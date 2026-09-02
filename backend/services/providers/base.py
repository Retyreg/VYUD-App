"""Abstract base for all social platform providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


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
    # Set when the platform cannot serve stats for this post AT ALL — a missing
    # API product/permission, not a post that merely has no engagement yet.
    # Distinguishes "we know we'll never get numbers here" from "zero so far",
    # so callers can stay quiet about the former instead of logging it per post
    # on every refresh tick. Providers set it; is_empty() deliberately ignores
    # it (it describes availability, not the counters).
    unavailable_reason: Optional[str] = None

    def is_empty(self) -> bool:
        """True when no metric carries meaningful data (all counters zero)."""
        return not (
            self.views or self.likes or self.comments or self.shares or self.subscribers
        )


class PartialPublishError(Exception):
    """A multi-step publish (e.g. a thread) partially succeeded before failing.

    Callers MUST NOT respond to this by blindly retrying publish() from
    scratch — the content is re-read fresh from the DB and posted from step
    one again, duplicating whatever already went out. Carries a PostResult so
    the caller can still record what did publish (e.g. the thread's anchor
    tweet id) instead of losing it.
    """

    def __init__(self, partial_result: PostResult, message: str) -> None:
        self.partial_result = partial_result
        super().__init__(message)


class SocialProvider(ABC):
    """Uniform interface for posting to any social platform.

    Each provider is constructed with credentials via from_account(),
    then publish() is called to post content. fetch_stats() returns
    engagement metrics for an already-published post.
    """

    @classmethod
    @abstractmethod
    def from_account(cls, account: dict, post: Optional[dict] = None) -> "SocialProvider":
        """Build provider from a publisher_accounts DB row.

        ``post`` is the row being published, passed only where there is one
        (the scheduler's publish path). Every provider that talks to an
        external API ignores it: the account alone is what authenticates, and
        publish() already receives the content. It exists for `blog`, which
        publishes into our own database and needs fields that a flat
        ``content`` string cannot carry — title, slug, locale. Handing it in at
        construction (rather than via a setter after the fact) keeps the object
        either fully usable or not built at all.
        """
        ...

    @abstractmethod
    async def publish(
        self,
        content: str,
        image_url: Optional[str] = None,
    ) -> PostResult:
        """Publish content and return a PostResult with platform post ID."""
        ...

    async def send_attachments(
        self,
        attachments: list,
        reply_to: Optional[str] = None,
    ) -> None:
        """Send the post's files, after publish() has already put it live.

        Deliberately a separate call rather than an argument to publish(): the
        caller persists the published status and platform_post_id *first*, so
        a crash while uploading files can never leave a post that is already
        in the channel looking unpublished — which is what would later get it
        published a second time. Failures here are therefore about the files
        only; the post itself has succeeded by definition.

        ``attachments`` is [{"url", "filename", "size"}]. Default is a no-op:
        only Telegram can send files today.
        """
        return None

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

