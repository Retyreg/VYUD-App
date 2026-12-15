"""LinkedIn OAuth 2.0 (authorization code) + token refresh.

The original LinkedIn integration only stored a pasted access token, which
LinkedIn expires after ~60 days — so posting silently died and had to be
reconnected by hand. This module runs the full authorization-code flow so we
capture a refresh token too and renew the access token automatically.

Refresh tokens are only issued to apps approved for "programmatic refresh
tokens". When LinkedIn does not return one we still get a fresh 60-day access
token from the flow; auto-refresh just won't be available and the user is
prompted to reconnect when it eventually lapses.

Required env:
  LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET
Optional env:
  LINKEDIN_REDIRECT_URI  (default https://vyud.app/api/accounts/linkedin/callback)
  LINKEDIN_SCOPES        (default "openid profile w_member_social")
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

CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "")
# ВАЖНО (переезд домена на vyud.app): redirect_uri обязан
# побайтово совпадать с Redirect URL, зарегистрированным в настройках
# OAuth-приложения на стороне платформы. Замените Redirect URL в настройках
# платформы (LinkedIn — developer.linkedin.com) на
# https://vyud.app/api/accounts/linkedin/callback — иначе OAuth сломается
# (redirect_uri_mismatch). Значение из env (LINKEDIN_REDIRECT_URI) перекрывает
# дефолт ниже.
REDIRECT_URI = os.getenv(
    "LINKEDIN_REDIRECT_URI", "https://vyud.app/api/accounts/linkedin/callback"
)
SCOPES = os.getenv("LINKEDIN_SCOPES", "openid profile w_member_social")

_AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
_USERINFO_URL = "https://api.linkedin.com/v2/userinfo"

_STATE_TTL = 600  # signed state is valid for 10 minutes


def is_configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _state_secret() -> bytes:
    # Tie the state HMAC to the app secret; if OAuth isn't configured the flow
    # is unusable anyway, so the fallback only keeps imports from crashing.
    return (CLIENT_SECRET or "vyud-linkedin-state").encode()


def sign_state(user_id: str) -> str:
    """CSRF state that also carries the initiating user's id (the LinkedIn
    redirect to /callback has no JWT, so we trust this signed value instead)."""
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
            "response_type": "code",
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPES,
            "state": state,
        }
    )


async def exchange_code(code: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI,
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    resp.raise_for_status()
    return resp.json()


async def refresh_access_token(refresh_token: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    resp.raise_for_status()
    return resp.json()


async def fetch_userinfo(access_token: str) -> dict:
    """OpenID Connect userinfo — `sub` is the member id, plus name fields."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            _USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}
        )
    resp.raise_for_status()
    return resp.json()
