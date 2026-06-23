"""Accounts router — manage Telegram / LinkedIn / VK / Instagram publishing accounts.

IMPORTANT: Uses SUPABASE_SERVICE_KEY (not anon key) to bypass RLS.
"""

import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

# Resolve the caller's UUID from their JWT. Accounts hold publishing
# credentials (bot tokens, OAuth tokens) and must be strictly per-user.
from routers.api_keys import _get_user_id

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
                    "select": "id,name,platform,created_at",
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
        "token": account.bot_token,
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
        return data[0] if isinstance(data, list) else data
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error adding Telegram account: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error adding Telegram account: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/linkedin", response_model=Dict[str, Any], status_code=201)
async def add_linkedin_account(account: LinkedInAccount, authorization: Optional[str] = Header(None)):
    payload = {
        "platform": "linkedin",
        "name": account.name,
        "token": account.access_token,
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
        return data[0] if isinstance(data, list) else data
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
        "token": account.access_token,
        "channel_id": owner_id,
        "user_id": user_id,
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
        return data[0] if isinstance(data, list) else data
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
    payload = {
        "platform": "instagram",
        "name": account.name,
        "token": account.access_token,
        "channel_id": account.ig_user_id,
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
        return data[0] if isinstance(data, list) else data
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


@router.patch("/{account_id}", response_model=Dict[str, Any])
async def update_account(account_id: str, data: AccountUpdate, authorization: Optional[str] = Header(None)):
    user_id = await _get_user_id(authorization)
    payload = {k: v for k, v in data.model_dump().items() if v is not None}
    if not payload:
        raise HTTPException(status_code=400, detail="No fields to update")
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
