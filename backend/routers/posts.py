"""Posts router — CRUD for scheduled posts via Supabase REST API."""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

# Reuse the trusted-backend helpers already defined for api_keys:
#   _service_headers() — service_role headers that legitimately bypass RLS
#   _get_user_id()     — resolve the owner's UUID from the caller's JWT
from routers.api_keys import _get_user_id, _service_headers
from services.media_urls import is_own_media_url
# Правило для slug живёт в провайдере: валидация на входе в API и валидация
# при публикации должны быть одной и той же, иначе они разъедутся.
from services.providers.blog import SLUG_RE as BLOG_SLUG_RE
from services.dzen_meta import DzenMetaError, normalize_dzen_meta

from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")

# A post can only be edited / rescheduled / deleted / returned-to-draft while it
# is still queued. Once the scheduler claims it (publishing) or it has been sent
# (published) or is mid-retry, user-facing mutations are rejected with 409.
EDITABLE_STATUSES = {"draft", "scheduled"}

# `failed` is terminal for the scheduler, but not for the human: the text is
# still an asset. Two exits exist — back to draft (the post didn't go out, the
# content is alive, the schedule/retry state is wiped) or to the archive (the
# content is stale, hide it from the queue but keep the row for history).
# `archived` is also revertible to draft; that's the only way out of it —
# the scheduler never claims an archived post, so re-publishing means
# draft → scheduled again, never a retry.
DRAFTABLE_STATUSES = EDITABLE_STATUSES | {"failed", "archived"}
ARCHIVABLE_STATUSES = {"failed", "draft"}
ARCHIVED = "archived"
# Page size for /stats; must not exceed PostgREST's db-max-rows (1000).
STATS_PAGE = 1000
# Which timestamp a bulk-archive cut-off compares against, per status.
BULK_CUTOFF_COLUMN = {"failed": "scheduled_at", "draft": "created_at"}

# Each attachment is a separate Telegram message; a handful is a follow-up
# file, a hundred is a flood the channel would rate-limit us for.
MAX_ATTACHMENTS = 5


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


def _require_instagram_image(platform: Optional[str], status: Optional[str], image_url: Optional[str]) -> None:
    """Reject scheduling a text-only Instagram post (400).

    Instagram's Graph API has no text-only post type — services/providers/
    instagram.py's publish() already raises on a missing image_url, but only
    once the scheduler claims the post, which previously meant ~65 minutes of
    pointless retries (3 attempts) before it landed on a terminal "failed"
    status. Catching it here, at the API boundary, means it's rejected the
    moment someone tries to schedule it instead of after the slot has passed.
    Draft posts are exempt — a draft is a work in progress and may not have
    an image yet. Re-validates the full merged state on every PATCH (not just
    the fields being changed), so an unrelated edit (e.g. a content typo fix)
    on a pre-existing invalid row also surfaces this — hence the message
    talks about staying scheduled rather than the specific edit that was made.
    """
    if platform == "instagram" and status == "scheduled" and not image_url:
        raise HTTPException(
            status_code=400,
            detail="Instagram posts need an image to stay scheduled — generate or attach one",
        )


def _require_blog_meta(platform: Optional[str], status: Optional[str], blog_meta: Optional[Dict[str, Any]]) -> None:
    """Отклонить постановку статьи в расписание без title/slug (400).

    Тот же приём, что и с картинкой для Instagram: BlogProvider всё равно
    откажется публиковать такой пост, но только когда шедулер до него дойдёт —
    то есть после трёх ретраев и уже пропущенного слота. Здесь это видно сразу.
    Черновики не трогаем: черновик на то и черновик, что ещё не дописан.
    """
    if platform != "blog" or status != "scheduled":
        return
    meta = blog_meta or {}
    missing = [field for field in ("title", "slug") if not (meta.get(field) or "").strip()]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Статью нельзя поставить в расписание без полей: {', '.join(missing)}. "
                "Они задаются в blog_meta"
            ),
        )
    slug = meta["slug"].strip().lower()
    if not BLOG_SLUG_RE.match(slug):
        raise HTTPException(
            status_code=400,
            detail=f"Slug {slug!r} не годится для URL: латиница в нижнем регистре, цифры и дефисы",
        )


def _require_dzen_meta(
    platform: Optional[str],
    status: Optional[str],
    dzen_meta: Optional[Dict[str, Any]],
    content: Optional[str],
    image_url: Optional[str],
) -> None:
    """Отклонить постановку в расписание поста для Дзена с негодным dzen_meta (400).

    Та же normalize_dzen_meta, что вызывает DzenProvider при публикации, —
    иначе пост прошёл бы API и упал в шедулере после пропущенного слота.
    Черновики не проверяем, как и у блога.
    """
    if platform != "dzen" or status != "scheduled":
        return
    try:
        normalize_dzen_meta(dzen_meta, content, image_url)
    except DzenMetaError as e:
        raise HTTPException(status_code=400, detail=f"Пост для Дзена не готов: {e}")


