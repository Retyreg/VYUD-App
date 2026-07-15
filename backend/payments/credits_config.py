"""Monetization config for VYUD Publisher — Telegram Stars credits.

Edit the numbers here to set your prices and per-action credit costs.
Prices are in Telegram Stars (XTR). These are one-time credit packs
(no subscription_period), matching the "credits / packages" model.
"""

import os

from dataclasses import dataclass


@dataclass(frozen=True)
class Package:
    id: str
    title: str
    description: str
    credits: int
    stars: int  # price in Telegram Stars (XTR)


# --- Three packages: Start / Pro / Agency -----------------------------------
# Higher tiers give a better credits-per-star rate (volume discount).
# Tune freely — only these numbers change pricing.
PACKAGES: dict[str, Package] = {
    "start": Package(
        id="start",
        title="Start",
        description="100 credits — to try things out",
        credits=100,
        stars=150,
    ),
    "pro": Package(
        id="pro",
        title="Pro",
        description="500 credits — best for regular posting",
        credits=500,
        stars=600,
    ),
    "agency": Package(
        id="agency",
        title="Agency",
        description="2000 credits — for heavy / multi-client use",
        credits=2000,
        stars=2000,
    ),
}

# --- How many credits each paid action costs --------------------------------
# Referenced by the require_credits() dependency on the gated endpoints.
CREDIT_COSTS: dict[str, int] = {
    "ai_generate": 1,        # one AI post generation
    "content_plan_day": 1,   # per day of a generated content plan
    "image": 5,              # one OpenRouter image (FLUX/Gemini, ≈ several text gens in real cost)
    "publish": 1,            # publish a post now
    "schedule": 1,           # schedule a post
    "analytics_refresh": 2,  # trigger a live metrics refresh
}

# One-time welcome credits granted to a new user (freemium taste). 0 = off.
# Granted once per user — on web signup, or on first Telegram link if they
# never signed up on the web. 1 credit == 1 AI generation.
WELCOME_CREDITS = 10


def monetization_enabled() -> bool:
    """Whether credit gating is active.

    Read from the MONETIZATION_ENABLED env var at CALL TIME (not import) so the
    gate can be flipped on the server with just a restart — no code change /
    redeploy of logic. "1" / "true" / "yes" (case-insensitive) -> enabled.
    Anything else -> disabled. Unset -> enabled (default True).

    When disabled, gated endpoints run for free: no credits are consumed and no
    402 is raised. Reading the balance and listing packages always work.
    """
    return os.environ.get("MONETIZATION_ENABLED", "true").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def package_or_none(package_id: str) -> Package | None:
    return PACKAGES.get(package_id)
