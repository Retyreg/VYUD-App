"""APScheduler-based auto-posting service with retry state machine.

Post lifecycle:
  scheduled → publishing → published
                        ↓
                      failed (retry_count < MAX_RETRIES)
                        ↓
                      retrying → publishing → published
                                           ↓
                                         failed (retry_count >= MAX_RETRIES, terminal)

Terminal for the scheduler is not terminal for the user: routers/posts.py
lets a failed post go back to draft (retry state wiped) or to `archived`
(written off, row kept). Neither poller nor _claim_post ever touch an
archived post — the only way to publish it again is draft → scheduled.
"""

import logging
import os
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Optional

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from services.encryption import decrypt_or_plaintext, encrypt
from services.providers import PartialPublishError, get_provider
from services import watermark

logger = logging.getLogger(__name__)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

MAX_RETRIES = 3
# Backoff delays in minutes: attempt 1 → 5m, attempt 2 → 15m, attempt 3 → 45m
RETRY_DELAYS = [5, 15, 45]

# Every Supabase REST call in the scheduler must be bounded — an unbounded await
# in the APScheduler coroutine is exactly what can hang the event loop (a failure
# mode this service has hit before). Connect fast, allow slower reads.
_DB_TIMEOUT = httpx.Timeout(20.0, connect=10.0)

# Posts left in 'publishing' longer than this are reconciled by the sweeper.
_PUBLISHING_STUCK_MINUTES = 15

_scheduler: Optional[AsyncIOScheduler] = None


def _service_headers() -> Dict[str, str]:
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


async def _fetch_account(account_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_service_headers(),
            params={"id": f"eq.{account_id}"},
        )
    resp.raise_for_status()
    rows = resp.json()
    return rows[0] if rows else {}


async def _update_account(account_id: str, data: Dict[str, Any]) -> bool:
    """Returns whether the write actually succeeded — callers that persist a
    one-shot value (e.g. a rotated refresh_token) need to know, not just fire
    and forget."""
    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                params={"id": f"eq.{account_id}"},
                json=data,
            )
        if not resp.is_success:
            logger.error("Update account %s -> %s: %s", account_id, resp.status_code, resp.text[:300])
        return resp.is_success
    except Exception as e:
        logger.error("Failed to update account %s: %s", account_id, e)
        return False


async def _ensure_fresh_linkedin_token(account: Dict[str, Any]) -> Dict[str, Any]:
    """Refresh a LinkedIn access token that is expired or about to expire.

    LinkedIn access tokens last ~60 days; with a stored refresh token we renew
    them automatically (and persist the new token) so posting never silently
    dies. No-op for other platforms or when no refresh token is stored.
    """
    if account.get("platform") != "linkedin":
        return account
    refresh_token = decrypt_or_plaintext(account.get("refresh_token"))
    if not refresh_token:
        return account

    expires_at = account.get("token_expires_at")
    needs_refresh = True
    if expires_at:
        try:
            exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            needs_refresh = exp <= datetime.now(timezone.utc) + timedelta(days=1)
        except ValueError:
            needs_refresh = True
    if not needs_refresh:
        return account

    try:
        from services import linkedin_oauth

        tokens = await linkedin_oauth.refresh_access_token(refresh_token)
        now = datetime.now(timezone.utc)
        updates: Dict[str, Any] = {"token": encrypt(tokens["access_token"])}
        if tokens.get("expires_in"):
            updates["token_expires_at"] = (
                now + timedelta(seconds=int(tokens["expires_in"]))
            ).isoformat()
            # New expiry window → allow a fresh expiry alert later.
            updates["expiry_alerted_at"] = None
        # LinkedIn may rotate the refresh token on use.
        if tokens.get("refresh_token"):
            updates["refresh_token"] = encrypt(tokens["refresh_token"])
        await _update_account(account["id"], updates)
        logger.info("Refreshed LinkedIn token for account %s", account.get("id"))
        return {**account, **updates}
    except Exception as e:
        logger.warning("LinkedIn token refresh failed for %s: %s", account.get("id"), e)
        return account


