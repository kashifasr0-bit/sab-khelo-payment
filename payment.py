
import json
import os
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8775652777
DATA_FILE = "qr_data.json"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id == ADMIN_ID:
        await update.message.reply_text(
            "Welcome Admin! Apna naya UPI QR photo yahan bhejiye."
        )
    else:
        await update.message.reply_text(
            "Welcome! Payment ke liye apne group mein UPI PAYMENT button dabayein."
        )


async def receive_qr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    photo = update.message.photo[-1]
    data = load_data()
    data["qr_file_id"] = photo.file_id
    save_data(data)

    await update.message.reply_text(
        "✅ Naya QR code save ho gaya!\n"
        "Ab group mein /updateqr command bhejkar QR button update karein."
    )


async def setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "💰 UPI PAYMENT",
            callback_data="show_qr"
        )]
    ])

    msg = await update.message.reply_text(
        "💰 SAB KHELO SAB JEETO\n\n"
        "Payment karne ke liye neeche button dabayein.",
        reply_markup=keyboard
    )

    try:
        await context.bot.pin_chat_message(
            chat_id=update.effective_chat.id,
            message_id=msg.message_id
        )
    except Exception as e:
        logger.warning("Pin error: %s", e)


async def update_qr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    data = load_data()
    if not data.get("qr_file_id"):
        await update.message.reply_text(
            "Pehle mujhe Private Chat mein naya QR photo bhejiye."
        )
        return

    await update.message.reply_text(
        "QR save hai. Payment button pehle se kaam karega."
    )


async def show_qr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = load_data()
    qr_id = data.get("qr_file_id")

    if not qr_id:
        await query.message.reply_text(
            "Abhi QR code upload nahi hua hai. Kripya Admin se sampark karein."
        )
        return

    await context.bot.send_photo(
        chat_id=query.message.chat_id,
        photo=qr_id,
        caption="💰 Payment ke liye QR code scan karein."
    )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN missing!")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("setup", setup))
    app.add_handler(CommandHandler("updateqr", update_qr))

    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & filters.PHOTO,
            receive_qr
        )
    )

    app.add_handler(
        CallbackQueryHandler(show_qr, pattern="^show_qr$")
    )

    print("Payment Bot Started!")
    app.run_polling()


if __name__ == "__main__":
    main()
