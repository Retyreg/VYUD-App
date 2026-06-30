"""Posts router — CRUD for scheduled posts via Supabase REST API."""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel

from payments.auth import get_current_user_id
from payments.credits_config import CREDIT_COSTS, monetization_enabled
from payments.deps import _packages_payload

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# A post can only be edited / rescheduled / deleted / returned-to-draft while it
# is still queued. Once it enters the publish pipeline the scheduler owns it, so
# user-facing mutations are rejected with 409.
EDITABLE_STATUSES = {"draft", "scheduled"}


def _headers(token: Optional[str] = None) -> Dict[str, str]:
    key = SUPABASE_KEY
    auth = f"Bearer {token}" if token else f"Bearer {key}"
    return {
        "apikey": key,
        "Authorization": auth,
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


def _require_future(scheduled_at: str) -> None:
    """Reject a schedule time that is not strictly in the future (400)."""
    try:
        when = datetime.fromisoformat(scheduled_at.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid scheduled_at format")
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    if when <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="scheduled_at must be in the future")


async def _get_owned_post(post_id: str, token: Optional[str]) -> Dict[str, Any]:
    """Fetch a post under the caller's JWT so RLS scopes it to the owner.

    Returns the row, or raises 404 if it doesn't exist or isn't the caller's
    (RLS makes both cases indistinguishable, which is the desired no-leak
    behavior). Used to enforce status guards before a mutation.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/posts",
            headers=_headers(token),
            params={"id": f"eq.{post_id}"},
        )
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise HTTPException(status_code=404, detail="Post not found")
    return rows[0]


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
    token = authorization.replace("Bearer ", "") if authorization else None
    params = {"order": "scheduled_at.desc"}
    if status:
        params["status"] = f"eq.{status}"
    if platform:
        params["platform"] = f"eq.{platform}"

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_headers(token),
                params=params,
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error listing posts: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error listing posts: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/", response_model=Dict[str, Any], status_code=201)
async def create_post(
    post: PostCreate,
    request: Request,
    authorization: Optional[str] = Header(None),
    user_id: str = Depends(get_current_user_id),
):
    # Drafts are free. Charge only on a real action.
    action = (
        "schedule" if post.status == "scheduled"
        else "publish" if post.status == "published"
        else None
    )
    svc = request.app.state.credits
    # Only charge when there's a billable action AND monetization is enabled.
    charged = action is not None and monetization_enabled()
    if charged:
        cost = CREDIT_COSTS[action]
        new_balance = await svc.consume(user_id, cost, reason=action)
        if new_balance < 0:
            raise HTTPException(
                status_code=402,
                detail={"error": "insufficient_credits", "needed": cost,
                        "action": action, "packages": _packages_payload()},
            )

    token = authorization.replace("Bearer ", "") if authorization else None
    try:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{SUPABASE_URL}/rest/v1/posts",
                    headers=_headers(token),
                    json=post.model_dump(exclude_none=True),
                )
            resp.raise_for_status()
            data = resp.json()
            return data[0] if isinstance(data, list) else data
        except httpx.HTTPStatusError as e:
            logger.error("Supabase error creating post: %s", e.response.text)
            raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
        except Exception as e:
            logger.error("Error creating post: %s", e)
            raise HTTPException(status_code=500, detail=str(e))
    except Exception:
        if charged:
            await svc.add(user_id, CREDIT_COSTS[action], reason=f"refund:{action}")
        raise


@router.get("/{post_id}", response_model=Dict[str, Any])
async def get_post(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    token = authorization.replace("Bearer ", "") if authorization else None
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_headers(token),
                params={"id": f"eq.{post_id}"},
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
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error fetching post: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/{post_id}", response_model=Dict[str, Any])
async def update_post(
    post_id: str,
    post: PostUpdate,
    authorization: Optional[str] = Header(None),
):
    token = authorization.replace("Bearer ", "") if authorization else None
    try:
        current = await _get_owned_post(post_id, token)
        if current.get("status") not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=409,
                detail=f"Post is '{current.get('status')}' and can no longer be edited",
            )
        if post.scheduled_at is not None:
            _require_future(post.scheduled_at)

        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_headers(token),
                params={"id": f"eq.{post_id}"},
                json=post.model_dump(exclude_none=True),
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
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error updating post: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{post_id}/publish", response_model=Dict[str, Any])
async def publish_post(
    post_id: str,
    user_id: str = Depends(get_current_user_id),
):
    """Publish a queued post immediately, reusing the scheduler pipeline."""
    # Local import avoids a posts <-> scheduler circular import at module load.
    from services.scheduler import (
        PostNotFound,
        PostNotPublishable,
        publish_post_now,
    )

    try:
        return await publish_post_now(post_id, user_id)
    except PostNotFound:
        raise HTTPException(status_code=404, detail="Post not found")
    except PostNotPublishable as e:
        raise HTTPException(
            status_code=409,
            detail=f"Post is '{e.status}' and can no longer be published",
        )
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error publishing post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error publishing post: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{post_id}/draft", response_model=Dict[str, Any])
async def revert_to_draft(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    """Move a scheduled post back to draft and clear its schedule.

    Unlike PATCH (which uses exclude_none and would silently drop a null), this
    explicitly nulls scheduled_at so the post leaves the calendar/queue.
    """
    token = authorization.replace("Bearer ", "") if authorization else None
    try:
        current = await _get_owned_post(post_id, token)
        if current.get("status") not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=409,
                detail=f"Post is '{current.get('status')}' and cannot be reverted to draft",
            )
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_headers(token),
                params={"id": f"eq.{post_id}"},
                json={"status": "draft", "scheduled_at": None},
            )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            raise HTTPException(status_code=404, detail="Post not found")
        return data[0]
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error reverting post to draft: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error reverting post to draft: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{post_id}", status_code=204)
async def delete_post(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    token = authorization.replace("Bearer ", "") if authorization else None
    try:
        current = await _get_owned_post(post_id, token)
        if current.get("status") not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=409,
                detail=f"Post is '{current.get('status')}' and can no longer be deleted",
            )
        async with httpx.AsyncClient() as client:
            resp = await client.delete(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_headers(token),
                params={"id": f"eq.{post_id}"},
            )
        resp.raise_for_status()
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error deleting post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
    except Exception as e:
        logger.error("Error deleting post: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