# Refresh an X token once it is within this many minutes of expiry. X access
# tokens live only ~2h (vs LinkedIn's ~60 days), so this window has to be
# short relative to the token lifetime, not the 1-day one LinkedIn uses.
_X_REFRESH_WINDOW_MINUTES = 10


async def _ensure_fresh_x_token(account: Dict[str, Any]) -> Dict[str, Any]:
    """Refresh an X access token that is expired or about to expire.

    X rotates the refresh token on every use — the new one MUST be persisted
    each time, or the account is bricked after the old refresh_token is
    consumed. No-op for other platforms or when no refresh token is stored
    (e.g. a manually-pasted token with no OAuth refresh available).
    """
    if account.get("platform") != "x":
        return account
    refresh_token = decrypt_or_plaintext(account.get("refresh_token"))
    if not refresh_token:
        return account

    expires_at = account.get("token_expires_at")
    needs_refresh = True
    if expires_at:
        try:
            exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            needs_refresh = exp <= datetime.now(timezone.utc) + timedelta(
                minutes=_X_REFRESH_WINDOW_MINUTES
            )
        except ValueError:
            needs_refresh = True
    if not needs_refresh:
        return account

    try:
        from services import x_oauth

        tokens = await x_oauth.refresh_access_token(refresh_token)
        now = datetime.now(timezone.utc)
        updates: Dict[str, Any] = {"token": encrypt(tokens["access_token"])}
        if tokens.get("expires_in"):
            updates["token_expires_at"] = (
                now + timedelta(seconds=int(tokens["expires_in"]))
            ).isoformat()
            updates["expiry_alerted_at"] = None
        # X always rotates the refresh token on use — persist it or the next
        # refresh attempt fails with an already-consumed token.
        if tokens.get("refresh_token"):
            updates["refresh_token"] = encrypt(tokens["refresh_token"])

        # X has just invalidated the OLD refresh_token server-side, so losing
        # this write bricks auto-refresh for the account until it's manually
        # reconnected. One immediate retry before giving up — cheap insurance
        # against a single transient Supabase blip.
        persisted = await _update_account(account["id"], updates)
        if not persisted:
            persisted = await _update_account(account["id"], updates)
        if not persisted:
            logger.error(
                "X token refresh for account %s succeeded but FAILED TO PERSIST "
                "after retry — the rotated refresh_token is now lost, so this "
                "account's auto-refresh is broken until the user reconnects it",
                account.get("id"),
            )
            return account

        logger.info("Refreshed X token for account %s", account.get("id"))
        return {**account, **updates}
    except Exception as e:
        logger.warning("X token refresh failed for %s: %s", account.get("id"), e)
        return account


# Refresh an OK (Odnoklassniki) token once it is within this many minutes of
# expiry. OK access tokens live only ~30 minutes — shorter even than X's ~2h —
# so this window has to be proportionally tighter than _X_REFRESH_WINDOW_MINUTES.
_OK_REFRESH_WINDOW_MINUTES = 5


