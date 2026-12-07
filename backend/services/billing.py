"""Billing service for VYUD Publisher v3.0 — Telegram Stars payments."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional

import httpx

from payments.credits import CreditsService

logger = logging.getLogger(__name__)

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "VyudPublisherBot")
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

_REST = f"{SUPABASE_URL}/rest/v1"
LINK_TTL_MIN = int(os.getenv("LINK_TOKEN_TTL_MIN", "15"))
_HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}


@dataclass(frozen=True)
class Product:
    id: str
    title: str
    description: str
    stars: int
    is_subscription: bool = False
    period_days: int = 30
    credits_text: int = 0
    credits_image: int = 0
    credits_plan: int = 0


PRODUCTS: dict[str, Product] = {
    "sub_pro": Product(id="sub_pro", title="Expert / Pro (500 ⭐/мес)", description="5 каналов, 300 AI-постов/мес, безлимит контент-планов, все 400+ моделей", stars=500, is_subscription=True, period_days=30),
    "sub_business": Product(id="sub_business", title="Business (1500 ⭐/мес)", description="20 каналов, безлимит текстов, 150 картинок/мес, все 400+ моделей", stars=1500, is_subscription=True, period_days=30),
    "pack_plan_30": Product(id="pack_plan_30", title="Quick Start Pack — контент-план на месяц + 30 AI-постов (200 ⭐)", description="30 AI-постов + 3 контент-плана, все модели", stars=200, is_subscription=False, credits_text=30, credits_plan=3),
    "credits_text_100": Product(id="credits_text_100", title="+100 AI-текстов (120 ⭐)", description="100 генераций текстов/планов любой модели", stars=120, is_subscription=False, credits_text=100),
    "credits_img_50": Product(id="credits_img_50", title="+50 AI-картинок (250 ⭐)", description="50 генераций картинок (FLUX/Gemini)", stars=250, is_subscription=False, credits_image=50),
}


class BillingService:
    def __init__(self, credits: CreditsService):
        self.credits = credits
        self._client = httpx.AsyncClient(timeout=20)

    async def close(self):
        await self._client.aclose()

    async def _tg_call(self, method: str, **payload) -> dict:
        r = await self._client.post(f"{TELEGRAM_API}/{method}", json=payload)
        r.raise_for_status()
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method} failed: {data}")
        return data.get("result", {})

    async def create_invoice_link(self, user_id: str, product_id: str, telegram_id: int) -> str:
        product = PRODUCTS.get(product_id)
        if not product:
            raise ValueError(f"Unknown product: {product_id}")
        payload = f"prod:{product_id}"
        if product.is_subscription:
            result = await self._tg_call("createInvoiceLink", title=f"VYUD Publisher — {product.title}", description=product.description, payload=payload, provider_token="", currency="XTR", prices=[{"label": product.title, "amount": product.stars}], subscription_period=2592000, send_email_to_provider=False, send_phone_number_to_provider=False, is_flexible=False)
        else:
            result = await self._tg_call("createInvoiceLink", title=f"VYUD Publisher — {product.title}", description=product.description, payload=payload, provider_token="", currency="XTR", prices=[{"label": product.title, "amount": product.stars}], send_email_to_provider=False, send_phone_number_to_provider=False, is_flexible=False)
        return result["invoice_link"]

    async def answer_pre_checkout(self, query_id: str, ok: bool, error_message: Optional[str] = None):
        await self._tg_call("answerPreCheckoutQuery", pre_checkout_query_id=query_id, ok=ok, error_message=error_message)

    async def process_successful_payment(self, telegram_id: int, payment: dict) -> dict:
        payload = payment.get("invoice_payload", "")
        if not payload.startswith("prod:"):
            return {"status": "ignored", "reason": "invalid_payload"}
        product_id = payload.split(":", 1)[1]
        product = PRODUCTS.get(product_id)
        if not product:
            return {"status": "error", "reason": "unknown_product"}
        charge_id = payment["telegram_payment_charge_id"]
        stars = payment["total_amount"]
        user_id = await self.credits.user_for_telegram(telegram_id)
        if not user_id:
            logger.critical("Stars payment %s from telegram_id=%s — account not linked!", charge_id, telegram_id)
            return {"status": "error", "reason": "account_not_linked", "charge_id": charge_id}
        await self._record_payment(user_id, telegram_id, charge_id, product_id, stars, payment)
        if product.is_subscription:
            tier = "pro" if product_id == "sub_pro" else "business"
            await self._grant_subscription(user_id, tier, product.stars, charge_id, product.period_days)
            return {"status": "ok", "type": "subscription", "tier": tier, "charge_id": charge_id}
        else:
            if product.credits_text: await self._add_credits(user_id, "extra_text_credits", product.credits_text, charge_id)
            if product.credits_image: await self._add_credits(user_id, "extra_image_credits", product.credits_image, charge_id)
            if product.credits_plan: await self._add_credits(user_id, "extra_plan_credits", product.credits_plan, charge_id)
            return {"status": "ok", "type": "credit_pack", "product": product_id, "charge_id": charge_id}

    async def _record_payment(self, user_id: str, telegram_id: int, charge_id: str, product_id: str, stars: int, payload: dict):
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            await client.post("/rpc/record_payment", json={"p_user_id": user_id, "p_telegram_id": telegram_id, "p_charge_id": charge_id, "p_product_code": product_id, "p_amount_stars": stars, "p_payload": payload})

    async def _grant_subscription(self, user_id: str, tier: str, stars_price: int, charge_id: str, period_days: int):
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            await client.post("/rpc/grant_subscription", json={"p_user_id": user_id, "p_tier": tier, "p_stars_price": stars_price, "p_charge_id": charge_id, "p_period_days": period_days})

    async def _add_credits(self, user_id: str, field: str, amount: int, ref: str):
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.get("/users", params={"id": f"eq.{user_id}", "select": field})
            resp.raise_for_status()
            rows = resp.json()
            current = rows[0].get(field, 0) if rows else 0
            new_val = current + amount
            await client.patch("/users", params={"id": f"eq.{user_id}"}, json={field: new_val})
            await self.credits.add(user_id, amount, reason=f"pack:{field}", ref=ref)

    async def cancel_subscription(self, user_id: str) -> bool:
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.post("/rpc/cancel_subscription", json={"p_user_id": user_id})
            resp.raise_for_status()
            return resp.json()

    async def refund_payment(self, charge_id: str) -> bool:
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.post("/rpc/refund_payment", json={"p_charge_id": charge_id})
            resp.raise_for_status()
            return resp.json()

    async def get_subscription_status(self, user_id: str) -> dict:
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.get("/subscriptions", params={"user_id": f"eq.{user_id}", "status": "eq.active", "order": "created_at.desc", "limit": "1", "select": "tier,status,stars_price,current_period_start,current_period_end,auto_renew"})
            resp.raise_for_status()
            rows = resp.json()
            if not rows: return {"tier": "free", "active": False}
            sub = rows[0]
            return {"tier": sub["tier"], "active": True, "stars_price": sub["stars_price"], "period_start": sub["current_period_start"], "period_end": sub["current_period_end"], "auto_renew": sub["auto_renew"]}

    async def generate_link_code(self, user_id: str) -> str:
        """One-time Telegram-binding token.

        Was rpc/generate_link_code (missing on the prod DB -> 404 on every
        /billing visit). Reimplemented over REST on the telegram_link_tokens
        table — the SAME one-time-token system the active bot webhook redeems
        via redeem_link_token(), so the deep link actually binds the account.
        """
        import secrets
        from datetime import datetime, timedelta, timezone
        token = secrets.token_urlsafe(24)
        expires = (datetime.now(timezone.utc) + timedelta(minutes=LINK_TTL_MIN)).isoformat()
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.post(
                "/telegram_link_tokens",
                json={"token": token, "user_id": user_id, "expires_at": expires},
            )
            resp.raise_for_status()
        return token

    async def get_usage_stats(self, user_id: str) -> dict:
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.post("/rpc/get_usage_stats", json={"p_user_id": user_id, "p_days": 30})
            resp.raise_for_status()
            rows = resp.json()
            return {r["action_type"]: {"total_units": r["total_units"], "by_model": r["by_model"]} for r in rows}


def get_products_list() -> list[dict]:
    return [{"id": p.id, "title": p.title, "description": p.description, "stars": p.stars, "is_subscription": p.is_subscription, "period_days": p.period_days, "credits_text": p.credits_text, "credits_image": p.credits_image, "credits_plan": p.credits_plan} for p in PRODUCTS.values()]
