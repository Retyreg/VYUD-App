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
        # Error 27 ("method is unavailable with group auth") on the upload chain
        # is always a token-type problem; say which field is wrong instead of
        # echoing VK. Diagnose any token with groups.getTokenPermissions
        # (community → permission list, user → error 5), see
        # docs/ADMIN_ONBOARDING.md §2.
        if code == 27 and step in ("getMessagesUploadServer", "saveMessagesPhoto"):
            raise ValueError(
                "VK API error at {step} 27: этот путь загрузки рассчитан на ключ "
                "доступа сообщества, а в поле «Новый токен» VK-аккаунта лежит "
                "что-то другое (скорее всего пользовательский токен). Проверьте "
                "тип токена через groups.getTokenPermissions.".format(step=step)
            )
        if code == 27 and step in ("getWallUploadServer", "saveWallPhoto"):
            raise ValueError(
                "VK API error at {step} 27: в поле «Ключ доступа пользователя» "
                "VK-аккаунта лежит токен сообщества, а не пользователя, либо "
                "пользователь не админ сообщества. Поле необязательное — "
                "очистите его или вставьте настоящий пользовательский токен.".format(step=step)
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


async def _upload_photo(
    client: httpx.AsyncClient,
    access_token: str,
    owner_id: Optional[str],
    image_bytes: bytes,
    *,
    via: str,
) -> str:
    """Run one VK photo upload chain and return a wall.post attachment string
    in the form "photo{owner_id}_{media_id}".

    ``via="messages"`` — photos.getMessagesUploadServer / saveMessagesPhoto.
    The only upload server a *community* token may call, BUT the resulting
    photo does not render on the wall: wall.post accepts the attachment and
    returns a post_id, and the published post shows text only (verified
    live 2026-09-19, post wall-235903023_64). Kept for reference; NOT used
    for wall posts.

    ``via="wall"`` — photos.getWallUploadServer / saveWallPhoto. Refused for
    community tokens (VK error 27, VKCOM/vk-api-schema#242); needs a VK
    *user* token of a community admin. Kept as the fallback for accounts
    that still carry one.
    """
    group_id = _group_id_param(owner_id)
    if via == "wall":
        server_method, server_step = "photos.getWallUploadServer", "getWallUploadServer"
        save_method, save_step = "photos.saveWallPhoto", "saveWallPhoto"
        scope: dict = {"group_id": group_id} if group_id else {}
    elif via == "messages":
        server_method, server_step = "photos.getMessagesUploadServer", "getMessagesUploadServer"
        save_method, save_step = "photos.saveMessagesPhoto", "saveMessagesPhoto"
        scope = {}
    else:  # pragma: no cover - programmer error
        raise ValueError(f"unknown upload path {via!r}")

    # 1. Get an upload server URL.
    params: dict = {"access_token": access_token, "v": _VK_API_VERSION, **scope}
    resp = await client.post(f"{_VK_API}/{server_method}", data=params)
    resp.raise_for_status()
    upload_server = _check_vk_error(resp.json(), server_step)
    upload_url = upload_server.get("response", {}).get("upload_url")
    if not upload_url:
        raise ValueError(f"VK {server_step} returned no upload_url")

    # 2. Upload the (already downloaded) image to the VK upload server.
    files = {"photo": ("photo.jpg", image_bytes, "image/jpeg")}
    up_resp = await client.post(upload_url, files=files)
    up_resp.raise_for_status()
    uploaded = up_resp.json()  # {"server": ..., "photo": ..., "hash": ...}
    _check_vk_error(uploaded, "photo upload")
    if not uploaded.get("photo") or uploaded.get("photo") == "[]":
        raise ValueError("VK photo upload returned an empty photo payload")

    # 3. Save the uploaded photo.
    save_params: dict = {
        "access_token": access_token,
        "v": _VK_API_VERSION,
        "server": uploaded.get("server"),
        "photo": uploaded.get("photo"),
        "hash": uploaded.get("hash"),
        **scope,
    }
    save_resp = await client.post(f"{_VK_API}/{save_method}", data=save_params)
    save_resp.raise_for_status()
    saved = _check_vk_error(save_resp.json(), save_step)
    saved_items = saved.get("response", [])
    if not saved_items:
        raise ValueError(f"VK {save_step} returned no photo")

    # 4. Both save methods return owner_id with the correct sign.
    photo = saved_items[0]
    return f"photo{photo.get('owner_id')}_{photo.get('id')}"


async def _upload_photo_for_wall(
    client: httpx.AsyncClient,
    community_token: str,
    user_token: Optional[str],
    owner_id: Optional[str],
    image_url: str,
) -> str:
    """Upload an image for a wall post, or fail loudly.

    Only the wall upload server produces a photo that actually renders in a
    wall post, and only a VK *user* token may call it. A community token has
    no working path: the messages upload server accepts the file but the
    photo silently drops out of the published post (see _upload_photo).
    So without a user token this raises BEFORE wall.post — a loud "failed"
    with a clear reason beats a published post whose picture is missing.

    The source image is downloaded first: a dead CDN URL is a content
    problem and should be reported as such, not as a token problem.
    """
    if not user_token:
        raise ValueError(
            "VK: для поста с картинкой нужен пользовательский токен («Ключ доступа "
            "пользователя» в настройках VK-аккаунта). Ключ доступа сообщества не "
            "может загрузить фото на стену, а фото из messages-альбома в посте не "
            "отображается. Пока токена нет — публикуйте в VK без картинки."
        )
    img_resp = await client.get(image_url, follow_redirects=True)
    img_resp.raise_for_status()
    image_bytes = img_resp.content
    if not image_bytes:
        raise ValueError(f"VK image download returned an empty body: {image_url}")
    return await _upload_photo(client, user_token, owner_id, image_bytes, via="wall")


class VKProvider(SocialProvider):
    def __init__(
        self,
        access_token: str,
        owner_id: Optional[str],
        upload_token: Optional[str] = None,
    ) -> None:
        self.access_token = access_token
        self.owner_id = owner_id  # negative numeric ID for groups, e.g. "-123456"
        # Optional VK *user* token, required for image posts: only the wall
        # upload server yields a photo that renders in a wall post, and only a
        # user token may call it. Without it, publish() with image_url fails
        # loudly instead of posting text-only (2026-09-19 finding).
        self.upload_token = upload_token

    @classmethod
    def from_account(cls, account: dict, post: Optional[dict] = None) -> "VKProvider":
        from services.encryption import decrypt_or_plaintext

        upload = decrypt_or_plaintext(account.get("upload_token") or "") or None
        return cls(
            access_token=decrypt_or_plaintext(account.get("token") or "") or os.getenv("VK_ACCESS_TOKEN", ""),
            owner_id=account.get("channel_id") or None,
            upload_token=upload or os.getenv("VK_UPLOAD_TOKEN", "") or None,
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

        async with httpx.AsyncClient(timeout=60.0) as client:
            if image_url:
                # Needs the user token; raises before wall.post when absent so
                # the post lands in "failed" with a reason, not text-only.
                params["attachments"] = await _upload_photo_for_wall(
                    client, self.access_token, self.upload_token, self.owner_id, image_url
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