def _require_valid_attachments(platform: Optional[str], attachments: Optional[List[Any]]) -> None:
    """Reject attachments the publisher cannot actually send (400).

    Only Telegram has a sendDocument-style API here; every other provider
    silently ignores the field, so accepting a file for e.g. LinkedIn would
    promise something the post never delivers. Also enforces the item shape,
    since the URL is later fetched and re-uploaded by the provider.
    """
    if not attachments:
        return
    if platform != "telegram":
        raise HTTPException(
            status_code=400,
            detail=f"Attachments are only supported for Telegram posts, not '{platform}'",
        )
    if len(attachments) > MAX_ATTACHMENTS:
        raise HTTPException(status_code=400, detail=f"At most {MAX_ATTACHMENTS} attachments per post")
    for item in attachments:
        if not isinstance(item, dict) or not is_own_media_url(item.get("url")):
            raise HTTPException(
                status_code=400,
                detail="Each attachment must be an object whose 'url' came from /api/media/upload-document",
            )


class PostCreate(BaseModel):
    content: str
    platform: str
    account_id: Optional[str] = None
    scheduled_at: Optional[str] = None
    status: str = "draft"
    image_url: Optional[str] = None
    attachments: Optional[List[Dict[str, Any]]] = None
    utm_params: Optional[Dict[str, Any]] = None
    # Платформа blog: {title, slug, locale, excerpt, cover_url, seo,
    # translation_group, announce_account_ids, announce_lead}. У статьи есть
    # поля, которых в плоском content нет.
    blog_meta: Optional[Dict[str, Any]] = None
    # Платформа dzen: {format, title, cover_url, description, index, comments,
    # adult, draft, canonical_url} — см. services/dzen_meta.py.
    dzen_meta: Optional[Dict[str, Any]] = None


class PostUpdate(BaseModel):
    content: Optional[str] = None
    status: Optional[str] = None
    scheduled_at: Optional[str] = None
    platform: Optional[str] = None
    account_id: Optional[str] = None
    image_url: Optional[str] = None
    attachments: Optional[List[Dict[str, Any]]] = None
    utm_params: Optional[Dict[str, Any]] = None
    blog_meta: Optional[Dict[str, Any]] = None
    dzen_meta: Optional[Dict[str, Any]] = None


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
    else:
        # Archived posts are hidden from the default feed on purpose — they
        # are written off, not queued. Ask for them explicitly.
        params["status"] = f"neq.{ARCHIVED}"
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


