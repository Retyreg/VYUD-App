"""X (Twitter) social provider — text/link posts, single image, and threads.

Stability order matches the rollout priority: plain text+link is the
load-bearing path; image upload and threads build on top of it and must not
regress it.

Threads are opt-in via an explicit delimiter line — `[THREAD-BREAK]` on its
own line — rather than something like "---" that could plausibly appear in
real post content (a markdown rule, a signature) and silently fragment a
normal post into a broken "thread".
"""

import asyncio
import logging
import os
import re
from typing import Optional

import httpx

from services.providers.base import PartialPublishError, PostResult, SocialProvider, StatsResult

logger = logging.getLogger(__name__)

_API_BASE = "https://api.x.com/2"
_MEDIA_V2_URL = "https://api.x.com/2/media/upload"
_MEDIA_V1_URL = "https://upload.twitter.com/1.1/media/upload.json"

_THREAD_DELIMITER = re.compile(r"\n\s*\[THREAD-BREAK\]\s*\n")
_LINK_RE = re.compile(r"https?://")

_MAX_IMAGE_BYTES = 5 * 1024 * 1024  # X's image size cap
_ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
_EXT_BY_TYPE = {"image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp"}

# Cap how long a single 429 honors X's Retry-After for. X's windows commonly
# run 15 minutes; sleeping that long inside the scheduler's sequential,
# single-instance publish loop would stall every other due post (any
# platform) behind it. Past this cap, let the request fail and fall into the
# normal retry/backoff state machine instead of blocking the shared tick.
_MAX_RATE_LIMIT_WAIT_SECONDS = 30.0


def _split_thread(content: str) -> "list[str]":
    parts = [p.strip() for p in _THREAD_DELIMITER.split(content.strip())]
    return [p for p in parts if p]


def _warn_if_paid_link(text: str) -> None:
    """X's pay-per-use tier bills a post containing a link at ~$0.20 vs ~$0.015
    for a plain post. Not enforced here — just surfaced for cost analytics."""
    if _LINK_RE.search(text):
        logger.warning(
            "X post contains a link — may be billed at the ~$0.20 pay-per-use "
            "rate instead of the ~$0.015 base rate"
        )


async def _request_with_backoff(
    method: str, url: str, access_token: str, json: Optional[dict] = None, max_attempts: int = 3
) -> httpx.Response:
    """Issue a request, retrying on 429 with exponential backoff (honoring
    Retry-After when X sends one)."""
    headers = {"Authorization": f"Bearer {access_token}"}
    delay = 1.0
    resp: Optional[httpx.Response] = None
    async with httpx.AsyncClient(timeout=30.0) as client:
        for attempt in range(max_attempts):
            resp = await client.request(method, url, headers=headers, json=json)
            if resp.status_code != 429:
                if resp.status_code == 401:
                    logger.error("X API 401 on %s: %s", url, resp.text[:300])
                    raise ValueError(
                        "X: access token invalid/expired (401) even after refresh — "
                        "reconnect the account in Settings"
                    )
                if not resp.is_success:
                    logger.error("X API error %s %s: %s", resp.status_code, url, resp.text[:300])
                resp.raise_for_status()
                return resp
            wait = min(float(resp.headers.get("retry-after", delay)), _MAX_RATE_LIMIT_WAIT_SECONDS)
            logger.warning(
                "X API 429 rate limited on %s, retrying in %.1fs (attempt %d/%d)",
                url, wait, attempt + 1, max_attempts,
            )
            await asyncio.sleep(wait)
            delay *= 2
    logger.error("X API exhausted retries on 429 for %s", url)
    resp.raise_for_status()
    return resp


