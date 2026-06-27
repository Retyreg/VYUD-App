"""Media upload router — uploads images to Supabase Storage."""

import logging
import os
import uuid
from typing import Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, UploadFile, File

# Require a valid session to upload — otherwise anyone could dump files into
# our storage bucket (abuse / cost / quota exhaustion).
from routers.api_keys import _get_user_id
from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)
router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
BUCKET = "post-media"

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
MAX_SIZE_MB = 10


@router.post("/upload")
async def upload_media(
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(None),
):
    await _get_user_id(authorization)  # reject unauthenticated uploads

    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file.content_type}. Allowed: jpg, png, gif, webp")

    data = await file.read()
    if len(data) > MAX_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large. Max {MAX_SIZE_MB}MB")

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else "jpg"
    filename = f"{uuid.uuid4()}.{ext}"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{SUPABASE_URL}/storage/v1/object/{BUCKET}/{filename}",
                headers={
                    "apikey": SUPABASE_SERVICE_KEY,
                    "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
                    "Content-Type": file.content_type,
                    "x-upsert": "false",
                },
                content=data,
            )

        if not resp.is_success:
            logger.error("Storage upload failed: %s %s", resp.status_code, resp.text)
            raise HTTPException(status_code=502, detail=UPSTREAM_ERROR_DETAIL)

        public_url = f"{SUPABASE_URL}/storage/v1/object/public/{BUCKET}/{filename}"
        logger.info("Uploaded media: %s (%d bytes)", filename, len(data))
        return {"url": public_url, "filename": filename, "size": len(data)}

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Media upload error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)
