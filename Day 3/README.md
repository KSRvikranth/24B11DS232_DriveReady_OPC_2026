# Task 3: LangChain Hotel Assistant, Evaluation Suite & Agent Preview

## 1. What the Task Is & System Chosen
- **Goal:** Build a stateful conversational assistant in LangChain (`ChatPromptTemplate`, `MessagesPlaceholder`, `StrOutputParser`) using Groq (`openai/gpt-oss-20b`), test it against a custom benchmark, and preview a LangChain agent (`create_agent`).
- **Selected Business System:** **StayEase Hotel**, a demonstration hotel front-desk assistant.
- **Environment:** Google Colab (Python 3) or local Python, with the Groq key loaded from Colab Secrets or an environment variable.

## 2. Core Implementation
1. **Setup:** Loads the existing Groq API key configuration and initializes `ChatGroq(model="openai/gpt-oss-20b", temperature=0.3)`.
2. **Conversational Chain with Memory:** Builds the LCEL pipeline `prompt | llm | StrOutputParser()` using `MessagesPlaceholder("history")` and `ask(question)`. The assistant can retain a guest's name and context across turns.
3. **Automated Test Runner:** `run_tests()` checks ten hotel questions against expected keywords. These are simple keyword checks, not a complete semantic or factual evaluation.
4. **LangChain Agent Preview:** Initializes `create_agent(model=llm, tools=[], system_prompt=SYSTEM)` to demonstrate the agent interface before adding verified hotel-system tools.

## 3. Hotel Facts Used
- Standard Room: Rs 2500 per night.
- Deluxe Room: Rs 4000 per night.
- Suite: Rs 6500 per night.
- Check-in: 2 PM.
- Check-out: 11 AM.
- Front desk: 24 hours.

These are sample values used to demonstrate the code. Replace them with the actual hotel's approved rates and policies.

## 4. Architecture Classification
- **Calculating room cost:** Plain Python code because arithmetic is deterministic.
- **Answering a hotel FAQ:** One LLM call using the known hotel facts.
- **Checking live inventory, creating a reservation, processing payment, or updating a PMS:** Requires an agent connected to verified hotel systems. Those live integrations are outside this sample.

## 5. How to Run
1. Install packages: `pip install langchain langchain-groq`.
2. Add the existing Groq key as the Colab Secret `Groq` or set `GROQ_API_KEY` locally.
3. Run `python task_3.py` (or execute the file in Colab).
4. Review the assistant examples and the benchmark output.

## Important Note
A passing keyword check does not prove that a response is fully correct. Review the answers manually before using the assistant with real guests.
