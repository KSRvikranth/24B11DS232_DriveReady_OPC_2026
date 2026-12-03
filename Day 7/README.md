# Task 7: Human-in-the-Loop Manager Approval Graph & Local VS Code Setup in LangGraph

## 1. Project Overview & Business Domain
- **Objective:** Build a local Visual Studio Code project featuring a four-node **LangGraph** (`StateGraph`) workflow with `InMemorySaver` checkpointing, Pydantic structured extraction, and a human-in-the-loop (`interrupt()`) manager approval gate before saving a booking request.
- **Selected Domain:** **StayEase Hotel** — extracting structured room-booking details from guest messages, pausing execution for Hotel Manager confirmation (`yes` / `no`), and logging manager-approved requests to `data/bookings.csv`.
- **Execution Environment:** Visual Studio Code (`Python 3`, `.venv` virtual environment, local terminal CLI).

---

## 2. Graph Architecture & Approval Flow
```text
                    ┌───────────┐
                    │   START   │
                    └─────┬─────┘
                          ▼
                    ┌──────────────┐
                    │ receptionist │  (ChatGroq + structured HotelBooking)
                    └─────┬────────┘
                          ▼
                    ┌─────────────────┐
                    │ manager_approval│  (interrupt() — waits for manager)
                    └───────┬─────────┘
                ┌───────────┴───────────┐
                ▼ (approved == True)    ▼ (approved == False)
        ┌────────────────┐       ┌──────────────┐
        │ reservations   │       │   decline    │
        │ (save CSV &    │       │ (polite      │
        │  reply)        │       │  rejection)  │
        └───────┬────────┘       └──────┬───────┘
                └───────────┬───────────┘
                            ▼
                          END
```

---

## 3. Tech Stack & Configuration
| Component | Library / Service | Details |
| :--- | :--- | :--- |
| **Graph Orchestration** | `langgraph` (`StateGraph`, `START`, `END`) | Four-node typed workflow with conditional branching and `Command(resume=...)` |
| **Persistence & Checkpointing** | `langgraph.checkpoint.memory` (`InMemorySaver`) | Per-booking `thread_id` persistence required to pause at `interrupt()` and resume |
| **Structured Extraction** | `pydantic` (`BaseModel`, `Field`) + `llm.with_structured_output(HotelBooking)` | Enforces room category, guest count, nights, date, time, and urgency |
| **LLM & Environment** | `langchain-groq` (`openai/gpt-oss-20b`), `python-dotenv` | Reads `GROQ_API_KEY` securely from local `.env` |
| **Storage & CLI Runner** | Python `csv`, `uuid` | Saves manager-approved requests to `data/bookings.csv` and isolates each request with a `thread_id` |

---

## 4. State Schema, Role Split & Approval Nodes

### A. Role Split (Receptionist vs. Reservations)
- **`receptionist`:** Extracts guest name, room type, number of guests, nights, check-in date, preferred time, and urgency. Calculates an estimated room total from the configured sample rates.
- **`manager_approval`:** Pauses execution with `interrupt(...)` and accepts `yes` / `y` as approval.
- **`reservations`:** Runs only after manager approval and appends the request to `data/bookings.csv`.
- **`decline`:** Returns a polite response without saving the request.

### B. Graph State (`HotelState`) & Hand-off Model (`HotelBooking`)
- `HotelState` tracks `message`, `booking`, `approved`, and `reply`.
- `HotelBooking` validates:
  - `guest_name`: Guest's full name.
  - `room_type`: Standard Room, Deluxe Room, or Suite.
  - `guests`: 1–8 guests.
  - `nights`: 1–30 nights.
  - `check_in_date`: Date stated by the guest.
  - `check_in_time`: Preferred arrival time, or `not specified`.
  - `urgent`: Whether urgent assistance was requested.

### C. Nodes & Conditional Routing
| Node / Edge | Role & Behavior |
|---|---|
| `receptionist` | Runs `extractor.invoke(state["message"])` and calculates `estimated_total = ROOM_RATES[room_type] * nights`. |
| `manager_approval` | Pauses for manager confirmation and sets `approved`. |
| `after_approval` | Routes to `reservations` if approved, otherwise `decline`. |
| `reservations` | Saves the approved request to `data/bookings.csv`. |
| `decline` | Leaves the CSV unchanged and returns a rejection message. |

---

## 5. Approval Flow & Validation Tests

| Guest Message | Manager Decision | Expected Result |
|---|---|---|
| `I'm Ravi, 2 guests, Deluxe Room for 2 nights from 15 Dec` | `yes` | Saves one manager-approved request with estimated total Rs 8000. |
| `I'm Ananya, 1 guest, Suite for 1 night from 20 Dec` | `no` | Does not save the request. |
| `Book a room for me` | Not reached if required fields cannot be extracted | Structured extraction may fail; CLI asks for complete booking details. |

**Important:** The manager approval is an internal approval of the request. The sample project does not query live hotel inventory or guarantee that the room is available.

---

## 6. Project File Layout (`Day 7/`)
| File | Responsibility |
|---|---|
| `tools.py` | Loads `.env`, initializes `ChatGroq`, defines sample `ROOM_RATES`, and saves approved requests to CSV. |
| `graph.py` | Defines `HotelBooking`, `HotelState`, all four nodes, conditional edges, and `InMemorySaver`. |
| `app.py` | Interactive terminal loop with a unique `uuid4()` thread ID and `Command(resume=answer)`. |
| `requirements.txt` | Lists the Python dependencies. |
| `.gitignore` | Excludes `.env`, `.venv/`, `__pycache__/`, and `data/`. |

---

## 7. Important Implementation Observation
Do not call `save_booking()` inside `manager_approval()` before `interrupt()`. LangGraph may replay the interrupted node when it resumes, which can create duplicate records. The save operation belongs in the `reservations` node, which runs only after approval.

---

## 8. How to Run
1. Open the `Day 7` folder in **Visual Studio Code**.
2. Create and activate a virtual environment:
   - `python -m venv .venv`
   - Windows PowerShell: `.venv\Scripts\Activate.ps1`
3. Install dependencies: `pip install -r requirements.txt`.
4. Create a `.env` file and add `GROQ_API_KEY=your_existing_groq_key`.
5. Run `python app.py`.
6. Test both `yes` and `no` manager decisions.

## Sample Data Notice
Standard Room Rs 2500, Deluxe Room Rs 4000, and Suite Rs 6500 per night are demonstration rates. Replace them with approved hotel rates. The CSV contains booking requests, not a live reservation/PMS record.
