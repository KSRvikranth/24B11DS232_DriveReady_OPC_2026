import asyncio
import logging
import os
import uuid

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log"), logging.StreamHandler()],
)
logging.getLogger("httpx").setLevel(logging.WARNING)

from team import graph
from tools import MENU

log = logging.getLogger("team")
pending = {}  # thread_id -> customer chat_id


def run_team(payload, tid):
    config = {"configurable": {"thread_id": tid}, "recursion_limit": 15}
    return graph.invoke(payload, config)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Welcome to StayEase Hotel! Ask about room rates, check-in/check-out, "
        "hotel information, or send your room-booking request. Type /menu for room rates."
    )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(f"Your chat id is {update.effective_chat.id}")


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lines = ["StayEase Hotel — Sample Room Rates (per night):"]
    for room_type, price in MENU.items():
        lines.append(f"• {room_type.title()}: Rs {price}")
    lines.append("Rates are demonstration values; confirm current prices with the hotel.")
    await update.message.reply_text("\n".join(lines))


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    owner_chat_id = int(os.environ["OWNER_CHAT_ID"])
    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    if text.lower().startswith("owner:"):
        text = text[6:].strip()
    if chat_id == owner_chat_id:
        text = "Owner: " + text

    tid = str(uuid.uuid4())
    log.info(
        "telegram: new request from %s",
        "owner" if chat_id == owner_chat_id else "guest"
    )

    try:
        result = await asyncio.to_thread(
            run_team, {"message": text, "done": []}, tid
        )
    except GraphRecursionError:
        await update.message.reply_text(
            "Sorry, that took longer than expected. The hotel team will follow up."
        )
        return
    except Exception:
        log.exception("team error")
        await update.message.reply_text(
            "Sorry, something went wrong. Please try again in a minute."
        )
        return

    if "__interrupt__" in result:
        booking = result["__interrupt__"][0].value["booking"]
        pending[tid] = chat_id

        buttons = InlineKeyboardMarkup(
            [[
                InlineKeyboardButton("Approve", callback_data=f"yes|{tid}"),
                InlineKeyboardButton("Decline", callback_data=f"no|{tid}"),
            ]]
        )

        await context.bot.send_message(
            owner_chat_id,
            f"New hotel booking request: {booking['name']} · {booking['guests']} guest(s) · "
            f"{booking['nights']} night(s) · {booking['room_type']} · "
            f"{booking['check_in_date']} · Rs {booking['total']}",
            reply_markup=buttons,
        )
        await update.message.reply_text(
            "Your booking request has been sent to the hotel manager for approval. "
            "It is not confirmed until the hotel verifies live room availability."
        )
        return

    await update.message.reply_text(
        result.get("reply", "Thank you for contacting StayEase Hotel.")
    )


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    owner_chat_id = int(os.environ["OWNER_CHAT_ID"])
    query = update.callback_query
    await query.answer()

    if query.from_user.id != owner_chat_id:
        await query.answer("Only the configured hotel manager can approve.", show_alert=True)
        return

    answer, tid = query.data.split("|", 1)
    customer = pending.pop(tid, None)
    if customer is None:
        await query.edit_message_text("This booking request has already been handled or expired.")
        return

    try:
        result = await asyncio.to_thread(
            run_team, Command(resume=answer), tid
        )
        await query.edit_message_text(
            query.message.text + ("\n\nManager decision: Approved" if answer == "yes"
                                  else "\n\nManager decision: Declined")
        )
        await context.bot.send_message(
            customer,
            result.get("reply", "The hotel manager has processed your request.")
        )
    except Exception:
        log.exception("approval resume failed")
        await query.edit_message_text(query.message.text + "\n\nCould not complete this action.")
        await context.bot.send_message(
            customer,
            "The hotel could not complete the approval workflow. Please contact the front desk."
        )


def main() -> None:
    if not os.getenv("TELEGRAM_BOT_TOKEN"):
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your .env file.")
    if not os.getenv("OWNER_CHAT_ID"):
        raise RuntimeError("Set OWNER_CHAT_ID in your .env file.")

    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
