"""Dynamic model catalog backed by OpenRouter.

OpenRouter exposes 400+ models behind one API. Instead of a hardcoded list of
11 models in AVAILABLE_MODELS, the product now resolves ANY model id the user
picks from this live catalog (vendor/model slugs), routes generation through
OpenRouter, and falls back to direct providers only for legacy ids.

The catalog is public (no API key) and cached in-process for CATALOG_TTL.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
CATALOG_TTL = int(os.getenv("MODEL_CATALOG_TTL", "21600"))  # 6h

_CACHE: Dict[str, Any] = {"ts": 0.0, "models": [], "by_id": {}}

# Curated defaults shown first in the UI and used when the live catalog is
# unavailable. Slugs verified against the live OpenRouter catalog (2026-12).
FEATURED: List[str] = [
    "openai/gpt-4o-mini",
    "anthropic/claude-haiku-5.5",
    "google/gemini-2.5-flash-lite",
    "meta-llama/llama-3.3-70b-instruct",
    "deepseek/deepseek-chat",
    "openai/gpt-4o",
    "mistralai/mistral-large-2512",
    "qwen/qwen-2.5-72b-instruct",
    "x-ai/grok-4.7",
]

# Legacy ids from the old hardcoded AVAILABLE_MODELS → OpenRouter slugs.
LEGACY_ALIASES: Dict[str, str] = {
    "gpt-4o": "openai/gpt-4o",
    "gpt-4o-mini": "openai/gpt-4o-mini",
    "claude-opus-5": "anthropic/claude-opus-4",
    "claude-sonnet-5": "anthropic/claude-sonnet-4",
    "claude-haiku-4-5": "anthropic/claude-haiku-4.5",
    "gemini-2.0-flash": "google/gemini-2.0-flash-001",
    "gemini-2.5-flash": "google/gemini-2.5-flash",
    "openrouter/anthropic/claude-opus-4": "anthropic/claude-opus-4",
    "openrouter/anthropic/claude-sonnet-4": "anthropic/claude-sonnet-4",
    "openrouter/openai/gpt-4o": "openai/gpt-4o",
    "openrouter/openai/gpt-4o-mini": "openai/gpt-4o-mini",
    "openrouter/google/gemini-2.0-flash-001": "google/gemini-2.0-flash-001",
    "openrouter/meta-llama/llama-3.3-70b-instruct": "meta-llama/llama-3.3-70b-instruct",
    "openrouter/mistralai/mistral-large-2411": "mistralai/mistral-large-2411",
    "openrouter/deepseek/deepseek-chat": "deepseek/deepseek-chat",
    "openrouter/qwen/qwen-2.5-72b-instruct": "qwen/qwen-2.5-72b-instruct",
    "openrouter/x-ai/grok-2-1212": "x-ai/grok-2-1212",
}


# ─── Margin safety: platform-key price cap ────────────────────────────────────
# OpenRouter prices come as USD strings PER TOKEN (e.g. "0.000005" = $5/1M).
# Caps are configured in USD per 1M tokens (easy to read) and compared against
# the per-token price × 1_000_000. Models above the cap are hidden from the
# catalog and rejected at the gate even if a caller posts the slug directly —
# otherwise a flagship reasoning model could burn the platform balance in one
# call, bypassing the UI.
MAX_MODEL_PROMPT_USD_PER_1M = float(os.getenv("MAX_MODEL_PROMPT_USD_PER_1M", "5.0"))
MAX_MODEL_COMPLETION_USD_PER_1M = float(os.getenv("MAX_MODEL_COMPLETION_USD_PER_1M", "15.0"))


def _per_1m(pricing_value: Any) -> Optional[float]:
    """Convert an OpenRouter per-token price string to USD per 1M tokens."""
    try:
        v = float(pricing_value)
    except (TypeError, ValueError):
        return None
    return v * 1_000_000


def is_over_price_cap(entry: Dict[str, Any]) -> bool:
    """True when the model is too expensive for the platform key (or its
    pricing is missing/invalid — we do not gamble on unknown pricing)."""
    p = _per_1m((entry.get("pricing") or {}).get("prompt"))
    c = _per_1m((entry.get("pricing") or {}).get("completion"))
    if p is None or c is None:
        return True
    if p < 0 or c < 0:
        return True
    return p > MAX_MODEL_PROMPT_USD_PER_1M or c > MAX_MODEL_COMPLETION_USD_PER_1M


def is_free_model(entry: Dict[str, Any]) -> bool:
    """A model is 'free' when its prompt price is zero (:free tier on OR)."""
    pricing = entry.get("pricing") or {}
    try:
        return float(pricing.get("prompt", "1") or "1") == 0.0
    except (TypeError, ValueError):
        return False


async def get_catalog(force: bool = False) -> List[Dict[str, Any]]:
    """Live OpenRouter catalog, cached. Returns [] on failure (never raises)."""
    global _CACHE
    global _CACHE
    now = time.time()
    if not force and _CACHE["models"] and now - _CACHE["ts"] < CATALOG_TTL:
        return _CACHE["models"]
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(OPENROUTER_MODELS_URL)
            resp.raise_for_status()
            raw = resp.json().get("data", [])
    except Exception as e:
        logger.warning("OpenRouter catalog fetch failed (%s); serving cache/empty", e)
        return _CACHE["models"]

    models = []
    for m in raw:
        pricing = m.get("pricing") or {}
        entry = {
            "id": m.get("id"),
            "name": m.get("name") or m.get("id"),
            "provider": "openrouter",
            "description": (m.get("description") or "")[:180],
            "context_length": m.get("context_length"),
            "pricing": pricing,
            "pricing_prompt": pricing.get("prompt"),
            "pricing_completion": pricing.get("completion"),
            "free": is_free_model(m),
        }
        # Margin safety: hide models above the platform-key price cap (or with
        # unknown/negative pricing) so they never reach the UI or the gate.
        if is_over_price_cap(entry):
            continue
        models.append(entry)
    by_id = {m["id"]: m for m in models if m.get("id")}
    _CACHE = {"ts": now, "models": models, "by_id": by_id}
    logger.info("OpenRouter catalog refreshed: %d models", len(models))
    return models


async def catalog_entry(model_id: str) -> Optional[Dict[str, Any]]:
    """Resolve one model id (also through legacy aliases). None if unknown."""
    models = await get_catalog()
    if not models:
        return None
    by_id = _CACHE.get("by_id", {})
    if model_id in by_id:
        return by_id[model_id]
    alias = LEGACY_ALIASES.get(model_id)
    if alias:
        return by_id.get(alias)
    # 'openrouter/<slug>' prefixed ids map directly to the slug.
    if model_id.startswith("openrouter/"):
        return by_id.get(model_id[len("openrouter/"):])
    return None


async def is_model_free(model_id: str) -> Optional[bool]:
    """True/False from the live catalog; None when the catalog is unavailable."""
    entry = await catalog_entry(model_id)
    if entry is None:
        return None
    return entry.get("free", False)
