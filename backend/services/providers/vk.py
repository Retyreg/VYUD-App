"""VK social provider."""

import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider

logger = logging.getLogger(__name__)

_VK_API = "https://api.vk.com/method"
_VK_API_VERSION = "5.199"


class VKProvider(SocialProvider):
    def __init__(self, access_token: str, owner_id: Optional[str]) -> None:
        self.access_token = access_token
        self.owner_id = owner_id  # negative numeric ID for groups, e.g. "-123456"

    @classmethod
    def from_account(cls, account: dict) -> "VKProvider":
        return cls(
            access_token=account.get("token") or os.getenv("VK_ACCESS_TOKEN", ""),
            owner_id=account.get("channel_id") or None,
        )

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        params: dict = {
            "access_token": self.access_token,
            "message": content,
            "v": _VK_API_VERSION,
            "from_group": 1,
        }
        if self.owner_id:
            params["owner_id"] = self.owner_id
        if image_url:
            params["attachments"] = image_url

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(f"{_VK_API}/wall.post", data=params)

        resp.raise_for_status()
        result = resp.json()

        if "error" in result:
            err = result["error"]
            raise ValueError(f"VK API error {err.get('error_code')}: {err.get('error_msg')}")

        post_id = result.get("response", {}).get("post_id")
        logger.info("VK post published, post_id=%s owner_id=%s", post_id, self.owner_id)
        return PostResult(platform_post_id=str(post_id) if post_id else None, raw=result)
