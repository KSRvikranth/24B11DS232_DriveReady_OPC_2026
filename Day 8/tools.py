import csv
import os
from pathlib import Path
import chromadb
from dotenv import load_dotenv
from langchain.tools import tool
from langchain_groq import ChatGroq

load_dotenv()

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

# Demonstration rates per room per night (Rs).
MENU = {
    "standard room": 2500,
    "deluxe room": 4000,
    "suite": 6500,
}

# The sample hotel front desk is available 24 hours.
HOURS = {
    "mon": "24 hours",
    "tue": "24 hours",
    "wed": "24 hours",
    "thu": "24 hours",
    "fri": "24 hours",
    "sat": "24 hours",
    "sun": "24 hours",
}

FAQS = {
    "location": "StayEase Hotel is located at Main Road, Rajahmundry. This is sample address data; confirm the actual hotel address.",
    "checkin": "The sample check-in time is 2:00 PM.",
    "checkout": "The sample check-out time is 11:00 AM.",
    "frontdesk": "The sample front desk is available 24 hours every day.",
    "parking": "Parking availability and charges have not been configured. Please confirm with the hotel team.",
    "restaurant": "Restaurant timings, menu, and room-service availability have not been configured. Please confirm with the hotel team.",
    "wifi": "Wi-Fi availability and access instructions must be confirmed with the hotel team.",
    "payments": "Accepted payment methods have not been configured. Please confirm with the hotel team.",
    "cancellation": "Cancellation and refund policies have not been configured. Please confirm with the hotel team.",
    "early_checkin": "Early check-in is subject to hotel approval and room readiness.",
    "late_checkout": "Late check-out is subject to hotel approval and room availability.",
    "availability": "Actual room availability must be confirmed by hotel staff or the live Property Management System. Demo inventory is not live availability.",
    "privacy": "Guests should not share payment-card numbers, passwords, or sensitive identity information in chat.",
}

os.makedirs("data", exist_ok=True)
client = chromadb.PersistentClient(path="data/chroma")
faq = client.get_or_create_collection(name="stayease_hotel_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))


@tool
def get_price(room_type: str) -> str:
    """Look up the sample nightly room rate in Rs for Standard Room, Deluxe Room, or Suite."""
    key = room_type.strip().lower()
    if key in MENU:
        return f"{key.title()}: Rs {MENU[key]} per night (sample rate)."
    return f"Unknown room type '{room_type}'. Available: {', '.join(MENU.keys())}."


@tool
def is_open(day: str) -> str:
    """Check front-desk availability for a 3-letter day like mon, tue, wed, thu, fri, sat, sun."""
    key = day.strip().lower()[:3]
    if key not in HOURS:
        return f"Invalid day '{day}'. Use mon through sun."
    return f"{key.title()}: front desk available {HOURS[key]} (sample hotel information)."


@tool
def search_faq(query: str) -> str:
    """Search StayEase Hotel FAQs for location, check-in, check-out, parking, restaurant, Wi-Fi, payment, cancellation and policies."""
    res = faq.query(query_texts=[query], n_results=3)
    docs = res.get("documents", [[]])[0]
    return "\n".join(docs) if docs else "No matching hotel FAQ found. Please confirm with the hotel team."


def save_booking_csv(booking: dict, path: str = "data/bookings.csv") -> None:
    """Append one manager-approved booking request to the CSV file."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    is_new = not os.path.exists(path)
    fieldnames = [
        "name", "room_type", "guests", "nights",
        "check_in_date", "check_in_time", "urgent", "total"
    ]
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow({key: booking.get(key, "") for key in fieldnames})


def save_booking(booking: dict) -> None:
    """Save one manager-approved request to the local CSV file."""
    save_booking_csv(booking)
