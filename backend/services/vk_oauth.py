"""VK OAuth 2.0 (authorization code) + admin-group enumeration.

The original VK integration required a user to paste a wall-scoped access token
— effectively developer-only. This module runs the standard VK OAuth flow so a
non-technical user connects in one click. We request the `offline` scope, so the
returned access token does not expire.

After the token is obtained we enumerate the groups the user administers
(groups.get?filter=admin) and create one publisher_account per group, so they
can post to any of their communities without hunting for numeric group ids.

Required env:
  VK_CLIENT_ID, VK_CLIENT_SECRET
Optional env:
  VK_REDIRECT_URI  (default https://vyud.app/api/accounts/vk/callback)
  VK_SCOPES        (default "photos,wall,groups,offline")

`photos` is required so the minted user token can run the photos.getWallUpload-
Server / saveWallPhoto chain for image posts. Prod may override via the env var.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlencode

import httpx

CLIENT_ID = os.getenv("VK_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("VK_CLIENT_SECRET", "")
REDIRECT_URI = os.getenv(
    "VK_REDIRECT_URI", "https://vyud.app/api/accounts/vk/callback"
)
# ВАЖНО (переезд домена на vyud.app): redirect_uri обязан
# совпадать с доверенным redirect URI в настройках приложения ВКонтакте
# (vk.com/editapp) — обновите его и там, иначе OAuth сломается.
SCOPES = os.getenv("VK_SCOPES", "photos,wall,groups,offline")
API_VERSION = "5.199"

_AUTH_URL = "https://oauth.vk.com/authorize"
_TOKEN_URL = "https://oauth.vk.com/access_token"
_API = "https://api.vk.com/method"

_STATE_TTL = 600  # signed state is valid for 10 minutes


def is_configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _state_secret() -> bytes:
    return (CLIENT_SECRET or "vyud-vk-state").encode()


def sign_state(user_id: str) -> str:
    """CSRF state that also carries the initiating user's id (the VK redirect to
    /callback has no JWT, so we trust this signed value instead)."""
    payload = base64.urlsafe_b64encode(
        json.dumps({"u": user_id, "t": int(time.time())}).encode()
    ).decode()
    sig = hmac.new(_state_secret(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{payload}.{sig}"


def verify_state(state: str) -> str | None:
    try:
        payload, sig = state.split(".", 1)
    except ValueError:
        return None
    expected = hmac.new(_state_secret(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode()))
    except Exception:
        return None
    if int(time.time()) - int(data.get("t", 0)) > _STATE_TTL:
        return None
    return data.get("u")


def build_authorize_url(state: str) -> str:
    return f"{_AUTH_URL}?" + urlencode(
        {
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPES,
            "response_type": "code",
            "v": API_VERSION,
            "state": state,
        }
    )


async def exchange_code(code: str) -> dict:
    """Exchange the authorization code for a (non-expiring) user access token.

    Returns the raw VK response: {access_token, expires_in, user_id}. With the
    `offline` scope expires_in is 0 (never expires).
    """
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(
            _TOKEN_URL,
            params={
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "redirect_uri": REDIRECT_URI,
                "code": code,
            },
        )
    data = resp.json()
    if "access_token" not in data:
        raise ValueError(f"VK token exchange failed: {data.get('error_description') or data}")
    return data


async def fetch_admin_groups(access_token: str) -> list[dict]:
    """Return the groups the user can post to (admin/editor), as
    [{"id": <positive int>, "name": str}]. VK wall.post wants a NEGATIVE owner id,
    so callers prefix with '-'."""
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(
            f"{_API}/groups.get",
            params={
                "access_token": access_token,
                "filter": "admin",
                "extended": "1",
                "v": API_VERSION,
            },
        )
    data = resp.json()
    if "error" in data:
        err = data["error"]
        raise ValueError(f"VK groups.get error {err.get('error_code')}: {err.get('error_msg')}")
    items = data.get("response", {}).get("items", [])
    return [{"id": g["id"], "name": g.get("name") or f"group {g['id']}"} for g in items]
