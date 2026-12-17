"""Bot user language: detection from language_code, persistence and /lang.

Covers:
  1. lang_from_code mapping: en/en-US → EN; ru/uk/be/kk/uz/None → RU.
  2. A user with language_code='en' gets the English welcome, and the choice
     is persisted to bot_user_lang (007_bot_user_lang.sql).
  3. language_code='ru' (and CIS locales kk/uz/uk/be) → Russian welcome.
  4. The stored preference wins over the message's language_code.
  5. /lang shows Русский / English buttons; picking one switches the language,
     persists it and confirms in the NEW language.
  6. The webinar reminder goes out in each registered user's language.

The Supabase REST layer (bot_lead._rest), the Bot API (bot_lead._bot_api) and
TelegramStars._call are replaced with in-memory fakes — no network, no
pytest-asyncio (asyncio.run, matching the other tests in this repo).
"""

import asyncio

import pytest

from payments import bot_lead
from payments.bot_i18n import lang_from_code
from payments.telegram_stars import TelegramStars


LANG_TABLE = "/bot_user_lang"


class FakeResp:
    def __init__(self, status_code: int = 200, data=None):
        self.status_code = status_code
        self._data = data if data is not None else []

    def json(self):
        return self._data

    def raise_for_status(self):
        return None


class FakeCredits:
    """Minimal CreditsService stand-in: nothing linked, zero balance."""

    async def user_for_telegram(self, telegram_id):
        return None

    async def balance(self, user_id):
        return 0


@pytest.fixture
def db(monkeypatch):
    """In-memory bot tables + reset bot_lead globals for isolation."""
    lang_by_tid: dict[int, str] = {}
    sessions: dict[int, dict] = {}
    webinar: dict[int, str] = {}

    monkeypatch.setattr(bot_lead, "_durable_ok", True)
    monkeypatch.setattr(bot_lead, "_lang_table_ok", True)
    monkeypatch.setattr(bot_lead, "_user_lang", {})
    monkeypatch.setattr(bot_lead, "_sessions", {})
    monkeypatch.setattr(bot_lead, "_free_used", {})
    monkeypatch.setattr(bot_lead, "_webinar_registered", {})
    monkeypatch.setattr(bot_lead, "_webinar_reminder_sent", False)

    async def fake_rest(method, path, **kw):
        if path == LANG_TABLE:
            if method == "GET":
                params = kw.get("params") or {}
                eq = str(params.get("telegram_id", ""))
                if eq.startswith("eq."):
                    tid = int(eq.split(".", 1)[1])
                    rows = [{"telegram_id": tid, "lang": lang_by_tid[tid]}] if tid in lang_by_tid else []
                    return FakeResp(200, rows)
                return FakeResp(200, [{"telegram_id": t, "lang": l} for t, l in lang_by_tid.items()])
            if method == "POST":
                row = kw["json"]
                lang_by_tid[row["telegram_id"]] = row["lang"]
                return FakeResp(201, [row])
        if path == "/bot_sessions":
            if method == "GET":
                return FakeResp(200, [])
            if method == "POST":
                row = kw["json"]
                sessions[row["chat_id"]] = row["state"]
                return FakeResp(201, [row])
        if path == "/bot_free_drafts":
            if method == "GET":
                return FakeResp(200, [])
            if method == "POST":
                return FakeResp(201, [kw["json"]])
        if path == "/webinar_registrations":
            if method == "GET":
                params = kw.get("params") or {}
                eq = str(params.get("telegram_id", ""))
                if eq.startswith("eq."):
                    tid = int(eq.split(".", 1)[1])
                    rows = [{"telegram_id": tid, "source": webinar[tid]}] if tid in webinar else []
                    return FakeResp(200, rows)
                return FakeResp(200, [{"telegram_id": t, "source": s} for t, s in webinar.items()])
            if method == "POST":
                row = kw["json"]
                webinar.setdefault(row["telegram_id"], row["source"])
                return FakeResp(201, [row])
        raise AssertionError(f"unexpected _rest call: {method} {path}")

    async def fake_bot_api(method, data=None, files=None):
        return {}

    monkeypatch.setattr(bot_lead, "_rest", fake_rest)
    monkeypatch.setattr(bot_lead, "_bot_api", fake_bot_api)
    return {"lang": lang_by_tid, "sessions": sessions, "webinar": webinar}


def make_stars(monkeypatch):
    """TelegramStars with a captured _call: no network, sends are recorded."""
    calls: list[tuple[str, dict]] = []

    async def fake_call(self, method, **payload):
        calls.append((method, payload))
        return {"ok": True, "result": {}}

    monkeypatch.setattr(TelegramStars, "_call", fake_call)
    return TelegramStars(FakeCredits()), calls


def sent_texts(calls):
    return [p.get("text", "") for m, p in calls if m == "sendMessage"]


def sent_keyboards(calls):
    return [p.get("reply_markup") for m, p in calls if m == "sendMessage" and p.get("reply_markup")]


