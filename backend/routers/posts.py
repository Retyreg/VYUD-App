"""Posts router — CRUD for scheduled posts via Supabase REST API."""

import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

# Reuse the trusted-backend helpers already defined for api_keys:
#   _service_headers() — service_role headers that legitimately bypass RLS
#   _get_user_id()     — resolve the owner's UUID from the caller's JWT
from routers.api_keys import _get_user_id, _service_headers
from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")


class PostCreate(BaseModel):
    content: str
    platform: str
    account_id: Optional[str] = None
    scheduled_at: Optional[str] = None
    status: str = "draft"
    image_url: Optional[str] = None
    utm_params: Optional[Dict[str, Any]] = None


class PostUpdate(BaseModel):
    content: Optional[str] = None
    status: Optional[str] = None
    scheduled_at: Optional[str] = None
    platform: Optional[str] = None
    account_id: Optional[str] = None
    image_url: Optional[str] = None
    utm_params: Optional[Dict[str, Any]] = None


@router.get("/", response_model=List[Dict[str, Any]])
async def list_posts(
    status: Optional[str] = None,
    platform: Optional[str] = None,
    authorization: Optional[str] = Header(None),
):
    # Scope strictly to the caller. We read under the service role and filter by
    # user_id explicitly rather than relying on RLS, so legacy rows with a null
    # user_id never leak into another user's feed.
    user_id = await _get_user_id(authorization)
    params = {"order": "scheduled_at.desc", "user_id": f"eq.{user_id}"}
    if status:
        params["status"] = f"eq.{status}"
    if platform:
        params["platform"] = f"eq.{platform}"

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params=params,
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error listing posts: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error listing posts: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


async def _assert_account_owned(account_id: str, user_id: str) -> None:
    """Reject an account_id that does not belong to the caller, so a post can
    never be attached to (and later published to) another user's channel."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={"id": f"eq.{account_id}", "user_id": f"eq.{user_id}", "select": "id", "limit": "1"},
        )
    resp.raise_for_status()
    if not resp.json():
        raise HTTPException(status_code=403, detail="Account not found or not yours")


@router.post("/", response_model=Dict[str, Any], status_code=201)
async def create_post(
    post: PostCreate,
    authorization: Optional[str] = Header(None),
):
    # The backend is a trusted server component, so writes go in under the
    # service_role key (which bypasses RLS legitimately) rather than the anon
    # key — an anon insert is what the RLS policy rejects with code 42501.
    payload = post.model_dump(exclude_none=True)
    # Auth is mandatory: an unauthenticated/anonymous post would be orphaned
    # (null user_id) and invisible to everyone, so reject it outright.
    user_id = await _get_user_id(authorization)
    payload["user_id"] = user_id
    if payload.get("account_id"):
        await _assert_account_owned(payload["account_id"], user_id)

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        return data[0] if isinstance(data, list) else data
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error creating post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error creating post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/{post_id}/publish", response_model=Dict[str, Any])
async def publish_post(post_id: str, authorization: Optional[str] = Header(None)):
    # Local import to avoid a posts <-> scheduler circular import at module load.
    from services.scheduler import publish_post_now

    # Verify the post belongs to the caller before sending it to the platform —
    # otherwise any authenticated user could publish another user's post (and
    # to another user's channel).
    user_id = await _get_user_id(authorization)
    async with httpx.AsyncClient() as client:
        owner_resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/posts",
            headers=_service_headers(),
            params={"id": f"eq.{post_id}", "user_id": f"eq.{user_id}", "select": "id", "limit": "1"},
        )
    owner_resp.raise_for_status()
    if not owner_resp.json():
        raise HTTPException(status_code=404, detail="Post not found")

    try:
        return await publish_post_now(post_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error publishing post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error publishing post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.get("/{post_id}", response_model=Dict[str, Any])
async def get_post(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    user_id = await _get_user_id(authorization)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={"id": f"eq.{post_id}", "user_id": f"eq.{user_id}"},
            )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            raise HTTPException(status_code=404, detail="Post not found")
        return data[0]
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error fetching post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error fetching post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.patch("/{post_id}", response_model=Dict[str, Any])
async def update_post(
    post_id: str,
    post: PostUpdate,
    authorization: Optional[str] = Header(None),
):
    user_id = await _get_user_id(authorization)
    update_data = post.model_dump(exclude_none=True)
    if update_data.get("account_id"):
        await _assert_account_owned(update_data["account_id"], user_id)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={"id": f"eq.{post_id}", "user_id": f"eq.{user_id}"},
                json=update_data,
            )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            raise HTTPException(status_code=404, detail="Post not found")
        return data[0]
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error updating post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error updating post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.delete("/{post_id}", status_code=204)
async def delete_post(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    user_id = await _get_user_id(authorization)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.delete(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={"id": f"eq.{post_id}", "user_id": f"eq.{user_id}"},
            )
        resp.raise_for_status()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error deleting post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error deleting post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)
