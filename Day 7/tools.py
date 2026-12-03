import csv
import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0.2,
    max_retries=3
)

# Demonstration room rates in Rs per night.
# Replace these values with the hotel's approved rates.
ROOM_RATES = {
    "standard room": 2500,
    "deluxe room": 4000,
    "suite": 6500
}

def save_booking(booking: dict, path: str = "data/bookings.csv") -> None:
    """Save one manager-approved booking request to the local CSV file."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    is_new = not os.path.exists(path)
    fieldnames = [
        "guest_name", "room_type", "guests", "nights",
        "check_in_date", "check_in_time", "urgent", "estimated_total"
    ]
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow({key: booking.get(key, "") for key in fieldnames})
