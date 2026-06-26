"""User API keys (BYOK) router — CRUD + connection test."""

import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from payments.auth import get_current_user_id
from services.encryption import decrypt, encrypt, mask

logger = logging.getLogger(__name__)
router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

ALLOWED_PROVIDERS = ("openai", "anthropic", "google", "groq", "huggingface", "openrouter")


def _service_headers() -> Dict[str, str]:
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


async def _get_user_id(authorization: Optional[str]) -> str:
    """Resolve the caller's user id from their JWT.

    Prefer LOCAL verification (signature/exp/aud) — fast, no network, and the
    same verifier the billing/credits path uses, so data writes and charges
    can't resolve identity differently. Fall back to the GoTrue /auth/v1/user
    lookup only if local verification can't decide (e.g. a config gap), which
    preserves the previous behaviour with no regression.
    """
    try:
        return await get_current_user_id(authorization)
    except Exception:
        pass

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    token = authorization[len("Bearer "):]
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/auth/v1/user",
            headers={"apikey": SUPABASE_SERVICE_KEY, "Authorization": f"Bearer {token}"},
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid token")
    return resp.json()["id"]


class KeyCreate(BaseModel):
    provider: str
    api_key: str


class KeyOut(BaseModel):
    id: str
    provider: str
    key_last4: str
    is_active: bool
    last_tested_at: Optional[str] = None
    last_test_ok: Optional[bool] = None
    last_test_error: Optional[str] = None
    created_at: str


@router.get("/", response_model=List[KeyOut])
async def list_keys(authorization: Optional[str] = Header(default=None)):
    user_id = await _get_user_id(authorization)
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/user_api_keys",
            headers=_service_headers(),
            params={
                "user_id": f"eq.{user_id}",
                "select": "id,provider,key_last4,is_active,last_tested_at,last_test_ok,last_test_error,created_at",
                "order": "provider.asc",
            },
        )
    resp.raise_for_status()
    return resp.json()


@router.post("/", response_model=KeyOut, status_code=201)
async def create_key(data: KeyCreate, authorization: Optional[str] = Header(default=None)):
    user_id = await _get_user_id(authorization)
    if data.provider not in ALLOWED_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {data.provider}")
    if not data.api_key or len(data.api_key) < 8:
        raise HTTPException(status_code=400, detail="API key too short")

    encrypted = encrypt(data.api_key.strip())
    last4 = data.api_key.strip()[-4:]

    payload = {
        "user_id": user_id,
        "provider": data.provider,
        "key_encrypted": encrypted,
        "key_last4": last4,
        "is_active": True,
    }
    # Upsert: replace if exists
    async with httpx.AsyncClient() as client:
        # Delete existing first
        await client.delete(
            f"{SUPABASE_URL}/rest/v1/user_api_keys",
            headers=_service_headers(),
            params={"user_id": f"eq.{user_id}", "provider": f"eq.{data.provider}"},
        )
        resp = await client.post(
            f"{SUPABASE_URL}/rest/v1/user_api_keys",
            headers=_service_headers(),
            json=payload,
        )
    resp.raise_for_status()
    result = resp.json()
    return result[0] if isinstance(result, list) else result


@router.delete("/{key_id}", status_code=204)
async def delete_key(key_id: str, authorization: Optional[str] = Header(default=None)):
    user_id = await _get_user_id(authorization)
    async with httpx.AsyncClient() as client:
        resp = await client.delete(
            f"{SUPABASE_URL}/rest/v1/user_api_keys",
            headers=_service_headers(),
            params={"id": f"eq.{key_id}", "user_id": f"eq.{user_id}"},
        )
    resp.raise_for_status()


# ─── Connection test ──────────────────────────────────────────────────────────

