"""Проводка Дзена в API: лента по токену, страница публикации, аккаунты, посты.

Главное здесь — доступ: любой промах по токену ленты и любой чужой аккаунт
отвечают одинаковым 404. Supabase замокан через httpx.MockTransport (как в
test_posts_management.py), авторизация — подменой _get_user_id.
"""

import hashlib
import json

import httpx
import pytest
from cryptography.fernet import Fernet

from services.dzen_feed import check_feed

_REAL_ASYNC_CLIENT = httpx.AsyncClient

TOKEN = "A" * 43
OTHER_TOKEN = "B" * 43
LONG = "Осень — лучшее время для пилингов, кожа восстанавливается спокойнее. " * 6

ACCOUNT = {
    "id": "acc-dzen",
    "name": "Грань Эстетика",
    "user_id": "owner",
    "platform": "dzen",
    "config": {"channel_url": "https://dzen.ru/granestetica"},
    "feed_token_hash": hashlib.sha256(TOKEN.encode()).hexdigest(),
}

PUBLISHED = {
    "id": "11111111-1111-1111-1111-111111111111",
    "content": LONG,
    "image_url": None,
    "dzen_meta": {"format": "article", "title": "Осенний пилинг", "cover_url": "https://cdn.example.com/c.jpg"},
    "published_at": "2026-10-18T09:30:00+00:00",
    "account_id": "acc-dzen",
}


