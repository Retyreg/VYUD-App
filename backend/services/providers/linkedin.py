"""LinkedIn social provider."""

import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider

logger = logging.getLogger(__name__)

_LINKEDIN_REST_API = "https://api.linkedin.com/rest"
_LINKEDIN_VERSION = "202604"


async def _upload_linkedin_image(
    client: httpx.AsyncClient,
    access_token: str,
    author: str,
    image_url: str,
) -> str:
    """Upload an image via the LinkedIn REST Images API.

    Returns the image URN (urn:li:image:...) to embed in a post's content.media.
    """
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "LinkedIn-Version": _LINKEDIN_VERSION,
        "X-Restli-Protocol-Version": "2.0.0",
    }

    # 1. Initialize the upload to obtain an uploadUrl and the image URN.
    init_resp = await client.post(
        f"{_LINKEDIN_REST_API}/images?action=initializeUpload",
        headers=headers,
        json={"initializeUploadRequest": {"owner": author}},
    )
    if not init_resp.is_success:
        logger.error("LinkedIn initializeUpload error %s: %s", init_resp.status_code, init_resp.text)
    init_resp.raise_for_status()
    value = init_resp.json().get("value", {})
    upload_url = value.get("uploadUrl")
    image_urn = value.get("image")
    if not upload_url or not image_urn:
        raise ValueError("LinkedIn initializeUpload returned no uploadUrl/image")

    # 2. Download the source image and PUT the bytes to the upload URL.
    img_resp = await client.get(image_url, follow_redirects=True)
    img_resp.raise_for_status()
    put_resp = await client.put(
        upload_url,
        headers={"Authorization": f"Bearer {access_token}"},
        content=img_resp.content,
    )
    if not put_resp.is_success:
        logger.error("LinkedIn image upload error %s: %s", put_resp.status_code, put_resp.text)
    put_resp.raise_for_status()

    logger.info("LinkedIn image uploaded, urn=%s", image_urn)
    return image_urn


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

        async with httpx.AsyncClient(timeout=60.0) as client:
            if image_url:
                image_urn = await _upload_linkedin_image(
                    client, self.access_token, self.author, image_url
                )
                payload["content"] = {"media": {"id": image_urn}}

            resp = await client.post(
                f"{_LINKEDIN_REST_API}/posts", headers=headers, json=payload
            )

        if not resp.is_success:
            logger.error("LinkedIn API error %s: %s", resp.status_code, resp.text)
        resp.raise_for_status()

        post_id = resp.headers.get("x-restli-id") or None
        logger.info("LinkedIn post published, author=%s post_id=%s", self.author, post_id)
        return PostResult(platform_post_id=post_id, raw=dict(resp.headers))