PROVIDER_TEST_ENDPOINTS = {
    "openai": ("GET", "https://api.openai.com/v1/models", lambda k: {"Authorization": f"Bearer {k}"}),
    "anthropic": ("POST", "https://api.anthropic.com/v1/messages", lambda k: {
        "x-api-key": k, "anthropic-version": "2023-06-01", "Content-Type": "application/json",
    }),
    "google": ("GET", "https://generativelanguage.googleapis.com/v1beta/models", lambda k: {}),
    "groq": ("GET", "https://api.groq.com/openai/v1/models", lambda k: {"Authorization": f"Bearer {k}"}),
    "openrouter": ("GET", "https://openrouter.ai/api/v1/models", lambda k: {"Authorization": f"Bearer {k}"}),
    "huggingface": ("GET", "https://huggingface.co/api/whoami-v2", lambda k: {"Authorization": f"Bearer {k}"}),
}


async def _test_key(provider: str, plaintext_key: str) -> tuple[bool, str]:
    """Return (ok, error_msg)."""
    if provider not in PROVIDER_TEST_ENDPOINTS:
        return False, "Unknown provider"
    method, url, headers_fn = PROVIDER_TEST_ENDPOINTS[provider]
    headers = headers_fn(plaintext_key)

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            if provider == "google":
                # Google uses ?key= query param
                url = f"{url}?key={plaintext_key}"
                resp = await client.get(url)
            elif method == "GET":
                resp = await client.get(url, headers=headers)
            else:
                # Anthropic — minimal test message
                resp = await client.post(
                    url, headers=headers,
                    json={"model": "claude-haiku-4-5", "max_tokens": 5,
                          "messages": [{"role": "user", "content": "hi"}]},
                )
        if resp.status_code == 200:
            return True, ""
        if resp.status_code == 401:
            return False, "Неверный ключ"
        if resp.status_code in (402, 429):
            return False, "Ключ работает, но баланс/лимит исчерпан"
        return False, f"HTTP {resp.status_code}: {resp.text[:80]}"
    except Exception as e:
        return False, f"Ошибка сети: {str(e)[:80]}"


@router.post("/{key_id}/test")
async def test_key(key_id: str, authorization: Optional[str] = Header(default=None)):
    user_id = await _get_user_id(authorization)
    # Fetch the encrypted key
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/user_api_keys",
            headers=_service_headers(),
            params={
                "id": f"eq.{key_id}", "user_id": f"eq.{user_id}",
                "select": "provider,key_encrypted", "limit": "1",
            },
        )
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise HTTPException(status_code=404, detail="Key not found")

    row = rows[0]
    try:
        plaintext = decrypt(row["key_encrypted"])
    except ValueError:
        raise HTTPException(status_code=500, detail="Failed to decrypt key (encryption key changed?)")

    ok, err = await _test_key(row["provider"], plaintext)

    # Update last_tested fields
    from datetime import datetime, timezone
    async with httpx.AsyncClient() as client:
        await client.patch(
            f"{SUPABASE_URL}/rest/v1/user_api_keys",
            headers=_service_headers(),
            params={"id": f"eq.{key_id}"},
            json={
                "last_tested_at": datetime.now(timezone.utc).isoformat(),
                "last_test_ok": ok,
                "last_test_error": err if not ok else None,
            },
        )

    return {"ok": ok, "error": err}


# ─── Internal helper for AI router to use ─────────────────────────────────────

async def get_user_keys_for_request(authorization: Optional[str]) -> Dict[str, str]:
    """Fetch and decrypt all active keys for the user. Returns {provider: plaintext_key}.
    Returns {} if no Authorization header or no keys."""
    if not authorization or not authorization.startswith("Bearer "):
        return {}
    try:
        user_id = await _get_user_id(authorization)
    except HTTPException:
        return {}

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/user_api_keys",
            headers=_service_headers(),
            params={
                "user_id": f"eq.{user_id}",
                "is_active": "eq.true",
                "select": "provider,key_encrypted",
            },
        )
    if resp.status_code != 200:
        return {}

    keys: Dict[str, str] = {}
    for row in resp.json():
        try:
            keys[row["provider"]] = decrypt(row["key_encrypted"])
        except Exception:
            continue
    return keys
