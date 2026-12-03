import logging
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import (
    llm, MENU, get_price, is_open, search_faq,
    save_booking, send_email
)

log = logging.getLogger("team")


class Booking(BaseModel):
    name: str = Field(description="Guest's full name")
    room_type: Literal["standard room", "deluxe room", "suite"] = Field(
        description="Requested room category"
    )
    guests: int = Field(description="Number of guests", ge=1, le=8)
    nights: int = Field(description="Number of nights", ge=1, le=30)
    check_in_date: str = Field(description="Check-in date as the guest said it")
    check_in_time: str = Field(description="Preferred check-in time, or 'not specified'")
    urgent: bool = Field(description="True if the guest asked for urgent assistance")


class BookingCheck(BaseModel):
    complete: bool = Field(
        description="True only if name, room_type, guests, nights and check_in_date are ALL given"
    )
    booking: Optional[Booking] = Field(
        default=None, description="Fill only when complete is true"
    )


SALES_PROMPT = """You are Front Desk & Guest Support for StayEase Hotel.
Use get_price, is_open and search_faq; never guess. If the guest wants to book,
collect name, room_type, guests, nights, check_in_date, check_in_time and whether
the request is urgent. Ask for missing information. When all required booking
details are available, calculate the sample total and say the manager must approve
the request. Never claim live room availability or final reservation confirmation.
Under 60 words. Reply in the guest's language (English or Telugu)."""

sales_agent = create_agent(
    model=llm, tools=[get_price, is_open, search_faq], system_prompt=SALES_PROMPT
)
checker = llm.with_structured_output(BookingCheck, method="json_schema")


def sales(state: dict) -> dict:
    result = sales_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {
        "reply": result["messages"][-1].content,
        "done": state.get("done", []) + ["sales"],
    }
    try:
        check = checker.invoke(state["message"])
        if check and check.complete and check.booking:
            booking = check.booking.model_dump()
            booking["total"] = MENU[booking["room_type"]] * booking["nights"]
            update["booking"] = booking
    except Exception as e:
        log.warning("sales checker fallback: %s", e)
    log.info("sales: booking=%s", update.get("booking"))
    return update


def marketing(state: dict) -> dict:
    post = llm.invoke(
        [
            (
                "system",
                "You write short, warm promotional posts for StayEase Hotel. "
                "Under 40 words. Never invent room rates, discounts, facilities, "
                "or offers that the owner did not provide.",
            ),
            ("human", state["message"]),
        ]
    ).content
    log.info("marketing: draft post written")
    return {
        "post": post,
        "reply": "Draft post for you to review:\n" + post,
        "done": state.get("done", []) + ["marketing"],
    }


def owner_approval(state: dict) -> dict:
    decision = interrupt(
        {"question": "Approve this hotel booking request?", "booking": state["booking"]}
    )
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}


def operations(state: dict) -> dict:
    booking = state["booking"]
    save_booking(booking)

    invoice = (
        f"BOOKING REQUEST · StayEase Hotel\n"
        f"{booking['name']} · {booking['guests']} guest(s) · "
        f"{booking['nights']} night(s) · {booking['room_type']}\n"
        f"Check-in: {booking['check_in_date']} {booking['check_in_time']}\n"
        f"Estimated room total: Rs {booking['total']}"
    )

    owner_email = __import__("os").getenv("OWNER_EMAIL")
    if owner_email:
        send_email(
            owner_email,
            f"Hotel booking request: {booking['name']} · Rs {booking['total']}",
            invoice,
        )

    log.info("operations: saved booking request, estimated total Rs %s", booking["total"])
    return {
        "invoice": invoice,
        "reply": (
            f"Your booking request has been approved by the manager, {booking['name']}.\n"
            f"{invoice}\nThe hotel team must verify live room availability before final confirmation."
        ),
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    log.info("decline: manager said no")
    return {
        "reply": "Sorry, the manager did not approve this booking request. Please contact the hotel front desk."
    }
