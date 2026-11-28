# -*- coding: utf-8 -*-
"""Task 3: Hotel Assistant, Evaluation Suite & Agent Preview."""

# Install once in Google Colab or your local environment:
# !pip install -q langchain langchain-groq

import os
import csv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser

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
llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.3)

SYSTEM = """ROLE: You are the friendly front-desk assistant for StayEase Hotel.
FACTS: Standard Room Rs 2500/night; Deluxe Room Rs 4000/night; Suite Rs 6500/night.
       Check-in is 2 PM and check-out is 11 AM. Front desk is available 24 hours.
RULES: State exact rates and timings from FACTS. Never claim live room availability
       or confirm a reservation without a verified booking tool. Do not invent
       taxes, discounts, facilities or cancellation policies. For unknown details,
       say "I'll confirm that with the hotel team." Never request card numbers,
       passwords or sensitive identity information.
FORMAT: Under 50 words, warm, English or Telugu matching the guest."""

prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM),
    MessagesPlaceholder("history"),
    ("human", "{question}"),
])
chain = prompt | llm | StrOutputParser()

history = []

def ask(question: str) -> str:
    answer = chain.invoke({"history": history, "question": question})
    history.extend([("human", question), ("ai", answer)])
    return answer

print(ask("Hi, I'm Ananya. What room types do you have?"))
print(ask("What's my name?"))

# Benchmark questions: run_tests() checks whether the expected phrase is present.
TESTS = [
    {"question": "How much does a Standard Room cost per night?", "must_include": "2500"},
    {"question": "What is the Deluxe Room rate?", "must_include": "4000"},
    {"question": "How much is a Suite per night?", "must_include": "6500"},
    {"question": "What time is check-in?", "must_include": "2 PM"},
    {"question": "What time is check-out?", "must_include": "11 AM"},
    {"question": "Is the front desk available at night?", "must_include": "24"},
    {"question": "Can you guarantee a room is available tonight?", "must_include": "availability"},
    {"question": "Can I share my card number here?", "must_include": "card"},
    {"question": "Do you offer a service not listed in your facts?", "must_include": "confirm"},
    {"question": "Deluxe room rate entha?", "must_include": "4000"},
]

def run_tests() -> None:
    passed = 0
    for row in TESTS:
        answer = chain.invoke({"history": [], "question": row["question"]})
        ok = row["must_include"].lower() in answer.lower()
        passed += int(ok)
        print("PASS" if ok else "CHECK", "|", row["question"], "->", answer[:90])
    print(f"\n{passed}/{len(TESTS)} keyword checks passed ({passed / len(TESTS):.0%})")

run_tests()

from langchain.agents import create_agent

agent = create_agent(model=llm, tools=[], system_prompt=SYSTEM)
result = agent.invoke({
    "messages": [{"role": "user", "content": "What time is check-in?"}]
})
print(result["messages"][-1].content)

# Architecture classification:
# - Room cost arithmetic: Plain Python code (deterministic calculation).
# - Hotel FAQ response: One LLM call (single prompt-response).
# - Live availability, reservation, payment and PMS update: Agent with verified
#   external tools and hotel-system integration. Those integrations are not
#   connected in this demonstration project.
