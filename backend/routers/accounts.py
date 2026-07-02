"""Accounts router — manage Telegram / LinkedIn / VK / Instagram publishing accounts.

IMPORTANT: Uses SUPABASE_SERVICE_KEY (not anon key) to bypass RLS.
"""

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

# Resolve the caller's UUID from their JWT. Accounts hold publishing
# credentials (bot tokens, OAuth tokens) and must be strictly per-user.
from routers.api_keys import _get_user_id
from services import linkedin_oauth, vk_oauth
from services.encryption import encrypt
from services.providers import get_provider

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
# Service role key is required here — anon key is blocked by RLS on accounts table.
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

_VK_API = "https://api.vk.com/method"
_VK_API_VERSION = "5.199"


async def _resolve_vk_owner_id(access_token: str, group_id: str) -> str:
    """Resolve a VK group screen name or numeric id to a negative owner_id.

    VK wall posting to a group requires a *negative* numeric owner_id (e.g.
    "-235903023"), but users usually only know the screen name ("my_group") or
    the bare positive id. We always resolve through groups.getById so the stored
    value is canonical and the group is validated to exist at connect time.
    """
    # groups.getById accepts a screen name or a bare positive id; strip a minus.
    raw = group_id.strip().lstrip("-")
    if not raw:
        return ""

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{_VK_API}/groups.getById",
                params={"group_id": raw, "access_token": access_token, "v": _VK_API_VERSION},
            )
        resp.raise_for_status()
        data = resp.json()
    except httpx.HTTPError as e:
        logger.error("VK groups.getById request failed: %s", e)
        raise HTTPException(status_code=502, detail=f"VK API request failed: {e}")

    if "error" in data:
        err = data["error"]
        raise HTTPException(
            status_code=400,
            detail=f"VK groups.getById error {err.get('error_code')}: {err.get('error_msg')}",
        )

    # v5.199 returns {"response": {"groups": [...]}}; older shapes return a list.
    response = data.get("response")
    groups = response.get("groups") if isinstance(response, dict) else response
    if not groups:
        raise HTTPException(status_code=400, detail=f"VK group not found: {group_id}")

    gid = groups[0].get("id")
    if not gid:
        raise HTTPException(status_code=400, detail=f"VK group has no numeric id: {group_id}")

    return f"-{gid}"


def _service_headers() -> Dict[str, str]:
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


class TelegramAccount(BaseModel):
    name: str
    bot_token: str
    channel_id: str


class LinkedInAccount(BaseModel):
    name: str
    access_token: str
    profile_id: str


class VKAccount(BaseModel):
    name: str
    access_token: str
    group_id: Optional[str] = None
    # Optional VK *user* token (admin of the community). Community tokens cannot
    # call photos.getWallUploadServer (VK error 27), so posting an image needs a
    # user token; it is used only for the photo-upload chain. Omit it for
    # text-only communities.
    user_token: Optional[str] = None


class InstagramAccount(BaseModel):
    name: str
    access_token: str
    ig_user_id: str


@router.get("/", response_model=List[Dict[str, Any]])
async def list_accounts(authorization: Optional[str] = Header(None)):
    user_id = await _get_user_id(authorization)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                params={
                    "user_id": f"eq.{user_id}",
                    "order": "created_at.desc",
                    "select": "id,name,platform,created_at,last_checked_at,last_check_ok,last_check_error",
                },
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error listing accounts: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error listing accounts: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/telegram", response_model=Dict[str, Any], status_code=201)
async def add_telegram_account(account: TelegramAccount, authorization: Optional[str] = Header(None)):
    payload = {
        "platform": "telegram",
        "name": account.name,
        "token": encrypt(account.bot_token),
        "channel_id": account.channel_id,
        "user_id": await _get_user_id(authorization),
    }
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        account = data[0] if isinstance(data, list) else data
        # Validate the credentials right away and record the health status, so a
        # bad token/channel shows a red badge immediately instead of silently
        # failing on the first scheduled post. Never raises.
        await _check_one_account(account)
        return account
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding Telegram account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error adding Telegram account: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/linkedin/oauth/start")
async def linkedin_oauth_start(authorization: Optional[str] = Header(None)):
    """Return the LinkedIn consent URL. The frontend opens it; the signed state
    carries the caller's id so the public callback can attribute the account."""
    if not linkedin_oauth.is_configured():
        raise HTTPException(
            status_code=503,
            detail="LinkedIn OAuth not configured (set LINKEDIN_CLIENT_ID / LINKEDIN_CLIENT_SECRET)",
        )
    user_id = await _get_user_id(authorization)
    state = linkedin_oauth.sign_state(user_id)
    return {"authorize_url": linkedin_oauth.build_authorize_url(state)}


