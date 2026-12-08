
import os
import json
import base64
import logging
import requests

from flask import Flask, request
from threading import Thread

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = 8775652777
GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
GITHUB_REPO = "kashifasr0-bit/sab-khelo-payment"
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]

API = f"https://api.telegram.org/bot{BOT_TOKEN}"
GITHUB_API = f"https://api.github.com/repos/{GITHUB_REPO}/contents/qr_data.json"


def telegram(method, data=None):
    r = requests.post(
        f"{API}/{method}",
        json=data or {},
        timeout=30
    )
    r.raise_for_status()
    return r.json()


def load_data():
    headers = {"Authorization": f"Bearer {GITHUB_TOKEN}"}
    r = requests.get(GITHUB_API, headers=headers, timeout=20)

    if r.status_code == 404:
        return {}, None

    r.raise_for_status()
    result = r.json()
    content = base64.b64decode(result["content"]).decode()
    return json.loads(content), result["sha"]


def save_data(data):
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json"
    }

    old, sha = load_data()
    content = base64.b64encode(
        json.dumps(data).encode()
    ).decode()

    payload = {
        "message": "Update payment QR data",
        "content": content
    }

    if sha:
        payload["sha"] = sha

    r = requests.put(
        GITHUB_API,
        headers=headers,
        json=payload,
        timeout=20
    )
    r.raise_for_status()


def send_message(chat_id, text, keyboard=None):
    data = {"chat_id": chat_id, "text": text}
    if keyboard:
        data["reply_markup"] = keyboard
    return telegram("sendMessage", data)


def handle_update(update):
    if "callback_query" in update:
        query = update["callback_query"]
        telegram("answerCallbackQuery", {
            "callback_query_id": query["id"]
        })

        if query["data"] == "show_qr":
            data, _ = load_data()
            qr = data.get("qr_file_id")

            if qr:
                telegram("sendPhoto", {
                    "chat_id": query["message"]["chat"]["id"],
                    "photo": qr,
                    "caption": "💰 Payment ke liye QR scan karein."
                })
            else:
                send_message(
                    query["message"]["chat"]["id"],
                    "Abhi QR upload nahi hua hai."
                )
        return

    message = update.get("message")
    if not message:
        return

    user_id = message.get("from", {}).get("id")
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    text = message.get("text", "")

    if text.startswith("/start"):
        send_message(
            chat_id,
            "Welcome! Admin apna QR photo yahan bhej sakte hain. "
            "Group mein /setup command se payment button lagayein."
        )
        return

    if user_id != ADMIN_ID:
        return

    if text.startswith("/setup"):
        if chat.get("type") not in ("group", "supergroup"):
            send_message(chat_id, "Ye command apne group mein bhejein.")
            return

        data, _ = load_data()
        data["group_chat_id"] = chat_id
        save_data(data)

        keyboard = {
            "inline_keyboard": [[
                {
                    "text": "💰 UPI PAYMENT",
                    "callback_data": "show_qr"
                }
            ]]
        }

        result = send_message(
            chat_id,
            "💰 SAB KHELO SAB JEETO\n\n"
            "Payment ke liye neeche button dabayein.",
            keyboard
        )

        try:
            telegram("pinChatMessage", {
                "chat_id": chat_id,
                "message_id": result["result"]["message_id"],
                "disable_notification": True
            })
        except Exception:
            logging.exception("Pin failed")
        return

    if message.get("photo") and chat.get("type") == "private":
        qr_id = message["photo"][-1]["file_id"]
        data, _ = load_data()
        data["qr_file_id"] = qr_id
        save_data(data)

        send_message(
            chat_id,
            "✅ Naya QR code save ho gaya!\n"
            "Ab group ke UPI PAYMENT button se naya QR dikhega."
        )


@app.route("/", methods=["GET"])
def home():
    return "Sab Khelo Payment Bot is running!"


@app.route("/webhook", methods=["POST"])
def webhook():
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
        return "Unauthorized", 403

    try:
        handle_update(request.get_json(force=True))
    except Exception:
        logging.exception("Update processing failed")

    return "OK", 200


def set_webhook():
    url = os.environ.get("RENDER_EXTERNAL_URL")
    if url:
        telegram("setWebhook", {
            "url": url.rstrip("/") + "/webhook",
            "secret_token": WEBHOOK_SECRET
        })


set_webhook()