async def _ensure_fresh_ok_token(account: Dict[str, Any]) -> Dict[str, Any]:
    """Refresh an OK access token that is expired or about to expire.

    OK access tokens live ~30 minutes, so refresh happens on nearly every
    publish. OK's token.do refresh response is not documented to guarantee
    whether it rotates the refresh_token (unlike X, which documents rotation
    explicitly) — be defensive and persist one if it comes back. No-op for
    other platforms or when no refresh token is stored (e.g. a manually-pasted
    token with no OAuth refresh available).
    """
    if account.get("platform") != "ok":
        return account
    refresh_token = decrypt_or_plaintext(account.get("refresh_token"))
    if not refresh_token:
        return account

    expires_at = account.get("token_expires_at")
    needs_refresh = True
    if expires_at:
        try:
            exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            needs_refresh = exp <= datetime.now(timezone.utc) + timedelta(
                minutes=_OK_REFRESH_WINDOW_MINUTES
            )
        except ValueError:
            needs_refresh = True
    if not needs_refresh:
        return account

    try:
        from services import ok_oauth

        tokens = await ok_oauth.refresh_access_token(refresh_token)
        now = datetime.now(timezone.utc)
        updates: Dict[str, Any] = {"token": encrypt(tokens["access_token"])}
        if tokens.get("expires_in"):
            updates["token_expires_at"] = (
                now + timedelta(seconds=int(tokens["expires_in"]))
            ).isoformat()
            updates["expiry_alerted_at"] = None
        # If OK's response includes a refresh_token, treat it as authoritative
        # (rotation is undocumented, so assume it may rotate) — persist it or
        # the next refresh attempt fails with an already-consumed token.
        if tokens.get("refresh_token"):
            updates["refresh_token"] = encrypt(tokens["refresh_token"])

        # Same retry-persist-once insurance as X: losing a rotated
        # refresh_token here bricks auto-refresh for the account until it's
        # manually reconnected.
        persisted = await _update_account(account["id"], updates)
        if not persisted:
            persisted = await _update_account(account["id"], updates)
        if not persisted:
            logger.error(
                "OK token refresh for account %s succeeded but FAILED TO PERSIST "
                "after retry — the rotated refresh_token is now lost, so this "
                "account's auto-refresh is broken until the user reconnects it",
                account.get("id"),
            )
            return account

        logger.info("Refreshed OK token for account %s", account.get("id"))
        return {**account, **updates}
    except Exception as e:
        logger.warning("OK token refresh failed for %s: %s", account.get("id"), e)
        return account


# Refresh an Instagram token once it is within this many days of expiry.
_INSTAGRAM_REFRESH_WINDOW_DAYS = 10


async def _ensure_fresh_instagram_token(account: Dict[str, Any]) -> Dict[str, Any]:
    """Refresh an Instagram long-lived token nearing (or of unknown) expiry.

    Instagram tokens last ~60 days and refresh in place (no separate refresh
    token), so we renew when within the refresh window, or once when the expiry
    is unknown to learn the real value. No-op when expiry is still far off.
    """
    if account.get("platform") != "instagram":
        return account
    token = decrypt_or_plaintext(account.get("token"))
    if not token:
        return account

    expires_at = account.get("token_expires_at")
    now = datetime.now(timezone.utc)
    if not expires_at:
        # Unknown expiry (older accounts) — refresh once to learn the real
        # value from the API instead of guessing.
        needs_refresh = True
    else:
        try:
            exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            needs_refresh = exp <= now + timedelta(days=_INSTAGRAM_REFRESH_WINDOW_DAYS)
        except ValueError:
            needs_refresh = True
    if not needs_refresh:
        return account

    try:
        from services.providers.instagram import refresh_instagram_token

        tokens = await refresh_instagram_token(token)
        updates: Dict[str, Any] = {"token": encrypt(tokens["access_token"])}
        if tokens.get("expires_in"):
            updates["token_expires_at"] = (
                now + timedelta(seconds=int(tokens["expires_in"]))
            ).isoformat()
            updates["expiry_alerted_at"] = None
        await _update_account(account["id"], updates)
        logger.info("Refreshed Instagram token for account %s", account.get("id"))
        return {**account, **updates}
    except Exception as e:
        logger.warning("Instagram token refresh failed for %s: %s", account.get("id"), e)
        return account


async def _ensure_fresh_token(account: Dict[str, Any]) -> Dict[str, Any]:
    """Renew an expiring token for platforms that support it, before publishing."""
    platform = account.get("platform")
    if platform == "linkedin":
        return await _ensure_fresh_linkedin_token(account)
    if platform == "instagram":
        return await _ensure_fresh_instagram_token(account)
    if platform == "x":
        return await _ensure_fresh_x_token(account)
    if platform == "ok":
        return await _ensure_fresh_ok_token(account)
    return account


