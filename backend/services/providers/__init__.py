"""Factory for social platform providers."""

from services.providers.base import PartialPublishError, PostResult, SocialProvider, StatsResult
from services.providers.instagram import InstagramProvider
from services.providers.linkedin import LinkedInProvider
from services.providers.ok import OKProvider
from services.providers.telegram import TelegramProvider
from services.providers.vk import VKProvider
from services.providers.x import XProvider

_REGISTRY: dict[str, type[SocialProvider]] = {
    "telegram": TelegramProvider,
    "linkedin": LinkedInProvider,
    "vk": VKProvider,
    "instagram": InstagramProvider,
    "x": XProvider,
    "ok": OKProvider,
}


def get_provider(platform: str, account: dict) -> SocialProvider:
    """Return a ready-to-use SocialProvider for the given platform and account row."""
    provider_cls = _REGISTRY.get(platform)
    if not provider_cls:
        raise ValueError(f"Unsupported platform: {platform!r}")
    return provider_cls.from_account(account)


__all__ = [
    "SocialProvider",
    "PostResult",
    "StatsResult",
    "PartialPublishError",
    "TelegramProvider",
    "LinkedInProvider",
    "VKProvider",
    "InstagramProvider",
    "XProvider",
    "OKProvider",
    "get_provider",
]
