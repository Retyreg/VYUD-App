"""VK social provider."""

import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider, StatsResult

logger = logging.getLogger(__name__)

_VK_API = "https://api.vk.com/method"
_VK_API_VERSION = "5.199"


def _check_vk_error(result: dict, step: str) -> dict:
    """VK returns {"error": {...}} with HTTP 200. Raise ValueError if present."""
    if isinstance(result, dict) and "error" in result:
        err = result["error"]
        code = err.get("error_code")
        # Error 27 ("Group authorization failed: method is unavailable with group
        # auth") on the photo-upload chain means a *community* token was used —
        # community tokens cannot call photos.getWallUploadServer / saveWallPhoto
        # even with the Photos permission granted (VKCOM/vk-api-schema#242). A VK
        # *user* token (admin of the community) is required for image uploads.
        if code == 27 and step in ("getWallUploadServer", "saveWallPhoto"):
            raise ValueError(
                "VK API error at {step} 27: для публикации изображений нужен "
                "пользовательский токен VK — ключ доступа сообщества не может "
                "загружать фото. Добавьте «Ключ доступа пользователя» в настройках "
                "VK-аккаунта (см. подсказку в форме подключения).".format(step=step)
            )
        raise ValueError(
            f"VK API error at {step} "
            f"{code}: {err.get('error_msg')}"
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

    # 4. saveWallPhoto already returns owner_id with the correct sign.
    photo = saved_items[0]
    return f"photo{photo.get('owner_id')}_{photo.get('id')}"


class VKProvider(SocialProvider):
    def __init__(
        self,
        access_token: str,
        owner_id: Optional[str],
        upload_token: Optional[str] = None,
    ) -> None:
        self.access_token = access_token
        self.owner_id = owner_id  # negative numeric ID for groups, e.g. "-123456"
        # Optional VK *user* token used only for the photo-upload chain. A
        # community token (self.access_token) can post text and attach photos but
        # cannot call photos.getWallUploadServer (VK error 27), so image posts
        # need a user token. Falls back to access_token when not provided (correct
        # for the OAuth flow, which already mints a user token).
        self.upload_token = upload_token

    @classmethod
    def from_account(cls, account: dict) -> "VKProvider":
        from services.encryption import decrypt_or_plaintext

        upload = decrypt_or_plaintext(account.get("upload_token") or "") or None
        return cls(
            access_token=decrypt_or_plaintext(account.get("token") or "") or os.getenv("VK_ACCESS_TOKEN", ""),
            owner_id=account.get("channel_id") or None,
            upload_token=upload or os.getenv("VK_UPLOAD_TOKEN", "") or None,
        )

    # attachments is accepted and ignored: only Telegram sends files today,
    # and the scheduler passes the field to every provider uniformly.
    async def publish(
        self,
        content: str,
        image_url: Optional[str] = None,
        attachments: Optional[list] = None,
    ) -> PostResult:
        params: dict = {
            "access_token": self.access_token,
            "message": content,
            "v": _VK_API_VERSION,
            "from_group": 1,
        }
        if self.owner_id:
            params["owner_id"] = self.owner_id

        async with httpx.AsyncClient(timeout=60.0) as client:
            if image_url:
                # Photo upload requires a VK user token; the community token can
                # then attach the resulting group-owned photo in wall.post below.
                upload_token = self.upload_token or self.access_token
                params["attachments"] = await _upload_wall_photo(
                    client, upload_token, self.owner_id, image_url
                )

            resp = await client.post(f"{_VK_API}/wall.post", data=params)
            resp.raise_for_status()
            result = resp.json()

        _check_vk_error(result, "wall.post")

        post_id = result.get("response", {}).get("post_id")
        logger.info("VK post published, post_id=%s owner_id=%s", post_id, self.owner_id)
        return PostResult(platform_post_id=str(post_id) if post_id else None, raw=result)

    async def validate(self) -> "tuple[bool, str]":
        """Confirm the token works — groups.getById for a community owner_id,
        else users.get. VK returns {"error": {...}} with HTTP 200 on bad tokens."""
        if not self.access_token:
            return False, "Нет access token"
        params: dict = {"access_token": self.access_token, "v": _VK_API_VERSION}
        group_id = _group_id_param(self.owner_id)
        if group_id:
            method = "groups.getById"
            params["group_ids"] = group_id
        else:
            method = "users.get"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{_VK_API}/{method}", params=params)
        data = resp.json() if resp.is_success else {}
        if "error" in data:
            err = data["error"]
            return False, f"VK {err.get('error_code')}: {err.get('error_msg')}"
        if "response" not in data:
            return False, f"VK HTTP {resp.status_code}"
        return True, ""

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        """Fetch likes/comments/reposts/views for a VK wall post via wall.getById."""
        if not platform_post_id or not self.access_token or not self.owner_id:
            # A missing owner_id (the account's numeric group id) is the usual
            # silent cause of zeroed VK analytics — surface it for diagnosis.
            logger.info(
                "VK fetch_stats skipped: post_id=%s owner_id=%s token=%s",
                platform_post_id, self.owner_id, bool(self.access_token),
            )
            return StatsResult()

        posts_param = f"{self.owner_id}_{platform_post_id}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{_VK_API}/wall.getById",
                params={
                    "posts": posts_param,
                    "access_token": self.access_token,
                    "v": _VK_API_VERSION,
                },
            )

        if not resp.is_success:
            logger.warning("VK wall.getById HTTP %s for post %s", resp.status_code, posts_param)
            return StatsResult()

        data = resp.json()
        if "error" in data:
            logger.warning("VK API error for post %s: %s", posts_param, data["error"])
            return StatsResult()

        items = data.get("response", {}).get("items", [])
        if not items:
            return StatsResult()

        p = items[0]
        return StatsResult(
            likes=p.get("likes", {}).get("count", 0),
            comments=p.get("comments", {}).get("count", 0),
            shares=p.get("reposts", {}).get("count", 0),
            views=p.get("views", {}).get("count", 0),
            raw=data,
        )
