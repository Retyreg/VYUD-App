"""Analytics service — fetch real post metrics from Telegram and LinkedIn."""

import logging
from typing import Any, Dict

import httpx

logger = logging.getLogger(__name__)


async def fetch_telegram_channel_stats(bot_token: str, channel_id: str) -> Dict[str, Any]:
    """Get subscriber count for a Telegram channel via Bot API."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"https://api.telegram.org/bot{bot_token}/getChatMemberCount",
            params={"chat_id": channel_id},
        )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        raise ValueError(data.get("description", "Telegram API error"))
    return {
        "subscribers": data["result"],
        "views": 0,
        "likes": 0,
        "comments": 0,
        "shares": 0,
    }


async def fetch_linkedin_post_stats(access_token: str, post_id: str) -> Dict[str, Any]:
    """Get engagement stats for a LinkedIn post via socialMetadata API.

    post_id can be a bare numeric ID or a full URN (urn:li:ugcPost:...).
    Returns dict with likes, comments, shares, views.
    """
    if not post_id.startswith("urn:"):
        post_urn = f"urn:li:ugcPost:{post_id}"
    else:
        post_urn = post_id

    # URL-encode the URN for use as a path segment
    encoded = post_urn.replace(":", "%3A").replace(",", "%2C")

    headers = {
        "Authorization": f"Bearer {access_token}",
        "X-Restli-Protocol-Version": "2.0.0",
    }

    # Remove the parentheses
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"https://api.linkedin.com/rest/socialMetadata/{encoded}",
            headers={
                "Authorization": f"Bearer {access_token}",
                "LinkedIn-Version": "202401",
                "X-Restli-Protocol-Version": "2.0.0"
            },
        )

    if resp.status_code == 401:
        raise ValueError("LinkedIn token expired or missing r_member_social scope")

    if resp.status_code != 200:
        logger.warning("LinkedIn socialMetadata returned %s for %s", resp.status_code, post_id)
        return {"likes": 0, "comments": 0, "shares": 0, "views": 0, "subscribers": 0}

    data = resp.json()
    counts = (
        data.get("socialDetail", {})
        .get("totalSocialActivityCounts", {})
    )
    return {
        "likes": counts.get("numLikes", 0),
        "comments": counts.get("numComments", 0),
        "shares": counts.get("numShares", 0),
        "views": 0,     # requires r_organization_social scope; not fetched here
        "subscribers": 0,
    }


async def fetch_vk_post_stats(access_token: str, owner_id: str, post_id: str) -> dict:
    """Fetch likes, views, comments, reposts for a VK wall post.

    Args:
        access_token: VK API token with wall access.
        owner_id: Group or user ID (e.g. "-235903023").
        post_id: Numeric post ID returned when publishing.

    Returns:
        Metrics dict compatible with analytics table schema.
    """
    posts_param = f"{owner_id}_{post_id}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            "https://api.vk.com/method/wall.getById",
            params={
                "posts": posts_param,
                "access_token": access_token,
                "v": "5.199",
            },
        )

    if not resp.is_success:
        logger.warning("VK wall.getById HTTP %s for post %s", resp.status_code, posts_param)
        return {"likes": 0, "comments": 0, "shares": 0, "views": 0, "subscribers": 0}

    data = resp.json()
    if "error" in data:
        logger.warning("VK API error for post %s: %s", posts_param, data["error"])
        return {"likes": 0, "comments": 0, "shares": 0, "views": 0, "subscribers": 0}

    posts = data.get("response", {}).get("items", [])
    if not posts:
        return {"likes": 0, "comments": 0, "shares": 0, "views": 0, "subscribers": 0}

    p = posts[0]
    return {
        "likes":      p.get("likes", {}).get("count", 0),
        "comments":   p.get("comments", {}).get("count", 0),
        "shares":     p.get("reposts", {}).get("count", 0),
        "views":      p.get("views", {}).get("count", 0),
        "subscribers": 0,
    }
