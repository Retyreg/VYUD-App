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
    Works with the *community* token (the one every VK account has), and the
    saved photo is owned by the community (owner_id = -group), so wall.post
    from_group=1 attaches it fine. Verified live 2026-09-17 against the VYUD
    AI community with its community token.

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
    """Upload an image for a wall post using whatever credentials the account
    has, preferring the path that needs no second secret.

    Primary: the community token via the messages upload server. Fallback:
    the wall upload server with the user token, only when one is configured
    and the primary path failed — legacy accounts set up before the
    messages path existed. Both failures are reported together so a log line
    tells the whole story.

    The source image is downloaded once, up front: a dead CDN URL is a
    content problem, not a token problem, so it must not trigger (and be
    re-downloaded by) the fallback.
    """
    img_resp = await client.get(image_url, follow_redirects=True)
    img_resp.raise_for_status()
    image_bytes = img_resp.content
    if not image_bytes:
        raise ValueError(f"VK image download returned an empty body: {image_url}")

    try:
        return await _upload_photo(client, community_token, owner_id, image_bytes, via="messages")
    except (ValueError, httpx.HTTPError) as primary:
        if not user_token:
            raise
        logger.warning(
            "VK photo upload via community token failed (%s); retrying via user token", primary
        )
        try:
            return await _upload_photo(client, user_token, owner_id, image_bytes, via="wall")
        except (ValueError, httpx.HTTPError) as fallback:
            raise ValueError(f"{primary}; fallback via user token: {fallback}") from fallback


class VKProvider(SocialProvider):
    def __init__(
        self,
        access_token: str,
        owner_id: Optional[str],
        upload_token: Optional[str] = None,
    ) -> None:
        self.access_token = access_token
        self.owner_id = owner_id  # negative numeric ID for groups, e.g. "-123456"
        # Optional VK *user* token, used only as a fallback for the photo-upload
        # chain (wall upload server). Since 2026-09-17 the primary path uploads
        # with the community token via the messages upload server, so a user
        # token is no longer required for image posts — VK has blocked the
        # legacy implicit-flow apps that used to mint one (vkhost/Kate Mobile).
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
                # Community token uploads via the messages upload server; the
                # saved photo is group-owned, so wall.post attaches it as-is.
                # A configured user token is only a fallback.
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
