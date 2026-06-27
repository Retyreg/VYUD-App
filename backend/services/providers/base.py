"""Abstract base for all social platform providers."""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

# Per-platform text length ceilings (characters). Posting content longer than
# these makes the platform API reject the request with a 400 — a *deterministic*
# failure that the scheduler would otherwise retry to exhaustion before marking
# the post 'failed'. We clamp the text to fit so the post still goes out.
#   * Telegram: a photo caption is capped far lower than a plain message.
#   * Instagram: single caption limit (it always posts with an image).
#   * VK: wall posts allow a lot; this is a safe ceiling that almost never trims.
TELEGRAM_CAPTION_LIMIT = 1024   # sendPhoto caption
TELEGRAM_TEXT_LIMIT = 4096      # sendMessage text
INSTAGRAM_CAPTION_LIMIT = 2200
VK_MESSAGE_LIMIT = 16000

_ELLIPSIS = "…"


def clamp_text(text: Optional[str], limit: int, *, label: str = "post") -> str:
    """Trim `text` to at most `limit` characters, appending an ellipsis when it
    had to be cut. Prefers breaking on the last whitespace near the end so a
    word isn't split; falls back to a hard cut. No-op when already within limit.

    Note: counts Unicode code points, not UTF-16 units, so a caption packed with
    astral emoji right at the boundary can still marginally exceed a platform's
    own UTF-16 count. Rare; the scheduler still handles the resulting failure.
    """
    if not text:
        return ""
    if len(text) <= limit:
        return text

    logger.warning(
        "%s content %d chars exceeds %d-char limit — truncating",
        label, len(text), limit,
    )
    budget = max(limit - len(_ELLIPSIS), 0)
    cut = text[:budget]
    # Break on a word boundary if one sits reasonably close to the cut point.
    space = cut.rfind(" ")
    if space > 0 and space >= budget - 30:
        cut = cut[:space]
    return cut.rstrip() + _ELLIPSIS


@dataclass
class PostResult:
    platform_post_id: Optional[str] = None
    raw: dict = field(default_factory=dict)


@dataclass
class StatsResult:
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    subscribers: int = 0
    raw: dict = field(default_factory=dict)

    def is_empty(self) -> bool:
        """True when no metric carries meaningful data (all counters zero)."""
        return not (
            self.views or self.likes or self.comments or self.shares or self.subscribers
        )


class SocialProvider(ABC):
    """Uniform interface for posting to any social platform.

    Each provider is constructed with credentials via from_account(),
    then publish() is called to post content. fetch_stats() returns
    engagement metrics for an already-published post.
    """

    @classmethod
    @abstractmethod
    def from_account(cls, account: dict) -> "SocialProvider":
        """Build provider from a publisher_accounts DB row."""
        ...

    @abstractmethod
    async def publish(
        self,
        content: str,
        image_url: Optional[str] = None,
    ) -> PostResult:
        """Publish content and return a PostResult with platform post ID."""
        ...

    async def fetch_stats(
        self,
        platform_post_id: Optional[str] = None,
    ) -> StatsResult:
        """Fetch engagement metrics for a published post.

        Default returns an empty StatsResult; providers override this with
        platform-specific logic. May raise on hard auth errors so callers can
        log them; returns an empty StatsResult when there is nothing to record.
        """
        return StatsResult()

    async def validate(self) -> "tuple[bool, str]":
        """Cheaply check the account's credentials are still usable.

        Returns (ok, error_message). A lightweight "whoami"-style call per
        platform so the UI can flag revoked tokens / lost channel access
        instead of discovering them only when a post silently fails. Default
        assumes valid; providers override with a real check.
        """
        return True, ""

