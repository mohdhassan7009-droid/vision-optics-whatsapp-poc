"""FastAPI + pywa + Google Gemini WhatsApp AI agent backend for Vision Optics."""

import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from google import genai
from google.genai import types
from pywa import WhatsApp, filters
from pywa.types import Message

from shop_context import SHOP_CONTEXT

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("vision_optics")

PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
APP_ID = os.getenv("APP_ID") or None
APP_SECRET = os.getenv("APP_SECRET") or None
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

FALLBACK_REPLY = (
    "Thank you for messaging Vision Optics! We're experiencing a brief technical "
    "hiccup right now. Please try again in a moment, and we'll be happy to help."
)

app = FastAPI(title="Vision Optics WhatsApp AI Agent", version="0.1.0")

gemini_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
if not gemini_client:
    logger.warning("GEMINI_API_KEY is not set; incoming messages will receive the fallback reply.")

wa = WhatsApp(
    phone_id=PHONE_NUMBER_ID,
    token=WHATSAPP_TOKEN,
    server=app,
    verify_token=VERIFY_TOKEN,
    webhook_endpoint="/webhook",
    app_id=int(APP_ID) if APP_ID and APP_ID.isdigit() else APP_ID,
    app_secret=APP_SECRET,
    validate_updates=bool(APP_SECRET),
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Health check endpoint for Render keep-alive pings."""
    return {"status": "ok"}


def generate_ai_reply(user_message: str) -> str:
    """Generate a concise, grounded WhatsApp reply using Gemini 2.5 Flash."""
    if not gemini_client:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    response = gemini_client.models.generate_content(
        model="gemini-2.5-flash",
        contents=user_message,
        config=types.GenerateContentConfig(
            system_instruction=SHOP_CONTEXT,
        ),
    )
    reply_text = (response.text or "").strip()
    if not reply_text:
        raise RuntimeError("Gemini returned an empty response.")
    return reply_text


@wa.on_message(filters.text)
def handle_incoming_text(_: WhatsApp, msg: Message) -> None:
    """Handle incoming WhatsApp text messages and reply via Gemini."""
    user_text = (msg.text or "").strip()
    if not user_text:
        return

    sender = getattr(msg.from_user, "wa_id", "unknown")
    logger.info("Incoming message from %s", sender)

    try:
        reply_text = generate_ai_reply(user_text)
    except Exception:
        logger.exception("Failed to generate Gemini reply for %s", sender)
        reply_text = FALLBACK_REPLY

    try:
        msg.reply_text(reply_text)
    except Exception:
        logger.exception("Failed to send WhatsApp reply to %s", sender)
