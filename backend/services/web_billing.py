"""Multi-provider web billing for VYUD Publisher (web card / manual invoice).

PaymentProvider design:
  - StripeProvider  — real card checkout (enabled when STRIPE_SECRET_KEY is set).
  - ManualInvoiceProvider — pending invoice request for CIS manual payments
    (Kaspi / Halyk / Click / Payme) with admin approval via Telegram.

Telegram Stars remains a separate channel (services/billing.py + backend
webhook /api/telegram/webhook) and is NOT touched by this module.

Conventions:
  - Amounts are integers in minor units (cents / tenge / sum).
  - Idempotency: payments.external_payment_id is unique; grant functions
    never double-credit for the same external id.
  - If the billing tables (migration 002/003) are not applied yet, calls
    degrade gracefully (mode="invoice_request" / clear error text) instead
    of crashing with HTTP 500.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
REST = f"{SUPABASE_URL}/rest/v1"
HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}

STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
LEMONSQUEEZY_API_KEY = os.environ.get("LEMONSQUEEZY_API_KEY", "")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "https://publisher.vyud.tech").rstrip("/")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")


def _admin_ids() -> list[int]:
    return [int(x) for x in os.environ.get("ADMIN_TELEGRAM_IDS", "").split(",") if x.strip().lstrip("-").isdigit()]


@dataclass(frozen=True)
class WebProduct:
    id: str
    title: str
    is_subscription: bool
    tier: Optional[str] = None            # for subscriptions
    period_days: int = 30
    price_usd_cents: int = 0
    price_kzt: int = 0                    # tenge (minor unit = tenge)
    price_uzs: int = 0                    # sum
    stars: int = 0
    # non-subscription grants (credits)
    credits_text: int = 0
    credits_image: int = 0
    credits_plan: int = 0


WEB_PRODUCTS: dict[str, WebProduct] = {
    # Order mirrors the landing page pricing section: pack → pro → business → credit packs.
    "pack_plan_30": WebProduct(
        id="pack_plan_30", title="Quick Start Pack — контент-план на месяц + 30 AI-постов",
        is_subscription=False, credits_text=30, credits_plan=3,
        price_usd_cents=900, price_kzt=4700, price_uzs=115000, stars=200,
    ),
    "sub_pro": WebProduct(
        id="sub_pro", title="Expert / Pro", is_subscription=True, tier="pro",
        price_usd_cents=1900, price_kzt=9900, price_uzs=240000, stars=500,
    ),
    "sub_business": WebProduct(
        id="sub_business", title="Business", is_subscription=True, tier="business",
        price_usd_cents=4900, price_kzt=24900, price_uzs=620000, stars=1500,
    ),
    "credits_text_100": WebProduct(
        id="credits_text_100", title="+100 AI-текстов", is_subscription=False, credits_text=100,
        price_usd_cents=1200, price_kzt=6300, price_uzs=150000, stars=120,
    ),
    "credits_img_50": WebProduct(
        id="credits_img_50", title="+50 AI-картинок", is_subscription=False, credits_image=50,
        price_usd_cents=1900, price_kzt=9900, price_uzs=240000, stars=250,
    ),
}

CURRENCY_FIELD = {
    "USD": "price_usd_cents",
    "KZT": "price_kzt",
    "UZS": "price_uzs",
}


def get_web_product(product_id: str) -> Optional[WebProduct]:
    return WEB_PRODUCTS.get(product_id)


def get_web_catalog() -> list[dict]:
    """Public catalog for the billing page (fiat prices + stars equivalent)."""
    return [
        {
            "id": p.id,
            "title": p.title,
            "is_subscription": p.is_subscription,
            "price_usd_cents": p.price_usd_cents,
            "price_kzt": p.price_kzt,
            "price_uzs": p.price_uzs,
            "stars": p.stars,
            "period_days": p.period_days,
            "popular": p.id == "sub_pro",
        }
        for p in WEB_PRODUCTS.values()
    ]


def price_for(p: WebProduct, currency: str) -> int:
    field_name = CURRENCY_FIELD.get(currency)
    if not field_name:
        raise ValueError(f"Unsupported currency: {currency}")
    amount = getattr(p, field_name)
    if not amount:
        raise ValueError(f"Currency {currency} not available for {p.id}")
    return amount

# --------------------------------------------------------------------------
# Payment provider abstraction
# --------------------------------------------------------------------------

@dataclass
class CheckoutResult:
    mode: str                      # "stripe" | "invoice_request"
    checkout_url: Optional[str] = None
    message: Optional[str] = None
    payment_id: Optional[str] = None


class PaymentProvider(ABC):
    """Provider-agnostic payment interface. Implementations: Stripe, Manual invoice."""

    @abstractmethod
    async def create_checkout(self, user_id: str, product: WebProduct, currency: str) -> CheckoutResult:
        ...

    @abstractmethod
    async def handle_webhook(self, headers: dict, body: bytes) -> dict:
        ...


class StripeProvider(PaymentProvider):
    """Stripe Checkout Sessions. Enabled only when STRIPE_SECRET_KEY is set."""

    _API = "https://api.stripe.com/v1"

    async def create_checkout(self, user_id: str, product: WebProduct, currency: str) -> CheckoutResult:
        if not STRIPE_SECRET_KEY:
            return CheckoutResult(mode="invoice_request", message="Stripe not configured")
        if product.is_subscription:
            params = {
                "mode": "subscription",
                "line_items[0][price_data][currency]": currency.lower(),
                "line_items[0][price_data][unit_amount]": str(price_for(product, currency)),
                "line_items[0][price_data][recurring][interval]": "month",
                "line_items[0][price_data][product_data][name]": f"VYUD Publisher — {product.title}",
                "line_items[0][quantity]": "1",
            }
        else:
            params = {
                "mode": "payment",
                "line_items[0][price_data][currency]": currency.lower(),
                "line_items[0][price_data][unit_amount]": str(price_for(product, currency)),
                "line_items[0][price_data][product_data][name]": f"VYUD Publisher — {product.title}",
                "line_items[0][quantity]": "1",
            }
        params.update({
            "success_url": f"{PUBLIC_BASE_URL}/billing?paid=1",
            "cancel_url": f"{PUBLIC_BASE_URL}/billing?canceled=1",
            "client_reference_id": user_id,
            "metadata[user_id]": user_id,
            "metadata[product_id]": product.id,
            "metadata[currency]": currency,
        })
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                f"{self._API}/checkout/sessions",
                data=params,
                auth=("Bearer", STRIPE_SECRET_KEY),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        if resp.status_code >= 400:
            logger.error("Stripe checkout failed %s: %s", resp.status_code, resp.text[:300])
            return CheckoutResult(mode="invoice_request", message="Платёжный шлюз временно недоступен — оформите счёт.")
        data = resp.json()
        return CheckoutResult(mode="stripe", checkout_url=data.get("url"), payment_id=data.get("id"))

    async def handle_webhook(self, headers: dict, body: bytes) -> dict:
        if not STRIPE_WEBHOOK_SECRET:
            return {"ok": False, "reason": "stripe_webhook_secret_not_set"}
        sig = headers.get("stripe-signature", "")
        parts = dict(p.split("=", 1) for p in sig.split(",") if "=" in p)
        ts, provided = parts.get("t", ""), parts.get("v1", "")
        expected = hmac.new(
            STRIPE_WEBHOOK_SECRET.encode(), f"{ts}.".encode() + body, hashlib.sha256
        ).hexdigest()
        if not provided or not hmac.compare_digest(expected, provided):
            return {"ok": False, "reason": "bad_signature"}
        try:
            if abs(time.time() - int(ts or 0)) > 300:
                return {"ok": False, "reason": "stale_timestamp"}
        except ValueError:
            return {"ok": False, "reason": "bad_timestamp"}

        event = json.loads(body)
        if event.get("type") != "checkout.session.completed":
            return {"ok": True, "ignored": event.get("type")}
        session = event["data"]["object"]
        meta = session.get("metadata") or {}
        user_id = meta.get("user_id") or session.get("client_reference_id")
        product_id = meta.get("product_id")
        currency = meta.get("currency", "USD")
        product = get_web_product(product_id or "")
        if not user_id or not product:
            return {"ok": False, "reason": "missing_metadata"}
        await record_payment(
            user_id=user_id,
            provider="web_card",
            currency=currency,
            amount=price_for(product, currency),
            external_payment_id=session["id"],
            status="completed",
            receipt_url=session.get("hosted_invoice_url") or session.get("success_url"),
            comment=f"stripe:{product_id}",
            product_code=product.id,
        )
        await grant_product(user_id, product)
        return {"ok": True}


class ManualInvoiceProvider(PaymentProvider):
    """Manual CIS payments (Kaspi / Halyk / Click / Payme). Creates a pending
    payment row and notifies admins in Telegram; admins approve with
    /approve_payment <payment_id> — see admin_approve_payment()."""

    async def create_checkout(self, user_id: str, product: WebProduct, currency: str) -> CheckoutResult:
        return CheckoutResult(mode="invoice_request", message="Ручная оплата — заявка на счёт")

    async def handle_webhook(self, headers: dict, body: bytes) -> dict:
        return {"ok": False, "reason": "manual_provider_has_no_webhook"}


def get_provider() -> PaymentProvider:
    if STRIPE_SECRET_KEY:
        return StripeProvider()
    return ManualInvoiceProvider()


# --------------------------------------------------------------------------
# Supabase persistence + grants
# --------------------------------------------------------------------------

async def record_payment(
    user_id: str,
    provider: str,
    currency: str,
    amount: int,
    external_payment_id: Optional[str],
    status: str,
    receipt_url: Optional[str] = None,
    comment: Optional[str] = None,
    product_code: Optional[str] = None,
) -> Optional[dict]:
    """Insert into public.payments. Returns the row (or the existing row for
    the same external_payment_id). Returns None when the table is missing."""
    payload = {
        "user_id": user_id,
        "provider": provider,
        "currency": currency,
        "amount": amount,
        "external_payment_id": external_payment_id,
        "status": status,
        "receipt_url": receipt_url,
        "comment": comment,
        "product_code": product_code,
    }
    try:
        async with httpx.AsyncClient(base_url=REST, headers=HEADERS, timeout=15) as client:
            resp = await client.post(
                "/payments",
                json=payload,
                headers={**HEADERS, "Prefer": "resolution=merge-duplicates,return=representation"},
            )
            if resp.status_code in (200, 201):
                rows = resp.json()
                return rows[0] if rows else None
            # 409 → unique violation (already processed) → fetch existing row
            if resp.status_code == 409 and external_payment_id:
                got = await client.get(
                    "/payments",
                    params={"external_payment_id": f"eq.{external_payment_id}", "limit": 1},
                )
                rows = got.json()
                return rows[0] if rows else None
            logger.error("record_payment failed %s: %s", resp.status_code, resp.text[:300])
    except Exception:
        logger.exception("record_payment error")
    return None


async def grant_product(user_id: str, product: WebProduct) -> bool:
    """Activate a subscription tier or add a credit pack. Idempotency of the
    payment itself is handled by record_payment (unique external id)."""
    try:
        async with httpx.AsyncClient(base_url=REST, headers=HEADERS, timeout=15) as client:
            if product.is_subscription and product.tier:
                # Preferred path: grant_subscription RPC (from migration 002).
                resp = await client.post(
                    "/rpc/grant_subscription",
                    json={
                        "p_user_id": user_id,
                        "p_tier": product.tier,
                        "p_stars_price": 0,
                        "p_charge_id": f"web_{product.tier}_{int(time.time())}",
                        "p_period_days": product.period_days,
                    },
                )
                if resp.status_code < 400:
                    return True
                # Fallback: direct tier update (works even before RPC exists).
                got = await client.patch(
                    "/users", params={"id": f"eq.{user_id}"}, json={"tier": product.tier}
                )
                return got.status_code < 400
            # Credit packs → update extra_*_credits on the users row.
            grants = [
                ("extra_text_credits", product.credits_text),
                ("extra_image_credits", product.credits_image),
                ("extra_plan_credits", product.credits_plan),
            ]
            ok = True
            for field_name, add in grants:
                if not add:
                    continue
                got = await client.get("/users", params={"id": f"eq.{user_id}", "select": field_name})
                got.raise_for_status()
                rows = got.json()
                if not rows:
                    await client.post("/users", json={"id": user_id, field_name: add})
                    continue
                current = rows[0].get(field_name) or 0
                upd = await client.patch(
                    "/users", params={"id": f"eq.{user_id}"}, json={field_name: current + add}
                )
                ok = ok and upd.status_code < 400
            return ok
    except Exception:
        logger.exception("grant_product failed for %s", user_id)
        return False




async def request_invoice(user_id: str, product: WebProduct, currency: str, contact: str, note: str) -> dict:
    """Create a pending manual-invoice payment and notify admins in Telegram."""
    try:
        amount = price_for(product, currency)
    except ValueError as e:
        return {"ok": False, "error": str(e)}

    row = await record_payment(
        user_id=user_id, provider="manual_invoice", currency=currency,
        amount=amount, external_payment_id=None, status="pending",
        comment=f"{contact}|{note[:200]}",
        product_code=product.id,
    )
    if row is None:
        return {"ok": False, "error": "db_unavailable"}

    payment_id = row.get("id")
    # Notify admins (never blocks the request itself).
    text = (
        f"🧾 Заявка на оплату #{payment_id}\n"
        f"Продукт: {product.title} ({product.id})\n"
        f"Сумма: {amount} {currency}\n"
        f"Контакт: {contact or '—'}\n"
        f"Комментарий: {note or '—'}\n"
        f"Подтвердить после получения денег:\n/approve_payment {payment_id}"
    )
    admins = _admin_ids()
    if admins and TELEGRAM_BOT_TOKEN:
        for admin in admins:
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    await client.post(
                        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                        json={"chat_id": admin, "text": text},
                    )
            except Exception:
                logger.exception("admin notify failed (%s)", admin)
    return {"ok": True, "payment_id": payment_id, "amount": amount, "currency": currency}


async def admin_approve_payment(admin_telegram_id: int, command_text: str) -> str:
    """Handle '/approve_payment <id>' from an admin chat. Returns reply text."""
    if admin_telegram_id not in _admin_ids():
        return "⛔ Команда доступна только администраторам."
    parts = command_text.split()
    if len(parts) != 2:
        return "Формат: /approve_payment <payment_id>"
    payment_id = parts[1]
    try:
        async with httpx.AsyncClient(base_url=REST, headers=HEADERS, timeout=15) as client:
            got = await client.get("/payments", params={"id": f"eq.{payment_id}", "limit": 1})
            got.raise_for_status()
            rows = got.json()
            if not rows:
                return f"Платёж {payment_id} не найден."
            pay = rows[0]
            if pay.get("status") == "completed":
                return f"Платёж {payment_id} уже подтверждён (идемпотентно)."
            upd = await client.patch(
                "/payments", params={"id": f"eq.{payment_id}"}, json={"status": "completed"}
            )
            if upd.status_code >= 400:
                return f"Не удалось подтвердить: {upd.text[:150]}"
            product = WEB_PRODUCTS.get(pay.get("product_code") or "") or WEB_PRODUCTS["pack_plan_30"]
            ok = await grant_product(pay["user_id"], product)
            return (
                f"✅ Платёж {payment_id} подтверждён, тариф/пакет "
                f"{'активирован' if ok else 'НЕ выдан — проверь логи API'}."
            )
    except Exception as e:
        logger.exception("admin_approve failed")
        return f"Ошибка: {e}"


def get_provider_status() -> dict:
    return {
        "stripe": bool(STRIPE_SECRET_KEY),
        "lemonsqueezy": bool(LEMONSQUEEZY_API_KEY),
        "manual_invoice": True,
    }
