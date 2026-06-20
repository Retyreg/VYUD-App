"""LinkedIn API integration — post text/images to personal and org pages."""

import logging
from typing import Optional

import httpx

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


async def post_to_linkedin(
    access_token: str,
    profile_id: str,
    text: str,
    image_url: Optional[str] = None,
) -> dict:
    """Post content to LinkedIn using the REST Posts API.

    Args:
        access_token: OAuth 2.0 access token with w_member_social scope.
        profile_id: LinkedIn member URN (urn:li:person:xxx) or
                    organization URN (urn:li:organization:xxx).
        text: Post text content.
        image_url: Optional image URL (not yet supported by this integration).

    Returns:
        Dict with post id and status.

    Raises:
        httpx.HTTPStatusError: If LinkedIn API returns an error.
    """
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "LinkedIn-Version": _LINKEDIN_VERSION,
        "X-Restli-Protocol-Version": "2.0.0",
    }

    if not profile_id.startswith("urn:"):
        author = f"urn:li:person:{profile_id}"
    else:
        author = profile_id

    payload: dict = {
        "author": author,
        "commentary": text,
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
            image_urn = await _upload_linkedin_image(client, access_token, author, image_url)
            payload["content"] = {"media": {"id": image_urn}}

        resp = await client.post(f"{_LINKEDIN_REST_API}/posts", headers=headers, json=payload)

    if not resp.is_success:
        logger.error("LinkedIn API error %s: %s", resp.status_code, resp.text)
    resp.raise_for_status()

    post_id = resp.headers.get("x-restli-id", "")
    logger.info("LinkedIn post published for author %s, post id=%s", author, post_id)
    return {"id": post_id, "status": "published"}
