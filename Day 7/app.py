import uuid
from langgraph.types import Command
from graph import graph

print("StayEase Hotel booking approval demo. Type 'quit' to stop.")

while True:
    msg = input("\nGuest (or 'quit'): ").strip()
    if msg.lower() == "quit":
        break

    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    try:
        result = graph.invoke({"message": msg}, config)

        if "__interrupt__" in result:
            booking = result["__interrupt__"][0].value["booking"]
            print(
                f"\nMANAGER, approve? {booking['guest_name']} · "
                f"{booking['guests']} guest(s) · {booking['nights']} night(s) · "
                f"{booking['room_type']} · {booking['check_in_date']} "
                f"{booking['check_in_time']} · Rs {booking['estimated_total']}"
            )
            answer = input("yes / no: ").strip()
            result = graph.invoke(Command(resume=answer), config)

        print("Hotel Agent:", result["reply"])

    except Exception as e:
        print(
            "Hotel Agent: Sorry, I couldn't process that booking. Please provide "
            "guest name, room type, number of guests, nights, and check-in date."
        )
        print("   (error:", e, ")")