async def _claim_post(post_id: str) -> bool:
    """Atomically transition a post to 'publishing' iff it's claimable.

    A conditional PATCH (status in draft/scheduled/retrying/failed) acts as a
    compare-and-set lock. Returns True only if THIS caller won the claim; if an
    overlapping scheduler tick or a concurrent manual "publish now" already
    flipped it to 'publishing'/'published', the PATCH matches zero rows and we
    skip — the guard against double-posting to a live channel.
    """
    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                # _service_headers already sets Prefer: return=representation, so
                # the body echoes the rows actually updated.
                headers=_service_headers(),
                params={
                    "id": f"eq.{post_id}",
                    "status": "in.(draft,scheduled,retrying,failed)",
                },
                # Stamp updated_at so the stuck-publishing sweeper measures time
                # since the claim, not since some unrelated earlier edit.
                json={
                    "status": "publishing",
                    "last_error": None,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        if resp.is_success:
            return bool(resp.json())
        logger.warning("Claim PATCH for post %s -> %s: %s", post_id, resp.status_code, resp.text[:200])
        return False
    except Exception as e:
        logger.error("Failed to claim post %s: %s", post_id, e)
        return False


async def _update_post(post_id: str, data: Dict[str, Any]) -> None:
    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            await client.patch(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={"id": f"eq.{post_id}"},
                json=data,
            )
    except Exception as e:
        logger.error("Failed to update post %s: %s", post_id, e)


async def _publish_post(post: Dict[str, Any]) -> None:
    platform = post.get("platform", "")
    content = post.get("content", "")
    post_id = post.get("id")
    account_id = post.get("account_id")
    image_url = post.get("image_url")
    attachments = post.get("attachments")
    retry_count = post.get("retry_count", 0)

    logger.info("Publishing post id=%s platform=%s attempt=%d", post_id, platform, retry_count + 1)

    # Atomically claim the post (draft/scheduled/retrying/failed -> publishing).
    # If an overlapping scheduler tick or a concurrent manual publish already
    # claimed it, skip — this is the guard against double-posting to a channel.
    if not await _claim_post(post_id):
        logger.info("Post %s already claimed or published — skipping", post_id)
        return

    account: Dict[str, Any] = {}
    if account_id:
        try:
            account = await _fetch_account(account_id)
            # Renew an expiring token (LinkedIn/Instagram/X) before posting.
            account = await _ensure_fresh_token(account)
        except Exception as e:
            # A Supabase read hiccup here isn't a platform-level denial — don't
            # let a transient DB timeout masquerade as a bad/revoked VK-etc
            # credential on the account's health status.
            logger.error("Failed to fetch account %s: %s", account_id, e)
            await _handle_failure(post_id, retry_count, str(e))
            return

    try:
        # Пост передаётся целиком: платформе blog нужны title/slug/locale из
        # blog_meta, которых в плоском content нет. Остальные провайдеры его
        # игнорируют — см. SocialProvider.from_account.
        provider = get_provider(platform, account, post)
        # Водяная метка бесплатного тарифа: применяется ОДИН раз перед
        # публикацией и только для текстовых платформ (instagram — медиа,
        # blog/ok — вне списка, см. services/watermark.py). Идемпотентно:
        # если метка уже в тексте (пост ушёл в ретрай с ней), повторно она
        # не добавляется; платный тариф (pro/business или купленный пак)
        # и сбой чтения биллинга публикуют текст без метки.
        if platform in watermark.WATERMARK_PLATFORMS:
            content = await watermark._apply_watermark(post.get("user_id"), content)
        result = await provider.publish(content, image_url)
        await _update_post(post_id, {
            "status": "published",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "platform_post_id": result.platform_post_id,
            "retry_count": retry_count,
            "next_retry_at": None,
        })
        logger.info("Post %s published (platform_post_id=%s)", post_id, result.platform_post_id)

        # Files go out only after 'published' is durable. Doing it the other way
        # round would leave a post that is already in the channel looking
        # unpublished if the process died mid-upload, and the stuck-publishing
        # sweeper would then hand it back as a candidate to publish again.
        # A failure here is about the files, never the post: record it in
        # last_error and leave the post published.
        if attachments:
            try:
                await provider.send_attachments(attachments, reply_to=result.platform_post_id)
            except Exception as e:
                logger.error("Post %s published but attachments failed: %s", post_id, e)
                await _update_post(post_id, {"last_error": f"Post published, but {e}"[:500]})
        # A real publish is the strongest possible health signal — stronger than
        # the read-only checks in accounts.check-all, which can't see a wall/API
        # write being silently blocked while reads keep succeeding (VK error 214
        # is exactly this: the group looks fine, only writes are denied).
        if account_id:
            await _mark_account_health(account_id, ok=True, error=None)

        # Анонсы — последними и только для впервые вышедшей статьи. Повторная
        # публикация (правка текста, ретрай после сбоя) не должна плодить
        # второй анонс про то же самое: BlogProvider сообщает в raw["created"],
        # была ли строка создана или обновлена.
        if platform == "blog" and (result.raw or {}).get("created"):
            await _create_blog_announcements(post, result)

        # Кросспостинг Telegram → Дзен: копия в дзен-аккаунты, которые слушают
        # этот канал. Сюда приходим один раз на пост — повторная публикация
        # опубликованного поста отсекается _claim_post, а от дублей при сбое
        # между записью и выходом страхует уникальный индекс копий.
        if platform == "telegram":
            from services.dzen_mirror import mirror_to_dzen

            await mirror_to_dzen(post)

    except PartialPublishError as e:
        # A multi-step publish (e.g. a thread) posted some of its content
        # before failing. NEVER route this through the normal retry path —
        # retrying re-reads the same content and posts from step one again,
        # duplicating whatever already went out. Mark it terminal-failed
        # immediately instead, keeping the partial result's id so what did
        # publish stays linked/visible rather than orphaned.
        logger.error("Post %s partially published, marking terminal-failed: %s", post_id, e)
        await _update_post(post_id, {
            "status": "failed",
            "platform_post_id": e.partial_result.platform_post_id,
            "retry_count": MAX_RETRIES,
            "next_retry_at": None,
            "last_error": str(e)[:500],
        })
        if account_id:
            await _mark_account_health(account_id, ok=False, error=str(e))

    except Exception as e:
        logger.error("Failed to publish post %s: %s", post_id, e)
        await _handle_failure(post_id, retry_count, str(e), account_id)


async def _create_blog_announcements(post: Dict[str, Any], result: Any) -> None:
    """Создать черновики анонсов вышедшей статьи. Никогда не бросает.

    Статья к этому моменту уже published и записана в БД. Провал анонсов — это
    ненаписанные черновики, а не непубликованная статья, и уронить из-за них
    попытку публикации значило бы отправить в ретрай то, что уже успешно
    вышло.
    """
    try:
        from services.blog_announce import create_announcement_drafts

        await create_announcement_drafts(post, (result.raw or {}).get("url", ""))
    except Exception as e:
        logger.error("Не удалось создать черновики анонсов для поста %s: %s", post.get("id"), e)


async def _mark_account_health(account_id: str, ok: bool, error: Optional[str]) -> None:
    """Persist the outcome of a real publish attempt onto the account row, in
    the same last_check_ok/last_check_error fields accounts.check-all writes.
    Best-effort: swallows its own errors so a health-write failure can never
    take down the post's own status transition, regardless of what
    _update_account does internally."""
    try:
        await _update_account(account_id, {
            "last_checked_at": datetime.now(timezone.utc).isoformat(),
            "last_check_ok": ok,
            "last_check_error": None if ok else (error or "")[:300],
        })
    except Exception as e:
        logger.warning("Failed to mark account %s health: %s", account_id, e)


async def _handle_failure(
    post_id: str, retry_count: int, reason: str, account_id: Optional[str] = None
) -> None:
    next_count = retry_count + 1

    # Keep the reason compact — it is surfaced verbatim in the UI.
    short_reason = (reason or "")[:500]

    if next_count >= MAX_RETRIES:
        logger.warning("Post %s exhausted %d retries — marking terminal failed", post_id, MAX_RETRIES)
        await _update_post(post_id, {
            "status": "failed",
            "retry_count": next_count,
            "next_retry_at": None,
            "last_error": short_reason,
        })
        # Surface the failure on the account immediately, on the first
        # attempt — not just once retries are exhausted. A VK/LinkedIn/etc
        # write can be denied for days while every read-only check keeps
        # reporting healthy. Written after the post's own status transition,
        # best-effort — see _mark_account_health.
        if account_id:
            await _mark_account_health(account_id, ok=False, error=short_reason)
        return

    delay_minutes = RETRY_DELAYS[retry_count] if retry_count < len(RETRY_DELAYS) else RETRY_DELAYS[-1]
    next_retry_at = (datetime.now(timezone.utc) + timedelta(minutes=delay_minutes)).isoformat()

    logger.info(
        "Post %s failed (attempt %d/%d), retrying in %d min at %s",
        post_id, next_count, MAX_RETRIES, delay_minutes, next_retry_at,
    )
    await _update_post(post_id, {
        "status": "retrying",
        "retry_count": next_count,
        "next_retry_at": next_retry_at,
        "last_error": short_reason,
    })
    if account_id:
        await _mark_account_health(account_id, ok=False, error=short_reason)


async def publish_post_now(post_id: str) -> Dict[str, Any]:
    """Publish a single post immediately, reusing the scheduler's pipeline.

    Fetches the post row under the service_role key, runs it through the same
    _publish_post() used by the scheduler (so UTM tagging and status
    transitions stay identical), then re-reads and returns the fresh row.

    Raises:
        ValueError: If no post exists with the given id.
    """
    async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/posts",
            headers=_service_headers(),
            params={"id": f"eq.{post_id}"},
        )
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise ValueError("Post not found")

    await _publish_post(rows[0])

    async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/posts",
            headers=_service_headers(),
            params={"id": f"eq.{post_id}", "select": "id,status,platform,platform_post_id"},
        )
    resp.raise_for_status()
    rows = resp.json()
    return rows[0] if rows else {}


