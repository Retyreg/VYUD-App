"""Юнит-тесты агрегации TG-статистики (services/tg_stats) и чистых помощников
сборщика (collectors/tg_stats/parse). Без сети, без Telethon."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from collectors.tg_stats.parse import (
    message_row,
    normalize_channel,
    parse_channels,
    sum_reactions,
)
from services.tg_stats import (
    aggregate_channels,
    freshness,
    latest_per_post,
    parse_since,
)

NOW = datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc)


def _iso(dt):
    return dt.isoformat()


def snap(channel, days_ago, subscribers):
    return {
        "channel": channel,
        "captured_at": _iso(NOW - timedelta(days=days_ago)),
        "subscribers": subscribers,
    }


def post(channel, message_id, posted_days_ago, captured_days_ago, views, **extra):
    return {
        "channel": channel,
        "message_id": message_id,
        "posted_at": _iso(NOW - timedelta(days=posted_days_ago)),
        "captured_at": _iso(NOW - timedelta(days=captured_days_ago)),
        "views": views,
        "forwards": extra.get("forwards", 0),
        "replies": extra.get("replies", 0),
        "reactions": extra.get("reactions", 0),
    }


# ─── normalize_channel / parse_channels ──────────────────────────────────────

def test_normalize_channel_variants():
    assert normalize_channel("@Vyud_AI") == "vyud_ai"
    assert normalize_channel("https://t.me/vyud_ai/") == "vyud_ai"
    assert normalize_channel("t.me/VYUD_EN") == "vyud_en"
    assert normalize_channel("  bobovyud  ") == "bobovyud"


def test_parse_channels_default_and_dedup():
    assert parse_channels(None, "abc,bcd") == ["abc", "bcd"]
    assert parse_channels("  ", "abc,bcd") == ["abc", "bcd"]
    assert parse_channels("@Xxx, xxx; Yyy", "abc") == ["xxx", "yyy"]


def test_parse_channels_drops_invalid_names():
    # Символы PostgREST-фильтров и мусор не проходят валидацию.
    assert parse_channels("vyud_ai, bad)name, (x, кириллица, ab", "") == ["vyud_ai"]


# ─── message_row / sum_reactions ─────────────────────────────────────────────

def _msg(**kw):
    defaults = dict(
        id=100,
        date=NOW - timedelta(days=1),
        views=500,
        forwards=7,
        replies=SimpleNamespace(replies=3),
        reactions=SimpleNamespace(results=[SimpleNamespace(count=10), SimpleNamespace(count=5)]),
    )
    defaults.update(kw)
    return SimpleNamespace(**defaults)


def test_message_row_full():
    row = message_row("vyud_ai", _msg(), _iso(NOW), "2026-09-24")
    assert row == {
        "channel": "vyud_ai",
        "message_id": 100,
        "posted_at": _iso(NOW - timedelta(days=1)),
        "captured_at": _iso(NOW),
        "captured_on": "2026-09-24",
        "views": 500,
        "forwards": 7,
        "replies": 3,
        "reactions": 15,
    }


def test_message_row_skips_service_messages():
    # У сервисных сообщений (закреп, смена аватара) нет views — строки нет.
    assert message_row("vyud_ai", _msg(views=None), _iso(NOW), "2026-09-24") is None


def test_message_row_without_optional_blocks():
    row = message_row("vyud_ai", _msg(replies=None, reactions=None, forwards=None), _iso(NOW), "2026-09-24")
    assert row["replies"] is None
    assert row["reactions"] is None
    assert row["forwards"] == 0


def test_sum_reactions_none_when_absent():
    assert sum_reactions(SimpleNamespace(reactions=None)) is None
    assert sum_reactions(SimpleNamespace(reactions=SimpleNamespace(results=[]))) is None


# ─── latest_per_post ─────────────────────────────────────────────────────────

def test_latest_per_post_picks_freshest_measurement():
    rows = [
        post("vyud_ai", 1, 5, 3, views=100),
        post("vyud_ai", 1, 5, 0, views=150),  # свежее — победит
        post("vyud_ai", 2, 2, 0, views=50),
        post("vyud_en", 1, 1, 0, views=9),  # другой канал, тот же message_id
    ]
    latest = latest_per_post(rows)
    assert len(latest) == 3
    by_key = {(r["channel"], r["message_id"]): r for r in latest}
    assert by_key[("vyud_ai", 1)]["views"] == 150
    # Отсортировано по posted_at по убыванию.
    assert [r["message_id"] for r in latest][:1] == [1]
    assert latest[0]["channel"] == "vyud_en"


# ─── aggregate_channels ──────────────────────────────────────────────────────

def test_aggregate_channels_subscribers_and_views():
    since = NOW - timedelta(days=7)
    snapshots = [
        snap("vyud_ai", 10, 900),   # до since — игнорируется
        snap("vyud_ai", 6, 1000),   # начало периода
        snap("vyud_ai", 3, 1040),
        snap("vyud_ai", 0, 1100),   # конец периода
        snap("vyud_en", 2, 50),
    ]
    posts = [
        post("vyud_ai", 1, 6, 3, views=100, forwards=1, reactions=2),
        post("vyud_ai", 1, 6, 0, views=200, forwards=2, reactions=3),  # свежий замер того же поста
        post("vyud_ai", 2, 3, 0, views=50),
        post("vyud_ai", 3, 9, 0, views=999),  # опубликован до since — не в периоде
    ]
    result = aggregate_channels(snapshots, posts, since)
    by = {c["channel"]: c for c in result}

    ai = by["vyud_ai"]
    assert ai["subscribers_start"] == 1000
    assert ai["subscribers_end"] == 1100
    assert ai["subscribers_delta"] == 100
    assert ai["posts_in_period"] == 2
    assert ai["views_sum"] == 250  # 200 (свежий замер поста 1) + 50
    assert ai["forwards_sum"] == 2
    assert ai["reactions_sum"] == 3

    en = by["vyud_en"]
    assert en["subscribers_start"] == en["subscribers_end"] == 50
    assert en["subscribers_delta"] == 0
    assert en["posts_in_period"] == 0


def test_aggregate_channels_posts_without_snapshots():
    since = NOW - timedelta(days=7)
    result = aggregate_channels([], [post("bobovyud", 5, 1, 0, views=10)], since)
    assert result[0]["channel"] == "bobovyud"
    assert result[0]["subscribers_start"] is None
    assert result[0]["subscribers_delta"] is None
    assert result[0]["views_sum"] == 10


# ─── freshness ───────────────────────────────────────────────────────────────

def test_freshness_fresh_and_stale():
    # freshness() measures age against the REAL clock, so these snapshots must
    # be built from datetime.now() — the fixed NOW above turns into a time bomb
    # (a "fresh" snapshot pinned to NOW goes stale 24h after that date).
    real_now = datetime.now(timezone.utc)

    def real_snap(days_ago):
        return {
            "channel": "vyud_ai",
            "captured_at": _iso(real_now - timedelta(days=days_ago)),
            "subscribers": 1,
        }

    fresh = freshness([real_snap(0)])
    assert fresh["ok"] is True and fresh["stale"] is False
    assert fresh["channels"]["vyud_ai"] == _iso(real_now)

    stale = freshness([real_snap(2)])
    assert stale["ok"] is False and stale["stale"] is True
    assert "vyud-tg-stats" in stale["warning"]


def test_freshness_empty():
    empty = freshness([])
    assert empty["ok"] is False and empty["stale"] is True
    assert empty["last_capture_at"] is None
    assert "не настроен" in empty["warning"]


# ─── parse_since ─────────────────────────────────────────────────────────────

def test_parse_since():
    assert parse_since("2026-09-17") == datetime(2026, 9, 17, tzinfo=timezone.utc)
    assert parse_since("2026-09-17T10:00:00Z") == datetime(2026, 9, 17, 10, tzinfo=timezone.utc)
    default = parse_since(None)
    assert abs((datetime.now(timezone.utc) - timedelta(days=7)) - default).total_seconds() < 5
