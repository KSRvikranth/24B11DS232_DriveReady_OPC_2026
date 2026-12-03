import json
import logging
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from tools import llm
from agents import sales, marketing, owner_approval, operations, decline

log = logging.getLogger("team")


class TeamState(TypedDict, total=False):
    message: str
    reply: str
    booking: dict
    approved: bool
    invoice: str
    post: str
    done: list
    next: str


class Decision(BaseModel):
    next: Literal["marketing", "sales", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the StayEase Hotel AI team. Choose who works next.
- marketing: the HOTEL OWNER asks for a social post, offer announcement or promotion draft (messages starting "Owner:").
- sales: a GUEST asks a hotel question or wants to make a booking request.
- operations: a complete booking request exists and sales has finished; this route goes to manager approval first.
- FINISH: the request has been fully handled.
Do not choose operations for an incomplete booking. Each worker acts at most once per request."""


decider = llm.with_structured_output(Decision)


def supervisor(state: TeamState) -> dict:
    done = state.get("done", [])

    # Deterministic guards prevent repeated routing and agent loops.
    if state.get("approved") is True or "decline" in done or "operations" in done:
        nxt, why = "FINISH", "booking request already handled"
    elif "marketing" in done:
        nxt, why = "FINISH", "marketing draft completed"
    elif "sales" in done and not state.get("booking"):
        nxt, why = "FINISH", "guest question answered or booking details incomplete"
    elif "sales" in done and state.get("booking"):
        nxt, why = "operations", "complete booking request needs manager approval"
    else:
        summary = {
            "message": state["message"],
            "done": done,
            "has_booking": "booking" in state,
        }
        d = decider.invoke([
            ("system", SUPERVISOR_PROMPT),
            ("human", json.dumps(summary))
        ])
        nxt, why = d.next, d.reason

    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}


def route(state: TeamState) -> str:
    return state["next"]


def after_approval(state: TeamState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(TeamState)
for name, fn in [
    ("supervisor", supervisor),
    ("sales", sales),
    ("marketing", marketing),
    ("owner_approval", owner_approval),
    ("operations", operations),
    ("decline", decline),
]:
    builder.add_node(name, fn)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route,
    {
        "sales": "sales",
        "marketing": "marketing",
        "operations": "owner_approval",
        "FINISH": END,
    },
)
builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
for name in ["sales", "marketing", "operations", "decline"]:
    builder.add_edge(name, "supervisor")

graph = builder.compile(checkpointer=InMemorySaver())