async def check_and_publish_scheduled_posts() -> None:
    now = datetime.now(timezone.utc).isoformat()
    logger.debug("Checking scheduled/retrying posts at %s", now)

    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            # Fetch posts that are scheduled OR retrying and due
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "or": f"(status.eq.scheduled,and(status.eq.retrying,next_retry_at.lte.{now}))",
                    "scheduled_at": f"lte.{now}",
                    "order": "scheduled_at.asc",
                },
            )
        resp.raise_for_status()
        due_posts = resp.json()
    except Exception as e:
        logger.error("Failed to fetch scheduled posts: %s", e)
        return

    if not due_posts:
        return

    logger.info("Found %d post(s) ready to publish", len(due_posts))
    for post in due_posts:
        await _publish_post(post)


async def refresh_analytics() -> None:
    logger.info("Starting analytics refresh")

    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "status": "eq.published",
                    "select": "id,platform,account_id,platform_post_id,content",
                    "order": "created_at.desc",
                    "limit": "100",
                },
            )
        resp.raise_for_status()
        posts = resp.json()
    except Exception as e:
        logger.error("Analytics refresh: failed to fetch posts: %s", e)
        return

    if not posts:
        return

    account_ids = list({p["account_id"] for p in posts if p.get("account_id")})
    accounts_map: Dict[str, Dict[str, Any]] = {}
    if account_ids:
        try:
            async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
                resp = await client.get(
                    f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                    headers=_service_headers(),
                    params={"id": f"in.({','.join(account_ids)})"},
                )
            resp.raise_for_status()
            for acc in resp.json():
                accounts_map[acc["id"]] = acc
        except Exception as e:
            logger.error("Analytics refresh: failed to fetch accounts: %s", e)

    now = datetime.now(timezone.utc).isoformat()
    refreshed = 0

    for post in posts:
        post_id = post["id"]
        platform = post.get("platform", "")
        account = accounts_map.get(post.get("account_id", ""), {})
        platform_post_id = post.get("platform_post_id")

        try:
            try:
                provider = get_provider(platform, account)
            except ValueError:
                continue

            stats = await provider.fetch_stats(platform_post_id)
            if stats.unavailable_reason:
                # The platform can't serve stats for this post at all. The
                # provider already logged the cause (rate-limited to a couple of
                # lines a day); repeating it per post per tick would just be the
                # same fact times the number of published posts.
                logger.debug(
                    "Analytics: %s stats unavailable for post %s (%s)",
                    platform, post_id, stats.unavailable_reason,
                )
                continue
            if stats.is_empty():
                # Don't overwrite an existing row with zeros, but make the empty
                # result visible — recurring empties point at a stats-API issue.
                logger.info(
                    "Analytics: empty stats for %s post %s (platform_post_id=%s)",
                    platform, post_id, platform_post_id,
                )
                continue

            row = {
                "post_id": post_id,
                "platform": platform,
                "views": stats.views,
                "likes": stats.likes,
                "comments": stats.comments,
                "shares": stats.shares,
                "subscribers": stats.subscribers,
                "fetched_at": now,
                "updated_at": now,
                "post_content": (post.get("content") or "")[:200],
            }

            async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
                upsert_resp = await client.post(
                    f"{SUPABASE_URL}/rest/v1/analytics",
                    headers={**_service_headers(), "Prefer": "resolution=merge-duplicates,return=minimal"},
                    # post_id has a UNIQUE index; name it as the conflict target
                    # so an existing row is UPDATED in place instead of raising
                    # 409 (which silently froze analytics at first-insert values).
                    params={"on_conflict": "post_id"},
                    json=row,
                )
            upsert_resp.raise_for_status()
            refreshed += 1

        except Exception as e:
            logger.warning("Analytics refresh: failed for post %s: %s", post_id, e)

    logger.info("Analytics refresh complete — updated %d/%d posts", refreshed, len(posts))


