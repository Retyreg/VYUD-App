"""run_collect: изоляция сбоев по каналам. Telethon подменяется фейком в
sys.modules — настоящий telethon в тестовом окружении не нужен."""

import sys
import types

import pytest

from collectors.tg_stats import collector


class _FakeFloodWait(Exception):
    def __init__(self, seconds):
        super().__init__(f"flood {seconds}")
        self.seconds = seconds


class _FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    async def connect(self):
        return None

    async def is_user_authorized(self):
        return True

    async def disconnect(self):
        return None


@pytest.fixture
def fake_telethon(monkeypatch):
    telethon = types.ModuleType("telethon")
    telethon.TelegramClient = _FakeClient
    errors = types.ModuleType("telethon.errors")
    errors.FloodWaitError = _FakeFloodWait
    telethon.errors = errors
    monkeypatch.setitem(sys.modules, "telethon", telethon)
    monkeypatch.setitem(sys.modules, "telethon.errors", errors)
    return telethon


@pytest.fixture
def configured_env(monkeypatch, tmp_path):
    session = tmp_path / "test.session"
    session.write_bytes(b"")
    monkeypatch.setenv("TG_API_ID", "12345")
    monkeypatch.setenv("TG_API_HASH", "hash")
    monkeypatch.setenv("TG_STATS_SESSION", str(session))
    monkeypatch.setenv("TG_STATS_CHANNELS", "ch_one,ch_two,ch_three")
    monkeypatch.setenv("SUPABASE_URL", "https://dummy.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "dummy")
    monkeypatch.setattr(collector, "REQUEST_DELAY_SEC", 0)


def _patch_collect(monkeypatch, results):
    """results: channel -> (snapshot, rows) или Exception."""
    async def fake_collect(client, cfg, channel):
        outcome = results[channel]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(collector, "_collect_channel", fake_collect)


def test_store_failure_does_not_kill_other_channels(fake_telethon, configured_env, monkeypatch):
    _patch_collect(monkeypatch, {
        c: ({"channel": c, "subscribers": 1, "captured_at": "x"}, [])
        for c in ("ch_one", "ch_two", "ch_three")
    })
    stored = []

    async def fake_store(cfg, snapshot, rows):
        if snapshot["channel"] == "ch_one":
            raise RuntimeError("Supabase 503")
        stored.append(snapshot["channel"])

    monkeypatch.setattr(collector, "_store_channel", fake_store)
    exit_code = collector.main([])
    assert exit_code == 0  # два канала записались
    assert stored == ["ch_two", "ch_three"]


def test_collect_failure_isolated_and_all_failed_is_error(fake_telethon, configured_env, monkeypatch):
    _patch_collect(monkeypatch, {
        "ch_one": RuntimeError("boom"),
        "ch_two": RuntimeError("boom"),
        "ch_three": RuntimeError("boom"),
    })
    assert collector.main([]) == 1  # ни одного канала — прогон неуспешен


def test_dead_session_aborts_with_error(fake_telethon, configured_env, monkeypatch):
    dead = type("AuthKeyUnregisteredError", (Exception,), {})()
    _patch_collect(monkeypatch, {"ch_one": dead, "ch_two": None, "ch_three": None})
    assert collector.main([]) == 1


def test_second_floodwait_aborts_run(fake_telethon, configured_env, monkeypatch):
    _patch_collect(monkeypatch, {
        "ch_one": _FakeFloodWait(seconds=1),
        "ch_two": _FakeFloodWait(seconds=1),
        "ch_three": ({"channel": "ch_three", "subscribers": 1, "captured_at": "x"}, []),
    })
    stored = []

    async def fake_store(cfg, snapshot, rows):
        stored.append(snapshot["channel"])

    monkeypatch.setattr(collector, "_store_channel", fake_store)
    # Второй FloodWait обрывает прогон: до ch_three дело не доходит.
    assert collector.main([]) == 1
    assert stored == []


def test_long_floodwait_aborts_immediately(fake_telethon, configured_env, monkeypatch):
    _patch_collect(monkeypatch, {
        "ch_one": _FakeFloodWait(seconds=100000),
        "ch_two": ({"channel": "ch_two", "subscribers": 1, "captured_at": "x"}, []),
        "ch_three": ({"channel": "ch_three", "subscribers": 1, "captured_at": "x"}, []),
    })

    async def fake_store(cfg, snapshot, rows):
        pass

    monkeypatch.setattr(collector, "_store_channel", fake_store)
    import time

    start = time.monotonic()
    assert collector.main([]) == 1
    assert time.monotonic() - start < 5  # не пересиживали 100000 секунд


def test_not_configured_is_loud_failure(monkeypatch):
    monkeypatch.delenv("TG_API_ID", raising=False)
    monkeypatch.delenv("TG_API_HASH", raising=False)
    # Не 0: иначе юнит «успешен», а в БД ни одной записи (инцидент 2026-10).
    assert collector.main([]) == collector.EXIT_NOT_CONFIGURED
    assert collector.main(["--dry-run"]) == collector.EXIT_NOT_CONFIGURED


def test_missing_session_file_is_loud_failure(monkeypatch, tmp_path):
    monkeypatch.setenv("TG_API_ID", "12345")
    monkeypatch.setenv("TG_API_HASH", "hash")
    monkeypatch.setenv("TG_STATS_SESSION", str(tmp_path / "absent.session"))
    assert collector.main([]) == collector.EXIT_NOT_CONFIGURED
