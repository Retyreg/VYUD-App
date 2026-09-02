"""Telegram social provider."""

import html
import logging
import os
from typing import Optional

import httpx

from services.media_urls import is_own_media_url
from services.providers.base import PostResult, SocialProvider, StatsResult

logger = logging.getLogger(__name__)

# Reels Studio attaches rendered MP4s through the same image_url field posts
# have always used; Telegram needs sendVideo instead of sendPhoto for these.
_VIDEO_EXTENSIONS = (".mp4", ".mov", ".m4v", ".webm")

# Guard on the *download* of an attachment, independent of the upload-time cap
# in routers/media.py: an attachment URL can also arrive straight through the
# API/MCP without ever passing through our uploader.
_MAX_ATTACHMENT_MB = 20
_MAX_ATTACHMENT_BYTES = _MAX_ATTACHMENT_MB * 1024 * 1024


def _is_video_url(url: str) -> bool:
    path = url.split("?", 1)[0].split("#", 1)[0].lower()
    return path.endswith(_VIDEO_EXTENSIONS)


def _filename_from_url(url: str) -> str:
    """Last path segment, as a fallback display name for an attachment that
    arrived without one (e.g. a URL passed straight through the API)."""
    path = url.split("?", 1)[0].split("#", 1)[0]
    return _safe_filename(path.rsplit("/", 1)[-1]) or "file"


def _safe_filename(name: Optional[str]) -> str:
    """Strip what must never reach a multipart Content-Disposition header.

    The name is caller-supplied (API/MCP can set it without going through our
    uploader), and it is written verbatim into the sendDocument request — so
    drop CR/LF/quotes/path separators and cap the length here rather than
    trusting httpx's encoder to be the only line of defence.
    """
    cleaned = "".join(c for c in (name or "").strip() if c.isprintable() and c not in '"\\/\r\n')
    return cleaned[:150]


async def _download_bounded(client: httpx.AsyncClient, url: str, filename: str) -> bytes:
    """Fetch an attachment, refusing anything over the size limit.

    Streamed with a running counter rather than read whole then measured: a
    non-streaming read materialises the entire body before any check can run,
    so the limit would bound what we *send* but not what we allocate.
    """
    # Re-checked here, not only at the API boundary: this is the line where
    # the request actually leaves the process, and a stored row could predate
    # (or sidestep) the router's guard.
    if not is_own_media_url(url):
        raise ValueError(f"Attachment URL is not in our media storage: {url}")

    chunks: list[bytes] = []
    total = 0
    async with client.stream("GET", url) as resp:
        if not resp.is_success:
            raise ValueError(f"Could not fetch attachment (HTTP {resp.status_code}): {url}")
        declared = resp.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > _MAX_ATTACHMENT_BYTES:
            raise ValueError(f"Attachment {filename} is over the {_MAX_ATTACHMENT_MB}MB limit")
        async for chunk in resp.aiter_bytes():
            total += len(chunk)
            if total > _MAX_ATTACHMENT_BYTES:
                raise ValueError(f"Attachment {filename} is over the {_MAX_ATTACHMENT_MB}MB limit")
            chunks.append(chunk)
    return b"".join(chunks)


