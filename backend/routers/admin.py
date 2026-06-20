"""Admin router — operator-only actions gated by env, no role/RLS concept.

The project has no admin role, so access is granted by listing Supabase user
uuids in the ADMIN_USER_IDS env var (comma-separated). A request is admin-only
when its JWT subject (get_current_user_id) is in that set.

Env:
  ADMIN_USER_IDS   comma-separated Supabase user uuids allowed to call /api/admin/*

Endpoints:
  POST /api/admin/refund   — reverse a Telegram Stars purchase (Bot API refund +
                             reverse_purchase credits). Idempotent: a repeat for
                             an already-refunded charge returns reversed=false.
"""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from payments.auth import get_current_user_id

router = APIRouter()


class RefundIn(BaseModel):
    telegram_payment_charge_id: str
    telegram_id: int


def _admin_user_ids() -> set[str]:
    # Read at call time so tests can set ADMIN_USER_IDS via monkeypatch.
    return {x.strip() for x in os.environ.get("ADMIN_USER_IDS", "").split(",") if x.strip()}


async def require_admin(user_id: str = Depends(get_current_user_id)) -> str:
    if user_id not in _admin_user_ids():
        raise HTTPException(status_code=403, detail="Admin only")
    return user_id


@router.post("/refund")
async def admin_refund(body: RefundIn, request: Request, _admin: str = Depends(require_admin)):
    result = await request.app.state.stars.refund(body.telegram_id, body.telegram_payment_charge_id)
    # result is None when reverse_purchase found nothing to reverse (already
    # refunded / unknown) -> idempotent no-op.
    return {"ok": True, "reversed": result is not None, "balance": result}