@router.get("/linkedin/callback")
async def linkedin_oauth_callback(
    code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None
):
    """LinkedIn redirects here after consent. Exchanges the code for access +
    refresh tokens, stores the account, and bounces back to Settings. This is a
    browser redirect (no JWT) — the user is trusted via the signed state."""
    front = os.getenv("PUBLIC_BASE_URL", "https://publisher.vyud.tech").rstrip("/")

    if error or not code or not state:
        return RedirectResponse(f"{front}/settings?linkedin=error")
    user_id = linkedin_oauth.verify_state(state)
    if not user_id:
        return RedirectResponse(f"{front}/settings?linkedin=badstate")

    try:
        tokens = await linkedin_oauth.exchange_code(code)
        access = tokens["access_token"]
        info = await linkedin_oauth.fetch_userinfo(access)
        sub = info.get("sub", "")

        now = datetime.now(timezone.utc)

        def _expiry(seconds_key: str) -> Optional[str]:
            secs = tokens.get(seconds_key)
            return (now + timedelta(seconds=int(secs))).isoformat() if secs else None

        payload = {
            "platform": "linkedin",
            "name": info.get("name") or "LinkedIn",
            "token": encrypt(access),
            "channel_id": f"urn:li:person:{sub}" if sub else "",
            "user_id": user_id,
            "refresh_token": encrypt(tokens["refresh_token"]) if tokens.get("refresh_token") else None,
            "token_expires_at": _expiry("expires_in"),
            "refresh_token_expires_at": _expiry("refresh_token_expires_in"),
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        return RedirectResponse(f"{front}/settings?linkedin=connected")
    except httpx.HTTPStatusError as e:
        logger.error("LinkedIn OAuth callback failed: %s — %s", e, e.response.text)
        return RedirectResponse(f"{front}/settings?linkedin=error")
    except Exception as e:
        logger.error("LinkedIn OAuth callback failed: %s", e)
        return RedirectResponse(f"{front}/settings?linkedin=error")


@router.get("/vk/oauth/start")
async def vk_oauth_start(authorization: Optional[str] = Header(None)):
    """Return the VK consent URL. The signed state carries the caller's id so the
    public callback can attribute the created accounts."""
    if not vk_oauth.is_configured():
        raise HTTPException(
            status_code=503,
            detail="VK OAuth not configured (set VK_CLIENT_ID / VK_CLIENT_SECRET)",
        )
    user_id = await _get_user_id(authorization)
    state = vk_oauth.sign_state(user_id)
    return {"authorize_url": vk_oauth.build_authorize_url(state)}


@router.get("/vk/callback")
async def vk_oauth_callback(
    code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None
):
    """VK redirects here after consent. Exchanges the code for a (non-expiring)
    token, enumerates the user's admin groups, and creates one account per group
    so they can post to any of their communities. Browser redirect (no JWT) — the
    user is trusted via the signed state."""
    front = os.getenv("PUBLIC_BASE_URL", "https://publisher.vyud.tech").rstrip("/")

    if error or not code or not state:
        return RedirectResponse(f"{front}/settings?vk=error")
    user_id = vk_oauth.verify_state(state)
    if not user_id:
        return RedirectResponse(f"{front}/settings?vk=badstate")

    try:
        tokens = await vk_oauth.exchange_code(code)
        access = tokens["access_token"]
        groups = await vk_oauth.fetch_admin_groups(access)
        if not groups:
            return RedirectResponse(f"{front}/settings?vk=nogroups")

        # One account per admin group; VK wall.post wants a negative owner id.
        rows = [
            {
                "platform": "vk",
                "name": g["name"],
                "token": encrypt(access),
                "channel_id": f"-{g['id']}",
                "user_id": user_id,
            }
            for g in groups
        ]
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=rows,
            )
        resp.raise_for_status()
        return RedirectResponse(f"{front}/settings?vk=connected&groups={len(rows)}")
    except httpx.HTTPStatusError as e:
        logger.error("VK OAuth callback failed: %s — %s", e, e.response.text)
        return RedirectResponse(f"{front}/settings?vk=error")
    except Exception as e:
        logger.error("VK OAuth callback failed: %s", e)
        return RedirectResponse(f"{front}/settings?vk=error")


