from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, ROOM_RATES, save_booking


class HotelBooking(BaseModel):
    """Structured booking details extracted from a guest message."""
    guest_name: str = Field(description="Guest's full name")
    room_type: Literal["standard room", "deluxe room", "suite"] = Field(
        description="Requested hotel room category"
    )
    guests: int = Field(description="Number of guests", ge=1, le=8)
    nights: int = Field(description="Number of nights", ge=1, le=30)
    check_in_date: str = Field(description="Check-in date as mentioned by the guest")
    check_in_time: str = Field(description="Preferred arrival time, or 'not specified'")
    urgent: bool = Field(description="True if the guest requests urgent assistance")


class HotelState(TypedDict, total=False):
    message: str
    booking: dict
    approved: bool
    reply: str


extractor = llm.with_structured_output(HotelBooking)


# Node 1: Receptionist (extracts and validates booking details)
def receptionist(state: HotelState) -> dict:
    booking = extractor.invoke(state["message"])
    details = booking.model_dump()
    details["estimated_total"] = ROOM_RATES[booking.room_type] * booking.nights
    return {"booking": details}


# Node 2: Hotel Manager Approval (pauses graph)
def manager_approval(state: HotelState) -> dict:
    decision = interrupt({
        "question": "Approve this hotel booking request?",
        "booking": state["booking"]
    })
    approved = str(decision).strip().lower() in ("yes", "y")
    return {"approved": approved}


# Node 3: Reservations / Operations (saves only after manager approval)
def reservations(state: HotelState) -> dict:
    booking = state["booking"]
    save_booking(booking)
    return {
        "reply": (
            f"Your booking request has been approved by the manager, "
            f"{booking['guest_name']}. {booking['room_type'].title()} for "
            f"{booking['guests']} guest(s), {booking['nights']} night(s), "
            f"from {booking['check_in_date']}. Estimated room total: "
            f"Rs {booking['estimated_total']}. The hotel team must still verify "
            f"live room availability before issuing final confirmation."
        )
    }


# Node 4: Decline
def decline(state: HotelState) -> dict:
    return {
        "reply": (
            "Sorry, the manager did not approve this booking request. "
            "Please contact the hotel front desk for assistance."
        )
    }


def after_approval(state: HotelState) -> str:
    return "reservations" if state["approved"] else "decline"


builder = StateGraph(HotelState)
builder.add_node("receptionist", receptionist)
builder.add_node("manager_approval", manager_approval)
builder.add_node("reservations", reservations)
builder.add_node("decline", decline)

builder.add_edge(START, "receptionist")
builder.add_edge("receptionist", "manager_approval")
builder.add_conditional_edges(
    "manager_approval",
    after_approval,
    {"reservations": "reservations", "decline": "decline"}
)
builder.add_edge("reservations", END)
builder.add_edge("decline", END)

graph = builder.compile(checkpointer=InMemorySaver())
