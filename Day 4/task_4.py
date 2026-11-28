# -*- coding: utf-8 -*-
"""Task 4: Tool-Using Hotel Agent, Pydantic Validation & Google Sheets."""

# Install once in Google Colab or your local environment:
# !pip install -q langchain langchain-groq gspread

import os
from typing import Literal
from pydantic import BaseModel, Field
from langchain_groq import ChatGroq
from langchain.tools import tool

def load_groq_api_key():
    """Load the same Groq secret used by the reference project."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        try:
            from google.colab import userdata
            try:
                api_key = userdata.get("Groq")
            except Exception:
                api_key = userdata.get("GROQ_API_KEY")
        except Exception:
            api_key = None
    if not api_key:
        raise RuntimeError(
            "Add your Groq key as the Colab Secret 'Groq' or set GROQ_API_KEY."
        )
    os.environ["GROQ_API_KEY"] = api_key
    return api_key

load_groq_api_key()
llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

# Google Sheets is optional for local use. In Colab, authenticate with OAuth.
ws = None
try:
    from google.colab import auth
    import gspread
    from google.auth import default

    auth.authenticate_user()
    creds, _ = default()
    gc = gspread.authorize(creds)
    try:
        sh = gc.open("StayEase Hotel Bookings")
        ws = sh.sheet1
    except Exception:
        sh = gc.create("StayEase Hotel Bookings")
        ws = sh.sheet1
        ws.append_row(["name", "room_type", "guests", "nights", "check_in", "urgent", "total"])
    print("Sheet ready:", sh.url)
except ImportError:
    print("Google Sheets integration is unavailable in this environment; booking logs will be printed.")
except Exception as e:
    print("Google Sheets was not connected:", e)
    print("Booking logs will be printed instead.")

ROOM_RATES = {
    "standard room": 2500,
    "deluxe room": 4000,
    "suite": 6500
}

# Demonstration inventory only. Connect a real PMS before making availability claims.
SAMPLE_INVENTORY = {
    "standard room": 5,
    "deluxe room": 3,
    "suite": 1
}

class Booking(BaseModel):
    """A hotel booking request collected from a guest conversation."""
    name: str = Field(description="Guest name")
    room_type: Literal["standard room", "deluxe room", "suite"] = Field(
        description="Requested room category"
    )
    guests: int = Field(description="Number of guests", ge=1, le=8)
    nights: int = Field(description="Number of nights", ge=1, le=30)
    check_in: str = Field(description="Check-in date as stated by the guest")
    urgent: bool = Field(description="True if the guest requested urgent assistance")

@tool
def get_room_cost(room_type: str, nights: int = 1) -> str:
    """Calculate the sample total room rate in rupees for the requested number of nights.

    Args:
        room_type: standard room, deluxe room, or suite
        nights: Number of nights, from 1 to 30
    """
    room = room_type.lower().strip()
    if room not in ROOM_RATES:
        return f"'{room_type}' is not listed. Available categories: {', '.join(ROOM_RATES)}."
    if nights < 1 or nights > 30:
        return "Number of nights must be between 1 and 30."
    total = ROOM_RATES[room] * nights
    return f"{nights} night(s) x {room} = Rs {total} (sample room rate; taxes/fees not included)."

@tool
def check_sample_availability(room_type: str) -> str:
    """Check demonstration inventory only; this is not live hotel availability.

    Args:
        room_type: standard room, deluxe room, or suite
    """
    room = room_type.lower().strip()
    if room not in SAMPLE_INVENTORY:
        return f"'{room_type}' is not a listed room category."
    count = SAMPLE_INVENTORY[room]
    return (
        f"Demo inventory shows {count} {room} room(s). This is sample data only; "
        "contact hotel staff or the live PMS to confirm actual availability."
    )

@tool
def log_booking(name: str, room_type: str, guests: int, nights: int,
                check_in: str, urgent: bool) -> str:
    """Log a guest booking request after the guest has confirmed all required details.
    This records a request; it does not confirm a real reservation or payment."""
    try:
        booking = Booking(
            name=name,
            room_type=room_type.lower().strip(),
            guests=guests,
            nights=nights,
            check_in=check_in,
            urgent=urgent
        )
    except Exception as e:
        return f"Could not record the booking request: {e}. Ask the guest to correct it."

    total = ROOM_RATES[booking.room_type] * booking.nights
    row = [
        booking.name, booking.room_type, booking.guests, booking.nights,
        booking.check_in, "yes" if booking.urgent else "no", total
    ]
    try:
        if ws is not None:
            ws.append_row(row)
            destination = "Google Sheets"
        else:
            print("Booking request row:", row)
            destination = "the local console"
    except Exception as e:
        print("Google Sheets write failed:", e)
        print("Booking request row:", row)
        destination = "the local console"

    return (
        f"Booking request recorded in {destination}: {booking.name}, "
        f"{booking.room_type}, {booking.guests} guest(s), {booking.nights} night(s), "
        f"check-in {booking.check_in}, sample room total Rs {total}. "
        "This is a request log, not a confirmed reservation."
    )

from langchain.agents import create_agent

SYSTEM = """ROLE: You are the friendly front-desk assistant for StayEase Hotel.
FACTS: Sample rates per night: Standard Rs 2500, Deluxe Rs 4000, Suite Rs 6500.
       Check-in 2 PM; check-out 11 AM; front desk available 24 hours.
RULES: Always use get_room_cost for totals and check_sample_availability only
       when asked about the demonstration inventory. Clearly explain that the
       inventory is sample data and cannot confirm real availability.
       Never claim a reservation or payment is confirmed. Use log_booking only
       after collecting and confirming guest name, room type, guest count,
       number of nights and check-in date. Ask for missing details first.
       Never collect card numbers, passwords or sensitive identity information.
       Do not invent taxes, discounts, amenities or cancellation policies.
FORMAT: Under 60 words, warm, English or Telugu matching the guest."""

agent = create_agent(
    model=llm,
    tools=[get_room_cost, check_sample_availability, log_booking],
    system_prompt=SYSTEM
)

history = []

def chat(text: str) -> str:
    global history
    try:
        result = agent.invoke({"messages": history + [{"role": "user", "content": text}]})
        history = result["messages"]
        last_message = history[-1]
        return last_message.content if isinstance(last_message.content, str) else str(last_message.content)
    except Exception as e:
        print("Agent error:", e)
        return "Sorry, I couldn't complete that request. Please try again or contact the front desk."

if __name__ == "__main__":
    print(chat("What is the price for two nights in a Deluxe Room?"))
    print(chat("Please check the sample availability for a Suite."))
    print(chat("I'm Ananya. Please record a request for 2 guests in a Standard Room for 2 nights from 28 Nov."))

    # Inspect the execution trace (AI tool_calls -> ToolMessage -> final AIMessage).
    for m in history:
        if hasattr(m, "pretty_print"):
            m.pretty_print()

    # Structured extraction preview for an unformatted booking request.
    structured_llm = llm.with_structured_output(Booking)
    sample_message = (
        "Hi, I'm Ananya, need a deluxe room for 2 guests for 3 nights "
        "starting 5 Dec, urgent please."
    )
    try:
        print("Structured booking:", structured_llm.invoke(sample_message))
    except Exception as e:
        print("Structured extraction could not complete:", e)

    # Edge cases: unsupported room type and missing booking information.
    print("\n--- Edge Case Tests ---")
    print(chat("How much is a penthouse?"))
    print(chat("Please book a Suite for me."))  # Agent should ask for missing details.
