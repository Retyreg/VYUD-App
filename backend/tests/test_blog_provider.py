"""BlogProvider: валидация статьи, идемпотентная запись, ревалидация сайта.

Внешнего API у этой платформы нет — «публикация» это запись в собственную
схему `blog` плюс сброс кэша сайта. Проверяется то, что при отсутствии живого
API проверить больше нечем и негде: какие запросы уходят, с какими
заголовками, и что происходит, когда любой из двух шагов падает.
"""

import asyncio

import pytest

from services.providers.blog import (
    BlogProvider,
    BlogValidationError,
    reading_time_minutes,
)

ACCOUNT = {
    "id": "acc-1",
    "platform": "blog",
    "token": "секрет-ревалидации",
    "channel_id": "https://vatyutov.com",
    "config": {"site_url": "https://vatyutov.com", "default_locale": "ru"},
}

POST = {
    "id": "post-42",
    "content": "Тело статьи в markdown.",
    "blog_meta": {"title": "Заголовок", "slug": "zagolovok", "locale": "ru"},
}


class _Response:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload if payload is not None else []
        self.text = text

    @property
    def is_success(self):
        return 200 <= self.status_code < 300

    def json(self):
        return self._payload

    def raise_for_status(self):
        if not self.is_success:
            raise RuntimeError(f"HTTP {self.status_code}")


class _FakeClient:
    """Пишет все запросы в общий журнал и отдаёт заранее заданные ответы."""

    def __init__(self, log, responses):
        self._log = log
        self._responses = responses

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def _next(self, method, url, kwargs):
        self._log.append({"method": method, "url": url, **kwargs})
        key = next((k for k in self._responses if k in url), None)
        if key is None:
            raise AssertionError(f"неожиданный запрос: {method} {url}")
        queue = self._responses[key]
        return queue.pop(0) if isinstance(queue, list) else queue

    async def get(self, url, **kwargs):
        return self._next("GET", url, kwargs)

    async def post(self, url, **kwargs):
        return self._next("POST", url, kwargs)


def _install(monkeypatch, responses):
    """Подменить httpx.AsyncClient внутри модуля; вернуть журнал запросов."""
    from services.providers import blog as blog_module

    log = []
    monkeypatch.setattr(
        blog_module.httpx, "AsyncClient", lambda *a, **k: _FakeClient(log, responses)
    )
    monkeypatch.setattr(blog_module, "SUPABASE_URL", "https://db.example")
    monkeypatch.setattr(blog_module, "SUPABASE_SERVICE_KEY", "service-key")
    return log


# ───────────────────────────────────────────────────────────── from_account


def test_from_account_reads_config():
    provider = BlogProvider.from_account(ACCOUNT, POST)
    assert provider.site_url == "https://vatyutov.com"
    assert provider.default_locale == "ru"
    assert provider.revalidate_secret == "секрет-ревалидации"


def test_from_account_falls_back_to_channel_id_when_config_is_empty():
    account = {**ACCOUNT, "config": None}
    assert BlogProvider.from_account(account).site_url == "https://vatyutov.com"


def test_from_account_without_site_url_refuses_to_build():
    account = {**ACCOUNT, "config": {}, "channel_id": None}
    with pytest.raises(BlogValidationError, match="site_url"):
        BlogProvider.from_account(account)


def test_from_account_without_secret_refuses_to_build():
    with pytest.raises(BlogValidationError, match="секрет"):
        BlogProvider.from_account({**ACCOUNT, "token": ""})


def test_unknown_default_locale_falls_back_to_en():
    account = {**ACCOUNT, "config": {"site_url": "https://x.test", "default_locale": "de"}}
    assert BlogProvider.from_account(account).default_locale == "en"


def test_trailing_slash_in_site_url_does_not_double_up():
    account = {**ACCOUNT, "config": {"site_url": "https://vatyutov.com/", "default_locale": "ru"}}
    assert BlogProvider.from_account(account).site_url == "https://vatyutov.com"


# ───────────────────────────────────────────────────────────────── валидация


@pytest.mark.parametrize(
    "meta, content, expected",
    [
        ({"slug": "s", "locale": "ru"}, "тело", "title"),
        ({"title": "T", "locale": "ru"}, "тело", "slug"),
        ({"title": "T", "slug": "s", "locale": "ru"}, "   ", "body"),
    ],
)
def test_missing_required_fields_are_named_in_the_error(meta, content, expected):
    provider = BlogProvider.from_account(ACCOUNT, {**POST, "blog_meta": meta})
    with pytest.raises(BlogValidationError, match=expected):
        asyncio.run(provider.publish(content))


