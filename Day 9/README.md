# Task 9: Telegram Hotel Assistant, Manager Approval & Booking Operations

## 1. Project Overview & Business Domain
- **Objective:** Extend the multi-agent hotel team into a Telegram bot. Guests can ask hotel questions, view sample room rates, and submit booking requests. Complete booking requests are sent to the configured Hotel Manager for approval using Telegram inline buttons (`Approve` / `Decline`).
- **Selected Domain:** **StayEase Hotel** — a Telegram-based guest support and booking-request assistant with manager approval, booking storage, and optional email notification.
- **Execution Environment:** Visual Studio Code (`Python 3`, `.venv`, local terminal) with a Telegram bot created through BotFather.

---

## 2. Telegram & Approval Flow
```text
Guest Telegram Message
        |
        v
     Day 9 Bot
        |
        v
  LangGraph Supervisor
        |
   ┌────┴────────────┐
   ▼                 ▼
 sales            marketing
 (guest)          (owner only)
   |
   ▼
Booking details complete?
   |
   ▼
owner_approval interrupt
   |
   v
Hotel Manager Telegram message
   |
   ├── Approve ──> operations ──> Google Sheets / CSV + optional email
   |
   └── Decline ──> decline
   |
   v
Guest receives result
```

---

## 3. Tech Stack & Configuration
| Component | Library / Service | Details |
|---|---|---|
| Telegram Bot | `python-telegram-bot` | `/start`, `/myid`, `/menu`, text messages, inline approval buttons |
| Graph Orchestration | `langgraph` | Supervisor-routed graph, `InMemorySaver`, `Command(resume=...)` |
| Specialist Agents | `langchain` | Front-desk sales agent and owner marketing agent |
| LLM Provider | `langchain-groq` | `ChatGroq(model="openai/gpt-oss-20b", temperature=0.2)` |
| Hotel FAQ RAG | `chromadb` | Persistent `stayease_hotel_faq` collection in `data/chroma` |
| Booking Validation | `pydantic` | Guest, room type, guests, nights, check-in date/time, urgency |
| Booking Storage | `gspread` (optional) + CSV | Google Sheets when configured; local `data/bookings.csv` fallback |
| Email | Gmail SMTP (optional) | Sends a manager notification/invoice summary when configured |
| Configuration | `python-dotenv` | Reads API key and Telegram/optional integration settings from `.env` |

## 4. Telegram Commands & Roles

### Guest Commands
- `/start`: Welcome message and feature description.
- `/myid`: Displays the Telegram chat ID (useful when configuring the manager ID).
- `/menu`: Displays the sample room rates per night.
- Normal text: Routes the guest's question or booking request through the LangGraph team.

### Hotel Manager Actions
- Set `OWNER_CHAT_ID` to the manager's numeric Telegram chat ID.
- When a complete guest booking request is detected, the bot sends the manager a summary with **Approve** and **Decline** buttons.
- Only the configured manager account can use the approval buttons.
- Manager messages beginning with `Owner:` are routed to the marketing agent for a draft post.

## 5. Booking Workflow & Data
The booking request includes:
- Guest name.
- Room type: Standard Room, Deluxe Room, or Suite.
- Number of guests.
- Number of nights.
- Check-in date and preferred check-in time.
- Urgency flag.

After manager approval, `operations()` records the request in Google Sheets if configured, otherwise in `data/bookings.csv`. If Gmail settings and `OWNER_EMAIL` are configured, it also sends an email summary.

**Approval is not live inventory confirmation.** The hotel must verify availability in its authorized PMS before confirming the stay to the guest. No payment is processed by this project.

## 6. Environment Configuration
Create a `.env` file in the `Day 9` folder using `.env.example` as a guide:
- `GROQ_API_KEY`: the same Groq API key used by the earlier project stages.
- `TELEGRAM_BOT_TOKEN`: token generated for your Telegram bot via BotFather.
- `OWNER_CHAT_ID`: numeric Telegram chat ID of the hotel manager.
- Optional Google Sheets: `GOOGLE_SERVICE_ACCOUNT_FILE` and `SHEET_ID`.
- Optional Gmail: `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, and `OWNER_EMAIL`.

Never commit `.env`, `credentials.json`, or API keys to GitHub.

## 7. Project Structure
```text
Day 9/
├── agents.py           # Booking schemas, sales, marketing, approval, operations, decline
├── bot.py              # Telegram commands, guest messages, manager approval buttons
├── team.py             # TeamState, supervisor, routing, InMemorySaver checkpointer
├── tools.py            # ChatGroq, hotel FAQ RAG, rates, CSV/Sheets save, optional email
├── requirements.txt
├── .env.example
└── README.md
```

## 8. How to Run
1. Open the `Day 9` folder in VS Code.
2. Create and activate a virtual environment:
   - `python -m venv .venv`
   - Windows PowerShell: `.venv\Scripts\Activate.ps1`
3. Install dependencies: `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and fill in the Groq key, Telegram bot token, and manager chat ID.
5. Create a Telegram bot with BotFather and send `/start` to it.
6. Run `python bot.py`.
7. Send a guest message requesting a room. The configured manager receives approval buttons.
8. Test both approval and decline paths.

## 9. Important Notes
- Room prices and hotel address are demonstration values and must be replaced with verified hotel information.
- The bot uses in-memory LangGraph checkpointing. Pending approvals are lost if the bot process restarts.
- Google Sheets and Gmail are optional integrations; CSV storage is the local fallback.
- The project does not connect to a live Property Management System, check real-time inventory, take payments, or issue a final confirmed reservation.
