# -*- coding: utf-8 -*-
"""Day 6: Multi-Node Hotel Intent Router & Specialist Agents in LangGraph.

This script routes each guest message to a hotel FAQ specialist, booking
specialist, or general conversation node. The graph is stateless per invocation,
matching the Day 6 reference design; Day 5 contains thread-isolated memory.
"""

import os
from typing import Literal
from typing_extensions import TypedDict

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
from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel, Field
import chromadb

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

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

class Booking(BaseModel):
    """A hotel booking request collected from a guest conversation."""
    name: str = Field(description="Guest name")
    room_type: Literal["standard room", "deluxe room", "suite"] = Field(
        description="Requested room category"
    )
    guests: int = Field(description="Number of guests", ge=1, le=8)
    nights: int = Field(description="Number of nights", ge=1, le=30)
    check_in: str = Field(description="Check-in date as stated by the guest")
    urgent: bool = Field(description="True if urgent assistance was requested")

# Optional Google Sheets connection. A local console fallback is provided.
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
    except Exception:
        sh = gc.create("StayEase Hotel Bookings")
    ws = sh.sheet1
    if not ws.get_all_values():
        ws.append_row([
            "name", "room_type", "guests", "nights",
            "check_in", "urgent", "sample_total"
        ])
    print("Google Sheet ready:", sh.url)
except Exception as e:
    print("Google Sheets not connected; booking requests will be printed locally.")
    print("Details:", e)

@tool
def get_room_cost(room_type: str, nights: int = 1) -> str:
    """Calculate sample room charges in rupees for the requested number of nights.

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
    return f"{nights} night(s) x {room} = Rs {total} (sample rate; taxes/fees not included)."

@tool
def check_sample_availability(room_type: str) -> str:
    """Show demonstration room inventory only; not live hotel availability.

    Args:
        room_type: standard room, deluxe room, or suite
    """
    room = room_type.lower().strip()
    if room not in ROOM_INVENTORY_DEMO:
        return f"'{room_type}' is not a listed room category."
    return (
        f"Demo inventory shows {ROOM_INVENTORY_DEMO[room]} {room} room(s). "
        "This is sample data only; confirm actual availability with hotel staff or the live PMS."
    )

@tool
def log_booking(name: str, room_type: str, guests: int, nights: int,
                check_in: str, urgent: bool) -> str:
    """Record a guest booking request after all details are confirmed.
    This is a request log, not a confirmed reservation or payment."""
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
        f"check-in {booking.check_in}, sample total Rs {total}. "
        "This is not a confirmed reservation."
    )

# ChromaDB RAG knowledge base for hotel FAQ specialist.
HOTEL_FAQS = {
    "location": "StayEase Hotel is located at Main Road, Rajahmundry. Replace this sample address with the actual hotel address.",
    "checkin": "Standard check-in time is 2:00 PM.",
    "checkout": "Standard check-out time is 11:00 AM.",
    "frontdesk": "The sample front desk is available 24 hours.",
    "cancellation": "Cancellation and refund rules are not configured. Please confirm with the hotel team.",
    "payment": "Payment methods are not configured. Please confirm with the hotel team.",
    "early": "Early check-in is subject to hotel approval and room readiness.",
    "late": "Late check-out is subject to hotel approval and room availability.",
    "restaurant": "Restaurant timings, menu, and room-service availability are not configured.",
    "parking": "Parking availability and charges are not configured.",
    "wifi": "Wi-Fi availability and access instructions must be confirmed with the hotel team.",
    "privacy": "Guests should not share payment-card numbers, passwords, or sensitive identity information in chat.",
    "availability": "Actual room availability must be confirmed using the hotel's live Property Management System. Demo inventory is not live availability."
}

chroma_client = chromadb.Client()
hotel_faq = chroma_client.get_or_create_collection(name="stayease_hotel_faq")
hotel_faq.upsert(ids=list(HOTEL_FAQS.keys()), documents=list(HOTEL_FAQS.values()))
print(hotel_faq.count(), "hotel FAQ facts stored")

@tool
def search_hotel_faq(question: str) -> str:
    """Search hotel policies and FAQs: location, check-in/check-out, front desk,
    cancellation, payment, early check-in, late check-out, restaurant, parking,
    Wi-Fi, privacy, and real availability rules. Use this for hotel policy questions."""
    results = hotel_faq.query(query_texts=[question], n_results=3)
    docs = results.get("documents", [[]])[0]
    if not docs:
        return "No matching information was found. Please confirm with the hotel team."
    return "\n".join(docs)

# ---------------------------------------------------------------------
# LangGraph state and structured intent classifier.
# ---------------------------------------------------------------------

class HotelState(TypedDict):
    message: str
    intent: str
    reply: str

class Intent(BaseModel):
    intent: Literal["booking", "faq", "other"] = Field(
        description=(
            "booking = wants to reserve, book, request, modify, or ask for a room booking; "
            "faq = asks about room prices, hotel facilities, check-in/check-out, location, "
            "payment, cancellation, parking, restaurant, Wi-Fi, or hotel policies; "
            "other = greetings or messages unrelated to hotel services"
        )
    )

classifier = llm.with_structured_output(Intent)

FAQ_PROMPT = """You answer guest questions for StayEase Hotel.
Use get_room_cost for room prices and search_hotel_faq for hotel policies.
Use check_sample_availability only when the guest asks about demonstration inventory.
Never claim demo inventory is live availability. Never invent hotel facilities,
payment methods, cancellation policies, discounts, or services. If information
is missing, say "I'll confirm that with the hotel team." Never request card
numbers, passwords, or sensitive identity information. Under 50 words.
Reply in the same language as the guest: English to English, Telugu to Telugu."""

BOOKING_PROMPT = """You assist guests with StayEase Hotel booking requests.
Use get_room_cost for sample totals. Before log_booking, collect and confirm
guest name, room type, number of guests, number of nights, and check-in date.
Ask for missing information; do not assume it. Only log after the guest confirms
the details. Explain that logging a request is not a confirmed reservation.
Never claim live room availability or payment confirmation. Never request card
numbers, passwords, or sensitive identity information. Under 60 words.
Reply in the same language as the guest: English to English, Telugu to Telugu."""

faq_agent = create_agent(
    model=llm,
    tools=[search_hotel_faq, get_room_cost, check_sample_availability],
    system_prompt=FAQ_PROMPT
)

booking_agent = create_agent(
    model=llm,
    tools=[get_room_cost, log_booking],
    system_prompt=BOOKING_PROMPT
)

def classify(state: HotelState) -> dict:
    """Classify the guest message into booking, FAQ, or other."""
    prompt = f"""Classify the guest message into exactly one intent:
