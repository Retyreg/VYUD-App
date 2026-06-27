"""Instagram social provider (Instagram API with Instagram Login).

Uses the Instagram Platform API (graph.instagram.com) with an Instagram User
access token — the account is a Professional (Business/Creator) account
connected to the app via Instagram Login. The `channel_id` stored on the
account is the Instagram-scoped user id (the `user_id` returned by
GET graph.instagram.com/<ver>/me?fields=user_id).

Publishing is a two-step flow:
  1. POST /{ig_user_id}/media        → create a media container (creation_id)
  2. POST /{ig_user_id}/media_publish → publish the container (media id)

Instagram cannot publish text-only posts — an image is mandatory. A post with
no image_url raises a clear ValueError so the scheduler records it as the
failure reason instead of hitting an opaque Graph API error.
"""

import asyncio
import logging
import os
from typing import Optional

import httpx

from services.providers.base import (
    INSTAGRAM_CAPTION_LIMIT,
    PostResult,
    SocialProvider,
    StatsResult,
    clamp_text,
)

logger = logging.getLogger(__name__)

# Instagram API with Instagram Login is served from graph.instagram.com (NOT
# graph.facebook.com — that host is for the Facebook-Login flavour, which needs
# a Page token). The request/response shapes are otherwise identical.
_GRAPH_API = "https://graph.instagram.com"
_GRAPH_API_VERSION = "v21.0"


async def refresh_instagram_token(access_token: str) -> dict:
    """Refresh a long-lived Instagram User access token.

    Unlike LinkedIn, Instagram refreshes in place — there is no separate refresh
    token; the current long-lived token is exchanged for a new one valid ~60
    days. The token must be valid and at least 24h old. Returns the raw response
    ({access_token, token_type, expires_in}); raises on a non-2xx.
    """
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{_GRAPH_API}/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": access_token},
        )
    _check_graph_error(resp, "refresh_access_token")
    return resp.json()


def _check_graph_error(resp: httpx.Response, step: str) -> dict:
    """Graph API returns {"error": {...}} with a non-2xx status. Raise a
    readable ValueError so the reason is surfaced in the post's last_error."""
    data: dict = {}
    try:
        data = resp.json()
    except ValueError:
        pass

    if not resp.is_success or "error" in data:
        err = data.get("error", {}) if isinstance(data, dict) else {}
        msg = err.get("message") or resp.text or f"HTTP {resp.status_code}"
        raise ValueError(f"Instagram Graph API error at {step}: {msg}")
    return data


