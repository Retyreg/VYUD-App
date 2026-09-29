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
from services.media_urls import MEDIA_BUCKET

from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)
router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
BUCKET = MEDIA_BUCKET

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
MAX_SIZE_MB = 10

# Documents are validated by extension, not by content_type: browsers report
# .md as "" or application/octet-stream depending on the OS, so a content_type
# allowlist would reject exactly the files this feature exists for. The stored
# content type is looked up here instead of trusted from the client.
DOCUMENT_TYPES = {
    "md": "text/markdown",
    "txt": "text/plain",
    "csv": "text/csv",
    "json": "application/json",
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ppt": "application/vnd.ms-powerpoint",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "zip": "application/zip",
}
# Telegram's ceiling for a bot uploading a document is 50MB; stay well under it
# so a post can never be blocked by a file the channel would refuse anyway.
MAX_DOCUMENT_SIZE_MB = 20


async def _store(data: bytes, filename: str, content_type: str) -> str:
    """PUT bytes into the public post-media bucket, return the public URL."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{SUPABASE_URL}/storage/v1/object/{BUCKET}/{filename}",
            headers={
                "apikey": SUPABASE_SERVICE_KEY,
                "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
                "Content-Type": content_type,
                "x-upsert": "false",
            },
            content=data,
        )

    if not resp.is_success:
        logger.error("Storage upload failed: %s %s", resp.status_code, resp.text)
        raise HTTPException(status_code=502, detail=UPSTREAM_ERROR_DETAIL)

    return f"{SUPABASE_URL}/storage/v1/object/public/{BUCKET}/{filename}"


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
        public_url = await _store(data, filename, file.content_type)
        logger.info("Uploaded media: %s (%d bytes)", filename, len(data))
        return {"url": public_url, "filename": filename, "size": len(data)}

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Media upload error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/upload-document")
async def upload_document(
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(None),
):
    """Upload a file to attach to a post (Telegram sendDocument).

    Kept separate from /upload rather than widening its allowlist: the image
    field must not start accepting .zip, and documents have their own size cap.
    Returns the *original* filename alongside the URL — that name is what the
    channel shows, so it has to survive the uuid-based storage key.
    """
    await _get_user_id(authorization)  # reject unauthenticated uploads

    original = (file.filename or "").strip()
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in DOCUMENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: .{ext or '?'}. Allowed: {', '.join(sorted(DOCUMENT_TYPES))}",
        )

    data = await file.read()
    if len(data) > MAX_DOCUMENT_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large. Max {MAX_DOCUMENT_SIZE_MB}MB")

    content_type = DOCUMENT_TYPES[ext]
    stored_name = f"{uuid.uuid4()}.{ext}"

    try:
        public_url = await _store(data, stored_name, content_type)
        logger.info("Uploaded document: %s as %s (%d bytes)", original, stored_name, len(data))
        return {"url": public_url, "filename": original, "size": len(data)}

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Document upload error: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)
