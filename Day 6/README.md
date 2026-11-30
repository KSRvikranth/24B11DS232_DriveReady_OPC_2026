# Task 6: Multi-Node Hotel Intent Router & Specialist Agents in LangGraph

## 1. Project Overview & Business Domain
- **Objective:** Replace a single monolithic hotel assistant with a structured **LangGraph `StateGraph`** router. It classifies incoming guest messages by intent (`booking`, `faq`, `other`), dispatches them through conditional edges to specialist agents, and streams node updates.
- **Selected Domain:** **StayEase Hotel** — routing room-booking requests, hotel FAQs/policies, room-cost questions, and general greetings.
- **Execution Environment:** Google Colab (Python 3) or local Python.

---

## 2. Graph Architecture & Routing Flow
```text
                    START
                      |
                      v
                  classify
             (ChatGroq + Intent)
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
       booking       faq        other
   (Booking Agent) (FAQ Agent) (Welcome)
          |           |           |
          +-----------+-----------+
                      |
                      v
                     END
```

---

## 3. Tech Stack & Configuration
| Component | Library / Service | Details |
|---|---|---|
| Graph Orchestration | `langgraph` | `StateGraph`, `START`, `END`, conditional edges, `graph.stream(..., stream_mode="updates")` |
| Intent Classifier | `pydantic` + `llm.with_structured_output(Intent)` | Restricts intent to `booking`, `faq`, or `other` |
| Specialist Agents | `langchain.agents.create_agent` | FAQ agent and booking agent with separate tools/prompts |
| LLM Provider | `langchain-groq` | `ChatGroq(model="openai/gpt-oss-20b", temperature=0.2)` |
| Vector Store (RAG) | `chromadb` | Hotel FAQ collection `stayease_hotel_faq` |
| Booking Validation | `pydantic` | Validates guest name, room type, guest count, nights, check-in date, urgency |
| Booking Log | `gspread` (optional) | Google Sheet `StayEase Hotel Bookings`; local console fallback |

## 4. State Schema, Classifier & Specialist Nodes

### A. Graph State (`HotelState`) & Intent Model (`Intent`)
- `HotelState` tracks `message`, `intent`, and `reply`.
- `Intent` constrains classifier output:
  - `booking`: booking, reservation, or room-request intent.
  - `faq`: room prices, hotel policies, location, check-in/out, or facilities.
  - `other`: greetings or unrelated messages.

### B. Nodes & Conditional Routing
| Node / Edge | Role |
|---|---|
| `classify` | Uses the structured-output classifier to set the intent. |
| `route` | Selects the next node from the classified intent. |
| `faq` | Calls the FAQ specialist with ChromaDB retrieval, room-cost, and demo-inventory tools. |
| `booking` | Calls the booking specialist with room-cost and validated booking-request logging tools. |
| `other` | Returns a welcome message explaining the assistant's hotel capabilities. |

## 5. Specialist Agent Rules
- FAQ specialist uses retrieved hotel facts and deterministic room-cost tools.
- Booking specialist must collect guest name, room type, guest count, number of nights, and check-in date before logging.
- Demo inventory must never be described as live room availability.
- A logged request is not a confirmed reservation.
- The assistant must not invent payment methods, facilities, cancellation policies, or discounts.
- The assistant must not request payment-card numbers, passwords, or sensitive identity information.
- English messages should receive English replies; Telugu messages should receive Telugu replies.

## 6. Streamed Execution & Test Messages
The script tests:
1. A room-price and check-in question (FAQ branch).
2. A complete room booking request (booking branch).
3. A greeting (other branch).
4. Early check-in and cancellation questions (FAQ branch).
5. A Telugu-English room-rate question (FAQ branch).

`graph.stream(..., stream_mode="updates")` prints each node update. The script also attempts to display the Mermaid graph in Colab/Jupyter.

## 7. Memory Behavior
Day 6 intentionally follows the source project's stateless-per-invocation graph design. Each `run_message()` call is independent; it does not attach a checkpointer. Day 5 demonstrates guest-thread memory using `InMemorySaver` and `thread_id`.

## 8. How to Run
1. Install dependencies:
   `pip install -U langchain langchain-core langchain-groq langgraph chromadb gspread google-auth pydantic typing-extensions`
2. In Google Colab, add the existing Groq API key as Secret **`Groq`** and enable Notebook access. Locally, set `GROQ_API_KEY`.
3. Run `python task_6.py` or execute the script in Colab.
4. If running in Colab, approve Google OAuth if prompted. The script opens or creates `StayEase Hotel Bookings`; otherwise it uses a local console fallback.
5. Inspect the Mermaid graph (if supported), the streamed node updates, and each specialist response.

## Important Notes
- Sample room rates are Standard Rs 2500, Deluxe Rs 4000, and Suite Rs 6500 per night.
- Sample hotel location and timings must be replaced with verified hotel details.
- The code logs booking requests; it does not confirm real reservations or process payments.
- Live inventory and booking confirmation require integration with the hotel's authorized Property Management System (PMS).