async def _send_telegram_alert(chat_id: int, text: str) -> bool:
    """Fire-and-report a Telegram message via the existing bot token."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        return False
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            )
        return resp.is_success
    except Exception as e:
        logger.warning("Telegram alert to %s failed: %s", chat_id, e)
        return False


async def _telegram_chat_for_user(user_id: str) -> Optional[int]:
    """Resolve a user's linked Telegram chat id (telegram_links table)."""
    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/telegram_links",
                headers=_service_headers(),
                params={"user_id": f"eq.{user_id}", "select": "telegram_id"},
            )
        rows = resp.json() if resp.is_success else []
        return int(rows[0]["telegram_id"]) if rows else None
    except Exception as e:
        logger.warning("Failed to resolve telegram chat for user %s: %s", user_id, e)
        return None


# How many days before expiry to warn. LinkedIn member tokens last ~60 days and
# the app isn't approved for refresh tokens, so a heads-up avoids silent death.
TOKEN_ALERT_WINDOW_DAYS = 5


async def check_expiring_tokens() -> None:
    """Warn account owners (via Telegram) about tokens expiring soon.

    Only accounts with a known expiry (currently LinkedIn OAuth) are tracked.
    `expiry_alerted_at` gates re-sending; auto-refresh clears it so a future
    expiry alerts again. Falls back to ADMIN_TELEGRAM_IDS when the owner has no
    linked Telegram so the warning still reaches someone.
    """
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return

    horizon = (datetime.now(timezone.utc) + timedelta(days=TOKEN_ALERT_WINDOW_DAYS)).isoformat()
    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                headers=_service_headers(),
                params={
                    "select": "id,name,platform,user_id,token_expires_at,expiry_alerted_at",
                    "token_expires_at": f"lte.{horizon}",
                    "expiry_alerted_at": "is.null",
                },
            )
        resp.raise_for_status()
        accounts = resp.json()
    except Exception as e:
        logger.warning("Token expiry check: failed to fetch accounts: %s", e)
        return

    admins = [int(x) for x in os.getenv("ADMIN_TELEGRAM_IDS", "").split(",") if x.strip()]
    now_iso = datetime.now(timezone.utc).isoformat()

    for acc in accounts:
        expires = acc.get("token_expires_at")
        if not expires:
            continue
        chat_id = await _telegram_chat_for_user(acc["user_id"]) or (admins[0] if admins else None)
        if not chat_id:
            logger.warning(
                "Account %s (%s) token expires %s but no Telegram recipient",
                acc["id"], acc.get("name"), expires,
            )
            continue
        platform = (acc.get("platform") or "").capitalize()
        text = (
            f"⚠️ Токен <b>{platform}</b> «{acc.get('name')}» истекает <b>{expires[:10]}</b>.\n"
            f"Переподключи: Настройки → Добавить аккаунт → Подключить через {platform} (OAuth)."
        )
        if await _send_telegram_alert(chat_id, text):
            await _update_account(acc["id"], {"expiry_alerted_at": now_iso})
            logger.info("Sent token-expiry alert for account %s to chat %s", acc["id"], chat_id)


