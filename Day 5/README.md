# Task 5: Complete Hotel Management Assistant with ChromaDB RAG & Thread-Isolated Memory

## 1. Project Overview & Business Domain
- **Objective:** Build an end-to-end, stateful hotel assistant combining deterministic tool calling, **Retrieval-Augmented Generation (RAG)** via **ChromaDB**, **thread-isolated conversation memory** (`InMemorySaver` + `thread_id`), Pydantic-validated **Google Sheets** booking-request logging, out-of-scope guardrails, and a 12-question keyword evaluation benchmark.
- **Selected Domain:** **StayEase Hotel** — a demonstration front-desk assistant that answers hotel FAQs, calculates sample room costs, shows clearly labelled demonstration inventory, and records booking requests.
- **Execution Environment:** Google Colab (Python 3) or local Python.

---

## 2. Architecture & Request Flow
```text
Guest Message (with thread_id)
       |
       v
LangGraph Checkpointer (InMemorySaver) ---> Loads/saves guest-specific conversation history
       |
       v
LangChain Agent (create_agent + ChatGroq: openai/gpt-oss-20b, temp=0.2)
       |-- get_room_cost(room_type, nights) ------> Sample room total calculation
       |-- check_sample_availability(room_type) -> Demo inventory only; not live availability
       |-- search_hotel_faq(question) ------------> ChromaDB semantic search
       `-- log_booking(...) ----------------------> Pydantic validation + Google Sheets/local log
       |
       v
Grounded response (under 60 words, English or Telugu)
```

---

## 3. Tech Stack & Configuration
| Component | Library / Service | Details |
|---|---|---|
| LLM Provider | `langchain-groq` (`ChatGroq`) | `openai/gpt-oss-20b`, `temperature=0.2`, `max_retries=3` |
| Agent & Memory | `langchain`, `langgraph` | `create_agent` with `InMemorySaver()` and guest `thread_id` |
| Vector Store (RAG) | `chromadb` | In-memory collection `stayease_hotel_faq` |
| Data Validation | `pydantic` | `Booking` schema: room category, guest count, nights, check-in date |
| Database / Logging | `gspread`, `google.colab.auth` | Optional Google Sheet: `StayEase Hotel Bookings`; console fallback |
| Secrets | `google.colab.userdata` / environment | Existing Groq Secret name `Groq`, fallback `GROQ_API_KEY` |

## 4. Tools & Data Schema Reference

### A. Pydantic Booking Schema
| Field | Type / Constraint | Description |
|---|---|---|
| `name` | `str` | Guest name |
| `room_type` | `Literal["standard room", "deluxe room", "suite"]` | Valid room category |
| `guests` | `int`, 1–8 | Number of guests |
| `nights` | `int`, 1–30 | Number of nights |
| `check_in` | `str` | Check-in date as stated by the guest |
| `urgent` | `bool` | Whether urgent assistance was requested |

### B. Agent Tools
| Tool | Responsibility |
|---|---|
| `get_room_cost` | Calculates sample room totals using the configured rates |
| `check_sample_availability` | Shows demo inventory and explicitly warns that it is not live availability |
| `search_hotel_faq` | Retrieves hotel facts and policies from ChromaDB |
| `log_booking` | Validates and records a booking request; does not confirm a reservation or payment |

## 5. Hotel Knowledge Base
The ChromaDB collection contains 16 demonstration facts covering:
- Hotel location and front-desk hours.
- Check-in and check-out times.
- Standard, Deluxe, and Suite sample rates.
- Booking information and live-availability limitation.
- Cancellation, payment, early check-in, and late check-out policy fallbacks.
- Restaurant, parking, Wi-Fi, and guest privacy information.

The sample address, rates, and timings must be replaced with the actual hotel's approved information. Unconfigured policies deliberately direct the guest to the hotel team instead of inventing an answer.

## 6. Thread-Isolated Memory
The `chat(thread_id, text)` function supplies a `thread_id` to the LangGraph checkpointer. Messages in one guest thread can be recalled in later turns, while a different thread has separate conversation history. `InMemorySaver` is in-memory only: conversation history is lost when the Python process stops.

## 7. Evaluation
`run_agent_tests()` runs 12 hotel questions in separate evaluation threads. It checks whether a required keyword appears in each answer. These checks are smoke tests only; a keyword pass does not prove factual correctness or safe booking behavior. Review responses manually before deployment.

## 8. How to Run
1. Install dependencies:
   `pip install -U langchain langchain-core langchain-groq langgraph chromadb gspread google-auth pydantic`
2. In Colab, add your existing Groq API key as Secret **`Groq`** and enable Notebook access. Locally, set `GROQ_API_KEY`.
3. Run `python task_5.py` or execute the script in Colab.
4. If using Colab, approve Google OAuth when prompted. The script opens or creates `StayEase Hotel Bookings`; if Sheets is unavailable, it prints request rows locally.
5. Review the RAG, memory-isolation, booking-request, and evaluation outputs.

## Important Safety & Deployment Notes
- Room prices, inventory, address, and timings are sample data.
- Demo inventory is not live room availability.
- A logged booking request is not a confirmed reservation.
- No payment is processed.
- Live inventory, reservation confirmation, cancellations/refunds, payments, and PMS synchronization require authorized integrations with the hotel's systems.
- Do not put API keys in source files or README documents.
