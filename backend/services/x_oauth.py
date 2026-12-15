"""X (Twitter) OAuth 2.0 Authorization Code + PKCE, with automatic refresh.

Unlike LinkedIn, X mandates PKCE on every OAuth 2.0 client (confidential or
not) and expires access tokens after ~2 hours — a human re-pasting a token
every 2 hours isn't viable, so auto-refresh (via a stored refresh_token,
granted only when the "offline.access" scope is requested) is required, not
optional.

The browser round-trip (authorize -> user consents on x.com -> redirect to
our /callback) has no server-side session, so both the CSRF state and the
PKCE code_verifier must survive that hop stored only in the `state` param.
`sign_state`/`verify_state` HMAC-sign the blob for integrity (as LinkedIn's
does) AND Fernet-encrypt the code_verifier inside it — PKCE's whole point is
that the verifier stays secret, so it cannot ride along in plaintext base64.

X requires HTTP Basic (client_id:client_secret) on the token endpoint for a
confidential ("Web App") client, in addition to code_verifier in the body —
this differs from LinkedIn, which accepts client_id/secret as body params.

Required env:
  X_CLIENT_ID, X_CLIENT_SECRET
Optional env:
  X_REDIRECT_URI  (default https://vyud.app/api/accounts/x/callback)
  X_SCOPES        (default "tweet.read tweet.write users.read offline.access media.write" —
                   media.write is not in the original spec but is required by the v2
                   media upload endpoint used for image posts; drop it via env override
                   if the connected app's media upload ends up using the v1.1 endpoint only)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from urllib.parse import urlencode

import httpx

CLIENT_ID = os.getenv("X_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("X_CLIENT_SECRET", "")
# ВАЖНО (переезд домена на vyud.app): redirect_uri обязан
# побайтово совпадать с Callback URI, зарегистрированным в настройках
# OAuth-приложения на стороне платформы. Замените Callback URI в настройках
# платформы (X — developer.x.com) на https://vyud.app/api/accounts/x/callback —
# иначе OAuth сломается (invalid_redirect_uri). Значение из env (X_REDIRECT_URI)
# перекрывает дефолт ниже.
REDIRECT_URI = os.getenv(
    "X_REDIRECT_URI", "https://vyud.app/api/accounts/x/callback"
)
SCOPES = os.getenv(
    "X_SCOPES", "tweet.read tweet.write users.read offline.access media.write"
)

# X's user-facing consent screen; api.x.com only serves the token/data APIs.
_AUTH_URL = "https://x.com/i/oauth2/authorize"
_TOKEN_URL = "https://api.x.com/2/oauth2/token"
_USERINFO_URL = "https://api.x.com/2/users/me"

_STATE_TTL = 600  # signed state is valid for 10 minutes


def is_configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _state_secret() -> bytes:
    return (CLIENT_SECRET or "vyud-x-state").encode()


def generate_pkce_pair() -> "tuple[str, str]":
    """Return (code_verifier, code_challenge) for the S256 PKCE method."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(64)).rstrip(b"=").decode()
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    return verifier, challenge


def sign_state(user_id: str, code_verifier: str) -> str:
    """CSRF state that also carries the initiating user's id and the PKCE
    verifier (Fernet-encrypted — the callback has no session to stash it in,
    but it must stay secret, unlike the user id)."""
    from services.encryption import encrypt

    payload = base64.urlsafe_b64encode(
        json.dumps({"u": user_id, "t": int(time.time()), "v": encrypt(code_verifier)}).encode()
    ).decode()
    sig = hmac.new(_state_secret(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{payload}.{sig}"


def verify_state(state: str) -> "tuple[str, str] | tuple[None, None]":
    """Returns (user_id, code_verifier), or (None, None) if invalid/expired."""
    from services.encryption import decrypt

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
    try:
        verifier = decrypt(data["v"])
    except Exception:
        return None, None
    return data.get("u"), verifier


def build_authorize_url(state: str, code_challenge: str) -> str:
    return f"{_AUTH_URL}?" + urlencode(
        {
            "response_type": "code",
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPES,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
    )


def _basic_auth_header() -> dict:
    token = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


async def exchange_code(code: str, code_verifier: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI,
                "client_id": CLIENT_ID,
                "code_verifier": code_verifier,
            },
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                **_basic_auth_header(),
            },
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
            },
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                **_basic_auth_header(),
            },
        )
    resp.raise_for_status()
    return resp.json()


async def fetch_userinfo(access_token: str) -> dict:
    """GET /2/users/me — {"data": {"id": ..., "name": ..., "username": ...}}."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            _USERINFO_URL,
            params={"user.fields": "username"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
    resp.raise_for_status()
    return resp.json().get("data", {})
