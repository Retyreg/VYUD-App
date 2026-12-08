"""Public REST API (/v1) — API-key auth for external integrations (N8N/Make).

Design per docs/SPRINT_PRD.md, P1:

  * Keys live in the `public_api_keys` table. A key is `pvk_<32+ random
    characters>`; the plaintext is returned exactly once by POST /api-keys,
    afterwards only its sha256 hash (key_hash) is ever stored or compared.
  * Requests authenticate with the `X-API-Key` header. 401 — missing/unknown/
    revoked key, 403 — the key lacks the scope the endpoint needs.
  * Scopes are read-first: `posts:read`, `posts:write`, `analytics:read`.
  * Every successful use updates `last_used_at`, so a stale key is visible
    from the key-management UI.

This is a separate surface from the frontend /api routers: /v1 never reads
JWTs and /api never reads X-API-Key. The /v1 handlers reuse the same trusted
backend helpers (_service_headers) and the same Supabase tables the internal
routers write, so a post created through the public API is published by the
very same scheduler.
"""

import hashlib
import logging
import os
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from payments.auth import get_current_user_id
from routers.api_keys import _service_headers

# The future-date rule for a scheduled post is one and the same for the
# frontend router and the public API — otherwise they drift apart.
from routers.posts import _require_future

from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)
router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")

# Public scopes. posts:write is the only write scope; keep it read-first.
SCOPE_POSTS_READ = "posts:read"
SCOPE_POSTS_WRITE = "posts:write"
SCOPE_ANALYTICS_READ = "analytics:read"
VALID_SCOPES = (SCOPE_POSTS_READ, SCOPE_POSTS_WRITE, SCOPE_ANALYTICS_READ)

# The key material itself: pvk_ + 64 url-safe random characters.
KEY_PREFIX_TAG = "pvk_"

# GET /v1/posts pagination bounds (defensive: a public surface must not be
# able to ask for an unbounded page).
DEFAULT_LIMIT = 50
MAX_LIMIT = 100

# Hidden from the default feed for the same reason as in routers/posts.py:
# archived rows are written off, not queued.
ARCHIVED = "archived"


# ─── Authentication by X-API-Key ─────────────────────────────────────────────

def _hash_key(raw_key: str) -> str:
    """sha256 hex of the presented key — the only thing we ever store."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _new_key() -> str:
    """Generate a fresh plaintext key: pvk_<64 url-safe random characters>."""
    return KEY_PREFIX_TAG + secrets.token_urlsafe(48)


async def _lookup_key(key_hash: str) -> Optional[Dict[str, Any]]:
    """Fetch a public_api_keys row by its sha256 hash (never the prefix)."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/public_api_keys",
            headers=_service_headers(),
            params={
                "key_hash": f"eq.{key_hash}",
                "select": "id,user_id,scopes,revoked",
                "limit": "1",
            },
        )
        resp.raise_for_status()
        rows = resp.json()
        return rows[0] if rows else None


async def _touch_last_used(key_id: str) -> None:
    """Record that this key was just used. Best-effort: a failed touch must
    not fail the request that only wanted to read posts."""
    try:
        async with httpx.AsyncClient() as client:
            await client.patch(
                f"{SUPABASE_URL}/rest/v1/public_api_keys",
                headers=_service_headers(),
                params={"id": f"eq.{key_id}"},
                json={"last_used_at": datetime.now(timezone.utc).isoformat()},
            )
    except Exception as e:
        logger.warning(
            "Failed to update last_used_at for API key %s: %s", key_id, type(e).__name__
        )


