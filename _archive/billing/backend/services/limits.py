"""
VYUD Publisher — quota & tariff enforcement (v3.0).

Talks to Supabase over the REST API via httpx — NOT the Python SDK (see CLAUDE.md
"Критические архитектурные решения" #1: the SDK was dropped over a websockets /
Python-3.10 conflict). Uses the service-role key (backend only, bypasses RLS),
matching the pattern in routers/accounts.py.

Reuses the ecosystem-wide `users_credits` table (tariff, credits,
subscription_expires) and `generation_logs` (usage). No parallel billing tables.

Model:
  - Each tariff grants a MONTHLY quota of AI generations (text / image).
  - Quota usage is counted from `generation_logs` for the current calendar
    month, filtered to Publisher generation types (so VYUD AI quiz
    generations in the shared table don't count against Publisher quota).
  - When the monthly quota is exhausted, purchased CREDITS (users_credits.credits)
    are consumed atomically via the consume_credits() DB function.
  - Channel limit is enforced on account connect from publisher_accounts count.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import HTTPException

logger = logging.getLogger(__name__)

SUPABASE_URL = os.getenv("SUPABASE_URL")
# Service role key — backend only, bypasses RLS. Kept in backend/.env.
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")


def _headers(extra: Optional[dict] = None) -> dict:
    h = {
        "apikey": SUPABASE_SERVICE_KEY or "",
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY or ''}",
        "Content-Type": "application/json",
    }
    if extra:
        h.update(extra)
    return h


async def _rest(method: str, path: str, *, params: Optional[dict] = None,
                json: Optional[dict] = None, headers: Optional[dict] = None) -> httpx.Response:
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.request(
            method,
            f"{SUPABASE_URL}/rest/v1/{path}",
            headers=_headers(headers),
            params=params,
            json=json,
        )
    resp.raise_for_status()
    return resp


def _count_from(resp: httpx.Response) -> int:
    """Parse an exact row count out of PostgREST's Content-Range header.

    With Prefer: count=exact the header is like '0-0/123' (or '*/0' when empty).
    """
    cr = resp.headers.get("content-range", "")
    total = cr.split("/")[-1] if "/" in cr else ""
    return int(total) if total.isdigit() else 0


# --- Tariff configuration -------------------------------------------------
# Model IDs below MUST match services.ai.AVAILABLE_MODELS exactly.
# Free-tier cheap models (low-cost providers: Google Flash, Groq, small HF).
FREE_MODELS = [
    "gemini-2.0-flash", "gemini-2.5-flash",
    "llama-3.3-70b-versatile", "llama-3.1-8b-instant", "gemma2-9b-it",
]

# text/image = monthly generation quota. None = unlimited. channels = max connected accounts.
TARIFFS: dict[str, dict] = {
    "free":     {"channels": 3,  "text": 30,   "image": 0,   "models": FREE_MODELS},
    "pro":      {"channels": 7,  "text": 500,  "image": 30,  "models": "all"},
    "business": {"channels": 20, "text": None, "image": 150, "models": "all"},
}

# generation_logs.generation_type values that belong to Publisher.
TEXT_TYPES = ("post", "content_plan", "text")
IMAGE_TYPES = ("image",)

# Margin guard: premium LLMs cost more quota units than cheap ones, so heavy
# premium use can't erode gross margin below the 50% floor. A cheap generation
# consumes 1 unit; a premium one consumes PREMIUM_UNITS. Only the genuinely
# expensive flagships are premium (IDs from services.ai.AVAILABLE_MODELS);
# everything else — including the default llama-3.3-70b-versatile — is cheap.
PREMIUM_MODELS = {"gpt-4o", "claude-sonnet-4-5"}
PREMIUM_UNITS = 3


def model_cost(model: str) -> int:
    """Quota units a single generation with `model` consumes."""
    return PREMIUM_UNITS if model in PREMIUM_MODELS else 1


# Map a logical resource -> (tariff quota key, generation_type filter)
RESOURCES = {
    "text_gen": ("text", TEXT_TYPES),
    "image_gen": ("image", IMAGE_TYPES),
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _month_start() -> str:
    n = _now()
    return n.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()


async def get_account(telegram_id: int) -> dict:
    """Load the billing account row, creating a free row if missing."""
    resp = await _rest(
        "GET", "users_credits",
        params={
            "telegram_id": f"eq.{telegram_id}",
            "select": "telegram_id,tariff,credits,subscription_expires",
            "limit": 1,
        },
    )
    data = resp.json()
    if data:
        return data[0]
    # email is NOT NULL in the shared table; placeholder for bot-first users.
    await _rest(
        "POST", "users_credits",
        json={
            "telegram_id": telegram_id,
            "email": f"tg_{telegram_id}@telegram.local",
            "tariff": "free",
            "credits": 0,
        },
        headers={"Prefer": "return=minimal"},
    )
    return {"telegram_id": telegram_id, "tariff": "free", "credits": 0,
            "subscription_expires": None}


def effective_tariff(account: dict) -> str:
    """A subscription that has expired silently downgrades to free."""
    tariff = account.get("tariff") or "free"
    if tariff == "free":
        return "free"
    expires = account.get("subscription_expires")
    if not expires:
        return "free"
    exp = datetime.fromisoformat(str(expires).replace("Z", "+00:00"))
    return tariff if exp > _now() else "free"


async def _used_this_month(telegram_id: int, gen_types: tuple[str, ...]) -> int:
    resp = await _rest(
        "GET", "generation_logs",
        params={
            "telegram_id": f"eq.{telegram_id}",
            "generation_type": f"in.({','.join(gen_types)})",
            "created_at": f"gte.{_month_start()}",
            "select": "id",
        },
        headers={"Prefer": "count=exact", "Range": "0-0"},
    )
    return _count_from(resp)


async def log_generation(telegram_id: int, generation_type: str) -> None:
    """
    Record a successful generation (exactly one row — `generation_logs` is a
    shared ecosystem table; never write synthetic rows into it).

    Premium-model weighting is applied at the gate (check_and_consume: a premium
    gen needs `cost` units of headroom) and at paid-credit consumption
    (consume_credits(p_cost=cost)). The free monthly quota counts events, not
    weighted units — fully weighting it would require a numeric cost column on
    generation_logs (an additive migration, deliberately not made here).
    Best-effort: a logging failure must not fail an already-successful generation.
    """
    try:
        await _rest(
            "POST", "generation_logs",
            json={"telegram_id": telegram_id, "generation_type": generation_type},
            headers={"Prefer": "return=minimal"},
        )
    except Exception as e:  # pragma: no cover
        logger.warning("generation_logs insert failed (tg=%s, type=%s): %s",
                       telegram_id, generation_type, e)


async def usage_summary(telegram_id: int) -> dict:
    """Everything the UI/bot needs to render limits and upsell."""
    acc = await get_account(telegram_id)
    tariff = effective_tariff(acc)
    plan = TARIFFS[tariff]
    out = {"tariff": tariff, "credits": acc.get("credits") or 0,
           "subscription_expires": acc.get("subscription_expires"), "resources": {}}
    for resource, (quota_key, gen_types) in RESOURCES.items():
        limit = plan[quota_key]
        used = await _used_this_month(telegram_id, gen_types)
        out["resources"][resource] = {
            "limit": limit,  # None = unlimited
            "used": used,
            "remaining": None if limit is None else max(limit - used, 0),
        }
    return out


async def check_and_consume(telegram_id: int, resource: str, cost: int = 1) -> dict:
    """
    Gate an AI generation. Raises HTTP 402 with an upsell payload if the user
    has neither monthly quota nor credits left. The caller logs the generation
    via log_generation() on success (so quota counting stays accurate).

    Returns: {"source": "quota"|"credits", "tariff": <effective>}
    """
    if resource not in RESOURCES:
        raise HTTPException(status_code=400, detail=f"Unknown resource: {resource}")

    acc = await get_account(telegram_id)
    tariff = effective_tariff(acc)
    quota_key, gen_types = RESOURCES[resource]
    limit = TARIFFS[tariff][quota_key]

    # Unlimited quota for this tariff/resource.
    if limit is None:
        return {"source": "quota", "tariff": tariff}

    used = await _used_this_month(telegram_id, gen_types)
    if used + cost <= limit:
        return {"source": "quota", "tariff": tariff}

    # Out of monthly quota -> try purchased credits (atomic DB function).
    resp = await _rest("POST", "rpc/consume_credits",
                       json={"p_telegram_id": telegram_id, "p_cost": cost})
    if resp.json() is True:
        return {"source": "credits", "tariff": tariff}

    raise HTTPException(
        status_code=402,
        detail={
            "error": "quota_exceeded",
            "resource": resource,
            "tariff": tariff,
            "monthly_limit": limit,
            "message": "Лимит генераций исчерпан. Оформите подписку или докупите кредиты.",
            "upsell": ["sub_pro", "sub_business",
                       "credits_text_100" if resource == "text_gen" else "credits_image_50"],
        },
    )


async def check_channel_limit(telegram_id: int, user_id: Optional[str] = None) -> None:
    """Enforce max connected channels on account connect. Raises 402 if exceeded."""
    acc = await get_account(telegram_id)
    tariff = effective_tariff(acc)
    max_channels = TARIFFS[tariff]["channels"]

    params = {"is_active": "eq.true", "select": "id"}
    if user_id:
        params["user_id"] = f"eq.{user_id}"
    resp = await _rest("GET", "publisher_accounts", params=params,
                       headers={"Prefer": "count=exact", "Range": "0-0"})
    current = _count_from(resp)

    if current >= max_channels:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "channel_limit",
                "tariff": tariff,
                "max_channels": max_channels,
                "message": f"На тарифе {tariff} доступно {max_channels} каналов. "
                           f"Повысьте тариф, чтобы подключить больше.",
                "upsell": ["sub_pro", "sub_business"],
            },
        )


async def model_allowed(telegram_id: int, model: str) -> bool:
    """Free tier is restricted to cheap models."""
    acc = await get_account(telegram_id)
    allowed = TARIFFS[effective_tariff(acc)]["models"]
    return allowed == "all" or model in allowed
