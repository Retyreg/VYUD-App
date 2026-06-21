"""Instagram social provider (Graph API, business/creator accounts only).

Publishing is a two-step flow:
  1. POST /{ig_user_id}/media        → create a media container (creation_id)
  2. POST /{ig_user_id}/media_publish → publish the container (media id)

Instagram cannot publish text-only posts — an image is mandatory. A post with
no image_url raises a clear ValueError so the scheduler records it as the
failure reason instead of hitting an opaque Graph API error.
"""

import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider

logger = logging.getLogger(__name__)

_GRAPH_API = "https://graph.facebook.com"
_GRAPH_API_VERSION = "v21.0"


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
        return cls(
            access_token=account.get("token") or os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
            ig_user_id=account.get("channel_id") or os.getenv("INSTAGRAM_USER_ID", ""),
        )

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        if not image_url:
            raise ValueError("Instagram requires an image — text-only posts are not supported")
        if not self.ig_user_id:
            raise ValueError("Instagram account is missing the IG user id")

        base = f"{_GRAPH_API}/{_GRAPH_API_VERSION}/{self.ig_user_id}"

        async with httpx.AsyncClient(timeout=60.0) as client:
            # 1. Create a media container referencing the image + caption.
            create_resp = await client.post(
                f"{base}/media",
                data={
                    "image_url": image_url,
                    "caption": content,
                    "access_token": self.access_token,
                },
            )
            creation_id = _check_graph_error(create_resp, "media").get("id")
            if not creation_id:
                raise ValueError("Instagram media container returned no id")

            # 2. Publish the container.
            publish_resp = await client.post(
                f"{base}/media_publish",
                data={"creation_id": creation_id, "access_token": self.access_token},
            )
            result = _check_graph_error(publish_resp, "media_publish")

        media_id = result.get("id")
        logger.info("Instagram post published, ig_user_id=%s media_id=%s", self.ig_user_id, media_id)
        return PostResult(platform_post_id=str(media_id) if media_id else None, raw=result)
