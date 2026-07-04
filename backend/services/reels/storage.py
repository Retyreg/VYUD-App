"""Supabase Storage helpers for the Reels pipeline (service-key access).

Sources and outputs live in the existing public `post-media` bucket under
reels/<user_id>/<job_id>/... — same bucket the media router already uses, so
output URLs plug straight into posts.image_url.
"""

import logging
import os
from typing import Any, Dict

import httpx

logger = logging.getLogger(__name__)

BUCKET = "post-media"


def _base_url() -> str:
    return os.getenv("SUPABASE_URL", "").rstrip("/")


def _service_headers() -> Dict[str, str]:
    key = os.getenv("SUPABASE_SERVICE_KEY", "")
    return {"apikey": key, "Authorization": f"Bearer {key}"}


def object_key(user_id: str, job_id: str, filename: str) -> str:
    return f"reels/{user_id}/{job_id}/{filename}"


def public_url(key: str) -> str:
    return f"{_base_url()}/storage/v1/object/public/{BUCKET}/{key}"


async def create_signed_upload_url(key: str) -> Dict[str, Any]:
    """Signed upload URL so large sources go browser -> Storage directly,
    never through the API process."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{_base_url()}/storage/v1/object/upload/sign/{BUCKET}/{key}",
            headers=_service_headers(),
        )
    resp.raise_for_status()
    # Response: {"url": "/object/upload/sign/<bucket>/<key>?token=..."}
    path = resp.json()["url"].lstrip("/")
    return {"upload_url": f"{_base_url()}/storage/v1/{path}", "key": key}


async def object_info(key: str) -> Dict[str, Any]:
    """{"exists": bool, "size": int|None} — size from the real object, not
    anything the client declared."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.head(
            f"{_base_url()}/storage/v1/object/authenticated/{BUCKET}/{key}",
            headers=_service_headers(),
        )
    if not resp.is_success:
        return {"exists": False, "size": None}
    length = resp.headers.get("Content-Length")
    return {"exists": True, "size": int(length) if length and length.isdigit() else None}


async def object_exists(key: str) -> bool:
    return (await object_info(key))["exists"]


async def download_to(key: str, dest_path: str) -> None:
    async with httpx.AsyncClient(timeout=600.0) as client:
        async with client.stream(
            "GET",
            f"{_base_url()}/storage/v1/object/authenticated/{BUCKET}/{key}",
            headers=_service_headers(),
        ) as resp:
            resp.raise_for_status()
            with open(dest_path, "wb") as f:
                async for chunk in resp.aiter_bytes(1 << 20):
                    f.write(chunk)


async def upload_file(key: str, path: str, content_type: str) -> str:
    """Upload (upsert) a rendered artifact; returns its public URL."""
    with open(path, "rb") as f:
        data = f.read()
    async with httpx.AsyncClient(timeout=600.0) as client:
        resp = await client.post(
            f"{_base_url()}/storage/v1/object/{BUCKET}/{key}",
            headers={
                **_service_headers(),
                "Content-Type": content_type,
                "x-upsert": "true",
            },
            content=data,
        )
    resp.raise_for_status()
    return public_url(key)