class TelegramProvider(SocialProvider):
    def __init__(self, bot_token: str, channel_id: str) -> None:
        self.bot_token = bot_token
        self.channel_id = channel_id

    @classmethod
    def from_account(cls, account: dict, post: Optional[dict] = None) -> "TelegramProvider":
        from services.encryption import decrypt_or_plaintext

        return cls(
            bot_token=decrypt_or_plaintext(account.get("token") or "") or os.getenv("TELEGRAM_BOT_TOKEN", ""),
            channel_id=account.get("channel_id") or os.getenv("TELEGRAM_CHAT_ID", ""),
        )

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        base_url = f"https://api.telegram.org/bot{self.bot_token}"

        # parse_mode=HTML rejects raw <, >, & (common in AI text and UTM URLs)
        # with HTTP 400 — the post would then fail and exhaust retries. We don't
        # emit intentional HTML markup, so escaping is lossless and makes plain
        # text always post. Telegram still auto-links URLs in escaped text.
        safe_content = html.escape(content or "")

        # Telegram fetches videos by URL server-side; a rendered Reel takes
        # longer than a photo, so give that call more room.
        is_video = bool(image_url) and _is_video_url(image_url)
        async with httpx.AsyncClient(timeout=120.0 if is_video else 30.0) as client:
            if is_video:
                resp = await client.post(
                    f"{base_url}/sendVideo",
                    json={
                        "chat_id": self.channel_id,
                        "video": image_url,
                        "caption": safe_content,
                        "parse_mode": "HTML",
                        "supports_streaming": True,
                    },
                )
            elif image_url:
                resp = await client.post(
                    f"{base_url}/sendPhoto",
                    json={
                        "chat_id": self.channel_id,
                        "photo": image_url,
                        "caption": safe_content,
                        "parse_mode": "HTML",
                    },
                )
            else:
                resp = await client.post(
                    f"{base_url}/sendMessage",
                    json={
                        "chat_id": self.channel_id,
                        "text": safe_content,
                        "parse_mode": "HTML",
                    },
                )

        # Telegram returns its error text in the JSON body even on 4xx —
        # surface it instead of a bare raise_for_status(), so posts.last_error
        # says e.g. "chat_id is empty" rather than just "400 Bad Request".
        try:
            result = resp.json()
        except ValueError:
            resp.raise_for_status()
            raise ValueError(f"Telegram API returned non-JSON (HTTP {resp.status_code})")
        if not result.get("ok"):
            raise ValueError(
                f"Telegram API error (HTTP {resp.status_code}): "
                f"{result.get('description', 'Unknown')}"
            )

        message_id = result.get("result", {}).get("message_id")
        platform_post_id = str(message_id) if message_id else None
        logger.info("Telegram message sent to %s, message_id=%s", self.channel_id, message_id)
        return PostResult(platform_post_id=platform_post_id, raw=result)

    async def send_attachments(self, attachments: list, reply_to: Optional[str] = None) -> None:
        """Send each attachment as its own sendDocument message.

        Called only after the post is already live and recorded as published,
        so a failure here means "the post went out, the files did not" — it is
        reported against the post rather than retried (see base.py).
        """
        base_url = f"https://api.telegram.org/bot{self.bot_token}"
        for index, attachment in enumerate(attachments or []):
            url = (attachment or {}).get("url") if isinstance(attachment, dict) else None
            if not url:
                continue
            filename = _safe_filename(attachment.get("filename")) or _filename_from_url(url)
            try:
                await self._send_document(base_url, url, filename, reply_to)
            except Exception as e:
                raise ValueError(
                    f"attachment {index + 1}/{len(attachments)} ({filename}) failed: {e}"
                ) from e

    async def _send_document(
        self,
        base_url: str,
        url: str,
        filename: str,
        reply_to: Optional[str],
    ) -> None:
        """Upload one file to Telegram as a document.

        The bytes are fetched and re-uploaded multipart rather than handing
        Telegram the URL: sending by URL makes the channel display the storage
        key (a uuid) as the file name, which defeats the point of attaching a
        named prompt file. Multipart lets us set the display name explicitly.
        """
        # follow_redirects stays off: routers/posts.py pins attachment URLs to
        # our own storage bucket, and a followed redirect would step straight
        # back out of that guarantee.
        async with httpx.AsyncClient(timeout=60.0, follow_redirects=False) as client:
            data = await _download_bounded(client, url, filename)

            payload = {"chat_id": self.channel_id}
            if reply_to:
                payload["reply_to_message_id"] = str(reply_to)
            resp = await client.post(
                f"{base_url}/sendDocument",
                data=payload,
                files={"document": (filename, data)},
            )

        try:
            result = resp.json()
        except ValueError:
            raise ValueError(f"Telegram API returned non-JSON (HTTP {resp.status_code})")
        if not result.get("ok"):
            raise ValueError(
                f"Telegram sendDocument error (HTTP {resp.status_code}): "
                f"{result.get('description', 'Unknown')}"
            )
        logger.info("Telegram document '%s' sent to %s", filename, self.channel_id)

    async def validate(self) -> "tuple[bool, str]":
        """Check the bot token is valid (getMe) and the bot can see the channel
        (getChat). A revoked token returns 401; losing channel access returns a
        descriptive error — both are surfaced to the UI."""
        if not self.bot_token:
            return False, "Не задан bot token"
        base_url = f"https://api.telegram.org/bot{self.bot_token}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            me = await client.get(f"{base_url}/getMe")
            if me.status_code == 401:
                return False, "Bot token недействителен (401)"
            if not me.is_success or not me.json().get("ok"):
                return False, f"getMe: {me.json().get('description', me.status_code)}"
            if self.channel_id:
                chat = await client.get(f"{base_url}/getChat", params={"chat_id": self.channel_id})
                if not chat.is_success or not chat.json().get("ok"):
                    return False, f"Нет доступа к каналу: {chat.json().get('description', chat.status_code)}"
        return True, ""

    def _public_username(self) -> Optional[str]:
        """Public channels are stored as @username (resolvable by TGStat);
        numeric -100… ids have no public link, so return None for those."""
        cid = (self.channel_id or "").strip()
        return cid[1:] if cid.startswith("@") else None

    async def _tgstat_post_views(self, platform_post_id: Optional[str]) -> int:
        """Per-post view count via TGStat (Bot API can't provide it). Best-effort:
        needs TGSTAT_API_KEY and a public @username channel; any failure → 0."""
        token = os.getenv("TGSTAT_API_KEY")
        username = self._public_username()
        if not token or not username or not platform_post_id:
            return 0
        post_link = f"https://t.me/{username}/{platform_post_id}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    "https://api.tgstat.ru/posts/stat",
                    params={"token": token, "postId": post_link},
                )
            data = resp.json() if resp.is_success else {}
            if data.get("status") != "ok":
                logger.warning("TGStat posts/stat for %s: %s", post_link, data.get("error") or resp.status_code)
                return 0
            return int(data.get("response", {}).get("viewsCount", 0) or 0)
        except Exception as e:
            logger.warning("TGStat views failed for %s: %s", post_link, e)
            return 0

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        """Subscriber count via Bot API + per-post views via TGStat (best-effort).

        A revoked bot token makes getChatMemberCount fail; we log and keep going
        (rather than raising) so it isn't recorded as a hard post failure and so
        TGStat views can still be collected.
        """
        if not self.bot_token or not self.channel_id:
            return StatsResult()

        subscribers = 0
        raw: dict = {}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://api.telegram.org/bot{self.bot_token}/getChatMemberCount",
                params={"chat_id": self.channel_id},
            )
        data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.is_success and data.get("ok"):
            subscribers = data.get("result", 0) or 0
            raw = data
        else:
            logger.warning(
                "Telegram getChatMemberCount %s for %s: %s",
                resp.status_code, self.channel_id, data.get("description") or resp.text[:120],
            )

        views = await self._tgstat_post_views(platform_post_id)
        return StatsResult(subscribers=subscribers, views=views, raw=raw)