async def authenticate_api_key(x_api_key: Optional[str]) -> Dict[str, Any]:
    """Resolve the X-API-Key header into the calling key's context.

    Raises 401 for a missing, unknown or revoked key. A revoked key answers
    with the same 401 as a wrong one — it must be indistinguishable.
    """
    if not x_api_key or not x_api_key.strip():
        raise HTTPException(
            status_code=401, detail="Missing API key — pass it in the X-API-Key header"
        )
    key_hash = _hash_key(x_api_key.strip())
    try:
        row = await _lookup_key(key_hash)
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error looking up API key: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    if not row:
        raise HTTPException(status_code=401, detail="Invalid API key")
    if row.get("revoked"):
        raise HTTPException(status_code=401, detail="API key revoked")
    await _touch_last_used(row["id"])
    scopes = row.get("scopes") or []
    if not isinstance(scopes, list):  # jsonb arrives as a list, but be safe
        scopes = []
    return {"key_id": row["id"], "user_id": row["user_id"], "scopes": scopes}


def require_scope(scope: str):
    """FastAPI dependency: authenticate the X-API-Key and check its scopes.

    401 before any scope talk — an unknown key must not learn which scopes
    exist. 403 only once the key is real but too narrow.
    """

    async def dependency(
        x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    ) -> Dict[str, Any]:
        ctx = await authenticate_api_key(x_api_key)
        if scope not in ctx["scopes"]:
            raise HTTPException(
                status_code=403, detail=f"API key is missing the required scope: {scope}"
            )
        return ctx

    return dependency


# ─── Key management (JWT session, same as the frontend /api surface) ─────────


class ApiKeyCreate(BaseModel):
    name: str
    scopes: List[str] = []


class ApiKeyOut(BaseModel):
    id: str
    name: str
    prefix: str
    scopes: List[str]
    last_used_at: Optional[str] = None
    revoked: bool
    created_at: str


class ApiKeyCreatedOut(ApiKeyOut):
    # The plaintext key — present ONLY in the create response, never again.
    key: str


@router.post("/api-keys", response_model=ApiKeyCreatedOut, status_code=201)
async def create_api_key(
    data: ApiKeyCreate,
    user_id: str = Depends(get_current_user_id),
):
    name = (data.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name must not be empty")
    scopes = data.scopes or []
    unknown = [s for s in scopes if s not in VALID_SCOPES]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown scopes: {', '.join(unknown)}. Allowed: {', '.join(VALID_SCOPES)}",
        )

    raw_key = _new_key()
    prefix = raw_key[:8]  # first 8 characters, for display
    payload = {
        "user_id": user_id,
        "name": name,
        "key_hash": _hash_key(raw_key),
        "prefix": prefix,
        "scopes": scopes,
        "revoked": False,
    }
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/public_api_keys",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        result = resp.json()
        row = result[0] if isinstance(result, list) else result
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error creating API key: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error creating API key: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)
    return {**row, "key": raw_key}


@router.get("/api-keys", response_model=List[ApiKeyOut])
async def list_api_keys(user_id: str = Depends(get_current_user_id)):
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/public_api_keys",
                headers=_service_headers(),
                params={
                    "user_id": f"eq.{user_id}",
                    # No key_hash in the projection — hashes stay server-side.
                    "select": "id,name,prefix,scopes,last_used_at,revoked,created_at",
                    "order": "created_at.desc",
                },
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error listing API keys: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error listing API keys: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.delete("/api-keys/{key_id}", status_code=204)
async def revoke_api_key(key_id: str, user_id: str = Depends(get_current_user_id)):
    """Revoke — soft. The row stays (audit trail), but the key stops working
    immediately: authenticate_api_key answers 401 for anything revoked."""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/public_api_keys",
                headers=_service_headers(),
                params={"id": f"eq.{key_id}", "user_id": f"eq.{user_id}"},
                json={"revoked": True},
            )
        resp.raise_for_status()
        if not resp.json():
            raise HTTPException(status_code=404, detail="Key not found")
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error revoking API key: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error revoking API key: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


# ─── /v1/posts (posts:read / posts:write) ─────────────────────────────────────


class PublicPostCreate(BaseModel):
    channel: str
    text: str
    scheduled_at: str


def _clamp_paging(limit: int, offset: int) -> Dict[str, str]:
    return {"limit": str(max(1, min(limit, MAX_LIMIT))), "offset": str(max(0, offset))}


