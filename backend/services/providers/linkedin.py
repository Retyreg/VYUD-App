"""LinkedIn social provider."""

import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider, StatsResult

logger = logging.getLogger(__name__)

_LINKEDIN_REST_API = "https://api.linkedin.com/rest"
_LINKEDIN_VERSION = "202604"
# socialMetadata must use a currently-active version. The old 202401 was
# deprecated (HTTP 426 NONEXISTENT_VERSION), so track the posting version.
_LINKEDIN_ANALYTICS_VERSION = "202604"


def _parse_linkedin_social_counts(data: dict) -> StatsResult:
    """Extract like/comment/share counts from a socialMetadata response.

    LinkedIn has shipped a few response shapes for social counts across API
    versions, so we probe the known ones in order and return the first that
    yields data. Defensive by design — an unrecognised shape returns empties
    (logged by the caller) rather than guessing wrong.
    """
    if not isinstance(data, dict):
        return StatsResult()

    # Shape A — counts nested under socialDetail.totalSocialActivityCounts.
    # Shape B — the same block at the top level.
    counts = (data.get("socialDetail") or {}).get("totalSocialActivityCounts") or data.get(
        "totalSocialActivityCounts"
    )
    if isinstance(counts, dict) and counts:
        return StatsResult(
            likes=counts.get("numLikes", 0) or 0,
            comments=counts.get("numComments", 0) or 0,
            shares=counts.get("numShares", 0) or 0,
            raw=data,
        )

    # Shape C — reactionSummaries (map keyed by reaction type) + commentSummary.
    reactions = data.get("reactionSummaries") or {}
    likes = (
        sum(v.get("count", 0) or 0 for v in reactions.values() if isinstance(v, dict))
        if isinstance(reactions, dict)
        else 0
    )
    comment_block = data.get("commentSummary") or data.get("commentsSummary") or {}
    comments = (
        comment_block.get("count", 0) or comment_block.get("aggregatedTotalComments", 0) or 0
        if isinstance(comment_block, dict)
        else 0
    )
    if likes or comments:
        return StatsResult(likes=likes, comments=comments, raw=data)

    return StatsResult()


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
        from services.encryption import decrypt_or_plaintext

        return cls(
            access_token=decrypt_or_plaintext(account.get("token") or "") or os.getenv("LINKEDIN_ACCESS_TOKEN", ""),
            profile_id=account.get("channel_id") or os.getenv("LINKEDIN_PROFILE_ID", ""),
        )

    # attachments is accepted and ignored: only Telegram sends files today,
    # and the scheduler passes the field to every provider uniformly.
    async def publish(
        self,
        content: str,
        image_url: Optional[str] = None,
        attachments: Optional[list] = None,
    ) -> PostResult:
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

    async def validate(self) -> "tuple[bool, str]":
        """Confirm the token still authenticates via the OpenID userinfo endpoint."""
        if not self.access_token:
            return False, "Нет access token"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://api.linkedin.com/v2/userinfo",
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
        if resp.status_code == 401:
            return False, "LinkedIn токен истёк/недействителен (401)"
        if not resp.is_success:
            return False, f"LinkedIn userinfo HTTP {resp.status_code}"
        return True, ""

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        """Fetch likes/comments/shares via the LinkedIn socialMetadata API.

        platform_post_id may be a bare numeric id or a full URN. A bare id is
        ambiguous (share vs ugcPost), so we try both entity URN forms. Views
        require the r_organization_social scope and are not fetched here.
        """
        if not platform_post_id or not self.access_token:
            return StatsResult()

        if platform_post_id.startswith("urn:"):
            candidates = [platform_post_id]
        else:
            # A post id can resolve to either entity type depending on how it
            # was created; try the modern share URN first, then ugcPost.
            candidates = [
                f"urn:li:share:{platform_post_id}",
                f"urn:li:ugcPost:{platform_post_id}",
            ]

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "LinkedIn-Version": _LINKEDIN_ANALYTICS_VERSION,
            "X-Restli-Protocol-Version": "2.0.0",
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            for urn in candidates:
                # URL-encode the URN for use as a path segment.
                encoded = urn.replace(":", "%3A").replace(",", "%2C")
                resp = await client.get(
                    f"https://api.linkedin.com/rest/socialMetadata/{encoded}",
                    headers=headers,
                )

                if resp.status_code == 401:
                    raise ValueError("LinkedIn token expired or missing r_member_social scope")
                if resp.status_code != 200:
                    logger.warning(
                        "LinkedIn socialMetadata %s for %s: %s",
                        resp.status_code, urn, resp.text[:300],
                    )
                    continue

                data = resp.json()
                stats = _parse_linkedin_social_counts(data)
                if not stats.is_empty():
                    return stats
                # 200 but nothing parsed — log the shape so we can see why the
                # numbers stay at zero, then try the next URN candidate.
                logger.info(
                    "LinkedIn socialMetadata empty for %s; keys=%s",
                    urn, list(data.keys()) if isinstance(data, dict) else type(data).__name__,
                )

        return StatsResult()
