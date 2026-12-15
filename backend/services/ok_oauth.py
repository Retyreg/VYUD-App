"""Odnoklassniki (OK.ru) OAuth 2.0 (authorization code).

Unlike VK, OK's OAuth flow does not bundle a "list groups I administer" call
we can hit right after token exchange — the owner already knows their single
target group (gid), so instead of enumerating groups server-side we thread
the caller-supplied `gid` through the signed `state` blob, the same way
x_oauth threads its PKCE code_verifier through state to survive the browser
round-trip to /callback (which carries no server-side session and no JWT).

Required env:
  OK_APP_ID, OK_APP_KEY, OK_APP_SECRET
Optional env:
  OK_REDIRECT_URI  (default https://vyud.app/api/accounts/ok/callback)
  OK_SCOPES        (default "VALUABLE_ACCESS;GROUP_CONTENT;PHOTO_CONTENT")

OK_APP_SECRET (application_secret_key) must never reach the frontend — it is
only used server-side, both here (token exchange/refresh) and in
services/providers/ok.py (request signing).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
from urllib.parse import urlencode

import httpx

APP_ID = os.getenv("OK_APP_ID", "")
APP_KEY = os.getenv("OK_APP_KEY", "")
APP_SECRET = os.getenv("OK_APP_SECRET", "")
# ВАЖНО (переезд домена на vyud.app): redirect_uri обязан
# побайтово совпадать с URI, зарегистрированным в настройках OAuth-приложения
# на стороне платформы. Замените redirect URI в настройках платформы (OK,
# apiok.ru) на https://vyud.app/api/accounts/ok/callback — иначе OAuth
# сломается (redirect_uri_mismatch). Значение из env (OK_REDIRECT_URI)
# перекрывает дефолт ниже.
REDIRECT_URI = os.getenv(
    "OK_REDIRECT_URI", "https://vyud.app/api/accounts/ok/callback"
)
SCOPES = os.getenv("OK_SCOPES", "VALUABLE_ACCESS;GROUP_CONTENT;PHOTO_CONTENT")

_AUTH_URL = "https://connect.ok.ru/oauth/authorize"
_TOKEN_URL = "https://api.ok.ru/oauth/token.do"

_STATE_TTL = 600  # signed state is valid for 10 minutes


def is_configured() -> bool:
    return bool(APP_ID and APP_KEY and APP_SECRET)


class InvalidGid(ValueError):
    """Raised when a supplied OK group id can't be reduced to a bare number."""


def normalize_gid(raw: str) -> str:
    """Reduce whatever the owner typed into a bare numeric OK group id.

    `gid` is stored as-is in publisher_accounts.channel_id and passed straight
    to mediatopic.post, so a value that merely *looks* right silently produces
    a group that never receives posts. VK burned us for a month on exactly
    this (an owner_id missing its minus), so normalize and reject early rather
    than discovering it from an empty wall.

    Accepts a bare id, a full/partial group URL, and stray whitespace:
        "70000054103606"
        " 70000054103606 "
        "https://ok.ru/group/70000054103606"
        "ok.ru/group/70000054103606/"
    Rejects anything that doesn't reduce to digits — notably a group *alias*
    (ok.ru/bobo), which OK accepts in a browser URL but not as a gid.
    """
    value = (raw or "").strip()
    if not value:
        raise InvalidGid("Group ID (gid) не указан")

    match = re.search(r"ok\.ru/(?:group/)?([^/?#]+)", value, re.IGNORECASE)
    if match:
        value = match.group(1).strip()
    value = value.strip("/")

    if not value.isdigit():
        raise InvalidGid(
            f"gid должен быть числом, а не «{raw.strip()}». Открой группу на ok.ru — "
            "если в адресе буквенный алиас, а не цифры, возьми числовой id "
            "(Настройки группы, либо ссылка вида ok.ru/group/70000054103606)."
        )
    return value


def _state_secret() -> bytes:
    return (APP_SECRET or "vyud-ok-state").encode()


def sign_state(user_id: str, gid: str) -> str:
    """CSRF state that also carries the initiating user's id and the target
    group id (gid) — the OK redirect to /callback has no JWT and OK's OAuth
    flow has no enumerable "groups I administer" call bundled here, so the
    frontend supplies gid up front and we round-trip it through state."""
    payload = base64.urlsafe_b64encode(
        json.dumps({"u": user_id, "g": gid, "t": int(time.time())}).encode()
    ).decode()
    sig = hmac.new(_state_secret(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{payload}.{sig}"


def verify_state(state: str) -> "tuple[str, str] | tuple[None, None]":
    """Returns (user_id, gid), or (None, None) if invalid/expired."""
    try:
        payload, sig = state.split(".", 1)
    except ValueError:
        return None, None
    expected = hmac.new(_state_secret(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, expected):
        return None, None
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode()))
    except Exception:
        return None, None
    if int(time.time()) - int(data.get("t", 0)) > _STATE_TTL:
        return None, None
    return data.get("u"), data.get("g")


def build_authorize_url(state: str) -> str:
    return f"{_AUTH_URL}?" + urlencode(
        {
            "client_id": APP_ID,
            "scope": SCOPES,
            "response_type": "code",
            "redirect_uri": REDIRECT_URI,
            "layout": "w",
            "state": state,
        }
    )


async def exchange_code(code: str) -> dict:
    """Exchange the authorization code for access + refresh tokens.

    Returns the raw OK response: {access_token, refresh_token, expires_in, ...}.
    """
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": APP_ID,
                "client_secret": APP_SECRET,
                "redirect_uri": REDIRECT_URI,
            },
        )
    data = resp.json()
    if "access_token" not in data:
        raise ValueError(f"OK token exchange failed: {data.get('error_description') or data}")
    return data


async def refresh_access_token(refresh_token: str) -> dict:
    """Refresh an expired/expiring OK access token.

    OK's token.do is not publicly documented to state whether a NEW
    refresh_token comes back on refresh (unlike X, which documents rotation
    explicitly) — be defensive and treat a returned refresh_token as
    authoritative if present, same as the LinkedIn/X refresh helpers in
    scheduler.py. If OK's response omits it, the caller keeps the existing one.
    """
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": APP_ID,
                "client_secret": APP_SECRET,
            },
        )
    data = resp.json()
    if "access_token" not in data:
        raise ValueError(f"OK token refresh failed: {data.get('error_description') or data}")
    return data
