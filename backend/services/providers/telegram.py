"""Telegram social provider."""

import logging
import os
from typing import Optional

import httpx

from services.providers.base import PostResult, SocialProvider, StatsResult

logger = logging.getLogger(__name__)


class TelegramProvider(SocialProvider):
    def __init__(self, bot_token: str, channel_id: str) -> None:
        self.bot_token = bot_token
        self.channel_id = channel_id

    @classmethod
    def from_account(cls, account: dict) -> "TelegramProvider":
        return cls(
            bot_token=account.get("token") or os.getenv("TELEGRAM_BOT_TOKEN", ""),
            channel_id=account.get("channel_id") or os.getenv("TELEGRAM_CHAT_ID", ""),
        )

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        base_url = f"https://api.telegram.org/bot{self.bot_token}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            if image_url:
                resp = await client.post(
                    f"{base_url}/sendPhoto",
                    json={
                        "chat_id": self.channel_id,
                        "photo": image_url,
                        "caption": content,
                        "parse_mode": "HTML",
                    },
                )
            else:
                resp = await client.post(
                    f"{base_url}/sendMessage",
                    json={
                        "chat_id": self.channel_id,
                        "text": content,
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

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        """Telegram Bot API exposes a channel subscriber count, not per-post metrics."""
        if not self.bot_token or not self.channel_id:
            return StatsResult()

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://api.telegram.org/bot{self.bot_token}/getChatMemberCount",
                params={"chat_id": self.channel_id},
            )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise ValueError(data.get("description", "Telegram API error"))

        return StatsResult(subscribers=data.get("result", 0), raw=data)
