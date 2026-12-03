import logging
import uuid
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log"), logging.StreamHandler()],
)

from team import graph

print(
    "Type a guest message, or start with 'Owner:' for hotel-owner requests. "
    "Type 'quit' to stop."
)

while True:
    msg = input("\n> ").strip()
    if msg.lower() == "quit":
        break

    config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "recursion_limit": 15
    }
    try:
        result = graph.invoke({"message": msg, "done": []}, config)

        if "__interrupt__" in result:
            booking = result["__interrupt__"][0].value["booking"]
            print(
                f"\nMANAGER, approve? {booking['name']} · {booking['guests']} guest(s) · "
                f"{booking['nights']} night(s) · {booking['room_type']} · "
                f"{booking['check_in_date']} · Rs {booking['total']}"
            )
            result = graph.invoke(
                Command(resume=input("yes / no: ").strip()),
                config
            )

        print("Hotel Agent:", result["reply"])

    except GraphRecursionError:
        print("Hotel Agent: Sorry, that took longer than expected. The hotel manager will follow up.")
    except Exception:
        logging.getLogger("team").exception("error")
        print("Hotel Agent: Sorry, something went wrong. Please try again.")
