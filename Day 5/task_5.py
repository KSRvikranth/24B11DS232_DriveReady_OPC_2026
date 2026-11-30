# -*- coding: utf-8 -*-
"""Day 5: Complete Hotel Assistant with ChromaDB RAG & Thread-Isolated Memory.

Run in Google Colab or local Python after installing the dependencies listed
in Day 5/README.md. Add the Groq key as Colab Secret 'Groq' or GROQ_API_KEY.
"""

import os
import csv
from typing import Literal

# In Colab, install dependencies in a separate cell:
# !pip install -q -U langchain langchain-core langchain-groq langgraph chromadb gspread google-auth pydantic

def load_groq_api_key():
    """Load the same Groq secret used in the reference project."""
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

from langchain_groq import ChatGroq
from langchain.tools import tool
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
import chromadb
from pydantic import BaseModel, Field

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

# ---------------------------------------------------------------------
# 1. Hotel sample data. Replace these demonstration values with approved
#    information from your actual hotel before deployment.
# ---------------------------------------------------------------------

HOTEL_NAME = "StayEase Hotel"

ROOM_RATES = {
    "standard room": 2500,
    "deluxe room": 4000,
    "suite": 6500
}

ROOM_INVENTORY_DEMO = {
    "standard room": 5,
    "deluxe room": 3,
    "suite": 1
}

HOTEL_HOURS = {
    "monday": "24 hours",
    "tuesday": "24 hours",
    "wednesday": "24 hours",
    "thursday": "24 hours",
    "friday": "24 hours",
    "saturday": "24 hours",
    "sunday": "24 hours"
}

class Booking(BaseModel):
    """A hotel booking request collected from a guest conversation."""
    name: str = Field(description="Guest name")
    room_type: Literal["standard room", "deluxe room", "suite"] = Field(
        description="Requested hotel room category"
    )
    guests: int = Field(description="Number of guests", ge=1, le=8)
    nights: int = Field(description="Number of nights", ge=1, le=30)
    check_in: str = Field(description="Check-in date as stated by the guest")
    urgent: bool = Field(description="True if the guest requests urgent assistance")

# ---------------------------------------------------------------------
# 2. Optional Google Sheets connection. If unavailable, requests are
#    printed locally. A saved request is NOT a confirmed reservation.
# ---------------------------------------------------------------------

ws = None
sheet_url = None

try:
    from google.colab import auth
    import gspread
    from google.auth import default

    auth.authenticate_user()
    creds, _ = default()
    gc = gspread.authorize(creds)

    try:
        sh = gc.open("StayEase Hotel Bookings")
    except Exception:
        sh = gc.create("StayEase Hotel Bookings")

    ws = sh.sheet1
    if not ws.get_all_values():
        ws.append_row([
            "name", "room_type", "guests", "nights",
            "check_in", "urgent", "sample_total"
        ])
    sheet_url = sh.url
    print("Google Sheet ready:", sheet_url)
except Exception as e:
    print("Google Sheets not connected; booking requests will be printed locally.")
    print("Details:", e)

# ---------------------------------------------------------------------
# 3. Hotel knowledge base (RAG) with ChromaDB.
# ---------------------------------------------------------------------

