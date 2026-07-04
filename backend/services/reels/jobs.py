"""Worker-side reel_jobs access via PostgREST (service key).

Claiming mirrors the post scheduler: PATCH with a status filter inside the
UPDATE, so exactly one claimer wins a row and the pipeline stays idempotent.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

MAX_RETRIES = 2


def _base_url() -> str:
    return os.getenv("SUPABASE_URL", "").rstrip("/")


def _headers() -> Dict[str, str]:
    key = os.getenv("SUPABASE_SERVICE_KEY", "")
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def claim_next(from_status: str, to_status: str) -> Optional[Dict[str, Any]]:
    """Atomically move the oldest job in `from_status` to `to_status`.

    Two steps: pick a candidate id, then a filtered PATCH that only succeeds
    if the row is still in `from_status` — a losing racer gets zero rows and
    simply picks another candidate on the next poll.
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{_base_url()}/rest/v1/reel_jobs",
            headers=_headers(),
            params={
                "status": f"eq.{from_status}",
                "order": "created_at.asc",
                "limit": "1",
                "select": "id",
            },
        )
        resp.raise_for_status()
        rows = resp.json()
        if not rows:
            return None

        job_id = rows[0]["id"]
        resp = await client.patch(
            f"{_base_url()}/rest/v1/reel_jobs",
            headers=_headers(),
            params={"id": f"eq.{job_id}", "status": f"eq.{from_status}"},
            json={"status": to_status, "updated_at": _now()},
        )
        resp.raise_for_status()
        claimed = resp.json()
        return claimed[0] if claimed else None


async def update_job(job_id: str, fields: Dict[str, Any]) -> None:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.patch(
            f"{_base_url()}/rest/v1/reel_jobs",
            headers=_headers(),
            params={"id": f"eq.{job_id}"},
            json={**fields, "updated_at": _now()},
        )
        resp.raise_for_status()


async def fail_or_retry(job: Dict[str, Any], back_to: str, error: str) -> None:
    """Retry (back to the claimable status) or mark failed after MAX_RETRIES."""
    retries = int(job.get("retry_count") or 0)
    if retries >= MAX_RETRIES:
        await update_job(job["id"], {"status": "failed", "error": error[:2000]})
        logger.error("Reel job %s failed permanently: %s", job["id"], error[:300])
    else:
        await update_job(
            job["id"],
            {"status": back_to, "retry_count": retries + 1, "error": error[:2000]},
        )
        logger.warning(
            "Reel job %s retry %d/%d: %s", job["id"], retries + 1, MAX_RETRIES, error[:300]
        )


async def sweep_stale(stale_minutes: int) -> List[str]:
    """Recover jobs stuck in an in-flight status (worker died mid-stage).

    Returns the ids that were reset. Each goes back to its claimable status
    with a retry consumed, so a crash-looping job still terminates in failed.
    """
    cutoff = datetime.now(timezone.utc).timestamp() - stale_minutes * 60
    cutoff_iso = datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat()
    reset: List[str] = []
    for in_flight, back_to in (("transcribing", "uploaded"), ("rendering", "render_queued")):
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{_base_url()}/rest/v1/reel_jobs",
                headers=_headers(),
                params={
                    "status": f"eq.{in_flight}",
                    "updated_at": f"lt.{cutoff_iso}",
                    "select": "id,retry_count",
                },
            )
            resp.raise_for_status()
            for row in resp.json():
                await fail_or_retry(row, back_to, f"stale: stuck in {in_flight}")
                reset.append(row["id"])
    return reset
