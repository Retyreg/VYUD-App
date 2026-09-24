"""Проводка эндпоинтов /api/analytics/tg/* — Supabase замокан на уровне
_tg_fetch_all, авторизация — на уровне _get_user_id (как в остальных тестах)."""

from datetime import datetime, timedelta, timezone

import pytest

from routers import analytics

NOW = datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def authed(monkeypatch):
    async def fake_user(_authorization):
        return "user-1"

    monkeypatch.setattr(analytics, "_get_user_id", fake_user)


def _mock_tables(monkeypatch, tables):
    calls = []

    async def fake_fetch(table, params):
        calls.append((table, dict(params)))
        return tables.get(table, [])

    monkeypatch.setattr(analytics, "_tg_fetch_all", fake_fetch)
    return calls


def test_tg_status_stale_warning(client, authed, monkeypatch):
    _mock_tables(monkeypatch, {
        "tg_channel_snapshots": [
            {"channel": "vyud_ai", "captured_at": (NOW - timedelta(days=30)).isoformat()},
        ],
    })
    resp = client.get("/api/analytics/tg/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["stale"] is True
    assert "vyud-tg-stats" in body["warning"]


def test_tg_channels_aggregates_and_filters(client, authed, monkeypatch):
    calls = _mock_tables(monkeypatch, {
        "tg_channel_snapshots": [
            {"channel": "vyud_ai", "captured_at": (NOW - timedelta(days=2)).isoformat(), "subscribers": 100},
            {"channel": "vyud_ai", "captured_at": NOW.isoformat(), "subscribers": 110},
        ],
        "tg_post_stats": [
            {"channel": "vyud_ai", "message_id": 1,
             "posted_at": (NOW - timedelta(days=1)).isoformat(),
             "captured_at": NOW.isoformat(),
             "views": 42, "forwards": 1, "replies": 0, "reactions": 5},
        ],
    })
    resp = client.get("/api/analytics/tg/channels", params={"channels": "@Vyud_AI", "since": "2026-09-17"})
    assert resp.status_code == 200
    channels = resp.json()["channels"]
    assert len(channels) == 1
    assert channels[0]["subscribers_delta"] == 10
    assert channels[0]["views_sum"] == 42
    # Фильтр каналов дошёл до PostgREST в нормализованном виде.
    snap_call = next(p for t, p in calls if t == "tg_channel_snapshots")
    assert snap_call["channel"] == "in.(vyud_ai)"


def test_tg_channels_bad_since_is_400(client, authed, monkeypatch):
    _mock_tables(monkeypatch, {})
    resp = client.get("/api/analytics/tg/channels", params={"since": "позавчера"})
    assert resp.status_code == 400


def test_tg_posts_links_publisher_post(client, authed, monkeypatch):
    _mock_tables(monkeypatch, {
        "tg_post_stats": [
            {"channel": "vyud_ai", "message_id": 214,
             "posted_at": (NOW - timedelta(days=1)).isoformat(),
             "captured_at": NOW.isoformat(),
             "views": 500, "forwards": 2, "replies": 1, "reactions": 9},
            {"channel": "vyud_ai", "message_id": 215,
             "posted_at": NOW.isoformat(),
             "captured_at": NOW.isoformat(),
             "views": 100, "forwards": 0, "replies": 0, "reactions": 0},
        ],
        "publisher_accounts": [
            {"id": "acc-1", "channel_id": "@vyud_ai"},
        ],
        "posts": [
            {"id": "post-uuid-1", "account_id": "acc-1", "platform_post_id": "214"},
        ],
    })
    resp = client.get("/api/analytics/tg/posts")
    assert resp.status_code == 200
    posts = {p["message_id"]: p for p in resp.json()["posts"]}
    assert posts[214]["post_id"] == "post-uuid-1"
    assert posts[215]["post_id"] is None  # опубликован мимо Publisher
    assert posts[214]["link"] == "https://t.me/vyud_ai/214"

    # Фильтр post_ids оставляет только связанные посты Publisher.
    resp = client.get("/api/analytics/tg/posts", params={"post_ids": "post-uuid-1"})
    ids = [p["message_id"] for p in resp.json()["posts"]]
    assert ids == [214]


def test_tg_posts_linkage_scoped_to_caller(client, authed, monkeypatch):
    """publisher_accounts и posts читаются только по user_id вызывающего."""
    calls = _mock_tables(monkeypatch, {
        "tg_post_stats": [
            {"channel": "vyud_ai", "message_id": 1,
             "posted_at": NOW.isoformat(), "captured_at": NOW.isoformat(),
             "views": 1, "forwards": 0, "replies": 0, "reactions": 0},
        ],
        "publisher_accounts": [{"id": "acc-1", "channel_id": "@vyud_ai"}],
        "posts": [],
    })
    assert client.get("/api/analytics/tg/posts").status_code == 200
    acc_call = next(p for t, p in calls if t == "publisher_accounts")
    assert acc_call["user_id"] == "eq.user-1"
    posts_call = next(p for t, p in calls if t == "posts")
    assert posts_call["user_id"] == "eq.user-1"


def test_tg_posts_bad_channel_is_400(client, authed, monkeypatch):
    _mock_tables(monkeypatch, {})
    resp = client.get("/api/analytics/tg/posts", params={"channel": "x)‚drop"})
    assert resp.status_code == 400


def test_tg_posts_post_ids_widen_since(client, authed, monkeypatch):
    """post_ids без since ищет по всей истории, а не по последним 7 дням."""
    calls = _mock_tables(monkeypatch, {"tg_post_stats": [], "publisher_accounts": []})
    client.get("/api/analytics/tg/posts", params={"post_ids": "p1"})
    stats_call = next(p for t, p in calls if t == "tg_post_stats")
    since_value = stats_call["posted_at"].removeprefix("gte.")
    assert since_value < (NOW - timedelta(days=3000)).isoformat()
