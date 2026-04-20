"""LinkedIn social provider."""

import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider

logger = logging.getLogger(__name__)

_LINKEDIN_REST_API = "https://api.linkedin.com/rest"
_LINKEDIN_VERSION = "202604"


class LinkedInProvider(SocialProvider):
    def __init__(self, access_token: str, profile_id: str) -> None:
        self.access_token = access_token
        # Normalise to full URN
        if not profile_id.startswith("urn:"):
            self.author = f"urn:li:person:{profile_id}"
        else:
            self.author = profile_id

    @classmethod
    def from_account(cls, account: dict) -> "LinkedInProvider":
        return cls(
            access_token=account.get("token") or os.getenv("LINKEDIN_ACCESS_TOKEN", ""),
            profile_id=account.get("channel_id") or os.getenv("LINKEDIN_PROFILE_ID", ""),
        )

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        if image_url:
            logger.warning("LinkedIn image posting not yet supported; posting text only.")

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "LinkedIn-Version": _LINKEDIN_VERSION,
            "X-Restli-Protocol-Version": "2.0.0",
        }
        payload = {
            "author": self.author,
            "commentary": content,
            "visibility": "PUBLIC",
            "distribution": {
                "feedDistribution": "MAIN_FEED",
                "targetEntities": [],
                "thirdPartyDistributionChannels": [],
            },
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{_LINKEDIN_REST_API}/posts", headers=headers, json=payload
            )

        if not resp.is_success:
            logger.error("LinkedIn API error %s: %s", resp.status_code, resp.text)
        resp.raise_for_status()

        post_id = resp.headers.get("x-restli-id") or None
        logger.info("LinkedIn post published, author=%s post_id=%s", self.author, post_id)
        return PostResult(platform_post_id=post_id, raw=dict(resp.headers))
