"""Accounts router — manage Telegram / LinkedIn / VK / Instagram / X / OK / blog / dzen publishing accounts.

IMPORTANT: Uses SUPABASE_SERVICE_KEY (not anon key) to bypass RLS.
"""

import asyncio
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

# Resolve the caller's UUID from their JWT. Accounts hold publishing
# credentials (bot tokens, OAuth tokens) and must be strictly per-user.
from routers.api_keys import _get_user_id
from services import linkedin_oauth, ok_oauth, vk_oauth, x_oauth
from services.limits import check_channel_limit
from services.encryption import encrypt
from services.providers import get_provider

from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
# Service role key is required here — anon key is blocked by RLS on accounts table.
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

# Ре-экспорт из провайдера: список локалей блога должен жить в одном месте,
# иначе валидация в API и валидация при публикации разъедутся.
from services.providers.blog import SUPPORTED_LOCALES as SUPPORTED_BLOG_LOCALES  # noqa: E402
from collectors.dzen_stats.parse import normalize_channel_url as normalize_dzen_channel_url  # noqa: E402
from routers.dzen import token_hash as dzen_token_hash  # noqa: E402
from services.encryption import decrypt_or_plaintext  # noqa: E402
from services.providers.dzen import feed_url as dzen_feed_url  # noqa: E402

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
        # NB: str(e) for an HTTPStatusError embeds the request URL, which carries
        # the VK access_token query param — never log or return it. Class name only.
        logger.error("VK groups.getById request failed: %s", type(e).__name__)
        raise HTTPException(status_code=502, detail=UPSTREAM_ERROR_DETAIL)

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
    # Optional VK *user* token (admin of the community). REQUIRED for image
    # posts: only the wall upload server yields a photo that renders in a
    # wall post, and only a user token may call it (a community token's
    # messages-upload photo silently drops out of the post, 2026-09-19).
    # Text-only communities can omit it.
    user_token: Optional[str] = None


class InstagramAccount(BaseModel):
    name: str
    access_token: str
    ig_user_id: str


class XAccount(BaseModel):
    name: str
    access_token: str
    refresh_token: Optional[str] = None
    username: Optional[str] = None


class OKAccount(BaseModel):
    name: str
    gid: str
    access_token: str
    refresh_token: Optional[str] = None


class BlogAccount(BaseModel):
    """Канал `blog` — сайт, в который Publisher публикует статьи.

    OAuth здесь нет: «учётные данные» — это общий с сайтом секрет
    /api/revalidate. Он ложится в тот же `token`, что и токены остальных
    платформ, и так же шифруется.
    """

    name: str
    site_url: str
    revalidate_secret: str
    default_locale: str = "en"


class DzenAccount(BaseModel):
    """Канал `dzen` — публикация через RSS-ленту, которую забирает Дзен.

    Учётных данных Дзена у нас нет и не будет: «секрет» — это токен в URL
    ленты, его выпускает сам Publisher. channel_url — публичный адрес канала
    (https://dzen.ru/...), по нему сборщик снимает подписчиков и просмотры.
    """

    name: str
    channel_url: str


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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error listing accounts: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding Telegram account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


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
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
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


@router.get("/x/oauth/start")
async def x_oauth_start(authorization: Optional[str] = Header(None)):
    """Return the X consent URL. The PKCE verifier and the caller's id are
    packed into the signed state (Fernet-encrypted verifier) since there is no
    server-side session across the browser redirect to /callback."""
    if not x_oauth.is_configured():
        raise HTTPException(
            status_code=503,
            detail="X OAuth not configured (set X_CLIENT_ID / X_CLIENT_SECRET)",
        )
    user_id = await _get_user_id(authorization)
    code_verifier, code_challenge = x_oauth.generate_pkce_pair()
    state = x_oauth.sign_state(user_id, code_verifier)
    return {"authorize_url": x_oauth.build_authorize_url(state, code_challenge)}


