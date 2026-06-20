"""VK API integration — post text/images to groups and user walls."""

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

_VK_API = "https://api.vk.com/method"
_VK_API_VERSION = "5.199"


def _check_vk_error(result: dict, step: str) -> dict:
    """VK returns {"error": {...}} with HTTP 200. Raise ValueError if present."""
    if isinstance(result, dict) and "error" in result:
        error = result["error"]
        raise ValueError(
            f"VK API error at {step} "
            f"{error.get('error_code')}: {error.get('error_msg')}"
        )
    return result


def _group_id_param(owner_id: Optional[str]) -> Optional[str]:
    """VK photo methods expect group_id as a POSITIVE number (no minus),
    while wall.post uses a negative owner_id. Return the positive group id
    string for groups, or None for user walls."""
    if not owner_id:
        return None
    try:
        oid = int(owner_id)
    except (TypeError, ValueError):
        return None
    # Negative owner_id == group wall → group_id is the absolute value.
    return str(abs(oid)) if oid < 0 else None


async def _upload_wall_photo(
    client: httpx.AsyncClient,
    access_token: str,
    owner_id: Optional[str],
    image_url: str,
) -> str:
    """Run the full VK photo upload flow and return a wall.post attachment
    string in the form "photo{owner_id}_{media_id}"."""
    group_id = _group_id_param(owner_id)

    # 1. Get an upload server URL.
    params: dict = {"access_token": access_token, "v": _VK_API_VERSION}
    if group_id:
        params["group_id"] = group_id
    resp = await client.post(f"{_VK_API}/photos.getWallUploadServer", data=params)
    resp.raise_for_status()
    upload_server = _check_vk_error(resp.json(), "getWallUploadServer")
    upload_url = upload_server.get("response", {}).get("upload_url")
    if not upload_url:
        raise ValueError("VK getWallUploadServer returned no upload_url")

    # 2. Download the image and upload it to the VK upload server.
    img_resp = await client.get(image_url, follow_redirects=True)
    img_resp.raise_for_status()
    files = {"photo": ("photo.jpg", img_resp.content, "image/jpeg")}
    up_resp = await client.post(upload_url, files=files)
    up_resp.raise_for_status()
    uploaded = up_resp.json()  # {"server": ..., "photo": ..., "hash": ...}
    _check_vk_error(uploaded, "photo upload")
    if not uploaded.get("photo") or uploaded.get("photo") == "[]":
        raise ValueError("VK photo upload returned an empty photo payload")

    # 3. Save the uploaded photo to the wall.
    save_params: dict = {
        "access_token": access_token,
        "v": _VK_API_VERSION,
        "server": uploaded.get("server"),
        "photo": uploaded.get("photo"),
        "hash": uploaded.get("hash"),
    }
    if group_id:
        save_params["group_id"] = group_id
    save_resp = await client.post(f"{_VK_API}/photos.saveWallPhoto", data=save_params)
    save_resp.raise_for_status()
    saved = _check_vk_error(save_resp.json(), "saveWallPhoto")
    saved_items = saved.get("response", [])
    if not saved_items:
        raise ValueError("VK saveWallPhoto returned no photo")

    # 4. Build the attachment string. saveWallPhoto already returns owner_id
    #    with the correct sign (negative for groups), so use it directly.
    photo = saved_items[0]
    return f"photo{photo.get('owner_id')}_{photo.get('id')}"


async def post_to_vk(
    access_token: str,
    owner_id: Optional[str],
    text: str,
    image_url: Optional[str] = None,
) -> dict:
    """Post content to VK wall.

    Args:
        access_token: VK API access token with wall.post permission.
        owner_id: Group ID (negative, e.g. "-123456") or user ID.
                  If None, posts to the authenticated user's wall.
        text: Post text.
        image_url: Optional image URL (public URL for attachment).

    Returns:
        VK API response dict with post ID.

    Raises:
        httpx.HTTPStatusError: On HTTP errors.
        ValueError: On VK API logical errors.
    """
    params: dict = {
        "access_token": access_token,
        "message": text,
        "v": _VK_API_VERSION,
        "from_group": 1,
    }

    if owner_id:
        params["owner_id"] = owner_id

    async with httpx.AsyncClient(timeout=60.0) as client:
        if image_url:
            attachment = await _upload_wall_photo(client, access_token, owner_id, image_url)
            params["attachments"] = attachment

        resp = await client.post(f"{_VK_API}/wall.post", data=params)
        resp.raise_for_status()
        result = resp.json()

    _check_vk_error(result, "wall.post")

    post_id = result.get("response", {}).get("post_id")
    logger.info("VK post published, post_id=%s owner_id=%s", post_id, owner_id)
    return {"post_id": post_id, "status": "published"}