def message_update(tid: int, text: str, language_code: str | None) -> dict:
    frm: dict = {"id": tid, "is_bot": False, "first_name": "T"}
    if language_code is not None:
        frm["language_code"] = language_code
    return {"update_id": tid, "message": {
        "message_id": 1, "date": 0, "from": frm,
        "chat": {"id": tid, "type": "private"}, "text": text,
    }}


# ---- 1. language_code mapping -----------------------------------------------

def test_lang_from_code_mapping():
    assert lang_from_code("en") == "en"
    assert lang_from_code("en-US") == "en"
    assert lang_from_code("EN_gb") == "en"
    # RU-first: everything non-English stays Russian (incl. kk / uz for now).
    for code in ("ru", "ru-RU", "uk", "be", "kk", "uz", "de", "", None):
        assert lang_from_code(code) == "ru", code


# ---- 2/3. detection on first contact ----------------------------------------

def test_english_user_gets_english_welcome_and_choice_persisted(db, monkeypatch):
    stars, calls = make_stars(monkeypatch)
    asyncio.run(stars.handle_update(message_update(550001, "hello there", "en")))

    texts = " ".join(sent_texts(calls))
    assert "AI content factory" in texts
    assert "Choose an action" in texts
    assert "AI-фабрика" not in texts
    # The choice is persisted, not just detected per message.
    assert db["lang"][550001] == "en"


def test_russian_user_gets_russian_welcome(db, monkeypatch):
    stars, calls = make_stars(monkeypatch)
    asyncio.run(stars.handle_update(message_update(550002, "привет", "ru")))

    texts = " ".join(sent_texts(calls))
    assert "AI-фабрика контента" in texts
    assert "Выберите действие" in texts
    assert db["lang"][550002] == "ru"


def test_cis_and_other_locales_fall_back_to_russian(db, monkeypatch):
    for i, code in enumerate(("kk", "uz", "uk", "be", None)):
        tid = 550010 + i
        stars, calls = make_stars(monkeypatch)
        asyncio.run(stars.handle_update(message_update(tid, "hi", code)))
        texts = " ".join(sent_texts(calls))
        assert "AI-фабрика контента" in texts, code
        assert db["lang"].get(tid) in ("ru", None), code  # None: nothing to persist


# ---- 4. stored preference wins ----------------------------------------------

def test_stored_preference_wins_over_language_code(db, monkeypatch):
    db["lang"][550020] = "en"  # user picked English via /lang earlier
    stars, calls = make_stars(monkeypatch)
    asyncio.run(stars.handle_update(message_update(550020, "привет", "ru")))

    texts = " ".join(sent_texts(calls))
    assert "AI content factory" in texts
    assert "AI-фабрика" not in texts


# ---- 5. /lang command ---------------------------------------------------------

def test_lang_command_shows_buttons_and_switches_language(db, monkeypatch):
    tid = 550030
    stars, calls = make_stars(monkeypatch)

    # /lang → bilingual picker with Русский / English buttons.
    asyncio.run(stars.handle_update(message_update(tid, "/lang", "ru")))
    assert "Bot message language" in sent_texts(calls)[-1]
    buttons = [b for kb in sent_keyboards(calls) for row in kb["inline_keyboard"] for b in row]
    assert {"text": "Русский", "callback_data": "bl_lang:ru"} in buttons
    assert {"text": "English", "callback_data": "bl_lang:en"} in buttons
    assert db["lang"][tid] == "ru"

    # Picking English: confirmed in the NEW language and persisted.
    calls.clear()
    asyncio.run(stars.handle_update({"update_id": 2, "callback_query": {
        "id": "cb1", "from": {"id": tid, "is_bot": False, "first_name": "T", "language_code": "ru"},
        "data": "bl_lang:en",
        "message": {"message_id": 5, "date": 0, "chat": {"id": tid, "type": "private"}},
    }}))
    texts = " ".join(sent_texts(calls))
    assert "Message language: English" in texts
    assert "Язык сообщений: русский" not in texts
    assert db["lang"][tid] == "en"

    # From now on everything is served in English even with language_code=ru.
    calls.clear()
    asyncio.run(stars.handle_update(message_update(tid, "привет", "ru")))
    assert "AI content factory" in " ".join(sent_texts(calls))


# ---- 6. webinar reminder per user language ------------------------------------

def test_webinar_reminder_per_user_language(db, monkeypatch):
    from datetime import datetime, timezone

    db["webinar"][550040] = "direct"
    db["webinar"][550041] = "direct"
    db["lang"][550040] = "en"  # English-speaking registrant
    # 550041 has no stored language → RU default.

    sends: list[dict] = []

    async def capturing_bot_api(method, data=None, files=None):
        sends.append(data)
        return {}

    monkeypatch.setattr(bot_lead, "_bot_api", capturing_bot_api)
    monkeypatch.setattr(
        bot_lead, "_now_utc", lambda: datetime(2026, 12, 22, 12, 46, tzinfo=timezone.utc)
    )
    asyncio.run(bot_lead.webinar_reminder_tick())

    by_chat = {s["chat_id"]: s["text"] for s in sends}
    assert "Starting in 15 minutes" in by_chat[550040]
    assert "Уже через 15 минут" in by_chat[550041]
    assert all(bot_lead.WEBINAR_MEET_URL in t for t in by_chat.values())
