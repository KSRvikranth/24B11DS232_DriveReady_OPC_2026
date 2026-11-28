# Task 2: Stateful Multi-Turn Assistant Using OpenAI-Compatible Groq API

## 1. What the Task Is
The objective is to build a stateful, multi-turn conversational assistant using the standard `openai` Python SDK connected to Groq's OpenAI-compatible endpoint (`https://api.groq.com/openai/v1`). The assistant retains conversation context, uses structured room-rate data, logs helper function calls, handles API errors, and runs interactively in a console loop.

## 2. Systems & Setup Chosen
- **Use-Case / Domain System Selected:** Front-desk virtual assistant for **StayEase Hotel**.
- **Execution Environment:** Google Colab (Python 3) or local Python.
- **API & Model Setup:** Groq API accessed through the `openai` Python client (`base_url="https://api.groq.com/openai/v1"`) using `model="openai/gpt-oss-120b"` at `temperature=0.3`.
- **Authentication:** Reuses the reference project's Groq secret name `Groq` in Colab Secrets, with `GROQ_API_KEY` as a fallback. Local runs use the `GROQ_API_KEY` environment variable.
- **Libraries Used:** `openai`, `json`, and `functools`.

## 3. How It Was Implemented
1. **Connected OpenAI Client to Groq:** Initialized `OpenAI` with the existing Groq key configuration and the Groq-compatible base URL.
2. **Structured Room Data & JSON Handling:** Defined `ROOM_RATES` for Standard, Deluxe, and Suite rooms and used JSON serialization for prompt facts.
3. **Designed the Constrained System Prompt:** Added check-in/check-out times, rules against inventing availability or booking confirmations, privacy safeguards, and a fallback for unknown hotel information.
4. **Added a Logged Helper Function:** Built `get_room_cost(room_type, nights)` with a custom `@log_call` decorator to calculate a sample stay total and log the result.
5. **Implemented Sliding-Window Memory & Error Handling:** Stored messages in `history`, retained the system prompt and recent turns, and handled `RateLimitError` and `APIConnectionError`.
6. **Built the Interactive Chat Loop:** Accepts guest questions until the user enters `bye`, `exit`, or `quit`.

## 4. How to Run
1. Install the dependency: `pip install openai`.
2. Add the Groq API key to Colab Secrets as `Groq` or set `GROQ_API_KEY` locally.
3. Run `task_2.py` in Colab or from a terminal.
4. Enter questions at the `You:` prompt and type `bye` to end the chat.

## Important Note
Room rates are sample demonstration values, not verified hotel prices. The helper function calculates costs but does not check real-time room inventory or create reservations.
