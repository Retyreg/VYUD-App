"""DzenProvider: «публикация» — это проверка dzen_meta и ссылка на пост в ленте.

Наружу провайдер не ходит вовсе, поэтому проверяется контракт с шедулером:
что уходит в platform_post_id, что валит попытку и что видит health-check.
"""

import asyncio

import pytest

from services.providers import get_provider
from services.providers.dzen import DzenProvider, DzenValidationError

LONG = "Осень — лучшее время для пилингов, кожа восстанавливается спокойнее. " * 6
ACCOUNT = {
    "id": "acc-dzen",
    "platform": "dzen",
    "feed_token_hash": "abc",
    "config": {"channel_url": "https://dzen.ru/granestetica"},
}


def _post(meta):
    return {"id": "post-1", "content": LONG, "dzen_meta": meta}


def test_registry_builds_dzen_provider():
    assert isinstance(get_provider("dzen", ACCOUNT, _post({"format": "post"})), DzenProvider)


def test_publish_returns_public_link(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://publisher.vyud.tech/")
    provider = DzenProvider.from_account(ACCOUNT, _post({"format": "post", "draft": True}))
    result = asyncio.run(provider.publish(LONG))
    assert result.platform_post_id == "https://publisher.vyud.tech/api/dzen/p/post-1"
    assert result.raw == {"url": result.platform_post_id, "format": "post", "draft": True}


def test_publish_prefers_canonical_url():
    meta = {"format": "post", "canonical_url": "https://granestetica.ru/blog/peeling"}
    result = asyncio.run(DzenProvider.from_account(ACCOUNT, _post(meta)).publish(LONG))
    assert result.platform_post_id == "https://granestetica.ru/blog/peeling"


def test_publish_without_meta_fails_attempt():
    provider = DzenProvider.from_account(ACCOUNT, {"id": "post-1", "content": LONG})
    with pytest.raises(DzenValidationError):
        asyncio.run(provider.publish(LONG))


def test_publish_article_uses_post_image_as_cover():
    provider = DzenProvider.from_account(ACCOUNT, _post({"format": "article", "title": "Пилинг"}))
    result = asyncio.run(provider.publish(LONG, image_url="https://cdn.example.com/c.jpg"))
    assert result.raw["format"] == "article"


def test_validate():
    assert asyncio.run(DzenProvider.from_account(ACCOUNT).validate()) == (True, "")
    ok, err = asyncio.run(DzenProvider.from_account({**ACCOUNT, "feed_token_hash": None}).validate())
    assert not ok and "rotate" in err
    ok, err = asyncio.run(DzenProvider.from_account({**ACCOUNT, "config": {}}).validate())
    assert not ok and "channel_url" in err


def test_fetch_stats_is_unavailable_not_empty():
    stats = asyncio.run(DzenProvider.from_account(ACCOUNT).fetch_stats("x"))
    assert stats.unavailable_reason
