# -*- coding: utf-8 -*-
"""Task 2: Stateful Multi-Turn Hotel Assistant Using Groq API."""

# Install once in Google Colab or your local environment:
# !pip install -q openai

import os
import json
import functools
from openai import OpenAI, RateLimitError, APIConnectionError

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

client = OpenAI(
    api_key=load_groq_api_key(),
    base_url="https://api.groq.com/openai/v1",
)

MODEL = "openai/gpt-oss-120b"

ROOM_RATES = {
    "standard room": 2500,
    "deluxe room": 4000,
    "suite": 6500
}

SYSTEM = f"""ROLE: You are the friendly front-desk assistant for StayEase Hotel.
FACTS: Sample room rates per night in rupees: {json.dumps(ROOM_RATES)}
       Check-in is 2 PM; check-out is 11 AM. Front desk is available 24 hours.
RULES: Always use the exact room rates in FACTS. Calculate room totals carefully.
       Do not claim availability or confirm a booking without a verified booking
       action. Do not invent taxes, discounts, facilities or cancellation terms.
       If information is missing, say "I'll confirm that with the hotel team."
       Never ask guests to share card numbers, passwords or sensitive ID details.
       Remember the guest's name and requirements during the conversation.
FORMAT: Under 50 words, warm, English or Telugu matching the guest."""

def log_call(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        print(f"   [log] {func.__name__}{args} -> {result!r}")
        return result
    return wrapper

@log_call
def get_room_cost(room_type: str, nights: int = 1) -> int:
    """Return the sample total room cost in rupees for the requested nights."""
    room = room_type.lower().strip()
    if room not in ROOM_RATES:
        raise ValueError(f"Room type not listed. Choose from: {', '.join(ROOM_RATES)}")
    if nights < 1:
        raise ValueError("Number of nights must be at least 1.")
    return ROOM_RATES[room] * nights

history = [{"role": "system", "content": SYSTEM}]
MAX_TURNS = 8

def chat(user_text: str) -> str:
    history.append({"role": "user", "content": user_text})
    recent = [history[0]] + history[1:][-MAX_TURNS:]
    try:
        response = client.chat.completions.create(
            model=MODEL, messages=recent, temperature=0.3
        )
        reply = response.choices[0].message.content or "Please try asking again."
    except RateLimitError:
        reply = "We're a little busy. Please try again in a minute."
    except APIConnectionError:
        reply = "I can't reach the server right now. Please try again shortly."
    history.append({"role": "assistant", "content": reply})
    return reply

if __name__ == "__main__":
    while True:
        text = input("You: ")
        if text.lower().strip() in ("bye", "exit", "quit"):
            print("Bot: Thank you for contacting StayEase Hotel!")
            break
        print("Bot:", chat(text))
