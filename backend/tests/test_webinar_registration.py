"""Webinar registration scenario (bot_lead.webinar_register).

Covers:
  1. Registration is persisted and idempotent (second call → «уже записаны»,
     no duplicate row).
  2. source is recorded: the /start payload value for deep links, 'direct'
     for the plain /webinar command.
  3. The registration reply contains the webinar date and 'Google Meet'.
  4. webinar_reminder_tick sends the Meet link only inside the reminder
     window (12:45–13:00 UTC, Dec 22 2026) and only once.

The Supabase REST layer (bot_lead._rest) and Bot API (bot_lead._bot_api) are
replaced with in-memory fakes — no network, no pytest-asyncio (asyncio.run,
matching the other tests in this repo).
"""

import asyncio
from datetime import datetime, timezone

import pytest

from payments import bot_lead
from payments.bot_lead import webinar_register, webinar_reminder_tick


class FakeResp:
    def __init__(self, status_code: int = 200, data=None):
        self.status_code = status_code
        self._data = data if data is not None else []

    def json(self):
        return self._data

    def raise_for_status(self):
        return None


class FakeStars:
    """Stand-in for TelegramStars: records every send_message call."""

    def __init__(self):
        self.sent: list[tuple[int, str, dict | None]] = []

    async def send_message(self, chat_id: int, text: str, reply_markup: dict | None = None):
        self.sent.append((chat_id, text, reply_markup))
        return {}


@pytest.fixture
def store(monkeypatch):
    """In-memory webinar_registrations table + disabled Bot API uploads."""
    table: dict[int, str] = {}  # telegram_id -> source
    bot_lead._durable_ok = True

    async def fake_rest(method, path, **kw):
        if method == "GET" and path == "/webinar_registrations":
            params = kw.get("params") or {}
            eq = params.get("telegram_id")  # "eq.<telegram_id>"
            if eq:
                tid = int(eq.split(".", 1)[1])
                rows = (
                    [{"telegram_id": tid, "source": table[tid]}] if tid in table else []
                )
                return FakeResp(200, rows)
            rows = [{"telegram_id": tid, "source": src} for tid, src in table.items()]
            return FakeResp(200, rows)
        if method == "POST" and path == "/webinar_registrations":
            row = kw["json"]
            table.setdefault(row["telegram_id"], row["source"])
            return FakeResp(201, [row])
        raise AssertionError(f"unexpected _rest call: {method} {path}")

    async def fake_bot_api(method, data=None, files=None):
        return {}

    monkeypatch.setattr(bot_lead, "_rest", fake_rest)
    monkeypatch.setattr(bot_lead, "_bot_api", fake_bot_api)
    monkeypatch.setattr(bot_lead, "_webinar_registered", {})
    monkeypatch.setattr(bot_lead, "_webinar_reminder_sent", False)
    return table


def test_registration_saved_and_idempotent(store):
    stars = FakeStars()
    asyncio.run(webinar_register(stars, 101, 101))

    assert 101 in store
    first_texts = " ".join(t for _, t, _ in stars.sent)
    assert "уже записаны" not in first_texts

    # Second call must not create a duplicate row and must say «уже записаны».
    stars.sent.clear()
    asyncio.run(webinar_register(stars, 101, 101))

    assert list(store.keys()) == [101]
    second_texts = " ".join(t for _, t, _ in stars.sent)
    assert "уже записаны" in second_texts


def test_source_recorded(store):
    # Deep link ?start=webinar_22dec_ahub → source = payload value.
    asyncio.run(
        webinar_register(FakeStars(), 201, 201, source=bot_lead.WEBINAR_START_PAYLOAD)
    )
    # Plain command → source='direct'.
    asyncio.run(webinar_register(FakeStars(), 202, 202))

    assert store[201] == "webinar_22dec_ahub"
    assert store[202] == bot_lead.WEBINAR_SOURCE_DIRECT == "direct"


def test_registration_text_contains_date_and_google_meet(store):
    stars = FakeStars()
    asyncio.run(webinar_register(stars, 301, 301))

    text = " ".join(t for _, t, _ in stars.sent)
    assert bot_lead.WEBINAR_DATETIME_ALMATY == "22 декабря, 18:00 (Алматы)"
    assert bot_lead.WEBINAR_DATETIME_ALMATY in text
    assert "Google Meet" in text
    assert "15 минут" in text  # link arrives 15 min before the start


def test_reminder_only_inside_window_and_only_once(store, monkeypatch):
    store[401] = "direct"
    sends: list[dict] = []

    async def capturing_bot_api(method, data=None, files=None):
        sends.append(data)
        return {}

    monkeypatch.setattr(bot_lead, "_bot_api", capturing_bot_api)

    # Outside the window (before 12:45 UTC) — nothing is sent.
    monkeypatch.setattr(
        bot_lead, "_now_utc", lambda: datetime(2026, 12, 22, 12, 44, tzinfo=timezone.utc)
    )
    asyncio.run(webinar_reminder_tick())
    assert sends == []

    # Inside the window — exactly one blast, containing the Meet link.
    monkeypatch.setattr(
        bot_lead, "_now_utc", lambda: datetime(2026, 12, 22, 12, 46, tzinfo=timezone.utc)
    )
    asyncio.run(webinar_reminder_tick())
    asyncio.run(webinar_reminder_tick())  # idempotent: second tick is a no-op

    assert len(sends) == 1
    assert sends[0]["chat_id"] == 401
    assert bot_lead.WEBINAR_MEET_URL in sends[0]["text"]
    assert "Google Meet" in sends[0]["text"]

    # After the webinar start — a "fresh" service never sends a late blast.
    monkeypatch.setattr(bot_lead, "_webinar_reminder_sent", False)
    monkeypatch.setattr(
        bot_lead, "_now_utc", lambda: datetime(2026, 12, 22, 13, 5, tzinfo=timezone.utc)
    )
    asyncio.run(webinar_reminder_tick())
    assert len(sends) == 1