def _factory(handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    return factory


@pytest.fixture
def supabase(monkeypatch):
    """Фейковый PostgREST: таблица -> функция(params) -> строки. Пишет журнал запросов."""
    monkeypatch.setattr("routers.api_keys.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr("routers.accounts.SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode())
    state = {"tables": {}, "calls": []}

    def handler(request: httpx.Request):
        table = request.url.path.rsplit("/", 1)[-1]
        params = dict(request.url.params)
        body = json.loads(request.content) if request.content else None
        state["calls"].append((request.method, table, params, body))
        rows = state["tables"].get(table, lambda p: [])(params)
        return httpx.Response(200, json=rows)

    monkeypatch.setattr("httpx.AsyncClient", _factory(handler))
    return state


def _as_user(monkeypatch, module, user_id):
    async def _uid(authorization=None):
        return user_id

    monkeypatch.setattr(f"routers.{module}._get_user_id", _uid)


# ───────────────────────────── лента ─────────────────────────────


def _accounts_by_hash(params):
    want = params.get("feed_token_hash", "").removeprefix("eq.")
    return [ACCOUNT] if want == ACCOUNT["feed_token_hash"] and params.get("platform") == "eq.dzen" else []


def test_feed_valid_token(client, supabase):
    supabase["tables"]["publisher_accounts"] = _accounts_by_hash
    supabase["tables"]["posts"] = lambda p: [PUBLISHED]

    resp = client.get(f"/api/dzen/feed/{TOKEN}.xml")

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/rss+xml")
    assert check_feed(resp.text) == []
    assert "Осенний пилинг" in resp.text
    # Посты — только этого аккаунта, его владельца, опубликованные, платформы dzen.
    posts_params = next(p for m, t, p, _ in supabase["calls"] if t == "posts")
    assert posts_params["account_id"] == "eq.acc-dzen"
    assert posts_params["user_id"] == "eq.owner"
    assert posts_params["status"] == "eq.published"
    assert posts_params["platform"] == "eq.dzen"


def test_feed_foreign_or_unknown_token_is_404(client, supabase):
    supabase["tables"]["publisher_accounts"] = _accounts_by_hash
    supabase["tables"]["posts"] = lambda p: [PUBLISHED]

    resp = client.get(f"/api/dzen/feed/{OTHER_TOKEN}.xml")

    assert resp.status_code == 404
    assert "Грань" not in resp.text
    # До постов дело не дошло.
    assert all(t != "posts" for _, t, _, _ in supabase["calls"])


def test_feed_malformed_token_404_without_db(client, supabase):
    for bad in ("short", "x" * 100, "bad%20token" + "a" * 40):
        assert client.get(f"/api/dzen/feed/{bad}.xml").status_code == 404
    assert supabase["calls"] == []


def test_feed_ambiguous_hash_is_404(client, supabase):
    supabase["tables"]["publisher_accounts"] = lambda p: [ACCOUNT, {**ACCOUNT, "id": "acc-2"}]
    assert client.get(f"/api/dzen/feed/{TOKEN}.xml").status_code == 404


def test_feed_empty(client, supabase):
    supabase["tables"]["publisher_accounts"] = _accounts_by_hash
    resp = client.get(f"/api/dzen/feed/{TOKEN}.xml")
    assert resp.status_code == 200
    assert "<item>" not in resp.text
    assert check_feed(resp.text) == []


# ─────────────────────── страница публикации ───────────────────────


def test_post_page_published(client, supabase):
    supabase["tables"]["posts"] = lambda p: [PUBLISHED] if p.get("status") == "eq.published" else []
    supabase["tables"]["publisher_accounts"] = lambda p: [{"name": "Грань Эстетика"}]
    resp = client.get(f"/api/dzen/p/{PUBLISHED['id']}")
    assert resp.status_code == 200
    assert "Осенний пилинг" in resp.text


def test_post_page_unpublished_or_other_platform_is_404(client, supabase):
    # Фейковая БД ничего не находит — так выглядит черновик или пост в Telegram
    # под фильтрами platform=eq.dzen & status=eq.published.
    resp = client.get(f"/api/dzen/p/{PUBLISHED['id']}")
    assert resp.status_code == 404
    params = next(p for m, t, p, _ in supabase["calls"] if t == "posts")
    assert params["platform"] == "eq.dzen"
    assert params["status"] == "eq.published"


def test_post_page_bad_id_404_without_db(client, supabase):
    assert client.get("/api/dzen/p/1,2)").status_code == 404
    assert supabase["calls"] == []


# ───────────────────────────── аккаунты ─────────────────────────────


def _owned_dzen(params):
    """Аккаунт находится, только если фильтр user_id — владельца."""
    if params.get("user_id") == "eq.owner" and params.get("id") == "eq.acc-dzen":
        return [{**ACCOUNT}]
    return []


def test_get_feed_url_foreign_account_is_404(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "intruder")
    supabase["tables"]["publisher_accounts"] = _owned_dzen
    resp = client.get("/api/accounts/acc-dzen/dzen-feed")
    assert resp.status_code == 404
    assert "feed_url" not in resp.text


def test_rotate_foreign_account_is_404_and_writes_nothing(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "intruder")
    supabase["tables"]["publisher_accounts"] = _owned_dzen
    resp = client.post("/api/accounts/acc-dzen/dzen-feed/rotate")
    assert resp.status_code == 404
    assert all(m == "GET" for m, _, _, _ in supabase["calls"])


def test_rotate_own_account_issues_new_token(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "owner")
    supabase["tables"]["publisher_accounts"] = _owned_dzen
    resp = client.post("/api/accounts/acc-dzen/dzen-feed/rotate")
    assert resp.status_code == 200
    url = resp.json()["feed_url"]
    new_token = url.rsplit("/", 1)[-1].removesuffix(".xml")
    assert new_token != TOKEN
    patch = next(b for m, t, p, b in supabase["calls"] if m == "PATCH")
    assert patch["feed_token_hash"] == hashlib.sha256(new_token.encode()).hexdigest()
    assert patch["token"] != new_token  # в БД — шифротекст


def test_add_dzen_account(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "owner")

    def accounts_table(params):
        return [{"id": "acc-new", "name": "Грань Эстетика", "platform": "dzen",
                 "channel_id": "https://dzen.ru/granestetica",
                 "config": {"channel_url": "https://dzen.ru/granestetica"},
                 "feed_token_hash": "h"}]

    supabase["tables"]["publisher_accounts"] = accounts_table
    resp = client.post("/api/accounts/dzen", json={"name": "Грань Эстетика", "channel_url": "dzen.ru/GranEstetica/"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["feed_url"].startswith("https://publisher.vyud.tech/api/dzen/feed/")
    assert "token" not in body and "feed_token_hash" not in body
    insert = next(b for m, t, p, b in supabase["calls"] if m == "POST")
    assert insert["platform"] == "dzen"
    assert insert["config"] == {"channel_url": "https://dzen.ru/granestetica"}
    token = body["feed_url"].rsplit("/", 1)[-1].removesuffix(".xml")
    assert insert["feed_token_hash"] == hashlib.sha256(token.encode()).hexdigest()


def test_add_dzen_account_rejects_foreign_host(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "owner")
    resp = client.post("/api/accounts/dzen", json={"name": "x", "channel_url": "https://evil.example/x"})
    assert resp.status_code == 400
    assert supabase["calls"] == []


def test_patch_dzen_token_rejected(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "owner")
    supabase["tables"]["publisher_accounts"] = lambda p: [{"platform": "dzen"}]
    resp = client.patch("/api/accounts/acc-dzen", json={"token": "other"})
    assert resp.status_code == 400
    assert all(m == "GET" for m, _, _, _ in supabase["calls"])


# ───────────────────────────── посты ─────────────────────────────


def test_schedule_dzen_post_with_bad_meta_is_400(client, supabase, monkeypatch):
    _as_user(monkeypatch, "posts", "owner")
    resp = client.post("/api/posts/", json={
        "platform": "dzen",
        "content": "Коротко",
        "status": "scheduled",
        "scheduled_at": "2099-01-01T00:00:00+00:00",
        "dzen_meta": {"format": "article"},
    })
    assert resp.status_code == 400
    assert "title" in resp.json()["detail"]
    assert supabase["calls"] == []


def test_draft_dzen_post_is_not_validated(client, supabase, monkeypatch):
    _as_user(monkeypatch, "posts", "owner")
    supabase["tables"]["posts"] = lambda p: [{"id": "new"}]
    resp = client.post("/api/posts/", json={"platform": "dzen", "content": "черновик", "status": "draft"})
    assert resp.status_code == 201


# ───────────────────────────── аналитика ─────────────────────────────


def test_dzen_channel_stats_scoped_to_caller(client, monkeypatch):
    from routers import analytics

    async def fake_user(_authorization):
        return "owner"

    calls = []

    async def fake_fetch(table, params):
        calls.append((table, dict(params)))
        if table == "publisher_accounts":
            return [{"id": "acc-dzen", "name": "Грань Эстетика",
                     "config": {"channel_url": "https://dzen.ru/granestetica"}}]
        return [
            {"account_id": "acc-dzen", "captured_at": "2026-10-18T09:00:00+00:00",
             "subscribers": 100, "views": 500, "publications_seen": 3, "source": "json"},
            {"account_id": "acc-dzen", "captured_at": "2026-10-18T12:00:00+00:00",
             "subscribers": 104, "views": 650, "publications_seen": 4, "source": "json"},
        ]

    monkeypatch.setattr(analytics, "_get_user_id", fake_user)
    monkeypatch.setattr(analytics, "_tg_fetch_all", fake_fetch)

    resp = client.get("/api/analytics/dzen/channels", params={"since": "2026-10-11"})

    assert resp.status_code == 200
    (channel,) = resp.json()["channels"]
    assert channel["subscribers_delta"] == 4
    assert channel["views_delta"] == 150
    assert len(channel["points"]) == 2
    acc_params = next(p for t, p in calls if t == "publisher_accounts")
    assert acc_params["user_id"] == "eq.owner"
    assert acc_params["platform"] == "eq.dzen"
    stats_params = next(p for t, p in calls if t == "vyud_dzen_channel_stats")
    assert stats_params["account_id"] == "in.(acc-dzen)"


def test_dzen_channel_stats_without_accounts_skips_stats_table(client, monkeypatch):
    from routers import analytics

    async def fake_user(_authorization):
        return "nobody"

    calls = []

    async def fake_fetch(table, params):
        calls.append(table)
        return []

    monkeypatch.setattr(analytics, "_get_user_id", fake_user)
    monkeypatch.setattr(analytics, "_tg_fetch_all", fake_fetch)

    resp = client.get("/api/analytics/dzen/channels")
    assert resp.status_code == 200
    assert resp.json()["channels"] == []
    assert calls == ["publisher_accounts"]


# ───────────────────────────── кросспостинг ─────────────────────────────


def test_set_dzen_mirror_own_telegram(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "owner")

    def accounts_table(params):
        if params.get("id") == "eq.acc-dzen":
            return [{**ACCOUNT, "config": {"channel_url": "https://dzen.ru/innovatorfaq"}}]
        return [{"id": "acc-tg", "platform": "telegram"}, {"id": "acc-vk", "platform": "vk"}]

    supabase["tables"]["publisher_accounts"] = accounts_table
    resp = client.put("/api/accounts/acc-dzen/dzen-mirror", json={"source_account_ids": ["acc-tg", "acc-tg"]})
    assert resp.status_code == 200
    assert resp.json()["mirror_from_account_ids"] == ["acc-tg"]
    patch = next(b for m, t, p, b in supabase["calls"] if m == "PATCH")
    # Адрес канала для сборщика не потерян.
    assert patch["config"] == {"channel_url": "https://dzen.ru/innovatorfaq", "mirror_from_account_ids": ["acc-tg"]}


def test_set_dzen_mirror_rejects_non_telegram_and_foreign(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "owner")

    def accounts_table(params):
        if params.get("id") == "eq.acc-dzen":
            return [{**ACCOUNT}]
        return [{"id": "acc-vk", "platform": "vk"}]

    supabase["tables"]["publisher_accounts"] = accounts_table
    for bad in (["acc-vk"], ["someone-elses-tg"]):
        resp = client.put("/api/accounts/acc-dzen/dzen-mirror", json={"source_account_ids": bad})
        assert resp.status_code == 400
    assert all(m == "GET" for m, _, _, _ in supabase["calls"])


def test_set_dzen_mirror_foreign_dzen_is_404(client, supabase, monkeypatch):
    _as_user(monkeypatch, "accounts", "intruder")
    supabase["tables"]["publisher_accounts"] = _owned_dzen
    resp = client.put("/api/accounts/acc-dzen/dzen-mirror", json={"source_account_ids": []})
    assert resp.status_code == 404


def test_mirror_to_dzen_creates_copy_once(supabase):
    import asyncio

    from services.dzen_mirror import mirror_to_dzen

    tg_post = {"id": "p-tg", "platform": "telegram", "account_id": "acc-tg", "user_id": "owner",
               "content": "Пост из Telegram", "image_url": None}
    supabase["tables"]["publisher_accounts"] = lambda p: [
        {"id": "acc-dzen", "config": {"mirror_from_account_ids": ["acc-tg"]}},
        {"id": "acc-dzen-2", "config": {"mirror_from_account_ids": ["other"]}},
    ]
    assert asyncio.run(mirror_to_dzen(tg_post)) == 1
    inserts = [b for m, t, p, b in supabase["calls"] if m == "POST" and t == "posts"]
    assert len(inserts) == 1
    assert inserts[0]["account_id"] == "acc-dzen"
    assert inserts[0]["mirrored_from_post_id"] == "p-tg"
    lookup = next(p for m, t, p, b in supabase["calls"] if t == "publisher_accounts")
    assert lookup["user_id"] == "eq.owner" and lookup["platform"] == "eq.dzen"


def test_mirror_to_dzen_ignores_other_platforms(supabase):
    import asyncio

    from services.dzen_mirror import mirror_to_dzen

    assert asyncio.run(mirror_to_dzen({"id": "p", "platform": "vk", "account_id": "a", "user_id": "u"})) == 0
    assert supabase["calls"] == []