class InstagramProvider(SocialProvider):
    def __init__(self, access_token: str, ig_user_id: str) -> None:
        self.access_token = access_token
        self.ig_user_id = ig_user_id

    @classmethod
    def from_account(cls, account: dict) -> "InstagramProvider":
        from services.encryption import decrypt_or_plaintext

        return cls(
            access_token=decrypt_or_plaintext(account.get("token") or "") or os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
            ig_user_id=account.get("channel_id") or os.getenv("INSTAGRAM_USER_ID", ""),
        )

    async def _wait_until_finished(
        self, client: httpx.AsyncClient, creation_id: str, attempts: int = 15, delay: float = 2.0
    ) -> None:
        """Poll a media container's status_code until it is FINISHED.

        Instagram processes the container asynchronously; calling media_publish
        while it is still IN_PROGRESS fails with "Media ID is not available".
        Raises on an ERROR status; if it never reaches FINISHED within the
        budget we still proceed, letting media_publish surface the real error.
        """
        status_url = f"{_GRAPH_API}/{_GRAPH_API_VERSION}/{creation_id}"
        for _ in range(attempts):
            resp = await client.get(
                status_url,
                params={"fields": "status_code", "access_token": self.access_token},
            )
            if resp.is_success:
                status = resp.json().get("status_code")
                if status == "FINISHED":
                    return
                if status == "ERROR":
                    raise ValueError("Instagram media container failed to process (status ERROR)")
            await asyncio.sleep(delay)
        logger.warning("Instagram container %s not FINISHED after %d checks — publishing anyway",
                       creation_id, attempts)

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        if not image_url:
            raise ValueError("Instagram requires an image — text-only posts are not supported")
        if not self.ig_user_id:
            raise ValueError("Instagram account is missing the IG user id")

        base = f"{_GRAPH_API}/{_GRAPH_API_VERSION}/{self.ig_user_id}"
        # Graph API rejects a caption over 2200 chars with a 400; clamp so the
        # post publishes instead of failing every scheduler retry.
        caption = clamp_text(content, INSTAGRAM_CAPTION_LIMIT, label="Instagram")

        async with httpx.AsyncClient(timeout=60.0) as client:
            # 1. Create a media container referencing the image + caption.
            create_resp = await client.post(
                f"{base}/media",
                data={
                    "image_url": image_url,
                    "caption": caption,
                    "access_token": self.access_token,
                },
            )
            creation_id = _check_graph_error(create_resp, "media").get("id")
            if not creation_id:
                raise ValueError("Instagram media container returned no id")

            # 1b. The container is processed asynchronously. Publishing before it
            # finishes returns "Media ID is not available", so poll status_code
            # until FINISHED (images usually take a few seconds).
            await self._wait_until_finished(client, creation_id)

            # 2. Publish the container.
            publish_resp = await client.post(
                f"{base}/media_publish",
                data={"creation_id": creation_id, "access_token": self.access_token},
            )
            result = _check_graph_error(publish_resp, "media_publish")

        media_id = result.get("id")
        logger.info("Instagram post published, ig_user_id=%s media_id=%s", self.ig_user_id, media_id)
        return PostResult(platform_post_id=str(media_id) if media_id else None, raw=result)

    async def validate(self) -> "tuple[bool, str]":
        """Confirm the token can read the IG account object."""
        if not self.access_token or not self.ig_user_id:
            return False, "Нет токена или IG user id"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{_GRAPH_API}/{_GRAPH_API_VERSION}/{self.ig_user_id}",
                params={"fields": "id,username", "access_token": self.access_token},
            )
        if resp.is_success:
            return True, ""
        try:
            msg = resp.json().get("error", {}).get("message") or f"HTTP {resp.status_code}"
        except ValueError:
            msg = f"HTTP {resp.status_code}"
        return False, f"Instagram: {msg}"

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        """Fetch engagement for a published Instagram media via the Graph API.

        Likes/comments are read as direct fields on the media object (stable),
        while reach is fetched best-effort from the Insights API (metric
        availability varies by media/account type, so an insights failure must
        not discard the like/comment counts we already have).
        """
        if not platform_post_id or not self.access_token:
            return StatsResult()

        base = f"{_GRAPH_API}/{_GRAPH_API_VERSION}/{platform_post_id}"
        likes = comments = views = 0

        async with httpx.AsyncClient(timeout=15.0) as client:
            # 1. Direct media fields — likes and comments.
            fields_resp = await client.get(
                base,
                params={"fields": "like_count,comments_count", "access_token": self.access_token},
            )
            if fields_resp.is_success:
                d = fields_resp.json()
                likes = d.get("like_count") or 0
                comments = d.get("comments_count") or 0
            else:
                logger.warning(
                    "Instagram media fields HTTP %s for %s: %s",
                    fields_resp.status_code, platform_post_id, fields_resp.text,
                )

            # 2. Reach via Insights — best-effort, treated as views.
            try:
                ins_resp = await client.get(
                    f"{base}/insights",
                    params={"metric": "reach", "access_token": self.access_token},
                )
                if ins_resp.is_success:
                    for item in ins_resp.json().get("data", []):
                        if item.get("name") == "reach":
                            vals = item.get("values", [])
                            views = (vals[0].get("value", 0) if vals else 0) or 0
                else:
                    logger.warning(
                        "Instagram insights HTTP %s for %s: %s",
                        ins_resp.status_code, platform_post_id, ins_resp.text,
                    )
            except httpx.HTTPError as e:
                logger.warning("Instagram insights request failed for %s: %s", platform_post_id, e)

        return StatsResult(likes=likes, comments=comments, views=views)
