"""Credits service for VYUD Publisher.

Talks to Supabase with the SERVICE ROLE key (bypasses RLS) over PostgREST.
All credit mutations go through the security-definer SQL functions defined in
migrations/001_credits.sql, so they are atomic and idempotent.

Required env:
  SUPABASE_URL                e.g. https://xxxx.supabase.co
  SUPABASE_SERVICE_ROLE_KEY   service_role key (server-side ONLY — never ship to frontend)
"""

from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone

import httpx

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
LINK_TOKEN_TTL_MIN = int(os.environ.get("LINK_TOKEN_TTL_MIN", "15"))

_REST = f"{SUPABASE_URL}/rest/v1"
_HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}


class CreditsService:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(base_url=_REST, headers=_HEADERS, timeout=20)

    async def close(self) -> None:
        await self._client.aclose()

    async def _rpc(self, fn: str, **args):
        r = await self._client.post(f"/rpc/{fn}", json=args)
        r.raise_for_status()
        return r.json()

    # ---- Balance / ledger ---------------------------------------------------

    async def balance(self, user_id: str) -> int:
        r = await self._client.get(
            "/credit_balances",
            params={"user_id": f"eq.{user_id}", "select": "balance"},
        )
        r.raise_for_status()
        rows = r.json()
        return int(rows[0]["balance"]) if rows else 0

    async def transactions(self, user_id: str, limit: int = 50) -> list[dict]:
        r = await self._client.get(
            "/credit_transactions",
            params={
                "user_id": f"eq.{user_id}",
                "select": "delta,balance_after,reason,ref,created_at",
                "order": "created_at.desc",
                "limit": str(limit),
            },
        )
        r.raise_for_status()
        return r.json()

    async def add(self, user_id: str, amount: int, reason: str, ref: str | None = None) -> int:
        return int(await self._rpc("add_credits", p_user=user_id, p_amount=amount, p_reason=reason, p_ref=ref))

    async def grant_welcome(self, user_id: str, amount: int) -> int | None:
        """Grant the one-time welcome credits, idempotently.

        Returns the new balance if granted, or None if the user already has a
        'welcome' transaction — so signup and Telegram-link can both call this
        without double-granting.
        """
        if amount <= 0:
            return None
        r = await self._client.get(
            "/credit_transactions",
            params={
                "user_id": f"eq.{user_id}",
                "reason": "eq.welcome",
                "select": "delta",
                "limit": "1",
            },
        )
        r.raise_for_status()
        if r.json():
            return None  # already granted
        return await self.add(user_id, amount, reason="welcome")

    async def consume(self, user_id: str, cost: int, reason: str, ref: str | None = None) -> int:
        """Returns the new balance, or -1 if the user does not have enough credits."""
        return int(await self._rpc("consume_credits", p_user=user_id, p_cost=cost, p_reason=reason, p_ref=ref))

    # ---- Purchases ----------------------------------------------------------

    async def record_purchase(
        self, telegram_id: int, package_id: str, credits: int, stars: int, charge_id: str
    ) -> int | None:
        """Atomically credit a paid purchase. Returns new balance, or None if
        this charge was already processed or the Telegram user isn't linked."""
        user_id = await self.user_for_telegram(telegram_id)
        if not user_id:
            return None
        result = await self._rpc(
            "apply_purchase",
            p_user=user_id,
            p_telegram_id=telegram_id,
            p_package=package_id,
            p_credits=credits,
            p_stars=stars,
            p_charge_id=charge_id,
        )
        return None if result is None else int(result)

    async def mark_refunded(self, charge_id: str) -> int | None:
        result = await self._rpc("reverse_purchase", p_charge_id=charge_id)
        return None if result is None else int(result)

    async def telegram_id_for_charge(self, charge_id: str) -> int | None:
        """Resolve the buyer's telegram_id for a recorded Stars purchase."""
        r = await self._client.get(
            "/star_purchases",
            params={"telegram_payment_charge_id": f"eq.{charge_id}", "select": "telegram_id"},
        )
        r.raise_for_status()
        rows = r.json()
        return int(rows[0]["telegram_id"]) if rows else None

    # ---- Telegram account linking ------------------------------------------

    async def create_link_token(self, user_id: str) -> str:
        token = secrets.token_urlsafe(24)
        expires = datetime.now(timezone.utc) + timedelta(minutes=LINK_TOKEN_TTL_MIN)
        r = await self._client.post(
            "/telegram_link_tokens",
            json={"token": token, "user_id": user_id, "expires_at": expires.isoformat()},
        )
        r.raise_for_status()
        return token

    async def redeem_link_token(self, token: str, telegram_id: int, username: str | None) -> str | None:
        # Fetch a valid, unused, unexpired token.
        now_iso = datetime.now(timezone.utc).isoformat()
        r = await self._client.get(
            "/telegram_link_tokens",
            params={
                "token": f"eq.{token}",
                "used": "eq.false",
                "expires_at": f"gt.{now_iso}",
                "select": "token,user_id",
            },
        )
        r.raise_for_status()
        rows = r.json()
        if not rows:
            return None
        user_id = rows[0]["user_id"]

        # Mark used.
        await self._client.patch(
            "/telegram_link_tokens", params={"token": f"eq.{token}"}, json={"used": True}
        )
        # Upsert the link (telegram_id is PK).
        await self._client.post(
            "/telegram_links",
            params={"on_conflict": "telegram_id"},
            headers={**_HEADERS, "Prefer": "resolution=merge-duplicates"},
            json={"telegram_id": telegram_id, "user_id": user_id, "username": username},
        )
        return user_id

    async def user_for_telegram(self, telegram_id: int) -> str | None:
        r = await self._client.get(
            "/telegram_links",
            params={"telegram_id": f"eq.{telegram_id}", "select": "user_id"},
        )
        r.raise_for_status()
        rows = r.json()
        return rows[0]["user_id"] if rows else None