async def reconcile_stuck_publishing() -> None:
    """Recover posts stranded in 'publishing'.

    A post is flipped to 'publishing' before the platform call; if the process
    dies mid-publish or the final status write fails (e.g. a Supabase blip),
    it stays 'publishing' forever — the publish query never re-selects it, so it
    neither completes nor retries, and the UI shows it stuck.

    Reconciliation is conservative to avoid a duplicate post: if platform_post_id
    is set, the post DID go out → mark published; otherwise mark failed (we can't
    safely re-publish something that might already be live).
    """
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return

    cutoff = (
        datetime.now(timezone.utc) - timedelta(minutes=_PUBLISHING_STUCK_MINUTES)
    ).isoformat()
    try:
        async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=_service_headers(),
                params={
                    "status": "eq.publishing",
                    "updated_at": f"lt.{cutoff}",
                    "select": "id,platform_post_id",
                },
            )
        resp.raise_for_status()
        stuck = resp.json()
    except Exception as e:
        logger.error("Stuck-publishing sweep: fetch failed: %s", e)
        return

    for post in stuck:
        post_id = post["id"]
        if post.get("platform_post_id"):
            await _update_post(post_id, {
                "status": "published",
                "published_at": datetime.now(timezone.utc).isoformat(),
                "next_retry_at": None,
            })
            logger.info("Reconciled stuck post %s → published (had platform_post_id)", post_id)
        else:
            await _update_post(post_id, {
                "status": "failed",
                "next_retry_at": None,
                "last_error": "Reconciled: interrupted while publishing",
            })
            logger.warning("Reconciled stuck post %s → failed (no platform_post_id)", post_id)


