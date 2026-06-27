"""Analytics router — post performance metrics via platform APIs."""

import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, BackgroundTasks, Header, HTTPException

# Analytics rows have no user_id of their own; they hang off a post via the
# analytics.post_id -> posts.id FK. We scope every read to the caller by
# inner-joining posts and filtering on posts.user_id, reusing the trusted
# service-role helpers so the join is evaluated under a deterministic identity.
from routers.api_keys import _get_user_id, _service_headers
from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
TGSTAT_API_KEY = os.getenv("TGSTAT_API_KEY")


@router.get("/", response_model=List[Dict[str, Any]])
async def get_analytics(
    platform: Optional[str] = None,
    authorization: Optional[str] = Header(None),
):
    """Return analytics records from DB, enriched by the scheduler every 30 minutes."""
    user_id = await _get_user_id(authorization)
    params = {
        "order": "updated_at.desc",
        "limit": "200",
        # Inner-join posts so only the caller's rows come back.
        "select": "*,posts!inner(user_id)",
        "posts.user_id": f"eq.{user_id}",
    }
    if platform:
        params["platform"] = f"eq.{platform}"

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/analytics",
                headers=_service_headers(),
                params=params,
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error fetching analytics: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error fetching analytics: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/refresh")
async def trigger_refresh(
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None),
):
    """Manually trigger an analytics refresh in the background.

    The scheduler runs this automatically every 30 minutes; this
    endpoint allows on-demand refresh from the UI.
    """
    await _get_user_id(authorization)  # require a valid session
    from services.scheduler import refresh_analytics

    background_tasks.add_task(refresh_analytics)
    return {"status": "refresh started"}


@router.get("/summary")
async def get_summary(authorization: Optional[str] = Header(None)):
    """Return aggregated totals across the caller's posts."""
    user_id = await _get_user_id(authorization)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/analytics",
                headers=_service_headers(),
                params={
                    "select": "views,likes,comments,shares,subscribers,platform,posts!inner(user_id)",
                    "posts.user_id": f"eq.{user_id}",
                },
            )
        resp.raise_for_status()
        rows = resp.json()
    except Exception as e:
        logger.error("Error fetching analytics summary: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)

    totals: Dict[str, Any] = {
        "total_posts": len(rows),
        "total_views": sum(r.get("views", 0) or 0 for r in rows),
        "total_likes": sum(r.get("likes", 0) or 0 for r in rows),
        "total_comments": sum(r.get("comments", 0) or 0 for r in rows),
        "total_shares": sum(r.get("shares", 0) or 0 for r in rows),
        "total_subscribers": max((r.get("subscribers", 0) or 0 for r in rows), default=0),
        "by_platform": {},
    }

    for row in rows:
        p = row.get("platform", "unknown")
        if p not in totals["by_platform"]:
            totals["by_platform"][p] = {
                "posts": 0, "likes": 0, "comments": 0, "shares": 0, "subscribers": 0,
            }
        totals["by_platform"][p]["posts"] += 1
        totals["by_platform"][p]["likes"] += row.get("likes", 0) or 0
        totals["by_platform"][p]["comments"] += row.get("comments", 0) or 0
        totals["by_platform"][p]["shares"] += row.get("shares", 0) or 0
        totals["by_platform"][p]["subscribers"] = max(
            totals["by_platform"][p]["subscribers"],
            row.get("subscribers", 0) or 0,
        )

    return totals


@router.get("/tgstat/{channel_id}")
async def get_tgstat_stats(channel_id: str, authorization: Optional[str] = Header(None)):
    """Fetch channel stats directly from TGStat API (requires TGSTAT_API_KEY)."""
    await _get_user_id(authorization)  # require a valid session
    if not TGSTAT_API_KEY:
        raise HTTPException(status_code=503, detail="TGSTAT_API_KEY not configured")
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.tgstat.ru/channels/stat",
                params={"token": TGSTAT_API_KEY, "channelId": channel_id},
                timeout=15.0,
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)
