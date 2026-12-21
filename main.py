"""FastAPI + pywa + Google Gemini WhatsApp AI agent backend for Vision Optics."""

import logging
import os

import httpx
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
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

FALLBACK_REPLY = (
    "Thank you for messaging Vision Optics! We're experiencing a brief technical "
    "hiccup right now. Please try again in a moment, and we'll be happy to help."
)

app = FastAPI(title="Vision Optics WhatsApp AI Agent", version="0.1.0")

gemini_client = (
    genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    if GEMINI_API_KEY
    else None
)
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


def _call_gemini(model_name: str, user_message: str) -> str:
    """Call Gemini generate_content for a specific model name."""
    response = gemini_client.models.generate_content(
        model=model_name,
        contents=user_message,
        config=types.GenerateContentConfig(
            system_instruction=SHOP_CONTEXT,
        ),
    )
    reply_text = (response.text or "").strip()
    if not reply_text:
        raise RuntimeError("Gemini returned an empty response.")
    return reply_text


def generate_ai_reply(user_message: str) -> str:
    """Generate a concise, grounded WhatsApp reply using Gemini."""
    if not gemini_client:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    try:
        return _call_gemini(GEMINI_MODEL, user_message)
    except Exception as exc:
        if "404" not in str(exc):
            raise
        logger.warning("Model %s returned 404; discovering available Flash models.", GEMINI_MODEL)
        flash_models = [
            m.name.removeprefix("models/")
            for m in gemini_client.models.list()
            if "flash" in (m.name or "").lower()
            and not any(x in (m.name or "").lower() for x in ("-tts", "-audio", "-image", "-live"))
            and "generateContent" in (getattr(m, "supported_actions", None) or [])
        ]
        if not flash_models:
            raise
        logger.info("Retrying with available Flash model: %s", flash_models[0])
        return _call_gemini(flash_models[0], user_message)


def send_whatsapp_reply(msg: Message, recipient: str, reply_text: str) -> None:
    """Reply via pywa, falling back to a direct Cloud API text POST if pywa fails."""
    try:
        msg.reply_text(reply_text)
        return
    except Exception:
        logger.warning("pywa msg.reply_text failed for %s; trying direct Cloud API send.", recipient, exc_info=True)

    url = f"https://graph.facebook.com/v25.0/{PHONE_NUMBER_ID}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "text",
        "text": {"body": reply_text},
    }
    response = httpx.post(
        url,
        headers={"Authorization": f"Bearer {WHATSAPP_TOKEN}"},
        json=payload,
        timeout=15.0,
    )
    if response.is_error:
        logger.error("Direct Cloud API send failed (%s): %s", response.status_code, response.text)
        response.raise_for_status()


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
        send_whatsapp_reply(msg, sender, reply_text)
    except Exception:
        logger.exception("Failed to send WhatsApp reply to %s", sender)
