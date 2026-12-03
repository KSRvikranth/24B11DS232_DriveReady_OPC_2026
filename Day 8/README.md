# Task 8: Supervisor-Routed Hotel Management Team & Human-in-the-Loop Approval in LangGraph

## 1. Project Overview & Business Domain
- **Objective:** Build a multi-agent **LangGraph** team with a supervisor, a hotel front-desk/sales agent, a marketing agent, manager approval, and operations. The graph uses `InMemorySaver`, Pydantic structured extraction, conditional routing, and an approval pause before recording a booking request.
- **Selected Domain:** **StayEase Hotel** — answering hotel FAQs, collecting room-booking details, drafting owner-requested promotional posts, and recording manager-approved booking requests.
- **Execution Environment:** Visual Studio Code (`Python 3`, `.venv` virtual environment, local terminal CLI).

---

## 2. Graph Architecture & Team Flow
```text
                    ┌───────────┐
                    │   START   │
                    └─────┬─────┘
                          ▼
                    ┌───────────┐
         ┌─────────►│supervisor │◄─────────┐
         │          └─────┬─────┘          │
         │   ┌────────────┼────────────┐   │
         │   ▼ (sales)  ▼ (marketing)  ▼ (operations)
         │ ┌───────┐  ┌─────────┐  ┌──────────────┐
         │ │ sales │  │marketing│  │owner_approval│
         │ └───┬───┘  └────┬────┘  └──────┬───────┘
         │     │           │         ┌────┴────┐
         │     │           │   (yes) ▼         ▼ (no)
         │     │           │     ┌──────────┐┌───────┐
         │     │           │     │operations││decline│
         │     │           │     └────┬─────┘└───┬───┘
         │     │           │          │          │
         └─────┴───────────┴──────────┴──────────┘
                           ▼
                         FINISH
```

---

## 3. Tech Stack & Configuration
| Component | Library / Service | Details |
|---|---|---|
| **Graph Orchestration** | `langgraph` (`StateGraph`, `START`, `END`) | Supervisor-routed cyclic team graph with `InMemorySaver` and `Command(resume=...)` |
| **Specialist Agent & Tools** | `langchain.agents` (`create_agent`), `langchain.tools` (`@tool`) | `sales_agent` uses `get_price`, `is_open`, and `search_faq` |
| **Structured Outputs** | `pydantic` + `llm.with_structured_output(..., method="json_schema")` | Enforces `Booking`, `BookingCheck`, and supervisor `Decision` schemas |
| **Vector Store** | `chromadb` (`PersistentClient`) | Persistent `stayease_hotel_faq` collection in `data/chroma` |
| **Storage** | Python `csv` | Manager-approved booking requests in `data/bookings.csv` |
| **LLM & Observability** | `langchain-groq` (`openai/gpt-oss-20b`), `python-dotenv`, `logging` | Loads `GROQ_API_KEY` from `.env` and writes routing logs to `team.log` |

---

## 4. State Schema, Role Cards & Supervisor Routing

### A. Role Cards (StayEase Hotel)
- **`sales` (Front Desk & Guest Support):**
  - Answers hotel FAQs, room prices, and front-desk timing questions.
  - Collects guest name, room type, guest count, number of nights, check-in date/time, and urgency.
  - Uses `get_price`, `is_open`, and `search_faq`.
  - Does not write booking records directly or claim live room availability.
- **`marketing` (Hotel Promotions):**
  - Drafts short promotional posts when the hotel owner sends a message starting with `Owner:`.
  - Does not invent rates, discounts, facilities, or offers.
- **`owner_approval` (Hotel Manager):**
  - Pauses the graph using `interrupt(...)` and waits for `yes` / `no`.
- **`operations` (Reservations & Records):**
  - Saves the manager-approved request to `data/bookings.csv`.
  - Generates an estimated booking summary.
- **`decline`:**
  - Returns a polite message without saving an unapproved request.

### B. `TeamState` Contract
- `message`: guest or owner message.
- `reply`: final response for the CLI.
- `booking`: structured booking details and estimated total.
- `approved`: manager decision.
- `invoice`: estimated booking summary.
- `post`: marketing draft.
- `done`: completed worker names.
- `next`: supervisor's next routing choice.

### C. Nodes, Code Rules & Routing
| Node / Edge | Role & Behavior |
|---|---|
| `supervisor` | Applies deterministic completion guards, then uses `Decision` structured output for initial routing. |
| `route` | Maps the supervisor's choice to `sales`, `marketing`, `owner_approval`, or `END`. |
| `sales` | Runs the hotel assistant and uses `BookingCheck` to detect a complete booking request. |
| `marketing` | Creates a short promotional draft for owner review. |
| `owner_approval` | Pauses for manager confirmation. |
| `operations` / `decline` | Saves only manager-approved requests or returns a decline message. |

---

## 5. Multi-Agent Sign-Off Tests & Debugging Notes

### Sign-Off Scenarios (`app.py`)
| Test Prompt | Manager Decision | Expected Flow & Result |
|---|---|---|
| `What time is check-in?` | None | `supervisor -> sales -> FINISH`; answers using hotel FAQ information. |
| `I'm Ravi, 2 guests, Deluxe Room for 2 nights from 15 Dec` | `yes` | `supervisor -> sales -> owner_approval -> operations -> FINISH`; saves an approved request with estimated total Rs 8000. |
| Same complete booking request | `no` | `supervisor -> sales -> owner_approval -> decline -> FINISH`; CSV remains unchanged. |
| `Owner: write a post about a relaxing weekend stay` | None | `supervisor -> marketing -> FINISH`; returns a draft for owner review. |

### Debugging & Loop Prevention
1. The `sales()` function always returns its `update` dictionary, including when structured extraction is incomplete.
2. `supervisor()` contains deterministic completion guards so it does not repeatedly route the same message to `sales`.
3. The `owner_approval` node contains only the interrupt and decision logic. Saving happens in `operations`, avoiding duplicate side effects when LangGraph resumes an interrupted node.

---

## 6. Project Structure & How to Run
```text
Day 8/
├── tools.py            # ChatGroq, room rates, hours, ChromaDB FAQ, tools, CSV save
├── agents.py           # Booking schemas, sales, marketing, approval, operations, decline
├── team.py             # TeamState, Decision, supervisor, conditional routing, checkpointer
├── app.py              # CLI runner with thread IDs, interrupt resume, team.log
├── requirements.txt
└── README.md
```

### Run in VS Code
1. Open the `Day 8` folder in **Visual Studio Code**.
2. Create and activate `.venv`: `python -m venv .venv` then `.venv\Scripts\Activate.ps1` on Windows PowerShell.
3. Install packages: `pip install -r requirements.txt`.
4. Create `.env` and set `GROQ_API_KEY=your_existing_groq_key`.
5. Run `python app.py`.
6. Test hotel questions, complete booking requests with `yes` / `no`, and owner messages beginning with `Owner:`.

## Sample Data & Deployment Notes
- Sample room rates: Standard Rs 2500, Deluxe Rs 4000, Suite Rs 6500 per night.
- Sample location: Main Road, Rajahmundry. Verify the actual hotel's address before deployment.
- Sample front desk hours: 24 hours.
- The graph records a manager-approved booking request; it does not check live inventory, process payment, or create a confirmed PMS reservation.