@router.post("/linkedin", response_model=Dict[str, Any], status_code=201)
async def add_linkedin_account(account: LinkedInAccount, authorization: Optional[str] = Header(None)):
    payload = {
        "platform": "linkedin",
        "name": account.name,
        "token": encrypt(account.access_token),
        "channel_id": account.profile_id,
        "user_id": await _get_user_id(authorization),
    }
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        account = data[0] if isinstance(data, list) else data
        # Validate the credentials right away and record the health status, so a
        # bad token/channel shows a red badge immediately instead of silently
        # failing on the first scheduled post. Never raises.
        await _check_one_account(account)
        return account
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding LinkedIn account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error adding LinkedIn account: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/vk", response_model=Dict[str, Any], status_code=201)
async def add_vk_account(account: VKAccount, authorization: Optional[str] = Header(None)):
    user_id = await _get_user_id(authorization)
    # Resolve the group screen name / id to a canonical negative owner_id so the
    # scheduler can post to the group wall without further lookups (gotcha #7).
    owner_id = ""
    if account.group_id:
        owner_id = await _resolve_vk_owner_id(account.access_token, account.group_id)

    payload = {
        "platform": "vk",
        "name": account.name,
        "token": encrypt(account.access_token),
        "channel_id": owner_id,
        "user_id": user_id,
    }
    # Store the optional user token (for image uploads) encrypted, same as the
    # community token. Left NULL when not supplied.
    if account.user_token:
        payload["upload_token"] = encrypt(account.user_token)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        account = data[0] if isinstance(data, list) else data
        # Validate the credentials right away and record the health status, so a
        # bad token/channel shows a red badge immediately instead of silently
        # failing on the first scheduled post. Never raises.
        await _check_one_account(account)
        return account
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding VK account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error adding VK account: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/instagram", response_model=Dict[str, Any], status_code=201)
async def add_instagram_account(account: InstagramAccount, authorization: Optional[str] = Header(None)):
    # Instagram publishes via the Graph API; channel_id holds the IG user id of
    # the business/creator account linked to the connected Facebook Page.
    # Long-lived IG tokens last ~60 days and refresh in place, so seed an expiry
    # the scheduler can act on; the first successful refresh records the exact
    # value. (The pasted token may be older, so this is an upper bound.)
    expires_at = (datetime.now(timezone.utc) + timedelta(days=60)).isoformat()
    payload = {
        "platform": "instagram",
        "name": account.name,
        "token": encrypt(account.access_token),
        "channel_id": account.ig_user_id,
        "user_id": await _get_user_id(authorization),
        "token_expires_at": expires_at,
    }
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        account = data[0] if isinstance(data, list) else data
        # Validate the credentials right away and record the health status, so a
        # bad token/channel shows a red badge immediately instead of silently
        # failing on the first scheduled post. Never raises.
        await _check_one_account(account)
        return account
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding Instagram account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error adding Instagram account: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{account_id}", status_code=204)
async def delete_account(account_id: str, authorization: Optional[str] = Header(None)):
    user_id = await _get_user_id(authorization)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.delete(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                params={"id": f"eq.{account_id}", "user_id": f"eq.{user_id}"},
            )
        resp.raise_for_status()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error deleting account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error deleting account: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


class AccountUpdate(BaseModel):
    name: Optional[str] = None
    token: Optional[str] = None
    channel_id: Optional[str] = None
    # VK only: attach/replace the user token used for image uploads on an
    # already-connected community without delete + re-add.
    upload_token: Optional[str] = None


@router.patch("/{account_id}", response_model=Dict[str, Any])
async def update_account(account_id: str, data: AccountUpdate, authorization: Optional[str] = Header(None)):
    user_id = await _get_user_id(authorization)
    payload = {k: v for k, v in data.model_dump().items() if v is not None}
    if not payload:
        raise HTTPException(status_code=400, detail="No fields to update")
    # Encrypt a replacement token at rest, same as the connect endpoints.
    if payload.get("token"):
        payload["token"] = encrypt(payload["token"])
    if payload.get("upload_token"):
        payload["upload_token"] = encrypt(payload["upload_token"])
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                params={"id": f"eq.{account_id}", "user_id": f"eq.{user_id}"},
                json=payload,
            )
        resp.raise_for_status()
        data_list = resp.json()
        return data_list[0] if isinstance(data_list, list) and data_list else {"id": account_id}
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error updating account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error updating account: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# ─── Connection health-check ──────────────────────────────────────────────────


async def _check_one_account(account: Dict[str, Any]) -> Dict[str, Any]:
    """Validate one account's credentials via its provider and persist the result.

    Turns silently-revoked tokens (e.g. a Telegram bot kicked from a channel)
    into a visible status instead of a post that just fails later.
    """
    acc_id = account.get("id")
    try:
        provider = get_provider(account.get("platform", ""), account)
        ok, error = await provider.validate()
    except ValueError as e:
        ok, error = False, str(e)
    except Exception as e:  # network/unexpected — report, don't crash the batch
        ok, error = False, f"Ошибка проверки: {str(e)[:120]}"

    now = datetime.now(timezone.utc).isoformat()
    try:
        async with httpx.AsyncClient() as client:
            await client.patch(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                params={"id": f"eq.{acc_id}"},
                json={
                    "last_checked_at": now,
                    "last_check_ok": ok,
                    "last_check_error": None if ok else (error or "")[:300],
                },
            )
    except Exception as e:
        logger.warning("Failed to persist check result for %s: %s", acc_id, e)

    return {"id": acc_id, "ok": ok, "error": None if ok else error}


@router.post("/check-all")
async def check_all_accounts(authorization: Optional[str] = Header(None)):
    """Validate every account of the caller concurrently; returns per-account results."""
    user_id = await _get_user_id(authorization)
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={"user_id": f"eq.{user_id}", "select": "*"},
        )
    resp.raise_for_status()
    accounts = resp.json()
    results = await asyncio.gather(*[_check_one_account(a) for a in accounts])
    return {"results": list(results)}


@router.post("/{account_id}/check")
async def check_account(account_id: str, authorization: Optional[str] = Header(None)):
    """Validate a single account's credentials (token valid / channel reachable)."""
    user_id = await _get_user_id(authorization)
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={"id": f"eq.{account_id}", "user_id": f"eq.{user_id}", "limit": "1"},
        )
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise HTTPException(status_code=404, detail="Account not found")
    return await _check_one_account(rows[0])