async def _download_image(image_url: str) -> "tuple[bytes, str]":
    """Returns (bytes, content_type). content_type is always one of
    _ALLOWED_IMAGE_TYPES — callers must not guess it from a filename."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.get(image_url, follow_redirects=True)
    resp.raise_for_status()
    content_type = resp.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type not in _ALLOWED_IMAGE_TYPES:
        raise ValueError(f"Unsupported image type for X upload: {content_type!r}")
    if len(resp.content) > _MAX_IMAGE_BYTES:
        raise ValueError(
            f"Image too large for X ({len(resp.content)} bytes > {_MAX_IMAGE_BYTES} limit)"
        )
    return resp.content, content_type


def _image_filename(content_type: str) -> str:
    return f"image.{_EXT_BY_TYPE.get(content_type, 'jpg')}"


async def _upload_x_image_v2(access_token: str, image_bytes: bytes, content_type: str) -> str:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            _MEDIA_V2_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            files={"media": (_image_filename(content_type), image_bytes, content_type)},
            data={"media_category": "tweet_image"},
        )
    if not resp.is_success:
        logger.error("X media upload v2 error %s: %s", resp.status_code, resp.text[:300])
    resp.raise_for_status()
    data = resp.json()
    media_id = (data.get("data") or {}).get("id") or data.get("media_id_string")
    if not media_id:
        raise ValueError(f"X media upload v2 returned no media id: {data}")
    return str(media_id)


async def _upload_x_image_v1(access_token: str, image_bytes: bytes, content_type: str) -> str:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            _MEDIA_V1_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            files={"media": (_image_filename(content_type), image_bytes, content_type)},
        )
    if not resp.is_success:
        logger.error("X media upload v1.1 error %s: %s", resp.status_code, resp.text[:300])
    resp.raise_for_status()
    media_id = resp.json().get("media_id_string")
    if not media_id:
        raise ValueError(f"X media upload v1.1 returned no media_id_string: {resp.json()}")
    return media_id


async def _upload_x_image(access_token: str, image_url: str) -> str:
    """Upload one image, v2 media endpoint first, v1.1 legacy as fallback.

    NOT independently verified end-to-end (no live X app credentials at
    write time) — whether v2's simple (non-chunked) upload accepts this exact
    multipart shape on our API tier needs a real runtime check; the v1.1
    fallback is the well-established path if v2 4xxs.
    """
    image_bytes, content_type = await _download_image(image_url)
    try:
        return await _upload_x_image_v2(access_token, image_bytes, content_type)
    except Exception as e:
        logger.warning("X media upload v2 failed (%s) — falling back to v1.1", e)
        return await _upload_x_image_v1(access_token, image_bytes, content_type)


class XProvider(SocialProvider):
    def __init__(self, access_token: str, username: str = "") -> None:
        self.access_token = access_token
        self.username = username

    @classmethod
    def from_account(cls, account: dict) -> "XProvider":
        from services.encryption import decrypt_or_plaintext

        return cls(
            access_token=decrypt_or_plaintext(account.get("token") or "")
            or os.getenv("X_ACCESS_TOKEN", ""),
            username=account.get("channel_id") or "",
        )

    async def _create_tweet(
        self, text: str, media_ids: Optional[list] = None, reply_to: Optional[str] = None
    ) -> str:
        _warn_if_paid_link(text)
        payload: dict = {"text": text}
        if media_ids:
            payload["media"] = {"media_ids": media_ids}
        if reply_to:
            payload["reply"] = {"in_reply_to_tweet_id": reply_to}

        resp = await _request_with_backoff(
            "POST", f"{_API_BASE}/tweets", access_token=self.access_token, json=payload
        )
        tweet_id = (resp.json().get("data") or {}).get("id")
        if not tweet_id:
            raise ValueError(f"X tweet create returned no id: {resp.json()}")
        return tweet_id

    # attachments is accepted and ignored: only Telegram sends files today,
    # and the scheduler passes the field to every provider uniformly.
    async def publish(
        self,
        content: str,
        image_url: Optional[str] = None,
        attachments: Optional[list] = None,
    ) -> PostResult:
        parts = _split_thread(content)
        if len(parts) <= 1:
            media_ids = [await _upload_x_image(self.access_token, image_url)] if image_url else []
            tweet_id = await self._create_tweet(content.strip(), media_ids=media_ids)
            logger.info("X post published, tweet_id=%s", tweet_id)
            return PostResult(platform_post_id=tweet_id)

        return await self._publish_thread(parts, image_url)

    async def _publish_thread(self, parts: "list[str]", image_url: Optional[str]) -> PostResult:
        posted_ids: "list[str]" = []
        prev_id: Optional[str] = None
        for i, part in enumerate(parts):
            media_ids = []
            if i == 0 and image_url:
                media_ids = [await _upload_x_image(self.access_token, image_url)]
            try:
                tweet_id = await self._create_tweet(part, media_ids=media_ids, reply_to=prev_id)
            except Exception as e:
                logger.error(
                    "X thread broke at tweet %d/%d (already posted: %s): %s",
                    i + 1, len(parts), posted_ids, e,
                )
                if posted_ids:
                    # Don't lose the context of what already went out — surface
                    # the thread's anchor id plus how far it got. This MUST NOT
                    # look like success: publish() is re-read-and-restarted
                    # from scratch on any retry, so a "successful" PostResult
                    # here would both hide the failure and, on retry, duplicate
                    # every tweet that already posted.
                    raise PartialPublishError(
                        PostResult(
                            platform_post_id=posted_ids[0],
                            raw={"posted_ids": posted_ids, "failed_at_index": i},
                        ),
                        f"X thread failed at tweet {i + 1}/{len(parts)} after posting "
                        f"{len(posted_ids)}: {e}",
                    ) from e
                raise
            posted_ids.append(tweet_id)
            prev_id = tweet_id

        logger.info("X thread published, %d tweets, anchor=%s", len(posted_ids), posted_ids[0])
        return PostResult(platform_post_id=posted_ids[0], raw={"thread_ids": posted_ids})

    async def validate(self) -> "tuple[bool, str]":
        if not self.access_token:
            return False, "Нет access token"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{_API_BASE}/users/me", headers={"Authorization": f"Bearer {self.access_token}"}
            )
        if resp.status_code == 401:
            return False, "X токен истёк/недействителен (401) — переподключите аккаунт"
        if not resp.is_success:
            return False, f"X users/me HTTP {resp.status_code}"
        return True, ""

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        if not platform_post_id or not self.access_token:
            return StatsResult()
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{_API_BASE}/tweets/{platform_post_id}",
                params={"tweet.fields": "public_metrics"},
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
        if resp.status_code == 401:
            raise ValueError("X token expired or missing tweet.read scope")
        if not resp.is_success:
            return StatsResult()
        metrics = (resp.json().get("data") or {}).get("public_metrics") or {}
        if not metrics:
            return StatsResult()
        return StatsResult(
            likes=metrics.get("like_count", 0) or 0,
            comments=metrics.get("reply_count", 0) or 0,
            shares=metrics.get("retweet_count", 0) or 0,
            views=metrics.get("impression_count", 0) or 0,
            raw=metrics,
        )