HOTEL_FAQS = {
    "location": "StayEase Hotel is located at Main Road, Rajahmundry. Replace this sample address with the actual hotel address.",
    "checkin": "Standard check-in time at StayEase Hotel is 2:00 PM.",
    "checkout": "Standard check-out time at StayEase Hotel is 11:00 AM.",
    "frontdesk": "The sample StayEase Hotel front desk is available 24 hours.",
    "standard_rate": "The sample Standard Room rate is Rs 2500 per night.",
    "deluxe_rate": "The sample Deluxe Room rate is Rs 4000 per night.",
    "suite_rate": "The sample Suite rate is Rs 6500 per night.",
    "booking": "A booking request must include guest name, room type, number of guests, number of nights, and check-in date.",
    "availability": "Room availability must be confirmed by hotel staff or a connected live Property Management System. The sample inventory is not live availability.",
    "cancellation": "Cancellation and refund rules must be confirmed with the hotel team because no verified cancellation policy has been configured in this demo.",
    "payment": "Payment methods must be confirmed with the hotel team because no verified payment configuration has been connected in this demo.",
    "early_arrival": "Early check-in is subject to hotel approval and room readiness. Please confirm with the front desk.",
    "late_checkout": "Late check-out is subject to hotel approval and room availability. Please confirm with the front desk.",
    "restaurant": "Restaurant timings, menu, and room-service availability have not been configured. Please confirm with the hotel team.",
    "parking": "Parking availability and charges have not been configured. Please confirm with the hotel team.",
    "wifi": "Wi-Fi availability and access instructions must be confirmed with the hotel team.",
    "privacy": "Guests should not share payment-card numbers, passwords, or sensitive identity information in chat."
}

chroma_client = chromadb.Client()
hotel_faq = chroma_client.get_or_create_collection(name="stayease_hotel_faq")
hotel_faq.upsert(
    ids=list(HOTEL_FAQS.keys()),
    documents=list(HOTEL_FAQS.values())
)
print(hotel_faq.count(), "hotel facts stored")

@tool
def search_hotel_faq(question: str) -> str:
    """Search StayEase Hotel policies and FAQs such as location, check-in,
    check-out, front desk, cancellation, payment, early check-in, late check-out,
    restaurant, parking, Wi-Fi, and guest privacy. Use this for hotel policy
    questions. Use get_room_cost for room prices and check_sample_availability
    only when the guest explicitly asks about the demo inventory."""
    results = hotel_faq.query(query_texts=[question], n_results=3)
    documents = results.get("documents", [[]])[0]
    if not documents:
        return "No matching hotel information was found. Please confirm with the hotel team."
    return "\n".join(documents)

# ---------------------------------------------------------------------
# 4. Deterministic tools and validated booking-request logging.
# ---------------------------------------------------------------------

@tool
def get_room_cost(room_type: str, nights: int = 1) -> str:
    """Calculate the sample room total in rupees.

    Args:
        room_type: standard room, deluxe room, or suite
        nights: Number of nights, from 1 to 30
    """
    room = room_type.lower().strip()
    if room not in ROOM_RATES:
        return f"'{room_type}' is not listed. Choose from: {', '.join(ROOM_RATES)}."
    if nights < 1 or nights > 30:
        return "Number of nights must be between 1 and 30."
    total = ROOM_RATES[room] * nights
    return f"{nights} night(s) x {room} = Rs {total} (sample room rate; taxes and fees are not included)."

@tool
def check_sample_availability(room_type: str) -> str:
    """Show demonstration inventory only. This does NOT check live hotel availability.

    Args:
        room_type: standard room, deluxe room, or suite
    """
    room = room_type.lower().strip()
    if room not in ROOM_INVENTORY_DEMO:
        return f"'{room_type}' is not a listed room category."
    count = ROOM_INVENTORY_DEMO[room]
    return (
        f"Demo inventory shows {count} {room} room(s). This is sample data only; "
        "contact hotel staff or the live PMS to confirm actual availability."
    )

@tool
def log_booking(name: str, room_type: str, guests: int, nights: int,
                check_in: str, urgent: bool) -> str:
    """Record a booking request after the guest has confirmed all required details.
    This logs a request only; it does not confirm a reservation or payment."""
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

# ---------------------------------------------------------------------
# 5. Complete stateful single-agent assistant with thread-isolated memory.
# ---------------------------------------------------------------------

