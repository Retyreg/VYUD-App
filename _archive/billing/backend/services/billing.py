"""
VYUD Publisher — Telegram Stars billing service (v3.0).

Talks to Supabase over the REST API via httpx — NOT the Python SDK (see CLAUDE.md
"Критические архитектурные решения" #1). All money effects go through atomic,
idempotent Postgres functions, called as PostgREST RPC:
  - apply_stars_payment(...)  -> exactly-once credit/subscription grant
  - refund_stars_payment(...) -> exactly-once reversal
Idempotency is guaranteed by the UNIQUE index on payments_log.telegram_payment_id.

Telegram Stars notes (verified against Bot API):
  - currency MUST be "XTR"; amount is the number of Stars (no decimals).
  - subscription_period MUST be 2592000 (30 days) — the only value Telegram allows.
  - Refunds go back to the user's Stars balance via refundStarPayment.
  - Recurring subscriptions are cancelled via editUserStarSubscription.
"""
from __future__ import annotations

import os
from typing import Optional

import httpx
from fastapi import HTTPException

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")  # service_role — backend only

BOT_TOKEN = os.environ["PUBLISHER_BOT_TOKEN"]  # in backend/.env
TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
SUBSCRIPTION_PERIOD = 2_592_000  # 30 days, Telegram-fixed
SUB_DAYS = 30


def _sb_headers(extra: Optional[dict] = None) -> dict:
    h = {
        "apikey": SUPABASE_SERVICE_KEY or "",
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY or ''}",
        "Content-Type": "application/json",
    }
    if extra:
        h.update(extra)
    return h


async def _sb(method: str, path: str, *, params: Optional[dict] = None,
              json: Optional[dict] = None, headers: Optional[dict] = None) -> httpx.Response:
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.request(
            method,
            f"{SUPABASE_URL}/rest/v1/{path}",
            headers=_sb_headers(headers),
            params=params,
            json=json,
        )
    resp.raise_for_status()
    return resp


# --- Product catalog (Stars) ---------------------------------------------
# stars values are placeholders — finalize via A/B (see MONETIZATION_PLAN.md).
PRODUCTS: dict[str, dict] = {
    # Recurring subscriptions. Stars prices set cheaper than every competitor
    # while holding >=50% gross margin (worst-case mobile payout $0.009/Star,
    # cheap-default model routing + x3 premium weighting). See MONETIZATION_PLAN.md.
    "sub_pro": {
        "type": "subscription", "tariff": "pro", "stars": 450,
        "title": "VYUD Publisher Pro", "recurring": True,
        "description": "7 каналов · 500 генераций текста · 30 AI-картинок · все 11 LLM",
    },
    "sub_business": {
        "type": "subscription", "tariff": "business", "stars": 1300,
        "title": "VYUD Publisher Business", "recurring": True,
        "description": "20 каналов · безлимит текста · 150 картинок · команда · промпт-редактор",
    },
    # One-off credit packs (upsell over quota)
    "credits_text_100": {
        "type": "credit_pack", "resource": "text_gen", "credits": 100, "stars": 100,
        "title": "+100 генераций текста", "description": "Пакет генераций текста",
    },
    "credits_image_50": {
        "type": "credit_pack", "resource": "image_gen", "credits": 50, "stars": 200,
        "title": "+50 AI-картинок", "description": "Пакет AI-изображений",
    },
    "content_plan_30": {
        "type": "credit_pack", "resource": "text_gen", "credits": 30, "stars": 150,
        "title": "Контент-план на месяц", "description": "30 готовых постов за раз",
    },
}


async def _tg(method: str, payload: dict) -> dict:
    """Call Telegram Bot API and unwrap the result, raising on error."""
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f"{TG_API}/{method}", json=payload)
    data = r.json()
    if not data.get("ok"):
        raise HTTPException(status_code=502,
                            detail=f"Telegram {method} failed: {data.get('description')}")
    return data["result"]


async def create_invoice_link(product_id: str) -> str:
    """Create a Stars invoice link the bot/web can open for payment."""
    product = PRODUCTS.get(product_id)
    if not product:
        raise HTTPException(status_code=400, detail=f"Unknown product: {product_id}")

    payload = {
        "title": product["title"],
        "description": product["description"],
        "payload": product_id,                 # echoed back in successful_payment
        "currency": "XTR",
        "prices": [{"label": product["title"], "amount": product["stars"]}],
    }
    if product["type"] == "subscription":
        payload["subscription_period"] = SUBSCRIPTION_PERIOD

    return await _tg("createInvoiceLink", payload)


async def answer_pre_checkout(pre_checkout_query_id: str, ok: bool = True,
                              error_message: str | None = None) -> None:
    """Must be answered within 10s or Telegram aborts the payment."""
    payload = {"pre_checkout_query_id": pre_checkout_query_id, "ok": ok}
    if not ok and error_message:
        payload["error_message"] = error_message
    await _tg("answerPreCheckoutQuery", payload)


async def apply_successful_payment(telegram_id: int, payment: dict) -> str:
    """
    Persist a successful Stars payment exactly once and grant its effect.
    `payment` is the Telegram SuccessfulPayment object.
    Returns 'applied' or 'duplicate' (safe to ignore duplicates).
    """
    product_id = payment.get("invoice_payload")
    product = PRODUCTS.get(product_id)
    if not product:
        raise HTTPException(status_code=400,
                            detail=f"Unknown product in payload: {product_id}")

    charge_id = payment["telegram_payment_charge_id"]
    stars = int(payment.get("total_amount", product["stars"]))
    is_recurring = bool(payment.get("is_recurring", product.get("recurring", False)))

    args = {
        "p_telegram_id": telegram_id,
        "p_charge_id": charge_id,
        "p_product_id": product_id,
        "p_stars": stars,
        "p_payment_type": product["type"],
        "p_credits_added": product.get("credits", 0),
        "p_set_tariff": product.get("tariff"),
        "p_sub_days": SUB_DAYS,
        "p_is_recurring": is_recurring,
    }
    resp = await _sb("POST", "rpc/apply_stars_payment", json=args)
    return resp.json()  # 'applied' | 'duplicate'


async def refund_payment(telegram_id: int, charge_id: str) -> dict:
    """Refund a Stars payment to the user's balance and reverse its effect."""
    await _tg("refundStarPayment",
              {"user_id": telegram_id, "telegram_payment_charge_id": charge_id})
    resp = await _sb("POST", "rpc/refund_stars_payment", json={"p_charge_id": charge_id})
    return {"refund": resp.json()}  # 'reversed' | 'noop'


async def cancel_subscription(telegram_id: int) -> dict:
    """Cancel auto-renewal of the user's active Stars subscription."""
    resp = await _sb(
        "GET", "users_credits",
        params={
            "telegram_id": f"eq.{telegram_id}",
            "select": "tg_subscription_charge_id",
            "limit": 1,
        },
    )
    rows = resp.json()
    charge_id = rows[0]["tg_subscription_charge_id"] if rows else None
    if not charge_id:
        raise HTTPException(status_code=404, detail="No active subscription")

    await _tg("editUserStarSubscription", {
        "user_id": telegram_id,
        "telegram_payment_charge_id": charge_id,
        "is_canceled": True,
    })
    await _sb(
        "PATCH", "users_credits",
        params={"telegram_id": f"eq.{telegram_id}"},
        json={"subscription_is_recurring": False},
        headers={"Prefer": "return=minimal"},
    )
    # Access remains until subscription_expires (no partial refund — Telegram policy).
    return {"status": "cancelled"}
