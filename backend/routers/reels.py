"""Reels Studio router — job CRUD, signed uploads, render control, to-post.

HTTP handlers stay fast: the heavy transcribe/render work happens in the
standalone worker (backend/reels_worker.py). This router only moves job rows
between statuses and signs Storage URLs.

Reads/updates go through PostgREST with the caller's JWT so RLS scopes rows
to the owner (same pattern as routers/posts.py). Storage signing needs the
service key.
"""

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from routers.api_keys import _get_user_id
from services.reels import storage
from services.reels.theme import DEFAULT_THEME, PRESET_LABELS, PRESETS

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

ALLOWED_VIDEO_TYPES = {
    "video/mp4": "mp4",
    "video/quicktime": "mov",
    "video/webm": "webm",
    "video/x-matroska": "mkv",
}
MAX_SOURCE_MB = int(os.getenv("REELS_MAX_SOURCE_MB", "500"))
ALLOWED_AUDIO_TYPES = {"audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/wav": "wav"}

# A render can be (re)queued from any settled state, never from an in-flight one.
RENDERABLE_STATUSES = {"range", "done", "failed"}


def _headers(token: Optional[str]) -> Dict[str, str]:
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {token or SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


def _token(authorization: Optional[str]) -> Optional[str]:
    return authorization.replace("Bearer ", "") if authorization else None


def _supabase_error(resp: httpx.Response, what: str) -> HTTPException:
    """Превратить ответ PostgREST в осмысленный HTTP-статус.

    Раньше здесь стоял голый resp.raise_for_status(): httpx.HTTPStatusError
    никто не ловил, и любая ошибка Supabase выходила наружу как 500. Протухший
    токен давал 500 вместо 401, а мусор в пути — 500 вместо 404.

    Текст ответа PostgREST наружу не отдаём (там детали схемы) — только в лог;
    тот же приём уже используется в create_upload ниже.
    """
    if resp.status_code in (401, 403):
        return HTTPException(status_code=401, detail="Not authenticated")
    logger.error("Supabase error (%s): %s %s", what, resp.status_code, resp.text)
    return HTTPException(status_code=502, detail=f"Could not {what}")


def _validate_job_id(job_id: str) -> None:
    """reel_jobs.id — колонка uuid. Значение не-uuid PostgREST отвергает 400-м
    ('invalid input syntax for type uuid'), что раньше превращалось в 500.
    Такой job_id существовать не может, поэтому честный ответ — 404.

    Сюда же попадает GET /api/reels/jobs: такого эндпоинта нет, путь матчится
    на /{job_id}, и до этой проверки он стабильно отдавал 500.
    """
    try:
        uuid.UUID(job_id)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status_code=404, detail="Reel job not found")


async def _get_owned_job(job_id: str, token: Optional[str]) -> Dict[str, Any]:
    """Fetch under the caller's JWT — RLS returns nothing for foreign rows,
    so not-found and not-yours are indistinguishable (no ownership leak)."""
    _validate_job_id(job_id)
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/reel_jobs",
            headers=_headers(token),
            params={"id": f"eq.{job_id}"},
        )
    if not resp.is_success:
        raise _supabase_error(resp, "load reel job")
    rows = resp.json()
    if not rows:
        raise HTTPException(status_code=404, detail="Reel job not found")
    return rows[0]


async def _patch_job(
    job_id: str,
    token: Optional[str],
    fields: Dict[str, Any],
    require_status: Optional[List[str]] = None,
) -> Dict[str, Any]:
    _validate_job_id(job_id)
    params: Dict[str, str] = {"id": f"eq.{job_id}"}
    if require_status:
        params["status"] = f"in.({','.join(require_status)})"
    fields = {**fields, "updated_at": datetime.now(timezone.utc).isoformat()}
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.patch(
            f"{SUPABASE_URL}/rest/v1/reel_jobs",
            headers=_headers(token),
            params=params,
            json=fields,
        )
    if not resp.is_success:
        raise _supabase_error(resp, "update reel job")
    rows = resp.json()
    if not rows:
        raise HTTPException(
            status_code=409,
            detail="Job is busy (transcribing/rendering) — try again when it settles",
        )
    return rows[0]


class UploadRequest(BaseModel):
    filename: str
    content_type: str
    size_bytes: int = Field(gt=0)
    source_type: str = Field(pattern="^(screen_recording|long_video)$")


