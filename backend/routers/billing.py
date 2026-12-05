"""Billing router for VYUD Publisher v3.0 — Telegram Stars payments."""

from __future__ import annotations

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel

from payments.auth import get_current_user_id
from payments.credits import CreditsService
from payments.deps import get_credits, get_stars
from services.billing import BillingService, get_products_list
from services.limits import get_quota_status, check_channel_limit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/billing", tags=["billing"])

TELEGRAM_BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "VyudPublisherBot")


class InvoiceRequest(BaseModel):
    product_id: str


class CancelRequest(BaseModel):
    pass


class RefundRequest(BaseModel):
    charge_id: str


class LinkCodeRequest(BaseModel):
    pass


@router.get("/products")
async def list_products():
    """Return all available products (subscriptions + credit packs)."""
    return get_products_list()


@router.post("/invoice")
async def create_invoice(
    req: InvoiceRequest,
    request: Request,
    authorization: str = Header(...),
    credits: CreditsService = Depends(get_credits),
):
    """Create a Telegram Stars invoice link for a product."""
    user_id = await get_current_user_id(authorization)

    # Get user's telegram_id
    telegram_id = await credits.user_for_telegram(user_id)
    if not telegram_id:
        raise HTTPException(
            status_code=400,
            detail="Telegram account not linked. Connect your account first.",
        )

    billing = BillingService(credits)
    try:
        invoice_link = await billing.create_invoice_link(user_id, req.product_id, telegram_id)
        return {"invoice_link": invoice_link}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Failed to create invoice: %s", e)
        raise HTTPException(status_code=500, detail="Failed to create invoice")


@router.post("/telegram-webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str = Header(default="", alias="X-Telegram-Bot-Api-Secret-Token"),
):
    """Handle Telegram webhook updates (pre_checkout_query, successful_payment)."""
    webhook_secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
    if not webhook_secret or x_telegram_bot_api_secret_token != webhook_secret:
        raise HTTPException(status_code=403, detail="Bad webhook secret")

    update = await request.json()
    stars = get_stars(request)

    try:
        await stars.handle_update(update)
    except Exception:
        logger.exception("Failed handling Telegram update")
    return {"ok": True}


@router.get("/subscription")
async def get_subscription(
    authorization: str = Header(...),
    credits: CreditsService = Depends(get_credits),
):
    """Get current subscription status."""
    user_id = await get_current_user_id(authorization)
    billing = BillingService(credits)
    return await billing.get_subscription_status(user_id)


@router.get("/usage")
async def get_usage(
    authorization: str = Header(...),
    credits: CreditsService = Depends(get_credits),
):
    """Get usage statistics for the current period."""
    user_id = await get_current_user_id(authorization)
    billing = BillingService(credits)
    return await billing.get_usage_stats(user_id)


@router.get("/quota")
async def get_quota(
    authorization: str = Header(...),
):
    """Get current quota status (tiers, limits, remaining)."""
    user_id = await get_current_user_id(authorization)
    return await get_quota_status(user_id)


@router.post("/cancel")
async def cancel_subscription(
    authorization: str = Header(...),
    credits: CreditsService = Depends(get_credits),
):
    """Cancel active subscription (disable auto-renew)."""
    user_id = await get_current_user_id(authorization)
    billing = BillingService(credits)
    result = await billing.cancel_subscription(user_id)
    return {"ok": result}


@router.post("/refund")
async def refund_payment(
    req: RefundRequest,
    authorization: str = Header(...),
    credits: CreditsService = Depends(get_credits),
):
    """Refund a Stars payment (admin/user)."""
    user_id = await get_current_user_id(authorization)
    billing = BillingService(credits)
    result = await billing.refund_payment(req.charge_id)
    return {"ok": result}


@router.post("/link-code")
async def generate_link_code(
    authorization: str = Header(...),
    credits: CreditsService = Depends(get_credits),
):
    """Generate a one-time link code for Telegram binding."""
    user_id = await get_current_user_id(authorization)
    billing = BillingService(credits)
    code = await billing.generate_link_code(user_id)
    deep_link = f"https://t.me/{TELEGRAM_BOT_USERNAME}?start={code}"
    return {"link_code": code, "deep_link": deep_link}


@router.get("/channel-limit")
async def get_channel_limit(
    authorization: str = Header(...),
):
    """Check if user can add another channel."""
    user_id = await get_current_user_id(authorization)
    return await check_channel_limit(user_id)