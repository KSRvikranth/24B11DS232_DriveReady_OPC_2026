# Task 1: Constrained Hotel Assistant & Prompt Guard

## Overview
This task covers two parts using the Groq API:
1. **Constrained Domain Assistant:** Built with `langchain_groq` (`ChatGroq`, model `openai/gpt-oss-120b`, `temperature=0`) acting as the front-desk assistant for **StayEase Hotel**.
2. **Prompt Injection Detection:** Uses the `groq` SDK with `meta-llama/llama-prompt-guard-2-22m` to test whether an input attempts to override hotel-assistant instructions.

## Setup & API Key
- Install packages: `pip install langchain-groq groq`
- In Google Colab, add the existing Groq API key as the Secret **`Groq`** (or `GROQ_API_KEY`) and enable Notebook access.
- For local execution, set the environment variable `GROQ_API_KEY`.
- The script loads the key securely; do not paste the key into source code or README files.

## What the Code Does
- **System Prompt (`StayEase Hotel`):** Defines sample room rates (Standard Rs 2500, Deluxe Rs 4000, Suite Rs 6500 per night), check-in at 2 PM, check-out at 11 AM, and a 24-hour front desk.
- **`ask(question)` & Test Queries:** Sends system and user messages to `llm.invoke(...)` and tests room-rate and availability questions.
- **Prompt Guard Check:** Sends a prompt-injection test string to `meta-llama/llama-prompt-guard-2-22m`.

## Important Note
The hotel name, room rates, and timings are demonstration data for this adapted project. Replace them with verified details from the actual hotel before using it operationally. The assistant does not connect to a live Property Management System (PMS) in this task.