@router.get("/x/callback")
async def x_oauth_callback(
    code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None
):
    """X redirects here after consent. Exchanges the code (+ PKCE verifier
    recovered from state) for access/refresh tokens, stores the account, and
    bounces back to Settings. Browser redirect (no JWT) — the user is trusted
    via the signed state, same as the LinkedIn/VK callbacks."""
    front = os.getenv("PUBLIC_BASE_URL", "https://publisher.vyud.tech").rstrip("/")

    if error or not code or not state:
        return RedirectResponse(f"{front}/settings?x=error")
    user_id, code_verifier = x_oauth.verify_state(state)
    if not user_id or not code_verifier:
        return RedirectResponse(f"{front}/settings?x=badstate")

    try:
        tokens = await x_oauth.exchange_code(code, code_verifier)
        access = tokens["access_token"]
        info = await x_oauth.fetch_userinfo(access)
        username = info.get("username", "")

        now = datetime.now(timezone.utc)
        expires_in = tokens.get("expires_in")
        expires_at = (
            (now + timedelta(seconds=int(expires_in))).isoformat() if expires_in else None
        )

        payload = {
            "platform": "x",
            "name": f"@{username}" if username else (info.get("name") or "X"),
            "token": encrypt(access),
            "channel_id": username,
            "user_id": user_id,
            "refresh_token": encrypt(tokens["refresh_token"]) if tokens.get("refresh_token") else None,
            "token_expires_at": expires_at,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        return RedirectResponse(f"{front}/settings?x=connected")
    except httpx.HTTPStatusError as e:
        logger.error("X OAuth callback failed: %s — %s", e, e.response.text)
        return RedirectResponse(f"{front}/settings?x=error")
    except Exception as e:
        logger.error("X OAuth callback failed: %s", e)
        return RedirectResponse(f"{front}/settings?x=error")


@router.get("/ok/oauth/start")
async def ok_oauth_start(gid: str, authorization: Optional[str] = Header(None)):
    """Return the OK (Odnoklassniki) consent URL.

    Unlike VK, OK's OAuth flow has no bundled "groups I administer" call to
    enumerate afterward — the owner already knows their single target group,
    so the frontend passes its gid here and we thread it through the signed
    state (same technique X uses to carry its PKCE code_verifier across the
    browser round-trip) so /ok/callback can read it back out and doesn't have
    to guess or leave channel_id empty for later manual entry.
    """
    if not ok_oauth.is_configured():
        raise HTTPException(
            status_code=503,
            detail="OK OAuth not configured (set OK_APP_ID / OK_APP_KEY / OK_APP_SECRET)",
        )
    try:
        gid = ok_oauth.normalize_gid(gid)
    except ok_oauth.InvalidGid as e:
        raise HTTPException(status_code=400, detail=str(e))
    user_id = await _get_user_id(authorization)
    state = ok_oauth.sign_state(user_id, gid)
    return {"authorize_url": ok_oauth.build_authorize_url(state)}


@router.get("/ok/callback")
async def ok_oauth_callback(
    code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None
):
    """OK redirects here after consent. Exchanges the code for access +
    refresh tokens, stores the account (gid recovered from the signed state),
    and bounces back to Settings. Browser redirect (no JWT) — the user is
    trusted via the signed state, same as the LinkedIn/VK/X callbacks."""
    front = os.getenv("PUBLIC_BASE_URL", "https://publisher.vyud.tech").rstrip("/")

    if error or not code or not state:
        return RedirectResponse(f"{front}/settings?ok=error")
    user_id, gid = ok_oauth.verify_state(state)
    if not user_id or not gid:
        return RedirectResponse(f"{front}/settings?ok=badstate")

    try:
        tokens = await ok_oauth.exchange_code(code)
        access = tokens["access_token"]

        now = datetime.now(timezone.utc)
        expires_in = tokens.get("expires_in")
        expires_at = (
            (now + timedelta(seconds=int(expires_in))).isoformat() if expires_in else None
        )

        payload = {
            "platform": "ok",
            "name": f"OK группа {gid}",
            "token": encrypt(access),
            "channel_id": gid,
            "user_id": user_id,
            "refresh_token": encrypt(tokens["refresh_token"]) if tokens.get("refresh_token") else None,
            "token_expires_at": expires_at,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        return RedirectResponse(f"{front}/settings?ok=connected")
    except httpx.HTTPStatusError as e:
        logger.error("OK OAuth callback failed: %s — %s", e, e.response.text)
        return RedirectResponse(f"{front}/settings?ok=error")
    except Exception as e:
        logger.error("OK OAuth callback failed: %s", e)
        return RedirectResponse(f"{front}/settings?ok=error")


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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding LinkedIn account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/vk", response_model=Dict[str, Any], status_code=201)
async def add_vk_account(account: VKAccount, authorization: Optional[str] = Header(None)):
    user_id = await _get_user_id(authorization)
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding VK account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding Instagram account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/x", response_model=Dict[str, Any], status_code=201)
async def add_x_account(account: XAccount, authorization: Optional[str] = Header(None)):
    """Manual fallback for pasting an already-obtained X user-context token
    (e.g. from a one-off OAuth Playground run) when the OAuth app isn't
    approved yet. Without a refresh_token there is no auto-refresh — the
    token (~2h lifetime) will need re-pasting until reconnected via OAuth."""
    payload = {
        "platform": "x",
        "name": account.name,
        "token": encrypt(account.access_token),
        "channel_id": account.username or "",
        "user_id": await _get_user_id(authorization),
    }
    if account.refresh_token:
        payload["refresh_token"] = encrypt(account.refresh_token)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        account_row = data[0] if isinstance(data, list) else data
        await _check_one_account(account_row)
        return account_row
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding X account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding X account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/ok", response_model=Dict[str, Any], status_code=201)
async def add_ok_account(account: OKAccount, authorization: Optional[str] = Header(None)):
    """Manual fallback for pasting an already-obtained OK access token (and
    optionally its refresh token) when OAuth isn't set up yet. Without a
    refresh_token there is no auto-refresh — OK tokens live ~30 minutes, so
    the token will need re-pasting frequently until reconnected via OAuth."""
    try:
        gid = ok_oauth.normalize_gid(account.gid)
    except ok_oauth.InvalidGid as e:
        raise HTTPException(status_code=400, detail=str(e))
    payload = {
        "platform": "ok",
        "name": account.name,
        "token": encrypt(account.access_token),
        "channel_id": gid,
        "user_id": await _get_user_id(authorization),
    }
    if account.refresh_token:
        payload["refresh_token"] = encrypt(account.refresh_token)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        account_row = data[0] if isinstance(data, list) else data
        # Validate the credentials right away and record the health status, so a
        # bad token/group shows a red badge immediately instead of silently
        # failing on the first scheduled post. Never raises.
        await _check_one_account(account_row)
        return account_row
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding OK account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding OK account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/blog", response_model=Dict[str, Any], status_code=201)
async def add_blog_account(account: BlogAccount, authorization: Optional[str] = Header(None)):
    """Подключить сайт-блог как канал публикации.

    site_url кладётся и в `config`, и в `channel_id`: первое читает провайдер,
    второе показывает UI в колонке «куда публикуем» наравне с группой VK и
    каналом Telegram.
    """
    site_url = account.site_url.strip().rstrip("/")
    if not site_url.startswith(("http://", "https://")):
        raise HTTPException(
            status_code=400,
            detail="site_url должен быть полным адресом со схемой, например https://vatyutov.com",
        )
    locale = account.default_locale.strip().lower()
    if locale not in SUPPORTED_BLOG_LOCALES:
        raise HTTPException(
            status_code=400,
            detail=f"default_locale должен быть одним из: {', '.join(SUPPORTED_BLOG_LOCALES)}",
        )

    payload = {
        "platform": "blog",
        "name": account.name,
        "token": encrypt(account.revalidate_secret),
        "channel_id": site_url,
        "config": {"site_url": site_url, "default_locale": locale},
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
        created = data[0] if isinstance(data, list) else data
        # Сразу проверяем секрет: разошедшийся с сайтом ключ иначе всплыл бы
        # только на первой публикации, уже после того как автор написал статью.
        await _check_one_account(created)
        return created
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding blog account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding blog account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


def _new_dzen_feed_token() -> Dict[str, str]:
    """Новый токен ленты: сам токен шифруется в `token`, хэш — для поиска.

    Хэш, а не шифротекст, потому что ленту ищем по токену из URL, а Fernet
    недетерминирован — одинаковый токен каждый раз шифруется по-разному.
    """
    token = secrets.token_urlsafe(32)
    return {"token": token, "token_enc": encrypt(token), "hash": dzen_token_hash(token)}


def _dzen_public(row: Dict[str, Any], token: str) -> Dict[str, Any]:
    """Что отдаём наружу про Дзен-аккаунт: без шифротекста и хэша."""
    return {
        "id": row.get("id"),
        "name": row.get("name"),
        "platform": "dzen",
        "channel_id": row.get("channel_id"),
        "config": row.get("config"),
        "feed_url": dzen_feed_url(token),
    }


@router.post("/dzen", response_model=Dict[str, Any], status_code=201)
async def add_dzen_account(account: DzenAccount, authorization: Optional[str] = Header(None)):
    """Подключить канал Дзена и выпустить для него RSS-ленту.

    feed_url из ответа владелец вставляет в Дзен-Студии (Настройки →
    импорт RSS) — это единственный ручной шаг, см. docs/dzen-integration.md.
    """
    channel_url = normalize_dzen_channel_url(account.channel_url)
    if not channel_url:
        raise HTTPException(
            status_code=400,
            detail="channel_url должен быть адресом канала Дзена: https://dzen.ru/<канал> или https://dzen.ru/id/<id>",
        )
    issued = _new_dzen_feed_token()
    payload = {
        "platform": "dzen",
        "name": account.name,
        "token": issued["token_enc"],
        "feed_token_hash": issued["hash"],
        "channel_id": channel_url,
        "config": {"channel_url": channel_url},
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
        created = data[0] if isinstance(data, list) else data
        await _check_one_account(created)
        return _dzen_public(created, issued["token"])
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding dzen account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error adding dzen account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


async def _get_owned_dzen_account(account_id: str, user_id: str) -> Dict[str, Any]:
    """Дзен-аккаунт вызывающего. Чужой, несуществующий и не-Дзен — один 404."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={
                "id": f"eq.{account_id}",
                "user_id": f"eq.{user_id}",
                "platform": "eq.dzen",
                "limit": "1",
            },
        )
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise HTTPException(status_code=404, detail="Account not found")
    return rows[0]


@router.get("/{account_id}/dzen-feed", response_model=Dict[str, Any])
async def get_dzen_feed(account_id: str, authorization: Optional[str] = Header(None)):
    """Показать URL ленты ещё раз (например, чтобы снова вставить в Дзен)."""
    user_id = await _get_user_id(authorization)
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
    limit_check = await check_channel_limit(user_id)
    if not limit_check["allowed"]:
        raise HTTPException(status_code=402, detail=limit_check["error"])
    row = await _get_owned_dzen_account(account_id, user_id)
    token = decrypt_or_plaintext(row.get("token") or "")
    # Токен могли подменить мимо rotate (старые строки, ручная правка в БД):
    # показывать URL, который отвечает 404, хуже, чем честно сказать об этом.
    if not token or dzen_token_hash(token) != row.get("feed_token_hash"):
        raise HTTPException(
            status_code=409,
            detail="Лента аккаунта не выпущена или повреждена — выпусти новую: POST /api/accounts/{id}/dzen-feed/rotate",
        )
    return _dzen_public(row, token)


@router.post("/{account_id}/dzen-feed/rotate", response_model=Dict[str, Any])
async def rotate_dzen_feed(account_id: str, authorization: Optional[str] = Header(None)):
    """Выпустить новый токен ленты. Старый URL сразу начинает отвечать 404.

    После ротации новый URL нужно заново вставить в Дзен-Студии.
    """
    user_id = await _get_user_id(authorization)
    row = await _get_owned_dzen_account(account_id, user_id)
    issued = _new_dzen_feed_token()
    async with httpx.AsyncClient() as client:
        resp = await client.patch(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={"id": f"eq.{account_id}", "user_id": f"eq.{user_id}", "platform": "eq.dzen"},
            json={"token": issued["token_enc"], "feed_token_hash": issued["hash"]},
        )
    resp.raise_for_status()
    return _dzen_public(row, issued["token"])


class DzenMirror(BaseModel):
    # Telegram-аккаунты, посты которых копируются в этот Дзен. [] — выключить.
    source_account_ids: List[str]


@router.put("/{account_id}/dzen-mirror", response_model=Dict[str, Any])
async def set_dzen_mirror(account_id: str, data: DzenMirror, authorization: Optional[str] = Header(None)):
    """Связать Дзен-аккаунт с Telegram-каналами: их посты будут копироваться в Дзен.

    Источники — только свои Telegram-аккаунты (см. services/dzen_mirror.py).
    Отдельный эндпоинт, а не PATCH config: config Дзена хранит и адрес канала
    для сборщика, и PATCH его не принимает.
    """
    from services.dzen_mirror import MIRROR_KEY, MIRROR_SOURCES

    user_id = await _get_user_id(authorization)
    row = await _get_owned_dzen_account(account_id, user_id)
    wanted = list(dict.fromkeys(i.strip() for i in data.source_account_ids if i and i.strip()))
    if wanted:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                params={"user_id": f"eq.{user_id}", "select": "id,platform"},
            )
        resp.raise_for_status()
        own = {str(a["id"]): a.get("platform") for a in resp.json()}
        bad = [i for i in wanted if own.get(i) not in MIRROR_SOURCES]
        if bad:
            # Чужой и несуществующий аккаунт неотличимы — как и везде здесь.
            raise HTTPException(
                status_code=400,
                detail=f"Копировать в Дзен можно только из своих Telegram-аккаунтов; не подходят: {', '.join(bad)}",
            )
    config = {**(row.get("config") or {}), MIRROR_KEY: wanted}
    async with httpx.AsyncClient() as client:
        resp = await client.patch(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={"id": f"eq.{account_id}", "user_id": f"eq.{user_id}", "platform": "eq.dzen"},
            json={"config": config},
        )
    resp.raise_for_status()
    return {"id": account_id, MIRROR_KEY: wanted}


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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error deleting account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


class AccountUpdate(BaseModel):
    name: Optional[str] = None
    token: Optional[str] = None
    channel_id: Optional[str] = None
    # VK only: attach/replace the user token used for image uploads on an
    # already-connected community without delete + re-add.
    upload_token: Optional[str] = None
    # blog only: {site_url, default_locale}. Хранится отдельно от token,
    # потому что это не секрет и его видно в UI.
    config: Optional[Dict[str, Any]] = None


async def _reject_dzen_raw_update(account_id: str, user_id: str) -> None:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={"id": f"eq.{account_id}", "user_id": f"eq.{user_id}", "select": "platform", "limit": "1"},
        )
    resp.raise_for_status()
    rows = resp.json()
    if rows and rows[0].get("platform") == "dzen":
        raise HTTPException(
            status_code=400,
            detail="У Дзен-аккаунта token и config напрямую не меняются: "
                   "токен ленты — через /dzen-feed/rotate, адрес канала — пересозданием аккаунта",
        )


@router.patch("/{account_id}", response_model=Dict[str, Any])
async def update_account(account_id: str, data: AccountUpdate, authorization: Optional[str] = Header(None)):
    user_id = await _get_user_id(authorization)
    payload = {k: v for k, v in data.model_dump().items() if v is not None}
    if not payload:
        raise HTTPException(status_code=400, detail="No fields to update")
    if payload.get("token") or payload.get("config"):
        # У Дзена token — это токен ленты в паре с feed_token_hash, а config
        # хранит адрес канала для сборщика. Свободная правка разорвала бы пару
        # (лента начнёт отвечать 404) или подсунула бы сборщику чужой хост.
        await _reject_dzen_raw_update(account_id, user_id)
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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error updating account: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


# ─── Connection health-check ──────────────────────────────────────────────────


async def _check_one_account(account: Dict[str, Any]) -> Dict[str, Any]:
    """Validate one account's credentials via its provider and persist the result.

    Turns silently-revoked tokens (e.g. a Telegram bot kicked from a channel)
    into a visible status instead of a post that just fails later.
    """
    acc_id = account.get("id")
    try:
        # Refresh first — OK's ~30min token lifetime otherwise makes a stale-token
        # false-negative the COMMON case here (vs. a rare edge case for platforms
        # with hour/day-scale tokens), since validate() would run against
        # whatever's in the DB row with no refresh attempt of its own.
        from services.scheduler import _ensure_fresh_token

        account = await _ensure_fresh_token(account)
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
