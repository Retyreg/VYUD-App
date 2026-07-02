"""FastAPI routes for credits + the Telegram webhook.

Mount with:  app.include_router(router)

Endpoints
  GET  /api/credits/packages       -> available Stars packages
  GET  /api/credits/balance        -> current user's balance (auth)
  GET  /api/credits/transactions   -> recent ledger entries (auth)
  POST /api/credits/link-token     -> issue a deep link to bind Telegram (auth)
  POST /api/telegram/webhook       -> Telegram updates (secured by secret header)

Set the webhook so Telegram calls you (run once, see integration_guide.md):
  https://api.telegram.org/bot<TOKEN>/setWebhook
    ?url=https://publisher.vyud.tech/api/telegram/webhook
    &secret_token=<TELEGRAM_WEBHOOK_SECRET>
    &allowed_updates=["message","callback_query","pre_checkout_query"]
"""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from .auth import get_current_user_id
from .credits import CreditsService
from .credits_config import PACKAGES
from .deps import get_credits, get_stars

router = APIRouter()

WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "")


@router.get("/api/credits/packages")
async def list_packages():
    return [
        {"id": p.id, "title": p.title, "credits": p.credits, "stars": p.stars, "description": p.description}
        for p in PACKAGES.values()
    ]


@router.get("/api/credits/balance")
async def get_balance(
    user_id: str = Depends(get_current_user_id),
    svc: CreditsService = Depends(get_credits),
):
    return {"balance": await svc.balance(user_id)}


@router.get("/api/credits/transactions")
async def get_transactions(
    user_id: str = Depends(get_current_user_id),
    svc: CreditsService = Depends(get_credits),
):
    return {"transactions": await svc.transactions(user_id)}


@router.post("/api/credits/link-token")
async def create_link_token(
    user_id: str = Depends(get_current_user_id),
    svc: CreditsService = Depends(get_credits),
):
    token = await svc.create_link_token(user_id)
    deep_link = f"https://t.me/{BOT_USERNAME}?start={token}" if BOT_USERNAME else None
    return {"token": token, "deep_link": deep_link}


@router.post("/api/telegram/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str = Header(default=""),
):
    # Telegram echoes the secret we set via setWebhook. Reject anything else.
    if not WEBHOOK_SECRET or x_telegram_bot_api_secret_token != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Bad webhook secret")
    update = await request.json()
    stars = get_stars(request)
    try:
        await stars.handle_update(update)
    except Exception:
        # Never 500 back to Telegram (it would retry forever). Log and ack.
        import logging
        logging.exception("Failed handling Telegram update")
    return {"ok": True}
