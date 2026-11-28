# Task 4: Tool-Using LangChain Hotel Agent, Pydantic Validation & Google Sheets Integration

## 1. What the Task Is & System Chosen
- **Goal:** Upgrade the conversational assistant into a LangChain Agent (`create_agent`) equipped with custom `@tool` functions, Pydantic input validation (`BaseModel`), structured extraction, execution trace inspection (`pretty_print()`), and optional Google Sheets persistence via `gspread`.
- **Selected Business System:** **StayEase Hotel** front-desk booking-request and room-rate assistant.
- **Environment & Setup:** Google Colab or local Python using `langchain`, `langchain-groq`, `pydantic`, and optionally `gspread`. The existing Groq key configuration is retained.

## 2. Core Implementation
1. **Setup & Google Sheet Initialization:** Initializes `ChatGroq(model="openai/gpt-oss-20b", temperature=0.2)`. In Colab, OAuth is used to open or create the `StayEase Hotel Bookings` spreadsheet. If Sheets is unavailable, booking requests are printed to the console.
2. **Pydantic Model & Custom Tools:**
   - `Booking` validates guest name, room category, guest count, nights, check-in date, and urgency.
   - `get_room_cost(room_type, nights)` calculates the sample room total.
   - `check_sample_availability(room_type)` displays demonstration inventory and explicitly warns that it is not live inventory.
   - `log_booking(...)` records a booking request in Google Sheets when connected, or prints it locally. It does not confirm a reservation or process payment.
3. **Stateful Agent Execution:** Creates an agent with the three tools and retains message history in `chat(text)`. The system prompt instructs the agent to ask for missing booking details and to avoid claiming that a request is a confirmed reservation.
4. **Trace Inspection & Edge-Case Testing:** Uses `pretty_print()` to inspect the agent messages and tests unsupported room types and incomplete booking requests.
5. **Structured Extraction:** Uses `llm.with_structured_output(Booking)` to demonstrate extracting a typed booking object from an informal guest message.

## 3. Sample Hotel Data
- Standard Room: Rs 2500 per night.
- Deluxe Room: Rs 4000 per night.
- Suite: Rs 6500 per night.
- Check-in: 2 PM; check-out: 11 AM.
- Demonstration inventory: 5 Standard, 3 Deluxe, 1 Suite.

All rates and inventory are sample data for development. Replace them with verified hotel details before operational use.

## 4. Booking & Safety Rules
- The agent must collect the guest name, room type, guest count, number of nights, and check-in date before logging a request.
- A logged request is not a confirmed reservation.
- No payment-card details, passwords, or sensitive identity information should be requested in chat.
- Live availability, actual reservations, payment processing, cancellation/refund handling, and PMS synchronization require integration with the hotel's approved systems. They are not implemented by this demonstration ZIP.

## 5. How to Run
1. Install packages: `pip install langchain langchain-groq gspread pydantic google-auth`.
2. Add the existing Groq key as the Colab Secret `Groq` or set `GROQ_API_KEY` locally.
3. Run `python task_4.py` or execute the file in Google Colab.
4. In Colab, approve Google OAuth if prompted. The script opens or creates `StayEase Hotel Bookings`.
5. Review the console output and, if connected, the Google Sheet rows.

## Important Note
This is a prototype assistant, not a complete production hotel management system. It does not connect to a live Property Management System (PMS), payment gateway, room-lock system, or channel manager. Validate all sample policies and connect authorized hotel systems before using it with real guests.
