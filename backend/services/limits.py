"""Tier quotas and limit enforcement for VYUD Publisher v3.0."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

import httpx
from fastapi import HTTPException

from payments.auth import get_current_user_id
from payments.deps import get_credits


SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]

_REST = f"{SUPABASE_URL}/rest/v1"
_HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}


@dataclass(frozen=True)
class TierQuota:
    channels: int
    texts_per_month: int
    images_per_month: int
    models_allowed: list[str]
    plans_per_month: int = 1   # content plans; -1 = unlimited (pro/business)


TIER_QUOTAS: dict[str, TierQuota] = {
    "free": TierQuota(
        channels=1,
        texts_per_month=7,
        images_per_month=0,
        models_allowed=["gemini-flash"],
        plans_per_month=1,
    ),
    "pro": TierQuota(
        channels=5,
        texts_per_month=300,
        images_per_month=30,
        plans_per_month=-1,
        models_allowed=[
            "gpt-4o",
            "gpt-4o-mini",
            "claude-3-5-sonnet",
            "claude-3-5-haiku",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
            "gemini-flash",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b",
            "gemma-2-9b",
        ],
    ),
    "business": TierQuota(
        channels=20,
        texts_per_month=-1,
        images_per_month=150,
        plans_per_month=-1,
        models_allowed=[
            "gpt-4o",
            "gpt-4o-mini",
            "claude-3-5-sonnet",
            "claude-3-5-haiku",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
            "gemini-flash",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b",
            "gemma-2-9b",
        ],
    ),
}

LEAD_MAGNET_TEXT_BONUS = 7


def get_tier_quota(tier: str) -> TierQuota:
    return TIER_QUOTAS.get(tier, TIER_QUOTAS["free"])


async def is_model_allowed(tier: str, model: str) -> bool:
    """Free tier → only zero-priced models (':free' on OpenRouter); paid
    tiers → any model within the platform-key price cap. A slug above the
    cap is rejected for EVERY tier (margin safety — protects the platform
    OpenRouter balance from a hand-crafted API call that bypasses the UI).
    Falls back to the legacy whitelist while the catalog is unavailable."""
    from services.model_catalog import catalog_entry, is_over_price_cap

    entry = await catalog_entry(model)
    if entry is not None:
        if is_over_price_cap(entry):
            return False
        if tier in ("pro", "business"):
            return True
        return bool(entry.get("free"))

    # Catalog unavailable or legacy id: fall back to the tier whitelist.
    return model in get_tier_quota(tier).models_allowed


async def _get_user_profile(user_id: str) -> dict:
    async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
        resp = await client.get(
            "/users",
            params={"id": f"eq.{user_id}", "select": "id,tier,extra_text_credits,extra_image_credits,extra_plan_credits,lead_magnet_claimed"},
        )
        resp.raise_for_status()
        rows = resp.json()
        if not rows:
            await client.post("/users", json={"id": user_id})
            return {"id": user_id, "tier": "free", "extra_text_credits": 0, "extra_image_credits": 0, "extra_plan_credits": 0, "lead_magnet_claimed": False}
        return rows[0]


async def _get_subscription_usage(user_id: str, action_type: str, days: int = 30) -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
        resp = await client.get(
            "/usage_ledger",
            params={
                "user_id": f"eq.{user_id}",
                "action_type": f"eq.{action_type}",
                "source": f"eq.subscription",
                "created_at": f"gte.{since}",
                "select": "units",
            },
        )
        resp.raise_for_status()
        rows = resp.json()
        return sum(r["units"] for r in rows)


async def _get_credit_usage(user_id: str, action_type: str, days: int = 30) -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
        resp = await client.get(
            "/usage_ledger",
            params={
                "user_id": f"eq.{user_id}",
                "action_type": f"eq.{action_type}",
                "source": f"eq.credits",
                "created_at": f"gte.{since}",
                "select": "units",
            },
        )
        resp.raise_for_status()
        rows = resp.json()
        return sum(r["units"] for r in rows)


async def _get_lead_magnet_usage(user_id: str, action_type: str, days: int = 30) -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
        resp = await client.get(
            "/usage_ledger",
            params={
                "user_id": f"eq.{user_id}",
                "action_type": f"eq.{action_type}",
                "source": f"eq.lead_magnet",
                "created_at": f"gte.{since}",
                "select": "units",
            },
        )
        resp.raise_for_status()
        rows = resp.json()
        return sum(r["units"] for r in rows)
async def _log_usage(user_id: str, action_type: str, model: str, units: int, source: str):
    """Log usage to usage_ledger via RPC."""
    async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
        await client.post(
            "/rpc/log_usage",
            json={
                "p_user_id": user_id,
                "p_action_type": action_type,
                "p_model": model,
                "p_units": units,
                "p_source": source,
            },
        )


async def check_and_consume_quota(
    user_id: str,
    action_type: Literal["text_gen", "content_plan", "image_gen"],
    model: str,
    units: int = 1,
    authorization: Optional[str] = None,
) -> dict:
    profile = await _get_user_profile(user_id)
    tier = profile.get("tier", "free")
    extra_text = profile.get("extra_text_credits", 0)
    extra_image = profile.get("extra_image_credits", 0)
    lead_claimed = profile.get("lead_magnet_claimed", False)
    quota = get_tier_quota(tier)

    if not await is_model_allowed(tier, model):
        allowed = ", ".join(quota.models_allowed)
        raise HTTPException(
            status_code=402,
            detail={
                "error": "model_not_allowed",
                "message": "Модель временно недоступна на платформенном ключе — выберите модель из каталога.",
                "tier": tier,
                "allowed_models": quota.models_allowed,
            },
        )

    if action_type == "content_plan":
        # Plans: 1 unit per plan against plans_per_month / extra_plan_credits.
        plan_limit = quota.plans_per_month
        used_plans = await _get_subscription_usage(user_id, "content_plan")
        remaining_plans = -1 if plan_limit == -1 else max(0, plan_limit - used_plans)
        if plan_limit != -1 and remaining_plans < units:
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "quota_exceeded",
                    "message": "Квота контент-планов на тарифе исчерпана — оформите подписку или пакет Quick Start.",
                    "tier": tier,
                    "action": action_type,
                    "limit": plan_limit,
                    "used": used_plans,
                },
            )
        if plan_limit != -1 and remaining_plans >= units:
            await _log_usage(user_id, action_type, model, 1, "subscription")
            return {"source": "subscription", "remaining": remaining_plans - units, "limit": plan_limit, "used": used_plans + units}
        # tier limit exhausted (or unlimited tier) → fall back to purchased plan credits
        extra_plan = profile.get("extra_plan_credits", 0)
        if plan_limit != -1 and extra_plan < units:
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "quota_exceeded",
                    "message": "Квота контент-планов на тарифе исчерпана — оформите подписку или пакет Quick Start.",
                    "tier": tier,
                    "action": action_type,
                    "limit": plan_limit,
                    "used": used_plans,
                    "extra_plan_credits": extra_plan,
                },
            )
        if plan_limit == -1:
            await _log_usage(user_id, action_type, model, 1, "subscription")
            return {"source": "subscription", "remaining": -1, "limit": -1, "used": used_plans + units}
        new_val = extra_plan - units
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.patch("/users", params={"id": f"eq.{user_id}"}, json={"extra_plan_credits": new_val})
            resp.raise_for_status()
        await _log_usage(user_id, action_type, model, 1, "credits")
        return {"source": "credits", "remaining": new_val, "limit": plan_limit, "used": used_plans + units}

    if action_type == "text_gen":
        # Was corrupted to "image_gen" (duplicate branch) — text generations
        # 400'd with "Unknown action_type: text_gen" for every free-tier user.
        limit = quota.texts_per_month
        used_sub = await _get_subscription_usage(user_id, action_type)
        used_credits = await _get_credit_usage(user_id, action_type)
        used_lead = await _get_lead_magnet_usage(user_id, action_type) if lead_claimed else 0
        extra_available = extra_text
        lead_available = LEAD_MAGNET_TEXT_BONUS - used_lead if lead_claimed and tier == "free" else 0
        credit_field = "extra_text_credits"
    elif action_type == "image_gen":
        limit = quota.images_per_month
        used_sub = await _get_subscription_usage(user_id, action_type)
        used_credits = await _get_credit_usage(user_id, action_type)
        used_lead = 0
        extra_available = extra_image
        lead_available = 0
        credit_field = "extra_image_credits"
    else:
        raise HTTPException(status_code=400, detail=f"Unknown action_type: {action_type}")

    if limit == -1:
        await _log_usage(user_id, action_type, model, units, "subscription")
        return {"source": "subscription", "remaining": -1}

    total_used = used_sub + used_credits + used_lead
    remaining_sub = max(0, limit - used_sub)

    if remaining_sub >= units:
        await _log_usage(user_id, action_type, model, units, "subscription")
        return {"source": "subscription", "remaining": remaining_sub - units, "limit": limit, "used": used_sub + units}

    if extra_available >= units:
        new_val = extra_available - units
        async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
            resp = await client.patch("/users", params={"id": f"eq.{user_id}"}, json={credit_field: new_val})
            resp.raise_for_status()
        await _log_usage(user_id, action_type, model, units, "credits")
        return {"source": "credits", "remaining": new_val, "limit": limit, "used": used_sub + used_credits + units}

    if lead_available >= units and tier == "free" and action_type in ("text_gen", "content_plan"):
        await _log_usage(user_id, action_type, model, units, "lead_magnet")
        return {"source": "lead_magnet", "remaining": lead_available - units, "limit": limit, "used": used_sub + used_credits + used_lead + units}

    raise HTTPException(
        status_code=402,
        detail={
            "error": "quota_exceeded",
            "message": f"{tier.title()} quota exhausted. Upgrade or buy credits.",
            "tier": tier,
            "action": action_type,
            "limit": limit,
            "used": total_used,
            "remaining_subscription": remaining_sub,
            "extra_credits": extra_available,
            "lead_magnet_remaining": lead_available,
            "model": model,
            "allowed_models": quota.models_allowed,
        },
    )

async def get_quota_status(user_id: str) -> dict:
    profile = await _get_user_profile(user_id)
    tier = profile.get("tier", "free")
    extra_text = profile.get("extra_text_credits", 0)
    extra_image = profile.get("extra_image_credits", 0)
    lead_claimed = profile.get("lead_magnet_claimed", False)
    quota = get_tier_quota(tier)

    text_used_sub = await _get_subscription_usage(user_id, "text_gen")
    text_used_credits = await _get_credit_usage(user_id, "text_gen")
    text_used_lead = await _get_lead_magnet_usage(user_id, "text_gen") if lead_claimed else 0

    plan_used_sub = await _get_subscription_usage(user_id, "content_plan")
    plan_used_credits = await _get_credit_usage(user_id, "content_plan")
    plan_used_lead = await _get_lead_magnet_usage(user_id, "content_plan") if lead_claimed else 0

    image_used_sub = await _get_subscription_usage(user_id, "image_gen")
    image_used_credits = await _get_credit_usage(user_id, "image_gen")

    def calc_remaining(limit, used_sub, used_credits, used_lead, extra):
        if limit == -1:
            return -1
        total_used = used_sub + used_credits + used_lead
        return max(0, limit - total_used)

    return {
        "tier": tier,
        "channels": {"limit": quota.channels, "used": 0},
        "texts": {
            "limit": quota.texts_per_month,
            "used_subscription": text_used_sub,
            "used_credits": text_used_credits,
            "used_lead_magnet": text_used_lead,
            "remaining": calc_remaining(quota.texts_per_month, text_used_sub, text_used_credits, text_used_lead, extra_text),
            "extra_credits": extra_text,
            "lead_magnet_remaining": max(0, LEAD_MAGNET_TEXT_BONUS - text_used_lead) if lead_claimed and tier == "free" else 0,
        },
        "images": {
            "limit": quota.images_per_month,
            "used_subscription": image_used_sub,
            "used_credits": image_used_credits,
            "remaining": calc_remaining(quota.images_per_month, image_used_sub, image_used_credits, 0, extra_image),
            "extra_credits": extra_image,
        },
        "content_plans": {
            "limit": quota.plans_per_month,
            "used_subscription": plan_used_sub,
            "extra_plan_credits": profile.get("extra_plan_credits", 0),
            "remaining": -1 if quota.plans_per_month == -1 else max(0, quota.plans_per_month - plan_used_sub),
        },
        "models_allowed": quota.models_allowed,
    }


async def check_channel_limit(user_id: str) -> dict:
    profile = await _get_user_profile(user_id)
    tier = profile.get("tier", "free")
    quota = get_tier_quota(tier)

    async with httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=10) as client:
        resp = await client.get("/publisher_accounts", params={"user_id": f"eq.{user_id}", "select": "id"})
        resp.raise_for_status()
        channels = len(resp.json())

    if quota.channels == -1 or channels < quota.channels:
        return {"allowed": True, "current": channels, "limit": quota.channels}

    return {"allowed": False, "current": channels, "limit": quota.channels, "error": f"Channel limit ({quota.channels}) reached for {tier} tier"}


VYUD_API_TOKEN = os.environ.get("VYUD_API_TOKEN")

def is_internal_call(authorization: Optional[str]) -> bool:
    if not VYUD_API_TOKEN:
        return False
    return authorization == f"Bearer {VYUD_API_TOKEN}"