def test_unknown_locale_is_rejected():
    post = {**POST, "blog_meta": {**POST["blog_meta"], "locale": "de"}}
    provider = BlogProvider.from_account(ACCOUNT, post)
    with pytest.raises(BlogValidationError, match="локаль"):
        asyncio.run(provider.publish("тело"))


@pytest.mark.parametrize("slug", ["Заголовок", "с пробелом", "-leading", "trailing-", "double--dash"])
def test_slug_must_be_url_safe(slug):
    post = {**POST, "blog_meta": {**POST["blog_meta"], "slug": slug}}
    provider = BlogProvider.from_account(ACCOUNT, post)
    with pytest.raises(BlogValidationError, match="[Ss]lug"):
        asyncio.run(provider.publish("тело"))


def test_slug_in_upper_case_is_normalised_not_rejected(monkeypatch):
    """Регистр — это опечатка, а не ошибка: приводим к нижнему и публикуем."""
    log = _install(
        monkeypatch,
        {
            "/rest/v1/posts": [_Response(200, []), _Response(201, [{"id": "r1"}])],
            "/api/revalidate": _Response(200),
        },
    )
    post = {**POST, "blog_meta": {**POST["blog_meta"], "slug": "Upper-Case"}}
    result = asyncio.run(BlogProvider.from_account(ACCOUNT, post).publish("тело"))
    assert log[1]["json"]["slug"] == "upper-case"
    assert result.platform_post_id.endswith("/ru/blog/upper-case")


def test_reading_time_is_at_least_one_minute():
    assert reading_time_minutes("") == 1
    assert reading_time_minutes("одно слово") == 1
    assert reading_time_minutes(" ".join(["слово"] * 400)) == 2


# ──────────────────────────────────────────────────────────────── публикация


def test_publish_writes_article_and_revalidates(monkeypatch):
    log = _install(
        monkeypatch,
        {
            "/rest/v1/posts": [_Response(200, []), _Response(201, [{"id": "blog-row-1"}])],
            "/api/revalidate": _Response(200, {"revalidated": True}),
        },
    )
    provider = BlogProvider.from_account(ACCOUNT, POST)
    result = asyncio.run(provider.publish("Тело статьи."))

    assert result.platform_post_id == "https://vatyutov.com/ru/blog/zagolovok"
    assert result.raw["created"] is True
    assert result.raw["blog_post_id"] == "blog-row-1"

    lookup, upsert, revalidate = log
    # Идемпотентность держится на source_post_id, а не на (locale, slug):
    # правка slug между попытками не должна плодить вторую статью.
    assert lookup["params"]["source_post_id"] == "eq.post-42"
    assert upsert["params"]["on_conflict"] == "source_post_id"
    assert "merge-duplicates" in upsert["headers"]["Prefer"]
    # Без Content-Profile запись ушла бы в public.posts — в таблицу Publisher.
    assert upsert["headers"]["Content-Profile"] == "blog"
    assert lookup["headers"]["Accept-Profile"] == "blog"

    row = upsert["json"]
    assert row["status"] == "published" and row["published_at"]
    assert row["source_post_id"] == "post-42"
    assert row["reading_time_min"] == 1
    assert revalidate["json"]["paths"] == ["/ru", "/ru/blog/zagolovok"]
    assert revalidate["headers"]["x-revalidate-secret"] == "секрет-ревалидации"


def test_republishing_updates_the_same_row_and_reports_not_created(monkeypatch):
    log = _install(
        monkeypatch,
        {
            "/rest/v1/posts": [
                _Response(200, [{"id": "blog-row-1", "translation_group": "grp-1", "slug": "old"}]),
                _Response(200, [{"id": "blog-row-1"}]),
            ],
            "/api/revalidate": _Response(200),
        },
    )
    provider = BlogProvider.from_account(ACCOUNT, POST)
    result = asyncio.run(provider.publish("Тело статьи."))

    assert result.raw["created"] is False
    # Уже привязанный перевод надо нести с собой: апсерт заменяет строку
    # целиком, и без этого связь с парной статьёй порвалась бы.
    assert log[1]["json"]["translation_group"] == "grp-1"


