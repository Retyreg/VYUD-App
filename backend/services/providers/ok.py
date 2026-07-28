"""Odnoklassniki (OK.ru) social provider.

OK's REST API (fb.do) signs every request with an md5-based signature scheme
rather than a bearer header, and posts to a group wall via the generic
mediatopic.post method (there is no dedicated "wall.post" like VK). Image
posting is a two-step chain (get an upload URL, POST the bytes, then attach
the returned photo token) similar in shape to VK's photo upload chain but
using its own endpoints and payload shapes.

Token refresh is NOT handled in this provider — see _call()'s docstring.
"""

import hashlib
import json
import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider, StatsResult

logger = logging.getLogger(__name__)

OK_API_BASE = "https://api.ok.ru/fb.do"

_APP_KEY = os.getenv("OK_APP_KEY", "")
_APP_SECRET = os.getenv("OK_APP_SECRET", "")


def _sign(params: dict, access_token: str) -> str:
    """OK's request signature: md5(sorted "key=value" concat + secret_key).

    secret_key = md5(access_token + application_secret_key). Params are
    sorted by key ascending and concatenated with NO separators, using raw
    (pre-URL-encoded) values — access_token and sig themselves are excluded
    from the signed set (per OK's documented algorithm).
    """
    signable = {k: v for k, v in params.items() if k not in ("access_token", "sig")}
    base = "".join(f"{k}={signable[k]}" for k in sorted(signable))
    secret = hashlib.md5((access_token + _APP_SECRET).encode()).hexdigest()
    return hashlib.md5((base + secret).encode()).hexdigest()


async def _call(method: str, access_token: str, **params) -> dict:
    """Call one OK REST method and return its parsed JSON response.

    Deliberately does NOT attempt to refresh-and-retry on an auth error (e.g.
    error_code 102, session expired/invalid). Token refresh is the scheduler's
    responsibility (_ensure_fresh_ok_token runs BEFORE the provider is even
    constructed — see services/scheduler.py), same as every other provider in
    this codebase. Refreshing here too would duplicate that logic and risk a
    double-refresh race (two refreshes racing to consume/rotate the same
    refresh_token). So on any error_code, just raise cleanly and let the
    scheduler's normal failed-post retry state machine handle it.
    """
    all_params: dict = {
        "application_key": _APP_KEY,
        "method": method,
        "format": "json",
        **{k: v for k, v in params.items() if v is not None},
    }
    all_params["access_token"] = access_token
    all_params["sig"] = _sign(all_params, access_token)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # POST rather than GET — `attachment` (JSON-encoded media payload) can
        # be long enough to risk truncation/URL-length limits as a query string.
        resp = await client.post(OK_API_BASE, data=all_params)

    # Check for OK's own error body BEFORE raise_for_status(). VK is known to
    # return HTTP 200 with an {"error": {...}} body; OK's fb.do is not
    # confirmed to follow the same convention (it may 4xx on API-level errors
    # instead), so parse the body first whenever possible and surface OK's own
    # error_code/error_msg — a generic HTTPStatusError from raise_for_status()
    # would otherwise shadow the clean message this is meant to produce.
    try:
        result = resp.json()
    except ValueError:
        result = None
    if isinstance(result, dict) and "error_code" in result:
        raise ValueError(
            f"OK API error at {method} {result.get('error_code')}: {result.get('error_msg')}"
        )

    resp.raise_for_status()
    if result is None:
        raise ValueError(f"OK API returned a non-JSON response at {method}")
    return result


async def upload_group_photo(access_token: str, gid: str, image_bytes: bytes) -> Optional[str]:
    """Run OK's photo upload chain and return a photo token for mediatopic.post.

    Returns None (never raises) on any failure in the chain — a failed upload
    should fall back to a text-only post, not fail the whole publish.
    """
    try:
        upload_info = await _call("photosV2.getUploadUrl", access_token, gid=gid, count=1)
        upload_url = upload_info.get("upload_url")
        if not upload_url:
            logger.warning("OK photosV2.getUploadUrl returned no upload_url: %s", upload_info)
            return None

        async with httpx.AsyncClient(timeout=60.0) as client:
            # Pre-signed upload URL — plain multipart POST, not part of the
            # signed fb.do call scheme.
            up_resp = await client.post(
                upload_url, files={"pic1": ("photo.jpg", image_bytes, "image/jpeg")}
            )
        up_resp.raise_for_status()
        uploaded = up_resp.json()

        photos = uploaded.get("photos") or {}
        if not photos:
            logger.warning("OK photo upload returned no photos: %s", uploaded)
            return None
        first_photo = next(iter(photos.values()))
        token = first_photo.get("token")
        if not token:
            logger.warning("OK photo upload returned no token: %s", uploaded)
            return None
        return token
    except Exception as e:
        logger.warning("OK photo upload chain failed, falling back to text-only: %s", e)
        return None


class OKProvider(SocialProvider):
    def __init__(self, access_token: str, gid: str) -> None:
        self.access_token = access_token
        self.gid = gid  # OK group id, e.g. "70000054103606"

    @classmethod
    def from_account(cls, account: dict) -> "OKProvider":
        from services.encryption import decrypt_or_plaintext

        return cls(
            access_token=decrypt_or_plaintext(account.get("token") or ""),
            gid=account.get("channel_id") or "",
        )

    # attachments is accepted and ignored: only Telegram sends files today,
    # and the scheduler passes the field to every provider uniformly.
    async def publish(
        self,
        content: str,
        image_url: Optional[str] = None,
        attachments: Optional[list] = None,
    ) -> PostResult:
        media: list = [{"type": "text", "text": content}]

        if image_url:
            photo_token = None
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    img_resp = await client.get(image_url, follow_redirects=True)
                img_resp.raise_for_status()
                photo_token = await upload_group_photo(self.access_token, self.gid, img_resp.content)
            except Exception as e:
                # Downloading the source image is just as fallback-worthy as the
                # upload chain itself (upload_group_photo already catches its own
                # failures) — a 404/timeout on image_url must not crash the whole
                # publish when a text-only post is the graceful degradation.
                logger.warning("OK image download failed, falling back to text-only: %s", e)
            if photo_token:
                media.append({"type": "photo", "list": [{"id": photo_token}]})
            # else: log already happened above or inside upload_group_photo —
            # continue with a text-only post rather than failing the publish.

        attachment = {"media": media}
        result = await _call(
            "mediatopic.post",
            self.access_token,
            type="GROUP_THEME",
            gid=self.gid,
            onBehalfOfGroup="true",
            attachment=json.dumps(attachment, ensure_ascii=False),
        )

        # OK's response shape for the created topic id isn't consistently
        # documented — handle both a bare string/int and a {"topic_id": ...}
        # wrapper defensively.
        topic_id = result.get("topic_id") if isinstance(result, dict) else result
        logger.info("OK post published, topic_id=%s gid=%s", topic_id, self.gid)
        return PostResult(platform_post_id=str(topic_id) if topic_id else None, raw=result)

    async def validate(self) -> "tuple[bool, str]":
        """Cheap whoami-style check — users.getCurrentUser confirms the token
        is live before we ever attempt a real post."""
        if not self.access_token:
            return False, "Нет access token"
        try:
            await _call("users.getCurrentUser", self.access_token)
        except ValueError as e:
            return False, str(e)
        except Exception as e:
            return False, f"OK API error: {e}"
        return True, ""
