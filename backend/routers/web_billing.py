"""Web billing router — card checkout + manual CIS invoices.

Endpoints (all under /api/billing):
  POST /web/create-checkout  — Stripe checkout when configured; graceful
                               fallback to invoice-request mode otherwise.
  POST /web/webhook          — provider webhook (Stripe signature verified).
  POST /request-invoice      — pending manual payment (Kaspi/Payme/Click) +
                               admin Telegram notification.
  GET  /web/catalog          — fiat price catalog for the billing page.

Telegram Stars endpoints (/invoice, /telegram-webhook, /subscription,
/usage, /quota, /cancel) live in routers/billing.py and stay untouched.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from payments.auth import get_current_user_id
from services import web_billing
from services.web_billing import (
    CheckoutResult,
    get_web_catalog,
    get_web_product,
    get_provider_status,
    request_invoice,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/billing", tags=["billing-web"])


class CreateCheckoutRequest(BaseModel):
    product_id: str
    currency: str = "USD"


class RequestInvoiceRequest(BaseModel):
    product_id: str
    currency: str = "KZT"
    contact: str = ""
    comment: str = ""


@router.get("/web/catalog")
async def web_catalog():
    """Public fiat price catalog (no auth)."""
    return {"products": get_web_catalog(), "providers": get_provider_status()}


@router.post("/web/create-checkout")
async def web_create_checkout(
    req: CreateCheckoutRequest,
    authorization: str = Header(...),
):
    """Create a card-checkout session. When no acquiring keys are configured,
    returns mode='invoice_request' with a clear message instead of failing."""
    user_id = await get_current_user_id(authorization)
    product = get_web_product(req.product_id)
    if not product:
        raise HTTPException(status_code=400, detail=f"Неизвестный продукт: {req.product_id}")

    result: CheckoutResult = await web_billing.get_provider().create_checkout(
        user_id, product, req.currency
    )
    return {
        "mode": result.mode,
        "checkout_url": result.checkout_url,
        "message": result.message,
        "product_id": product.id,
        "currency": req.currency,
    }


@router.post("/web/webhook")
async def web_webhook(request: Request):
    """Provider webhook. Stripe signature is verified; always returns 200 so
    the provider does not retry a poisoned event forever."""
    body = await request.body()
    headers = {"stripe-signature": request.headers.get("stripe-signature", "")}
    try:
        result = await web_billing.get_provider().handle_webhook(headers, body)
    except Exception:
        logger.exception("web billing webhook failed")
        result = {"ok": False, "reason": "internal_error"}
    return result


@router.post("/request-invoice")
async def create_invoice_request(
    req: RequestInvoiceRequest,
    authorization: str = Header(...),
):
    """Manual payment request for CIS (Kaspi / Halyk / Click / Payme).
    Creates a pending payment and notifies admins in Telegram."""
    user_id = await get_current_user_id(authorization)
    product = get_web_product(req.product_id)
    if not product:
        raise HTTPException(status_code=400, detail=f"Неизвестный продукт: {req.product_id}")
    if not req.contact.strip():
        raise HTTPException(status_code=400, detail="Укажите контакт для связи (телефон или @username)")

    result = await request_invoice(
        user_id=user_id,
        product=product,
        currency=req.currency,
        contact=req.contact.strip(),
        note=req.comment,
    )
    if not result.get("ok"):
        status = 503 if result.get("error") == "db_unavailable" else 400
        raise HTTPException(status_code=status, detail=f"Не удалось создать заявку: {result.get('error')}")
    return {
        "ok": True,
        "payment_id": result.get("payment_id"),
        "amount": result.get("amount"),
        "currency": result.get("currency"),
        "message": (
            f"Заявка создана. Мы свяжемся с вами ({req.contact.strip()}) и пришлём реквизиты "
            f"для оплаты {result.get('amount')} {result.get('currency')}."
        ),
    }
