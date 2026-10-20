"""Factory for social platform providers."""

from typing import Optional

from services.providers.base import PartialPublishError, PostResult, SocialProvider, StatsResult
from services.providers.blog import BlogProvider, BlogValidationError
from services.providers.dzen import DzenProvider, DzenValidationError
from services.providers.instagram import InstagramProvider
from services.providers.linkedin import LinkedInProvider
from services.providers.ok import OKProvider
from services.providers.telegram import TelegramProvider
from services.providers.vk import VKProvider
from services.providers.x import XProvider

# Набор платформ живёт здесь, а не в БД: `posts.platform` и
# `publisher_accounts.platform` — обычный varchar без enum и без CHECK, так что
# новая платформа не требует ни одной миграции.
_REGISTRY: dict[str, type[SocialProvider]] = {
    "telegram": TelegramProvider,
    "linkedin": LinkedInProvider,
    "vk": VKProvider,
    "instagram": InstagramProvider,
    "x": XProvider,
    "ok": OKProvider,
    "blog": BlogProvider,
    "dzen": DzenProvider,
}


def get_provider(
    platform: str, account: dict, post: Optional[dict] = None
) -> SocialProvider:
    """Return a ready-to-use SocialProvider for the given platform and account row.

    ``post`` is optional because two of the three call sites have no post to
    give: analytics refresh and the account health check build a provider from
    the account alone. Only the publish path passes it, and only `blog` and `dzen`
    read it — see SocialProvider.from_account.
    """
    provider_cls = _REGISTRY.get(platform)
    if not provider_cls:
        raise ValueError(f"Unsupported platform: {platform!r}")
    return provider_cls.from_account(account, post)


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
    "BlogProvider",
    "BlogValidationError",
    "DzenProvider",
    "DzenValidationError",
    "get_provider",
]