@router.get("/posts", response_model=List[Dict[str, Any]])
async def list_public_posts(
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
    ctx: Dict[str, Any] = Depends(require_scope(SCOPE_POSTS_READ)),
):
    """The key owner's posts, newest by scheduled_at, limit/offset pagination."""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "user_id": f"eq.{ctx['user_id']}",
                    "status": f"neq.{ARCHIVED}",
                    "order": "scheduled_at.desc",
                    **_clamp_paging(limit, offset),
                },
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error listing public posts: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error listing public posts: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


async def _resolve_channel(
    client: httpx.AsyncClient, channel: str, user_id: str
) -> Optional[Dict[str, Any]]:
    """Map the public-API `channel` to one of the caller's publisher_accounts.

    Accepts either the internal account id or the account's channel_id
    (e.g. a Telegram @username). Two plain eq. lookups instead of an or=()
    expression — a user-supplied value can't inject PostgREST filter syntax.
    """
    for field in ("id", "channel_id"):
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={
                field: f"eq.{channel}",
                "user_id": f"eq.{user_id}",
                "select": "id,platform,name,channel_id",
                "limit": "1",
            },
        )
        resp.raise_for_status()
        rows = resp.json()
        if rows:
            return rows[0]
    return None


@router.post("/posts", response_model=Dict[str, Any], status_code=201)
async def create_public_post(
    body: PublicPostCreate,
    ctx: Dict[str, Any] = Depends(require_scope(SCOPE_POSTS_WRITE)),
):
    """Create a scheduled post through the existing posting pipeline.

    The row is written to the same `posts` table with status=scheduled, so the
    regular scheduler picks it up and publishes it — nothing public-API
    specific runs at publishing time. `scheduled_at` must be in the future.
    """
    user_id = ctx["user_id"]
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text must not be empty")
    # One shared future-check with routers/posts.py: invalid ISO-8601 -> 400,
    # a present/past moment -> 400.
    _require_future(body.scheduled_at)

    try:
        async with httpx.AsyncClient() as client:
            account = await _resolve_channel(client, body.channel.strip(), user_id)
            if not account:
                raise HTTPException(
                    status_code=404,
                    detail=f"Channel '{body.channel}' not found among your connected accounts",
                )
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                json={
                    "user_id": user_id,
                    "content": text,
                    "platform": account.get("platform"),
                    "account_id": account.get("id"),
                    "status": "scheduled",
                    "scheduled_at": body.scheduled_at,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            post = data[0] if isinstance(data, list) else data
        return {
            "id": post.get("id"),
            "status": post.get("status"),
            "platform": post.get("platform"),
            "account_id": post.get("account_id"),
            "scheduled_at": post.get("scheduled_at"),
        }
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error creating public post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error creating public post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


# ─── /v1/analytics (analytics:read) ───────────────────────────────────────────


@router.get("/analytics", response_model=Dict[str, Any])
async def public_analytics(
    ctx: Dict[str, Any] = Depends(require_scope(SCOPE_ANALYTICS_READ)),
):
    """View summary over the key owner's published posts.

    Same analytics rows and the same posts!inner(user_id) scoping as
    /api/analytics/summary — the public API only narrows the projection to
    what an integration actually needs.
    """
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/analytics",
                headers=_service_headers(),
                params={
                    "select": "views,platform,posts!inner(user_id)",
                    "posts.user_id": f"eq.{ctx['user_id']}",
                },
            )
        resp.raise_for_status()
        rows = resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error fetching public analytics: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error fetching public analytics: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)

    by_platform: Dict[str, int] = {}
    for row in rows:
        platform = row.get("platform", "unknown")
        by_platform[platform] = by_platform.get(platform, 0) + (row.get("views") or 0)
    return {
        "total_posts": len(rows),
        "total_views": sum(by_platform.values()),
        "views_by_platform": by_platform,
    }