@router.post("/upload")
async def create_upload(body: UploadRequest, authorization: Optional[str] = Header(None)):
    """Create a job + signed Storage URL; the browser uploads directly."""
    user_id = await _get_user_id(authorization)

    if body.content_type not in ALLOWED_VIDEO_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video type: {body.content_type}. Allowed: mp4, mov, webm, mkv",
        )
    if body.size_bytes > MAX_SOURCE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large. Max {MAX_SOURCE_MB}MB")

    job_id = str(uuid.uuid4())
    key = storage.object_key(user_id, job_id, f"source.{ALLOWED_VIDEO_TYPES[body.content_type]}")

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{SUPABASE_URL}/rest/v1/reel_jobs",
            headers=_headers(_token(authorization)),
            json={
                "id": job_id,
                "user_id": user_id,
                "source_type": body.source_type,
                "source_url": key,
                "status": "created",
            },
        )
    if not resp.is_success:
        logger.error("reel_jobs insert failed: %s %s", resp.status_code, resp.text)
        raise HTTPException(status_code=502, detail="Could not create reel job")

    try:
        signed = await storage.create_signed_upload_url(key)
    except Exception as e:
        logger.error("Signed upload URL failed for %s: %s", key, e)
        raise HTTPException(status_code=502, detail="Could not sign upload URL")

    return {"job_id": job_id, "upload_url": signed["upload_url"], "storage_path": key}


@router.post("/{job_id}/ingest")
async def confirm_upload(job_id: str, authorization: Optional[str] = Header(None)):
    """Client finished the direct upload — verify the object and queue the job."""
    token = _token(authorization)
    job = await _get_owned_job(job_id, token)
    if job["status"] not in ("created", "uploaded"):
        raise HTTPException(status_code=409, detail=f"Job is already '{job['status']}'")

    # Check the REAL uploaded object: the size declared to /upload is
    # client-controlled, and the bytes went browser -> Storage directly.
    info = await storage.object_info(job["source_url"])
    if not info["exists"]:
        raise HTTPException(status_code=400, detail="Source file not found in storage")
    if info["size"] is not None and info["size"] > MAX_SOURCE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large. Max {MAX_SOURCE_MB}MB")

    return await _patch_job(job_id, token, {"status": "uploaded", "error": None},
                            require_status=["created", "uploaded"])


def _with_source_url(job: Dict[str, Any]) -> Dict[str, Any]:
    """The row stores a Storage key; the player needs the public URL."""
    return {**job, "source_public_url": storage.public_url(job["source_url"])}


@router.get("/presets")
async def list_presets():
    """Caption theme presets for the UI picker. Registered before /{job_id}
    so 'presets' is not captured as a job id. Public metadata — no auth."""
    return [
        {
            "id": preset_id,
            "labels": PRESET_LABELS.get(preset_id, {"ru": preset_id, "en": preset_id}),
            "theme": {**DEFAULT_THEME, **preset},
        }
        for preset_id, preset in PRESETS.items()
    ]


@router.get("/", response_model=List[Dict[str, Any]])
async def list_jobs(authorization: Optional[str] = Header(None)):
    await _get_user_id(authorization)
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/reel_jobs",
            headers=_headers(_token(authorization)),
            params={"order": "created_at.desc", "limit": "50"},
        )
    if not resp.is_success:
        raise _supabase_error(resp, "list reel jobs")
    return [_with_source_url(j) for j in resp.json()]


@router.get("/{job_id}")
async def get_job(job_id: str, authorization: Optional[str] = Header(None)):
    # Проверяем токен явно, как в list_jobs. Без этого _headers() подставлял
    # анонимный ключ: RLS чужие строки всё равно не отдаёт, но анонимный
    # запрос получал 404 «не найдено» вместо честного 401.
    await _get_user_id(authorization)
    return _with_source_url(await _get_owned_job(job_id, _token(authorization)))


class ConfigureRequest(BaseModel):
    trim_start_sec: Optional[float] = Field(default=None, ge=0)
    trim_end_sec: Optional[float] = Field(default=None, gt=0)
    hook_text: Optional[str] = Field(default=None, max_length=200)
    layout: Optional[str] = Field(default=None, pattern="^(crop|blur_pad)$")
    caption_theme: Optional[Dict[str, Any]] = None
    music_url: Optional[str] = None


