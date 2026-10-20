"""Парсер страницы канала Дзена и сводка vyud_dzen_channel_stats — на фикстурах.

Фикстуры синтетические (см. tests/fixtures/dzen/README.md): проверяется логика
разбора, а не совместимость с сегодняшней вёрсткой Дзена.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from collectors.dzen_stats.parse import (
    Blocked,
    NotParsed,
    channel_key,
    normalize_channel_url,
    parse_channel_page,
    parse_count,
    stats_row,
)
from services.dzen_stats import aggregate

FIXTURES = Path(__file__).parent / "fixtures" / "dzen"


def _page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_json_page_subscribers_and_deduplicated_views():
    stats = parse_channel_page(_page("channel_json.html"))
    assert stats.source == "json"
    # Подписчики канала, а не похожего канала из рекомендаций (150).
    assert stats.subscribers == 1543
    # p-1 лежит в ленте и в «популярном» — посчитан один раз.
    assert stats.views == 1200 + 845 + 0
    assert stats.publications_seen == 3


def test_window_state_page_with_string_counters():
    stats = parse_channel_page(_page("channel_state.html"))
    assert stats.source == "json"
    assert stats.subscribers == 2310
    assert stats.views == 1500 + 300
    assert stats.publications_seen == 2


def test_text_fallback_ignores_scripts_and_styles():
    stats = parse_channel_page(_page("channel_text.html"))
    assert stats.source == "text"
    # 100500 из <script> и 999 из <style> не считаются.
    assert stats.subscribers == 12300
    assert stats.views == 1200 + 845
    assert stats.publications_seen == 2


def test_captcha_is_blocked_not_zero():
    with pytest.raises(Blocked):
        parse_channel_page(_page("captcha.html"))


def test_unknown_markup_is_not_parsed():
    with pytest.raises(NotParsed):
        parse_channel_page(_page("unknown.html"))


@pytest.mark.parametrize(
    "number,suffix,expected",
    [
        ("987", None, 987),
        ("1 234", None, 1234),
        ("1 234", None, 1234),
        ("12,3", "тыс.", 12300),
        ("5.6", "K", 5600),
        ("1,5", "млн", 1_500_000),
        ("2", "М", 2_000_000),
    ],
)
def test_parse_count(number, suffix, expected):
    assert parse_count(number, suffix) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://dzen.ru/granestetica", "https://dzen.ru/granestetica"),
        ("dzen.ru/GranEstetica/", "https://dzen.ru/granestetica"),
        ("https://www.dzen.ru/granestetica?utm_source=x", "https://dzen.ru/granestetica"),
        ("https://dzen.ru/id/64f0c0ffee0000000000abcd", "https://dzen.ru/id/64f0c0ffee0000000000abcd"),
        # Адрес из Дзен-Студии — тот, что обычно копируют, — сводится к публичному.
        ("https://dzen.ru/profile/editor/innovatorfaq", "https://dzen.ru/innovatorfaq"),
        ("dzen.ru/profile/editor/innovatorfaq/", "https://dzen.ru/innovatorfaq"),
        ("https://dzen.ru/profile/editor/id/64f0c0ffee0000000000abcd",
         "https://dzen.ru/id/64f0c0ffee0000000000abcd"),
        ("https://dzen.ru/profile", None),
        ("https://dzen.ru/profile/editor/", None),
        ("https://evil.example/profile/editor/innovatorfaq", None),
        ("https://evil.example/granestetica", None),
        ("https://dzen.ru.evil.example/x", None),
        ("https://dzen.ru/a/b/c", None),
        ("", None),
    ],
)
def test_normalize_channel_url(raw, expected):
    assert normalize_channel_url(raw) == expected


def test_stats_row_shape():
    stats = parse_channel_page(_page("channel_json.html"))
    row = stats_row("acc-1", "https://dzen.ru/id/64f0c0ffee0000000000abcd", stats, "2026-10-18T12:00:00+00:00")
    assert row == {
        "account_id": "acc-1",
        "channel": "id/64f0c0ffee0000000000abcd",
        "captured_at": "2026-10-18T12:00:00+00:00",
        "subscribers": 1543,
        "views": 2045,
        "publications_seen": 3,
        "source": "json",
    }
    assert channel_key("https://dzen.ru/granestetica") == "granestetica"


NOW = datetime(2026, 10, 18, 12, 0, tzinfo=timezone.utc)


def test_aggregate_deltas_and_stale():
    accounts = [
        {"id": "a1", "name": "Грань Эстетика", "config": {"channel_url": "https://dzen.ru/granestetica"}},
        {"id": "a2", "name": "Молчит", "config": {"channel_url": "https://dzen.ru/silent"}},
    ]
    rows = [
        {"account_id": "a1", "captured_at": NOW.isoformat(), "subscribers": 120, "views": 900,
         "publications_seen": 4, "source": "json"},
        {"account_id": "a1", "captured_at": (NOW - timedelta(days=2)).isoformat(), "subscribers": 100,
         "views": 500, "publications_seen": 3, "source": "json"},
    ]
    result = {r["account_id"]: r for r in aggregate(accounts, rows, now=NOW + timedelta(hours=1))}

    assert result["a1"]["subscribers_start"] == 100
    assert result["a1"]["subscribers_end"] == 120
    assert result["a1"]["subscribers_delta"] == 20
    assert result["a1"]["views_delta"] == 400
    assert result["a1"]["stale"] is False
    # Ряд для графика — по возрастанию времени, независимо от порядка строк.
    assert [p["subscribers"] for p in result["a1"]["points"]] == [100, 120]
    assert result["a2"]["points"] == []
    assert "warning" not in result["a1"]

    # Аккаунт без замеров виден — с предупреждением, а не пропадает из ответа.
    assert result["a2"]["subscribers_end"] is None
    assert result["a2"]["stale"] is True
    assert "vyud-dzen-stats" in result["a2"]["warning"]
