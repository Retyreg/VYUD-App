"""
VYUD Publisher — billing API (v3.0).

Mount in main.py:
    from routers import billing
    app.include_router(billing.router)

Telegram payment updates can reach the bot service directly OR this webhook.
If your Telegram webhook already points at the bot, forward pre_checkout_query
and successful_payment updates to /api/billing/telegram-webhook (or call the
billing service functions from the bot handlers — both are supported).
"""
from __future__ import annotations

import os
from fastapi import APIRouter, HTTPException, Request, Header

from services import billing, limits

router = APIRouter(prefix="/api/billing", tags=["billing"])

# Shared secret for the Telegram webhook (set in .env, also configured in setWebhook).
WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
# Admin token guarding the manual refund endpoint.
ADMIN_TOKEN = os.getenv("BILLING_ADMIN_TOKEN", "")


@router.get("/products")
async def list_products():
    """Public catalog for paywall UI (id, title, stars, type)."""
    return {
        pid: {k: p[k] for k in ("type", "title", "description", "stars") if k in p}
        for pid, p in billing.PRODUCTS.items()
    }


@router.post("/invoice")
async def create_invoice(body: dict):
    """Create a Stars invoice link. body: {"product_id": "sub_pro"}."""
    product_id = body.get("product_id")
    if not product_id:
        raise HTTPException(status_code=400, detail="product_id is required")
    link = await billing.create_invoice_link(product_id)
    return {"invoice_link": link}


@router.get("/usage")
async def usage(telegram_id: int):
    """Current tariff, credits and per-resource monthly quota."""
    return await limits.usage_summary(telegram_id)


@router.get("/subscription")
async def subscription(telegram_id: int):
    acc = await limits.get_account(telegram_id)
    return {
        "tariff": limits.effective_tariff(acc),
        "stored_tariff": acc.get("tariff"),
        "subscription_expires": acc.get("subscription_expires"),
        "is_recurring": acc.get("subscription_is_recurring", False),
        "credits": acc.get("credits") or 0,
    }


@router.post("/cancel")
async def cancel(body: dict):
    """Cancel auto-renewal. body: {"telegram_id": 123}."""
    tg = body.get("telegram_id")
    if not tg:
        raise HTTPException(status_code=400, detail="telegram_id is required")
    return await billing.cancel_subscription(int(tg))


@router.post("/refund")
async def refund(body: dict, x_admin_token: str = Header(default="")):
    """Admin-only Stars refund. body: {"telegram_id":123,"charge_id":"..."}."""
    if not ADMIN_TOKEN or x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="Forbidden")
    tg, charge = body.get("telegram_id"), body.get("charge_id")
    if not tg or not charge:
        raise HTTPException(status_code=400, detail="telegram_id and charge_id required")
    return await billing.refund_payment(int(tg), charge)


@router.post("/telegram-webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str = Header(default=""),
):
    """
    Handle Telegram payment updates:
      - pre_checkout_query  -> must answer within 10s
      - message.successful_payment -> grant exactly once (idempotent)
    """
    if WEBHOOK_SECRET and x_telegram_bot_api_secret_token != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Bad webhook secret")

    update = await request.json()

    # 1) Pre-checkout — approve so Telegram charges the user.
    if "pre_checkout_query" in update:
        pcq = update["pre_checkout_query"]
        try:
            await billing.answer_pre_checkout(pcq["id"], ok=True)
        except Exception as e:
            # Reject gracefully so the user isn't charged on our error.
            await billing.answer_pre_checkout(
                pcq["id"], ok=False, error_message="Платёж временно недоступен")
            raise HTTPException(status_code=500, detail=str(e))
        return {"ok": True}

    # 2) Successful payment — grant the product.
    msg = update.get("message") or {}
    sp = msg.get("successful_payment")
    if sp:
        telegram_id = msg["from"]["id"]
        result = await billing.apply_successful_payment(telegram_id, sp)
        return {"ok": True, "result": result}  # 'applied' | 'duplicate'

    return {"ok": True, "ignored": True}