def test_explicit_translation_group_wins_over_stored_one(monkeypatch):
    log = _install(
        monkeypatch,
        {
            "/rest/v1/posts": [
                _Response(200, [{"id": "r1", "translation_group": "старая"}]),
                _Response(200, [{"id": "r1"}]),
            ],
            "/api/revalidate": _Response(200),
        },
    )
    post = {**POST, "blog_meta": {**POST["blog_meta"], "translation_group": "новая"}}
    asyncio.run(BlogProvider.from_account(ACCOUNT, post).publish("тело"))
    assert log[1]["json"]["translation_group"] == "новая"


def test_cover_from_the_post_beats_the_one_in_meta(monkeypatch):
    log = _install(
        monkeypatch,
        {
            "/rest/v1/posts": [_Response(200, []), _Response(201, [{"id": "r1"}])],
            "/api/revalidate": _Response(200),
        },
    )
    post = {**POST, "blog_meta": {**POST["blog_meta"], "cover_url": "https://cdn/meta.png"}}
    provider = BlogProvider.from_account(ACCOUNT, post)
    asyncio.run(provider.publish("тело", image_url="https://cdn/post.png"))
    assert log[1]["json"]["cover_url"] == "https://cdn/post.png"


def test_failed_revalidation_fails_the_publish(monkeypatch):
    """Статья в базе, но невидима — это провал попытки, а не успех.

    Ретрай безопасен: апсерт идемпотентен, повтор обновит ту же строку.
    """
    _install(
        monkeypatch,
        {
            "/rest/v1/posts": [_Response(200, []), _Response(201, [{"id": "r1"}])],
            "/api/revalidate": _Response(403, text="Forbidden"),
        },
    )
    provider = BlogProvider.from_account(ACCOUNT, POST)
    with pytest.raises(RuntimeError, match="не сбросил кэш"):
        asyncio.run(provider.publish("тело"))


def test_failed_write_never_reaches_revalidation(monkeypatch):
    log = _install(
        monkeypatch,
        {
            "/rest/v1/posts": [_Response(200, []), _Response(409, text="duplicate key")],
            "/api/revalidate": _Response(200),
        },
    )
    provider = BlogProvider.from_account(ACCOUNT, POST)
    with pytest.raises(RuntimeError, match="blog.posts"):
        asyncio.run(provider.publish("тело"))
    assert not any("revalidate" in entry["url"] for entry in log)


def test_locale_falls_back_to_the_account_default(monkeypatch):
    log = _install(
        monkeypatch,
        {
            "/rest/v1/posts": [_Response(200, []), _Response(201, [{"id": "r1"}])],
            "/api/revalidate": _Response(200),
        },
    )
    post = {**POST, "blog_meta": {"title": "T", "slug": "t"}}
    result = asyncio.run(BlogProvider.from_account(ACCOUNT, post).publish("тело"))
    assert log[1]["json"]["locale"] == "ru"
    assert result.platform_post_id.endswith("/ru/blog/t")


# ────────────────────────────────────────────────────────── здоровье и статы


@pytest.mark.parametrize(
    "status, ok, fragment",
    [(200, True, ""), (403, False, "не совпадает"), (503, False, "REVALIDATE_SECRET")],
)
def test_validate_distinguishes_the_three_failure_modes(monkeypatch, status, ok, fragment):
    _install(monkeypatch, {"/api/revalidate": _Response(status, text="x")})
    provider = BlogProvider.from_account(ACCOUNT, POST)
    got_ok, error = asyncio.run(provider.validate())
    assert got_ok is ok
    assert fragment in error


def test_validate_sends_empty_paths_so_nothing_is_rerendered(monkeypatch):
    log = _install(monkeypatch, {"/api/revalidate": _Response(200)})
    asyncio.run(BlogProvider.from_account(ACCOUNT, POST).validate())
    assert log[0]["json"]["paths"] == []


def test_stats_are_reported_as_unavailable_not_empty():
    """Пустая статистика заставила бы refresh_analytics логировать её каждые
    полчаса по каждой статье, хотя брать её неоткуда."""
    stats = asyncio.run(BlogProvider.from_account(ACCOUNT, POST).fetch_stats("любой"))
    assert stats.unavailable_reason
    assert stats.is_empty()