async def _get_owned_post(post_id: str, user_id: str) -> Dict[str, Any]:
    """Fetch a post scoped to its owner, for status guards before a mutation.

    Reads under the service_role key but filters by user_id, so a missing row
    (wrong id *or* someone else's post) is an indistinguishable 404 — the
    desired no-leak behaviour.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/posts",
            headers=_service_headers(),
            params={"id": f"eq.{post_id}", "user_id": f"eq.{user_id}", "limit": "1"},
        )
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise HTTPException(status_code=404, detail="Post not found")
    return rows[0]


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
    _require_instagram_image(payload.get("platform"), payload.get("status"), payload.get("image_url"))
    _require_blog_meta(payload.get("platform"), payload.get("status"), payload.get("blog_meta"))
    _require_dzen_meta(
        payload.get("platform"),
        payload.get("status"),
        payload.get("dzen_meta"),
        payload.get("content"),
        payload.get("image_url"),
    )
    _require_valid_attachments(payload.get("platform"), payload.get("attachments"))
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


@router.get("/stats", response_model=Dict[str, Any])
async def post_stats(authorization: Optional[str] = Header(None)):
    """Queue counters for the caller's posts.

    `counts` is per status. `failed_by_account` breaks the failed pile down
    per account_id, so a single broken account (a VK wall that closed, an
    expired token) shows up as one loud number instead of being smeared
    across the total. Archived posts are reported under their own key and
    never inside `failed` — the point of archiving is that old write-offs
    stop masking new failures.
    """
    user_id = await _get_user_id(authorization)
    try:
        rows: List[Dict[str, Any]] = []
        async with httpx.AsyncClient() as client:
            # PostgREST silently caps one response at db-max-rows (1000 on
            # Supabase), which would turn a count into a wrong number with no
            # error — so page explicitly until a short page comes back.
            while True:
                start = len(rows)
                resp = await client.get(
                    f"{SUPABASE_URL}/rest/v1/posts",
                    headers={**_service_headers(), "Range": f"{start}-{start + STATS_PAGE - 1}"},
                    params={
                        "select": "status,account_id",
                        "user_id": f"eq.{user_id}",
                        "order": "id.asc",
                    },
                )
                resp.raise_for_status()
                page = resp.json()
                rows.extend(page)
                if len(page) < STATS_PAGE:
                    break
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error fetching post stats: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error fetching post stats: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)

    counts: Dict[str, int] = {}
    failed_by_account: Dict[str, int] = {}
    for row in rows:
        status = row.get("status") or "unknown"
        counts[status] = counts.get(status, 0) + 1
        if status == "failed":
            key = row.get("account_id") or "none"
            failed_by_account[key] = failed_by_account.get(key, 0) + 1
    return {
        "total": len(rows),
        "active": len(rows) - counts.get(ARCHIVED, 0),
        "counts": counts,
        "failed_by_account": failed_by_account,
    }


class BulkArchive(BaseModel):
    account_id: str
    # ISO timestamp. For failed posts the cut-off applies to scheduled_at
    # (the slot that died); for drafts to created_at — a draft usually has no
    # scheduled_at at all (revert-to-draft nulls it), and an `lt` filter never
    # matches NULL, so filtering drafts by slot would silently sweep nothing.
    before: str
    # Only failed posts by default — the use case is writing off the tail of
    # one broken account. Drafts can be swept too, but only when asked.
    status: str = "failed"


@router.post("/bulk-archive", response_model=Dict[str, Any])
async def bulk_archive(body: BulkArchive, authorization: Optional[str] = Header(None)):
    """Archive every post of one account with the given status scheduled
    before a cut-off. Returns the ids actually touched — the audit trail for
    a sweep that changes many rows at once.

    Deliberately narrow: one account, one status, one cut-off. There is no
    "archive everything failed" — writing content off is a human decision
    per account, not a housekeeping job.
    """
    user_id = await _get_user_id(authorization)
    if body.status not in ARCHIVABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Only {sorted(ARCHIVABLE_STATUSES)} posts can be archived, not '{body.status}'",
        )
    try:
        cutoff = datetime.fromisoformat(body.before.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid 'before' format")
    if cutoff.tzinfo is None:
        cutoff = cutoff.replace(tzinfo=timezone.utc)
    await _assert_account_owned(body.account_id, user_id)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "user_id": f"eq.{user_id}",
                    "account_id": f"eq.{body.account_id}",
                    "status": f"eq.{body.status}",
                    BULK_CUTOFF_COLUMN[body.status]: f"lt.{cutoff.isoformat()}",
                    "select": "id",
                },
                json={"status": ARCHIVED},
            )
        resp.raise_for_status()
        ids = [row["id"] for row in resp.json()]
        logger.info(
            "Bulk-archived %d %s post(s) of account %s before %s",
            len(ids), body.status, body.account_id, cutoff.isoformat(),
        )
        return {"archived": ids, "count": len(ids)}
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error bulk-archiving posts: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error bulk-archiving posts: %s", e)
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
            params={"id": f"eq.{post_id}", "user_id": f"eq.{user_id}", "select": "id,status", "limit": "1"},
        )
    owner_resp.raise_for_status()
    owner_rows = owner_resp.json()
    if not owner_rows:
        raise HTTPException(status_code=404, detail="Post not found")
    if owner_rows[0].get("status") == ARCHIVED:
        # The scheduler's claim excludes archived rows, so publish_post_now
        # would silently do nothing and echo the row back as a 200. Say no
        # out loud instead: archive → draft → schedule is the only way back.
        raise HTTPException(
            status_code=409,
            detail="Post is 'archived' and cannot be published — revert it to draft first",
        )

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
    # PATCH may only move a post between draft and scheduled. Every other
    # status has a dedicated endpoint with its own guards (/archive, /draft,
    # /publish) — a free-form status here would be a back door around them
    # (e.g. archiving a live scheduled post, or faking "published").
    if "status" in update_data and update_data["status"] not in EDITABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"status can only be set to {sorted(EDITABLE_STATUSES)} via PATCH; "
                   "use /archive, /draft or /publish",
        )
    if update_data.get("account_id"):
        await _assert_account_owned(update_data["account_id"], user_id)
    try:
        current = await _get_owned_post(post_id, user_id)
        if current.get("status") not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=409,
                detail=f"Post is '{current.get('status')}' and can no longer be edited",
            )
        if update_data.get("scheduled_at") is not None:
            _require_future(update_data["scheduled_at"])
        _require_instagram_image(
            update_data.get("platform", current.get("platform")),
            update_data.get("status", current.get("status")),
            update_data.get("image_url", current.get("image_url")),
        )
        _require_blog_meta(
            update_data.get("platform", current.get("platform")),
            update_data.get("status", current.get("status")),
            update_data.get("blog_meta", current.get("blog_meta")),
        )
        _require_dzen_meta(
            update_data.get("platform", current.get("platform")),
            update_data.get("status", current.get("status")),
            update_data.get("dzen_meta", current.get("dzen_meta")),
            update_data.get("content", current.get("content")),
            update_data.get("image_url", current.get("image_url")),
        )
        # Validate the merged state, not just the changed field: switching an
        # existing post's platform away from telegram has to surface its now
        # unsendable attachments, same as an edit that adds them.
        _require_valid_attachments(
            update_data.get("platform", current.get("platform")),
            update_data.get("attachments", current.get("attachments")),
        )

        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "id": f"eq.{post_id}",
                    "user_id": f"eq.{user_id}",
                    "status": f"in.({','.join(EDITABLE_STATUSES)})",
                },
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


@router.post("/{post_id}/draft", response_model=Dict[str, Any])
async def revert_to_draft(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    """Move a scheduled, failed or archived post back to draft.

    Unlike PATCH (exclude_none would drop a null), this explicitly nulls
    scheduled_at so the post leaves the calendar/queue. For a failed post it
    also wipes the retry bookkeeping (retry_count/next_retry_at/last_error):
    the text is coming back as a fresh draft, not as attempt four of a dead
    schedule. The status-conditional PATCH closes the race against a
    scheduler claim in between the guard read and the write.
    """
    user_id = await _get_user_id(authorization)
    try:
        current = await _get_owned_post(post_id, user_id)
        if current.get("status") not in DRAFTABLE_STATUSES:
            raise HTTPException(
                status_code=409,
                detail=f"Post is '{current.get('status')}' and cannot be reverted to draft",
            )
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "id": f"eq.{post_id}",
                    "user_id": f"eq.{user_id}",
                    "status": f"in.({','.join(sorted(DRAFTABLE_STATUSES))})",
                },
                json={
                    "status": "draft",
                    "scheduled_at": None,
                    "retry_count": 0,
                    "next_retry_at": None,
                    "last_error": None,
                },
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
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error reverting post to draft: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/{post_id}/archive", response_model=Dict[str, Any])
async def archive_post(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    """Write a failed or draft post off without deleting it.

    Only the status changes — scheduled_at, retry_count and last_error stay
    as the record of what happened. The scheduler never selects or claims
    archived rows; the default post feed hides them. Hard delete stays
    reserved for draft/scheduled: a failed post's text is an asset and
    deletion is irreversible, archiving is not (see /draft).
    """
    user_id = await _get_user_id(authorization)
    try:
        current = await _get_owned_post(post_id, user_id)
        if current.get("status") not in ARCHIVABLE_STATUSES:
            raise HTTPException(
                status_code=409,
                detail=f"Post is '{current.get('status')}' and cannot be archived",
            )
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "id": f"eq.{post_id}",
                    "user_id": f"eq.{user_id}",
                    "status": f"in.({','.join(sorted(ARCHIVABLE_STATUSES))})",
                },
                json={"status": ARCHIVED},
            )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            raise HTTPException(status_code=409, detail="Post changed state and can no longer be archived")
        return data[0]
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error archiving post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error archiving post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.delete("/{post_id}", status_code=204)
async def delete_post(
    post_id: str,
    authorization: Optional[str] = Header(None),
):
    user_id = await _get_user_id(authorization)
    try:
        current = await _get_owned_post(post_id, user_id)
        if current.get("status") not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=409,
                detail=f"Post is '{current.get('status')}' and can no longer be deleted",
            )
        # Status-conditional delete closes the TOCTOU window against the
        # scheduler's claim: if the poller flipped this post to 'publishing'
        # between the guard read and here, the delete matches zero rows and we
        # 409 instead of yanking a post out from under an in-flight publish.
        async with httpx.AsyncClient() as client:
            resp = await client.delete(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "id": f"eq.{post_id}",
                    "user_id": f"eq.{user_id}",
                    "status": f"in.({','.join(EDITABLE_STATUSES)})",
                },
            )
        resp.raise_for_status()
        if not resp.json():
            raise HTTPException(
                status_code=409,
                detail="Post is being published and can no longer be deleted",
            )
    except HTTPException:
        raise
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error deleting post: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error deleting post: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)