async def start_scheduler() -> None:
    global _scheduler
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        logger.warning("SUPABASE_URL or SUPABASE_SERVICE_KEY not set — scheduler disabled")
        return

    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.add_job(
        check_and_publish_scheduled_posts,
        trigger="interval",
        minutes=1,
        id="auto_publish",
        replace_existing=True,
        # Don't let a slow run overlap the next tick, and collapse a backlog of
        # missed ticks into one. The atomic claim makes overlap harmless even if
        # it occurs, but this avoids piling up work in the first place.
        max_instances=1,
        coalesce=True,
        misfire_grace_time=30,
    )
    _scheduler.add_job(
        refresh_analytics,
        trigger="interval",
        minutes=30,
        id="analytics_refresh",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    _scheduler.add_job(
        reconcile_stuck_publishing,
        trigger="interval",
        minutes=5,
        id="reconcile_stuck_publishing",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    _scheduler.add_job(
        check_expiring_tokens,
        trigger="interval",
        hours=24,
        id="token_expiry_alerts",
        replace_existing=True,
    )
    # One-off webinar reminder (bot_lead): the tick itself is window-gated —
    # it only fires while 12:45 UTC <= now < 13:00 UTC on 22 Dec 2026, so a
    # service that starts after that never sends a late blast. Running it on
    # a 1-min interval is what makes "the service happens to be up at 12:45"
    # enough, without a hard-coded run_date that misfires on restart.
    try:
        from payments.bot_lead import webinar_reminder_tick

        _scheduler.add_job(
            webinar_reminder_tick,
            trigger="interval",
            minutes=1,
            id="webinar_reminder",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=30,
        )
    except Exception as e:
        logger.warning("webinar reminder job not registered: %s", e)
    _scheduler.start()
    logger.info(
        "APScheduler started — publishing every 1 min, analytics every 30 min, "
        "stuck-publishing sweep every 5 min, token-expiry check daily"
    )


async def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("APScheduler stopped")