'booking', 'faq', or 'other'.

booking: wants to book, reserve, or make a room request.
faq: asks about room prices, hotel policies, check-in/out, location, or facilities.
other: greeting or unrelated request.

Return the structured Intent object.

Guest message: {state['message']}"""
    parsed = classifier.invoke(prompt)
    return {"intent": parsed.intent}

def ask_agent(specialist, message: str) -> str:
    result = specialist.invoke({
        "messages": [{"role": "user", "content": message}]
    })
    return result["messages"][-1].content

def answer_faq(state: HotelState) -> dict:
    return {"reply": ask_agent(faq_agent, state["message"])}

def handle_booking(state: HotelState) -> dict:
    return {"reply": ask_agent(booking_agent, state["message"])}

def handle_other(state: HotelState) -> dict:
    return {
        "reply": (
            "Welcome to StayEase Hotel! I can help with room prices, hotel "
            "information, and booking requests."
        )
    }

def route(state: HotelState) -> str:
    return state["intent"]

builder = StateGraph(HotelState)
builder.add_node("classify", classify)
builder.add_node("faq", answer_faq)
builder.add_node("booking", handle_booking)
builder.add_node("other", handle_other)

builder.add_edge(START, "classify")
builder.add_conditional_edges(
    "classify",
    route,
    {
        "booking": "booking",
        "faq": "faq",
        "other": "other"
    }
)
builder.add_edge("faq", END)
builder.add_edge("booking", END)
builder.add_edge("other", END)

graph = builder.compile()

def run_message(message: str, show_steps: bool = True) -> str:
    """Run one guest message through the graph and return the final reply."""
    final_state = None
    if show_steps:
        for step in graph.stream(
            {"message": message, "intent": "", "reply": ""},
            stream_mode="updates"
        ):
            print("Graph update:", step)
            for node_update in step.values():
                if isinstance(node_update, dict) and "reply" in node_update:
                    final_state = node_update
    else:
        final_state = graph.invoke(
            {"message": message, "intent": "", "reply": ""}
        )
    return final_state["reply"] if final_state else "Sorry, I could not process that request."

if __name__ == "__main__":
    # Optional Mermaid graph visualization in Colab/Jupyter.
    try:
        from IPython.display import Image, display
        display(Image(graph.get_graph().draw_mermaid_png()))
    except Exception as e:
        print("Graph image display is unavailable in this environment:", e)

    tests = [
        "What is the check-in time and how much is a Deluxe Room?",
        "I'm Ananya. Please record a booking request for 2 guests in a Standard Room for 2 nights from 15 December.",
        "Good morning!",
        "Can I get early check-in and what is the cancellation policy?",
        "Deluxe room ki one night rate entha?"
    ]

    for message in tests:
        print("\nGuest:", message)
        print("Hotel Agent:", run_message(message, show_steps=True))
