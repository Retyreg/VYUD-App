"""Telegram social provider."""

import html
import logging
import os
from typing import Optional

import httpx

from services.providers.base import (
    PostResult,
    SocialProvider,
    StatsResult,
    TELEGRAM_CAPTION_LIMIT,
    TELEGRAM_TEXT_LIMIT,
    clamp_text,
)

logger = logging.getLogger(__name__)


class TelegramProvider(SocialProvider):
    def __init__(self, bot_token: str, channel_id: str) -> None:
        self.bot_token = bot_token
        self.channel_id = channel_id

    @classmethod
    def from_account(cls, account: dict) -> "TelegramProvider":
        from services.encryption import decrypt_or_plaintext

        return cls(
            bot_token=decrypt_or_plaintext(account.get("token") or "") or os.getenv("TELEGRAM_BOT_TOKEN", ""),
            channel_id=account.get("channel_id") or os.getenv("TELEGRAM_CHAT_ID", ""),
        )

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        base_url = f"https://api.telegram.org/bot{self.bot_token}"

        # Clamp to Telegram's limit (lower for a photo caption than a plain
        # message) BEFORE escaping: Telegram counts the parsed text length, so
        # raw-content length is what its limit applies to. Over-limit content
        # otherwise gets a deterministic 400 and burns every scheduler retry.
        limit = TELEGRAM_CAPTION_LIMIT if image_url else TELEGRAM_TEXT_LIMIT
        content = clamp_text(content, limit, label="Telegram")

        # parse_mode=HTML rejects raw <, >, & (common in AI text and UTM URLs)
        # with HTTP 400 — the post would then fail and exhaust retries. We don't
        # emit intentional HTML markup, so escaping is lossless and makes plain
        # text always post. Telegram still auto-links URLs in escaped text.
        safe_content = html.escape(content or "")

        async with httpx.AsyncClient(timeout=30.0) as client:
            if image_url:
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

        resp.raise_for_status()
        result = resp.json()
        if not result.get("ok"):
            raise ValueError(f"Telegram API error: {result.get('description', 'Unknown')}")

        message_id = result.get("result", {}).get("message_id")
        platform_post_id = str(message_id) if message_id else None
        logger.info("Telegram message sent to %s, message_id=%s", self.channel_id, message_id)
        return PostResult(platform_post_id=platform_post_id, raw=result)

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
