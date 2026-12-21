# Vision Optics — WhatsApp AI Agent (PoC)

A minimal, stateless WhatsApp AI agent backend for **Vision Optics**, built with **FastAPI**, **pywa** (Meta WhatsApp Cloud API), and **Google Gemini (`gemini-2.5-flash`)**, ready for free-tier deployment on **Render**.

## Project Structure

- `main.py` — FastAPI app, `pywa.WhatsApp` webhook integration (`/webhook`), `/health` endpoint, and Gemini text message handler.
- `shop_context.py` — `SHOP_CONTEXT` system instruction with Vision Optics details and placeholders for final store info.
- `requirements.txt` — Python dependencies (`fastapi`, `uvicorn`, `pywa`, `google-genai`, `python-dotenv`).
- `.env.example` — Environment variable template.
- `render.yaml` — Render Blueprint for a free-tier Web Service.

## Local Development

1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your `WHATSAPP_TOKEN`, `GEMINI_API_KEY`, `VERIFY_TOKEN`, and optionally `APP_ID` / `APP_SECRET`:
   ```bash
   cp .env.example .env
   ```
4. Run the server:
   ```bash
   uvicorn main:app --reload --port 8000
   ```
5. Verify health check:
   ```bash
   curl http://localhost:8000/health
   ```

## Deploy to Render (Free Tier)

1. Push this repository to GitHub (e.g., `vision-optics-whatsapp-poc`).
2. In the [Render Dashboard](https://dashboard.render.com/), choose **New + -> Blueprint** (or **Web Service**) and connect your repository.
3. Render will detect `render.yaml` (`pip install -r requirements.txt` and `uvicorn main:app --host 0.0.0.0 --port $PORT`).
4. Set the required environment variables in Render:
   - `WHATSAPP_TOKEN`
   - `GEMINI_API_KEY`
   - `VERIFY_TOKEN` (any secret string you choose)
   - `APP_ID` & `APP_SECRET` (optional for initial PoC, recommended for webhook signature validation)
5. Once live, your webhook callback URL will be:
   ```text
   https://<your-render-service>.onrender.com/webhook
   ```

## Configure Meta WhatsApp Webhook

1. Open **Meta for Developers** -> your App -> **WhatsApp** -> **Configuration**.
2. Under **Webhook**, click **Edit**:
   - **Callback URL:** `https://<your-render-service>.onrender.com/webhook`
   - **Verify token:** The exact `VERIFY_TOKEN` value you set in Render.
3. Click **Verify and save**.
4. Under **Webhook fields**, click **Manage** and subscribe to **`messages`**.

## Testing

1. In **Meta for Developers -> WhatsApp -> API Setup**, add your personal WhatsApp number to the **To** recipient list if using the test number (`+1 (555) 199-1504`).
2. Send a WhatsApp message to `+1 (555) 199-1504` (e.g., *"Hi, when are you opening?"* or *"I want to book an eye test"*).
3. You should receive a concise, Vision Optics-grounded reply from Gemini.
4. **Security reminder:** Rotate or replace the temporary `WHATSAPP_TOKEN` with a permanent System User token after testing.
