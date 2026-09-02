"""Черновики анонсов: что именно уходит в соцсети после выхода статьи.

Ключевое требование — анонс создаётся ЧЕРНОВИКОМ, ссылка идёт отдельной
строкой полным адресом, и повторная публикация статьи не плодит вторые копии
(за это отвечает флаг created у BlogProvider — см. scheduler._publish_post).
"""

import asyncio

from services.blog_announce import (
    build_announcement,
    create_announcement_drafts,
    make_lead,
)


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
    def __init__(self, log, accounts_response, insert_response):
        self._log = log
        self._accounts = accounts_response
        self._insert = insert_response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, **kwargs):
        self._log.append({"method": "GET", "url": url, **kwargs})
        return self._accounts

    async def post(self, url, **kwargs):
        self._log.append({"method": "POST", "url": url, **kwargs})
        return self._insert


def _install(monkeypatch, accounts, insert=None):
    from services import blog_announce as module

    log = []
    monkeypatch.setattr(
        module.httpx,
        "AsyncClient",
        lambda *a, **k: _FakeClient(log, accounts, insert or _Response(201, [{"id": "draft-1"}])),
    )
    monkeypatch.setattr(module, "SUPABASE_URL", "https://db.example")
    monkeypatch.setattr(module, "SUPABASE_SERVICE_KEY", "service-key")
    return log


# ───────────────────────────────────────────────────────────────── текст


def test_link_goes_on_its_own_line_in_full():
    text = build_announcement("Написал про evals.", "https://vatyutov.com/ru/blog/evals")
    assert text == "Написал про evals.\n\nhttps://vatyutov.com/ru/blog/evals"


def test_explicit_lead_wins_over_excerpt():
    post = {"content": "тело"}
    meta = {"announce_lead": "Явный лид", "excerpt": "Описание"}
    assert make_lead(post, meta) == "Явный лид"


def test_excerpt_is_used_when_there_is_no_explicit_lead():
    assert make_lead({"content": "тело"}, {"excerpt": "Описание статьи"}) == "Описание статьи"


def test_lead_falls_back_to_the_first_paragraph_without_markdown():
    post = {"content": "## Заголовок\n\nПервый абзац с **жирным**.\n\nВторой абзац."}
    assert make_lead(post, {}) == "Первый абзац с жирным."


def test_long_lead_is_cut_on_a_word_boundary():
    post = {"content": " ".join(["слово"] * 200)}
    lead = make_lead(post, {})
    assert len(lead) <= 401 and lead.endswith("…")
    assert "слов…" not in lead  # обрезали по пробелу, а не посреди слова


# ─────────────────────────────────────────────────────────────── создание


def _post_with(accounts, **extra):
    return {
        "id": "post-1",
        "user_id": "user-1",
        "content": "Тело статьи",
        "blog_meta": {"excerpt": "Лид", "announce_account_ids": accounts},
        **extra,
    }


def test_drafts_are_created_as_drafts_for_every_selected_channel(monkeypatch):
    log = _install(
        monkeypatch,
        _Response(200, [
            {"id": "tg", "platform": "telegram", "is_active": True},
            {"id": "li", "platform": "linkedin", "is_active": True},
        ]),
        _Response(201, [{"id": "d1"}, {"id": "d2"}]),
    )
    created = asyncio.run(
        create_announcement_drafts(_post_with(["tg", "li"]), "https://vatyutov.com/ru/blog/a")
    )

    assert created == ["d1", "d2"]
    rows = log[1]["json"]
    assert {r["platform"] for r in rows} == {"telegram", "linkedin"}
    assert all(r["status"] == "draft" for r in rows)
    assert all(r["user_id"] == "user-1" for r in rows)
    assert all(r["content"].endswith("https://vatyutov.com/ru/blog/a") for r in rows)


def test_no_selected_channels_means_no_requests_at_all(monkeypatch):
    log = _install(monkeypatch, _Response(200, []))
    assert asyncio.run(create_announcement_drafts(_post_with([]), "https://x/y")) == []
    assert log == []


def test_blog_account_is_never_announced_to_itself(monkeypatch):
    log = _install(
        monkeypatch,
        _Response(200, [
            {"id": "blog", "platform": "blog", "is_active": True},
            {"id": "tg", "platform": "telegram", "is_active": True},
        ]),
    )
    asyncio.run(create_announcement_drafts(_post_with(["blog", "tg"]), "https://x/y"))
    assert [r["platform"] for r in log[1]["json"]] == ["telegram"]


def test_inactive_accounts_are_skipped(monkeypatch):
    log = _install(
        monkeypatch,
        _Response(200, [
            {"id": "tg", "platform": "telegram", "is_active": False},
            {"id": "vk", "platform": "vk", "is_active": True},
        ]),
    )
    asyncio.run(create_announcement_drafts(_post_with(["tg", "vk"]), "https://x/y"))
    assert [r["platform"] for r in log[1]["json"]] == ["vk"]


def test_cover_image_is_carried_into_the_announcement(monkeypatch):
    log = _install(
        monkeypatch,
        _Response(200, [{"id": "ig", "platform": "instagram", "is_active": True}]),
    )
    post = _post_with(["ig"], image_url="https://cdn/cover.png")
    asyncio.run(create_announcement_drafts(post, "https://x/y"))
    assert log[1]["json"][0]["image_url"] == "https://cdn/cover.png"


def test_a_failure_while_creating_drafts_is_swallowed(monkeypatch):
    """Статья уже опубликована — упасть здесь значило бы отменить успех."""
    _install(
        monkeypatch,
        _Response(200, [{"id": "tg", "platform": "telegram", "is_active": True}]),
        _Response(500, text="boom"),
    )
    assert asyncio.run(create_announcement_drafts(_post_with(["tg"]), "https://x/y")) == []
