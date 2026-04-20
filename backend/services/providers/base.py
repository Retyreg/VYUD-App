"""Abstract base for all social platform providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PostResult:
    platform_post_id: Optional[str] = None
    raw: dict = field(default_factory=dict)


class SocialProvider(ABC):
    """Uniform interface for posting to any social platform.

    Each provider is constructed with credentials via from_account(),
    then publish() is called to post content.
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
