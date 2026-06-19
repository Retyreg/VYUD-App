"""Shared dependencies: service accessors + the credit-gating dependency.

`require_credits(action)` consumes credits BEFORE the endpoint runs and
AUTO-REFUNDS if the endpoint raises, so users are only charged for work that
actually succeeds. If the user lacks credits it raises HTTP 402 with the
package list so the frontend can show a paywall / "buy credits" prompt.

Usage on a gated endpoint:

    @router.post("/api/ai/generate-post")
    async def generate_post(body: GenerateIn, hold = Depends(require_credits("ai_generate"))):
        ...  # if this raises, the credit is refunded automatically
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

from .auth import get_current_user_id
from .credits import CreditsService
from .credits_config import CREDIT_COSTS, PACKAGES, monetization_enabled


def get_credits(request: Request) -> CreditsService:
    return request.app.state.credits


def get_stars(request: Request):
    return request.app.state.stars


@dataclass
class CreditHold:
    user_id: str
    cost: int
    action: str
    balance_after: int


def _packages_payload() -> list[dict]:
    return [
        {"id": p.id, "title": p.title, "credits": p.credits, "stars": p.stars, "description": p.description}
        for p in PACKAGES.values()
    ]


def require_credits(action: str):
    if action not in CREDIT_COSTS:
        raise KeyError(f"Unknown credit action: {action}")
    cost = CREDIT_COSTS[action]

    async def dependency(
        user_id: str = Depends(get_current_user_id),
        svc: CreditsService = Depends(get_credits),
    ):
        # Monetization disabled -> run the endpoint for free: no consume, no 402,
        # nothing to refund. Auth (user_id) is still required.
        if not monetization_enabled():
            yield CreditHold(user_id=user_id, cost=0, action=action, balance_after=0)
            return

        new_balance = await svc.consume(user_id, cost, reason=action)
        if new_balance < 0:
            raise HTTPException(
                status_code=402,  # Payment Required
                detail={
                    "error": "insufficient_credits",
                    "needed": cost,
                    "action": action,
                    "packages": _packages_payload(),
                },
            )
        try:
            yield CreditHold(user_id=user_id, cost=cost, action=action, balance_after=new_balance)
        except Exception:
            # Endpoint failed — give the credits back.
            await svc.add(user_id, cost, reason=f"refund:{action}")
            raise

    return dependency