def _validate_music_key(music_url: str, user_id: str) -> None:
    """music_url is a Storage key the worker downloads with the SERVICE key
    (bypasses RLS) — restrict it to the caller's own reels/ namespace so it
    can't be pointed at another user's objects."""
    if ".." in music_url or not music_url.startswith(f"reels/{user_id}/"):
        raise HTTPException(
            status_code=400,
            detail="music_url must be a storage key inside your reels/ folder",
        )


@router.post("/{job_id}/configure")
async def configure_and_render(
    job_id: str,
    body: ConfigureRequest,
    authorization: Optional[str] = Header(None),
):
    """Store trim/hook/layout/theme and (re)queue the render."""
    token = _token(authorization)
    job = await _get_owned_job(job_id, token)
    if job["status"] not in RENDERABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Job is '{job['status']}' — configure is allowed after transcription",
        )

    if (
        body.trim_start_sec is not None
        and body.trim_end_sec is not None
        and body.trim_end_sec <= body.trim_start_sec
    ):
        raise HTTPException(status_code=400, detail="trim_end_sec must be after trim_start_sec")
    if body.music_url:
        _validate_music_key(body.music_url, job["user_id"])

    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    fields.update({"status": "render_queued", "error": None})
    return await _patch_job(job_id, token, fields, require_status=list(RENDERABLE_STATUSES))


@router.post("/{job_id}/render")
async def rerender(job_id: str, authorization: Optional[str] = Header(None)):
    """Force a (re)render with the job's stored settings."""
    token = _token(authorization)
    job = await _get_owned_job(job_id, token)
    if job["status"] not in RENDERABLE_STATUSES:
        raise HTTPException(status_code=409, detail=f"Job is '{job['status']}' — cannot render now")
    return await _patch_job(
        job_id, token,
        {"status": "render_queued", "error": None},
        require_status=list(RENDERABLE_STATUSES),
    )


class ToPostRequest(BaseModel):
    content: Optional[str] = None
    platform: str = "telegram"
    account_id: Optional[str] = None
    scheduled_at: Optional[str] = None


@router.post("/{job_id}/to-post")
async def to_post(
    job_id: str,
    body: ToPostRequest,
    authorization: Optional[str] = Header(None),
):
    """Dogfooding loop: attach the rendered MP4 to a new draft post.

    Reuses the existing media-to-post mechanism — the video's public URL goes
    into posts.image_url, exactly like an uploaded image. The Telegram
    provider detects video URLs and sends them via sendVideo.
    """
    user_id = await _get_user_id(authorization)
    token = _token(authorization)
    job = await _get_owned_job(job_id, token)
    if job["status"] != "done" or not job.get("output_url"):
        raise HTTPException(status_code=409, detail="Reel is not rendered yet")

    # Same guards as posts.py::create_post — a reel must never be attached to
    # (and later auto-published through) someone else's account.
    from routers.posts import _assert_account_owned, _require_future

    # An account-less post falls back to the env bot/channel at publish time —
    # empty in prod, so publishing fails with a cryptic Telegram 400. Require
    # an explicit channel choice.
    if not body.account_id:
        raise HTTPException(status_code=400, detail="account_id is required — choose a channel")
    await _assert_account_owned(body.account_id, user_id)
    if body.scheduled_at:
        _require_future(body.scheduled_at)

    post_payload: Dict[str, Any] = {
        "user_id": user_id,
        "content": body.content or job.get("hook_text") or "",
        "platform": body.platform,
        "status": "scheduled" if body.scheduled_at else "draft",
        "image_url": job["output_url"],
    }
    post_payload["account_id"] = body.account_id
    if body.scheduled_at:
        post_payload["scheduled_at"] = body.scheduled_at

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{SUPABASE_URL}/rest/v1/posts",
            headers=_headers(token),
            json=post_payload,
        )
    if not resp.is_success:
        logger.error("to-post insert failed: %s %s", resp.status_code, resp.text)
        raise HTTPException(status_code=502, detail="Could not create post")
    post = resp.json()[0]

    await _patch_job(job_id, token, {"post_id": post["id"]})
    return {"post_id": post["id"], "status": post["status"]}