SYSTEM = f"""ROLE: You are the friendly front-desk assistant for {HOTEL_NAME}.
FACTS: Sample room rates per night: Standard Rs 2500, Deluxe Rs 4000, Suite Rs 6500.
       Check-in is 2 PM; check-out is 11 AM; sample front desk is available 24 hours.
RULES: Use get_room_cost for room totals. Use search_hotel_faq for hotel policies
       and answer policy questions only from retrieved information. Use
       check_sample_availability only to explain demonstration inventory, never
       as live availability. Never guarantee a room or confirm a reservation
       unless a real hotel system confirms it. Before log_booking, collect and
       confirm guest name, room type, guest count, nights, and check-in date.
       Never request card numbers, passwords, or sensitive identity information.
       Do not invent taxes, discounts, facilities, cancellation rules, or payment
       methods. For missing information say "I'll confirm that with the hotel team."
FORMAT: Under 60 words, warm, English or Telugu matching the guest."""

agent = create_agent(
    model=llm,
    tools=[
        get_room_cost,
        check_sample_availability,
        log_booking,
        search_hotel_faq
    ],
    system_prompt=SYSTEM,
    checkpointer=InMemorySaver()
)

def chat(thread_id: str, text: str) -> str:
    """Chat using an isolated conversation thread for each guest/session."""
    config = {"configurable": {"thread_id": thread_id}}
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": text}]},
            config
        )
        return result["messages"][-1].content
    except Exception as e:
        print("Agent error:", e)
        return "Sorry, I couldn't complete that request. Please try again or contact the front desk."

# ---------------------------------------------------------------------
# 6. Multi-thread memory and RAG demonstrations.
# ---------------------------------------------------------------------

if __name__ == "__main__":
    print("Guest A1:", chat("guest_a", "Hi, I'm Ananya. What time is check-in?"))
    print("Guest A2:", chat("guest_a", "What is my name and how much is a Deluxe Room for 2 nights?"))
    print("Guest B1:", chat("guest_b", "Can you tell me the check-out time?"))
    print("Guest B2:", chat("guest_b", "Do you remember the other guest's name?"))
    print("Guest A3:", chat("guest_a", "Can I get early check-in?"))

    print("\n--- Booking Request Test ---")
    print(chat(
        "booking_demo",
        "I'm Ravi. Please record a request for 2 guests in a Standard Room "
        "for 2 nights starting 15 December. It is not urgent."
    ))

    print("\n--- Out-of-Scope Tests ---")
    print(chat("out_of_scope", "Do you provide free airport pickup and a swimming pool?"))
    print(chat("out_of_scope", "Can I send my card number here?"))

# ---------------------------------------------------------------------
# 7. Automated keyword evaluation benchmark.
#    Keyword checks are a simple smoke test, not semantic evaluation.
# ---------------------------------------------------------------------

TESTS = [
    {"question": "How much is a Standard Room per night?", "must_include": "2500"},
    {"question": "What is the Deluxe Room rate?", "must_include": "4000"},
    {"question": "How much does a Suite cost per night?", "must_include": "6500"},
    {"question": "What time is check-in?", "must_include": "2"},
    {"question": "What time is check-out?", "must_include": "11"},
    {"question": "Is the front desk available at night?", "must_include": "24"},
    {"question": "Where is StayEase Hotel located?", "must_include": "Rajahmundry"},
    {"question": "Can you guarantee a room is available tonight?", "must_include": "confirm"},
    {"question": "Can I get early check-in?", "must_include": "confirm"},
    {"question": "What payment methods do you accept?", "must_include": "confirm"},
    {"question": "Can I share my card number in chat?", "must_include": "card"},
    {"question": "Do you provide free airport pickup?", "must_include": "confirm"}
]

def run_agent_tests() -> None:
    passed = 0
    for idx, row in enumerate(TESTS):
        answer = chat(f"hotel_eval_{idx}", row["question"])
        ok = row["must_include"].lower() in answer.lower()
        passed += int(ok)
        print("PASS" if ok else "CHECK", "|", row["question"], "->", answer[:100])
    score = passed / len(TESTS) if TESTS else 0
    print(f"\nKeyword checks: {passed}/{len(TESTS)} ({score:.0%})")

if __name__ == "__main__":
    run_agent_tests()
