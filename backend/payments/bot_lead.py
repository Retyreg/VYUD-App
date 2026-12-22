"""Lead-magnet flows for @VyudPublisherBot.

Turns the bot from a payment terminal into an informative product entry point:

  🎙 Idea → post (voice) — user sends a voice note, we transcribe it (Groq
    Whisper), show the transcript for confirmation, then generate a draft post
    for the chosen platform with the existing LLM stack.
  📝 Idea → post (text)  — same flow with a typed idea.
  👀 Example             — canned before/after demo, no LLM call.
  🎁 n8n starter kit     — free workflow + checklist lead magnet, no gate.
  🗓 /webinar            — webinar registration: /webinar or the deep link
                           ?start=webinar_22dec_ahub; a one-off reminder with
                           the Google Meet link goes out 15 min before start.
  🌐 /lang               — switch bot language (Русский / English); the choice
                           is persisted in bot_user_lang (007_bot_user_lang.sql)
                           and every message below is served in that language.
  💎 / 📊 / ↗            — existing billing, balance and web workspace.

State is a small in-memory session map (single-worker uvicorn). Unlinked users
get one free draft per 24h (in-memory gate); linked users pay 1 text credit
per draft via the existing CreditsService (refunded if generation fails).

Language: RU-first by default. `resolve_user_lang` picks the language from the
Telegram `language_code` (en* → EN, everything else → RU) on first contact,
persists it, and the user can override it with /lang at any time.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import html
import json
import logging
import os
import re
import tempfile
import time

import httpx

from services.ai import generate_text
from .bot_i18n import DEFAULT_LANG, lang_from_code, norm, tr

logger = logging.getLogger(__name__)

WEB_URL = os.environ.get("PUBLIC_WEB_URL", "https://vyud.app")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_TRANSCRIBE_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
WHISPER_MODEL = os.environ.get("BOT_WHISPER_MODEL", "whisper-large-v3-turbo")
DEFAULT_MODEL = "gpt-4o-mini"

# 🎁 Стартовый набор n8n — assets shipped next to this file, sent on request.
# The checklist ships in RU and EN; the user gets the one matching /lang.
_ASSET_DIR = os.path.dirname(os.path.abspath(__file__))
N8N_WORKFLOW_PATH = os.path.join(_ASSET_DIR, "assets_n8n_workflow.json")
N8N_CHECKLIST_PATH = os.path.join(_ASSET_DIR, "assets_n8n_checklist.md")
N8N_CHECKLIST_EN_PATH = os.path.join(_ASSET_DIR, "assets_n8n_checklist.en.md")
N8N_WORKFLOW_NAME = "n8n_starter_workflow.json"  # name the checklist tells users to import

# 🗓 Вебинар 23 декабря 2026 — registration + reminder scenario. 20:00 по
# Алматы (UTC+5) == 15:00 UTC (18:00 МСК); ссылка Meet уходит за 15 минут
# до старта (14:45 UTC). Регистрация: /webinar или deep-link
# ?start=webinar_22dec_ahub (payload сохранён — разосланные ссылки работают).
WEBINAR_TITLE = "Год с AI-агентами в проде: что работает, что нет — 60 мин разбора + 15 Q&A"
WEBINAR_TITLE_EN = ("A year with AI agents in production: what works, what doesn't — "
                    "60 min breakdown + 15 min Q&A")
WEBINAR_DATETIME_ALMATY = "23 декабря, 20:00 (Алматы)  /  18:00 (МСК)"
WEBINAR_DATETIME_ALMATY_EN = "Dec 23, 20:00 (Almaty)"
WEBINAR_MEET_URL = "https://meet.google.com/mmr-xjea-zxp"
WEBINAR_START_PAYLOAD = "webinar_22dec_ahub"  # t.me/<bot>?start=webinar_22dec_ahub
WEBINAR_SOURCE_DIRECT = "direct"              # /webinar без deep-link
WEBINAR_START_AT_UTC = datetime(2026, 12, 23, 15, 0, tzinfo=timezone.utc)
WEBINAR_REMINDER_AT_UTC = WEBINAR_START_AT_UTC - timedelta(minutes=15)


def _webinar_title(lang: str = DEFAULT_LANG) -> str:
    return WEBINAR_TITLE if norm(lang) == "ru" else WEBINAR_TITLE_EN


def _webinar_when(lang: str = DEFAULT_LANG) -> str:
    return WEBINAR_DATETIME_ALMATY if norm(lang) == "ru" else WEBINAR_DATETIME_ALMATY_EN


PLATFORMS = {
    "tg": {"id": "telegram", "label": "✈️ Telegram"},
    "li": {"id": "linkedin", "label": "💼 LinkedIn"},
    "ig": {"id": "instagram", "label": "📸 Instagram"},
}
_PLATFORM_RU = {"telegram": "Telegram", "linkedin": "LinkedIn", "instagram": "Instagram"}

PLATFORM_STRUCTURE = {
    "telegram": (
        "Первая строка — крючок (до 8 слов). Дальше 3–5 абзацев по 1–3 строки. "
        "Конкретика и цифры вместо общих слов. В конце — вопрос аудитории."
    ),
    "linkedin": (
        "Деловой тон, 1–2 абзаца опыта плюс 3–5 коротких пунктов выводов. "
        "В конце — вопрос профессиональному сообществу. Без эмодзи-спама."
    ),
    "instagram": (
        "Живой разговорный тон, короткие абзацы, в конце 3–5 релевантных хэштегов."
    ),
}

PLATFORM_STRUCTURE_EN = {
    "telegram": (
        "The first line is a hook (up to 8 words). Then 3–5 paragraphs of 1–3 lines each. "
        "Concrete facts and numbers instead of generalities. End with a question to the audience."
    ),
    "linkedin": (
        "Business tone, 1–2 paragraphs of experience plus 3–5 short takeaways. "
        "End with a question to the professional community. No emoji spam."
    ),
    "instagram": (
        "Lively conversational tone, short paragraphs, 3–5 relevant hashtags at the end."
    ),
}

SYSTEM_PROMPT = (
    "Ты — опытный SMM-специалист и копирайтер с 10+ годами опыта. Ты превращаешь "
    "сырые идеи предпринимателя в живые посты, которые читают до конца. Никогда "
    "не пишешь шаблонный AI-контент: конкретика, честный тон, никакого пафоса. "
    "Пиши только сам пост, без пояснений и преамбулы."
)

SYSTEM_PROMPT_EN = (
    "You are an experienced SMM specialist and copywriter with 10+ years of experience. "
    "You turn raw founder ideas into posts people read to the end. You never write "
    "templated AI content: concrete facts, honest tone, no pathos. Write only the post "
    "itself, no explanations or preamble."
)

SESSION_TTL = 30 * 60
FREE_COOLDOWN = 24 * 3600

# chat_id -> {"step": str, "idea": str, "platform": str, "ts": float}
_sessions: dict[int, dict] = {}
# chat_id -> timestamp of the last free (unlinked) draft
_free_used: dict[int, float] = {}
# telegram_id -> source of webinar registrations when the durable table is not
# migrated yet (006_webinar_registrations.sql missing) — keeps idempotency.
_webinar_registered: dict[int, str] = {}
# In-process guard for the one-off reminder blast (window check is the
# date-level idempotency: past 15:00 UTC on Dec 23 the send never fires again).
_webinar_reminder_sent = False

# telegram_id -> 'ru' | 'en'. In-memory cache/fallback for the durable
# bot_user_lang table (007_bot_user_lang.sql): first contact writes the row,
# /lang updates it, and every message is served in the stored language.
_user_lang: dict[int, str] = {}
# Availability of bot_user_lang specifically — kept separate from _durable_ok
# so a missing language table can never disable session/free-gate persistence.
_lang_table_ok = True


_REST = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1"
_RH = {
    "apikey": os.environ["SUPABASE_SERVICE_ROLE_KEY"],
    "Authorization": f"Bearer {os.environ['SUPABASE_SERVICE_ROLE_KEY']}",
    "Content-Type": "application/json",
}
# Durable layer availability: flipped off permanently after a 404 (tables not
# migrated yet) so we degrade to in-memory instead of failing every request.
_durable_ok = True


async def _rest(method: str, path: str, **kw):
    headers = kw.pop("headers", None) or _RH
    async with httpx.AsyncClient(timeout=10) as c:
        return await c.request(method, _REST + path, headers=headers, **kw)


async def _bot_api(method: str, data: dict | None = None, files: dict | None = None) -> dict:
    """Call the Bot API — same helper pattern as _rest, but aimed at
    api.telegram.org. Passing `files` switches httpx to multipart/form-data,
    which sendDocument needs (the upload goes into the `document` field)."""
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"https://api.telegram.org/bot{token}/{method}", data=data, files=files)
    r.raise_for_status()
    payload = r.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {payload.get('description', payload)}")
    return payload.get("result", {})


async def _get_session(chat_id: int) -> dict | None:
    """Load session state from bot_sessions; fall back to in-memory."""
    global _durable_ok
    s = _sessions.get(chat_id)
    if s and time.time() - s.get("ts", 0) > SESSION_TTL:
        _sessions.pop(chat_id, None)
        s = None
    if not _durable_ok:
        return s
    try:
        r = await _rest(
            "GET", "/bot_sessions",
            params={"chat_id": f"eq.{chat_id}", "select": "state,updated_at"},
        )
        if r.status_code == 404:
            _durable_ok = False
            logger.warning("bot_sessions table missing (run 004_bot_lead.sql) — using in-memory state")
            return s
        r.raise_for_status()
        rows = r.json()
    except Exception as e:
        logger.warning("bot session load failed: %s", e)
        return s
    if not rows:
        return s  # in-memory may still hold it (e.g. pre-migration session)
    try:
        from datetime import datetime, timezone
        upd = rows[0]["updated_at"].replace("Z", "+00:00")
        age = time.time() - datetime.fromisoformat(upd).timestamp()
        if age > SESSION_TTL:
            asyncio.create_task(_clear_session(chat_id))
            return None
        state = rows[0]["state"] or {}
        state.setdefault("ts", time.time())
        return state
    except Exception as e:
        logger.warning("bad bot session payload: %s", e)
        return s


async def _save_session(chat_id: int, state: dict) -> None:
    global _durable_ok
    _touch(state)
    _sessions[chat_id] = state
    if not _durable_ok:
        return
    try:
        r = await _rest(
            "POST", "/bot_sessions",
            params={"on_conflict": "chat_id"},
            json={"chat_id": chat_id, "state": state},
            headers={**_RH, "Prefer": "resolution=merge-duplicates"},
        )
        if r.status_code == 404:
            _durable_ok = False
            logger.warning("bot_sessions table missing (run 004_bot_lead.sql) — using in-memory state")
    except Exception as e:
        logger.warning("bot session save failed: %s", e)


async def _clear_session(chat_id: int) -> None:
    global _durable_ok
    _sessions.pop(chat_id, None)
    if not _durable_ok:
        return
    try:
        r = await _rest("DELETE", "/bot_sessions", params={"chat_id": f"eq.{chat_id}"})
        if r.status_code == 404:
            _durable_ok = False
    except Exception as e:
        logger.warning("bot session clear failed: %s", e)


def _touch(state: dict) -> None:
    state["ts"] = time.time()


# ---- 🌐 user language (ru / en) ---------------------------------------------

async def _load_user_lang(telegram_id: int) -> str | None:
    """Stored language preference, or None when the user has none yet.

    Reads bot_user_lang once and caches in _user_lang; a missing table (007
    not applied) degrades to the in-memory store without touching _durable_ok.
    """
    global _lang_table_ok
    cached = _user_lang.get(telegram_id)
    if cached:
        return cached
    if not _lang_table_ok:
        return None
    try:
        r = await _rest(
            "GET", "/bot_user_lang",
            params={"telegram_id": f"eq.{telegram_id}", "select": "lang"},
        )
        if r.status_code == 404:
            _lang_table_ok = False
            logger.warning(
                "bot_user_lang table missing (run 007_bot_user_lang.sql) — "
                "using in-memory language store"
            )
            return None
        r.raise_for_status()
        rows = r.json()
    except Exception as e:
        logger.warning("bot user language load failed: %s", e)
        return None
    lang = norm((rows[0].get("lang") if rows else None))
    if rows:
        _user_lang[telegram_id] = lang
        return lang
    return None


async def set_user_lang(telegram_id: int, lang: str | None) -> str:
    """Persist the user's language choice (used by detection and /lang)."""
    global _lang_table_ok
    lang = norm(lang)
    _user_lang[telegram_id] = lang
    if not _lang_table_ok:
        return lang
    try:
        r = await _rest(
            "POST", "/bot_user_lang",
            params={"on_conflict": "telegram_id"},
            json={"telegram_id": telegram_id, "lang": lang},
            headers={**_RH, "Prefer": "resolution=merge-duplicates"},
        )
        if r.status_code == 404:
            _lang_table_ok = False
            logger.warning(
                "bot_user_lang table missing (run 007_bot_user_lang.sql) — "
                "using in-memory language store"
            )
    except Exception as e:
        logger.warning("bot user language save failed: %s", e)
    return lang


async def resolve_user_lang(telegram_id: int, language_code: str | None = None) -> str:
    """Language for this user's messages.

    A stored preference always wins. On first contact the Telegram
    `message.from_user.language_code` decides (en* → EN, everything else →
    RU) and the choice is persisted, so it survives restarts and can only be
    changed by the user via /lang afterwards.
    """
    stored = await _load_user_lang(telegram_id)
    if stored:
        return stored
    if language_code:
        return await set_user_lang(telegram_id, lang_from_code(language_code))
    return DEFAULT_LANG


def _kb(rows: list) -> dict:
    """rows: list of button rows; each row: list of (text, callback_data|None, url|None)."""
    keyboard = []
    for row in rows:
        line = []
        for text, cb, url in row:
            btn = {"text": text}
            if cb:
                btn["callback_data"] = cb
            else:
                btn["url"] = url
            line.append(btn)
        keyboard.append(line)
    return {"inline_keyboard": keyboard}


def _menu_keyboard(lang: str = DEFAULT_LANG) -> dict:
    L = norm(lang)
    return _kb([
        [(tr(L, "menu_voice"), "bl_voice", None)],
        [(tr(L, "menu_text"), "bl_text", None)],
        [(tr(L, "menu_demo"), "bl_demo", None)],
        [(tr(L, "menu_n8n"), "bl_n8n", None)],
        [(tr(L, "menu_webinar"), "bl_webinar", None)],
        [(tr(L, "menu_buy"), "bl_buy", None)],
        [(tr(L, "menu_balance"), "bl_balance", None)],
        [(tr(L, "menu_lang"), "bl_lang_menu", None)],
        [(tr(L, "menu_open"), None, WEB_URL)],
    ])


def _platform_keyboard(lang: str = DEFAULT_LANG) -> dict:
    L = norm(lang)
    return _kb(
        [[(v["label"], f"bl_platform:{k}", None)] for k, v in PLATFORMS.items()]
        + [[(tr(L, "platform_retry"), "bl_retry_text", None)]]
    )


def _draft_keyboard(lang: str = DEFAULT_LANG) -> dict:
    L = norm(lang)
    return _kb([
        [(tr(L, "draft_save"), "bl_save", None)],
        [(tr(L, "draft_again"), "bl_again", None)],
        [(tr(L, "draft_buy"), "bl_buy", None)],
    ])


def _idea_keyboard(lang: str = DEFAULT_LANG) -> dict:
    L = norm(lang)
    return _kb([
        [(tr(L, "idea_confirm"), "bl_confirm", None)],
        [(tr(L, "idea_retry"), "bl_retry_text", None)],
    ])


async def welcome(stars, chat_id: int, telegram_id: int, username: str | None,
                  lang: str = DEFAULT_LANG) -> None:
    L = norm(lang)
    linked = await stars.credits.user_for_telegram(telegram_id)
    balance_line = ""
    if linked:
        balance = await stars.credits.balance(linked)
        balance_line = "\n" + tr(L, "balance_line", balance=balance)
    await stars.send_message(
        chat_id,
        tr(L, "welcome", balance=balance_line),
        reply_markup=_menu_keyboard(L),
    )


async def _help(stars, chat_id: int, telegram_id: int, lang: str = DEFAULT_LANG) -> None:
    L = norm(lang)
    await stars.send_message(
        chat_id,
        tr(L, "help", url=WEB_URL),
        reply_markup=_menu_keyboard(L),
    )


async def _demo(stars, chat_id: int, lang: str = DEFAULT_LANG) -> None:
    L = norm(lang)
    await stars.send_message(chat_id, tr(L, "demo"))
    await stars.send_message(
        chat_id,
        tr(L, "demo_cta"),
        reply_markup=_kb([[(tr(L, "demo_voice_btn"), "bl_voice", None)],
                          [(tr(L, "demo_text_btn"), "bl_text", None)]]),
    )


def _checklist_text(lang: str = DEFAULT_LANG) -> str:
    """assets_n8n_checklist(.en).md as a Telegram-friendly message.

    Telegram renders neither markdown headings nor `---` rules, so '#' lines
    become bold, inline `code` becomes <code>…</code> and rules are dropped.
    Everything is HTML-escaped first (send_message always uses HTML).
    """
    path = N8N_CHECKLIST_EN_PATH if norm(lang) == "en" else N8N_CHECKLIST_PATH
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    lines: list[str] = []
    for line in raw.splitlines():
        stripped = line.strip()
        if set(stripped) <= {"-"}:
            continue
        m = re.match(r"#{1,6}\s+(.*)", stripped)
        if m:
            lines.append("<b>" + html.escape(m.group(1)) + "</b>")
        else:
            lines.append(re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(stripped)))
    return "\n".join(lines).strip()


async def _n8n_kit(stars, chat_id: int, lang: str = DEFAULT_LANG) -> None:
    """🎁 Стартовый набор n8n — free lead magnet: no credit gate, identical
    for new and linked users. Intro → checklist → workflow.json document."""
    L = norm(lang)
    await stars.send_message(chat_id, tr(L, "n8n_intro"))
    await stars.send_message(chat_id, _checklist_text(L))
    cta = _kb([[(tr(L, "n8n_cta_btn"), None, WEB_URL)]])
    try:
        with open(N8N_WORKFLOW_PATH, "rb") as f:
            await _bot_api(
                "sendDocument",
                data={
                    "chat_id": chat_id,
                    "caption": tr(L, "n8n_caption"),
                    "reply_markup": json.dumps(cta, ensure_ascii=False),
                },
                files={"document": (N8N_WORKFLOW_NAME, f, "application/json")},
            )
    except Exception as e:
        # The kit is already delivered; never drop the CTA because the upload
        # hiccuped — surface the failure and keep the button visible.
        logger.warning("n8n workflow upload failed: %s", e)
        await stars.send_message(chat_id, tr(L, "n8n_fail"), reply_markup=cta)


# ---- 🗓 Вебинар 23 декабря -------------------------------------------------

def _webinar_registration_text(lang: str = DEFAULT_LANG) -> str:
    L = norm(lang)
    return tr(L, "webinar_reg", title=_webinar_title(L), when=_webinar_when(L))


async def webinar_register(
    stars, chat_id: int, telegram_id: int, source: str = WEBINAR_SOURCE_DIRECT,
    lang: str = DEFAULT_LANG,
) -> None:
    """Регистрация на вебинар. Idempotent: повторный вызов не создаёт вторую
    строку и отвечает «вы уже записаны».

    source: значение payload из /start (например webinar_22dec_ahub — кампания
    AstanaHub) или 'direct' для команды /webinar.
    """
    global _durable_ok
    L = norm(lang)
    already = False
    if _durable_ok:
        try:
            r = await _rest(
                "GET", "/webinar_registrations",
                params={"telegram_id": f"eq.{telegram_id}", "select": "telegram_id"},
            )
            if r.status_code == 404:
                _durable_ok = False
                logger.warning(
                    "webinar_registrations table missing (run 006_webinar_registrations.sql) "
                    "— using in-memory registration"
                )
            else:
                r.raise_for_status()
                already = bool(r.json())
        except Exception as e:
            logger.warning("webinar registration lookup failed: %s", e)
    if already:
        await stars.send_message(
            chat_id,
            tr(L, "webinar_already", title=_webinar_title(L), when=_webinar_when(L)),
        )
        return
    if _durable_ok:
        try:
            await _rest(
                "POST", "/webinar_registrations",
                params={"on_conflict": "telegram_id"},
                json={"telegram_id": telegram_id, "source": source},
                headers={**_RH, "Prefer": "resolution=merge-duplicates"},
            )
        except Exception as e:
            logger.warning("webinar registration save failed: %s", e)
    else:
        # In-memory fallback keeps idempotency until the migration is applied.
        _webinar_registered.setdefault(telegram_id, source)
    await stars.send_message(chat_id, _webinar_registration_text(L))
    await stars.send_message(chat_id, _checklist_text(L))
    cta = _kb([[(f"🗓 {_webinar_title(L)}", "bl_webinar", None)]])
    try:
        with open(N8N_WORKFLOW_PATH, "rb") as f:
            await _bot_api(
                "sendDocument",
                data={
                    "chat_id": chat_id,
                    "caption": tr(L, "n8n_caption"),
                    "reply_markup": json.dumps(cta, ensure_ascii=False),
                },
                files={"document": (N8N_WORKFLOW_NAME, f, "application/json")},
            )
    except Exception as e:
        # Registration + checklist already delivered; never drop everything
        # because the upload hiccuped.
        logger.warning("n8n workflow upload failed: %s", e)
        await stars.send_message(chat_id, tr(L, "n8n_fail"), reply_markup=cta)


def _now_utc() -> datetime:
    """Indirection so tests can freeze 'now'."""
    return datetime.now(timezone.utc)


async def webinar_reminder_tick() -> None:
    """Рассылка ссылки Meet за 15 минут до старта (14:45 UTC, 23 декабря).

    Idempotent по дате: сообщение уходит только внутри окна
    [14:45 UTC, 15:00 UTC) 23 декабря 2026 — если сервис стартует позже,
    рассылки не будет. Внутри окна повторные тики подавляются флагом
    _webinar_reminder_sent, чтобы рестарт не задвоил рассылку.

    Каждый участник получает напоминание на сохранённом языке
    (bot_user_lang); без сохранённого выбора — по-русски (RU-first).
    """
    global _webinar_reminder_sent
    global _durable_ok
    if _webinar_reminder_sent:
        return
    now = _now_utc()
    if not (WEBINAR_REMINDER_AT_UTC <= now < WEBINAR_START_AT_UTC):
        return
    if not _durable_ok:
        return
    try:
        r = await _rest("GET", "/webinar_registrations", params={"select": "telegram_id"})
        if r.status_code == 404:
            _durable_ok = False
            return
        r.raise_for_status()
        rows = r.json()
    except Exception as e:
        logger.warning("webinar reminder load failed: %s", e)
        return
    # Flip the flag BEFORE sending: a Telegram hiccup for one chat must not
    # make the next tick re-blast everyone (per-chat failures are logged).
    _webinar_reminder_sent = True
    for row in rows:
        tid = row.get("telegram_id")
        if tid is None:
            continue
        L = norm(await _load_user_lang(tid) or DEFAULT_LANG)
        text = tr(L, "webinar_reminder", title=_webinar_title(L),
                  when=_webinar_when(L), url=WEBINAR_MEET_URL)
        try:
            await _bot_api("sendMessage", data={"chat_id": tid, "text": text})
        except Exception as e:
            logger.warning("webinar reminder to %s failed: %s", tid, e)


async def _transcribe_voice(file_id: str) -> str:
    """Download the voice note and transcribe it with Groq Whisper."""
    if not GROQ_API_KEY:
        raise RuntimeError("no transcription provider configured")
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    async with httpx.AsyncClient(timeout=90) as client:
        info = (await client.get(
            f"https://api.telegram.org/bot{token}/getFile",
            params={"file_id": file_id},
        )).json()
        if not info.get("ok"):
            raise RuntimeError(f"getFile failed: {info}")
        path = info["result"]["file_path"]
        data = (await client.get(f"https://api.telegram.org/file/bot{token}/{path}")).content
        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as f:
            f.write(data)
            tmp = f.name
        try:
            with open(tmp, "rb") as f:
                resp = await client.post(
                    GROQ_TRANSCRIBE_URL,
                    headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                    files={"file": ("voice.ogg", f, "audio/ogg")},
                    data={"model": WHISPER_MODEL, "response_format": "json"},
                )
            resp.raise_for_status()
            return (resp.json().get("text") or "").strip()
        finally:
            os.unlink(tmp)


async def handle_voice(stars, message: dict, lang: str = DEFAULT_LANG) -> bool:
    L = norm(lang)
    chat_id = message["chat"]["id"]
    s = await _get_session(chat_id)
    if not s or s.get("step") not in ("awaiting_voice",):
        return False  # voice outside the flow — ignore
    await _save_session(chat_id, s)
    await stars.send_message(chat_id, tr(L, "voice_transcribing"))
    try:
        transcript = await _transcribe_voice(message["voice"]["file_id"])
    except Exception as e:
        logger.warning("voice transcription failed: %s", e)
        await stars.send_message(
            chat_id,
            tr(L, "voice_fail"),
            reply_markup=_kb([[(tr(L, "voice_retry_btn"), "bl_retry_text", None)]]),
        )
        return True
    if not transcript:
        await stars.send_message(chat_id, tr(L, "voice_empty"))
        return True
    s["idea"] = transcript
    s["step"] = "confirm"
    await _save_session(chat_id, s)
    await stars.send_message(
        chat_id,
        tr(L, "voice_confirm", transcript=transcript[:2000]),
        reply_markup=_idea_keyboard(L),
    )
    return True


async def handle_message_text(stars, chat_id: int, telegram_id: int, text: str,
                              lang: str = DEFAULT_LANG) -> bool:
    L = norm(lang)
    s = await _get_session(chat_id)
    if not s or s.get("step") != "awaiting_text":
        return False
    s["idea"] = text.strip()
    s["step"] = "platform"
    await _save_session(chat_id, s)
    await stars.send_message(
        chat_id,
        tr(L, "text_accepted", idea=text.strip()[:1000]),
        reply_markup=_platform_keyboard(L),
    )
    return True


async def _start_flow(stars, chat_id: int, step: str, lang: str = DEFAULT_LANG) -> None:
    L = norm(lang)
    state = {"step": step, "idea": "", "platform": "", "ts": time.time()}
    await _save_session(chat_id, state)
    if step == "awaiting_voice":
        prompt = tr(L, "flow_voice_prompt")
    else:
        prompt = tr(L, "flow_text_prompt")
    await stars.send_message(chat_id, prompt)


async def _gate(stars, chat_id: int, telegram_id: int,
                lang: str = DEFAULT_LANG) -> tuple[str | None, str]:
    """Charge/quota gate. Returns (user_id, error_message). user_id None = free use."""
    global _durable_ok
    L = norm(lang)
    user_id = await stars.credits.user_for_telegram(telegram_id)
    if user_id:
        new_balance = await stars.credits.consume(user_id, 1, reason="bot_draft")
        if new_balance < 0:
            return None, tr(L, "gate_no_credits")
        return user_id, ""
    now = time.time()
    last = _free_used.get(chat_id, 0)
    if _durable_ok:
        try:
            r = await _rest(
                "GET", "/bot_free_drafts",
                params={"telegram_id": f"eq.{telegram_id}", "select": "last_used_at"},
            )
            if r.status_code == 404:
                _durable_ok = False
                logger.warning("bot_free_drafts table missing (run 004_bot_lead.sql) — using in-memory gate")
            else:
                r.raise_for_status()
                rows = r.json()
                if rows:
                    from datetime import datetime
                    lu = rows[0]["last_used_at"].replace("Z", "+00:00")
                    last = datetime.fromisoformat(lu).timestamp()
        except Exception as e:
            logger.warning("bot free-gate load failed: %s", e)
    if now - last < FREE_COOLDOWN:
        left = int((FREE_COOLDOWN - (now - last)) / 3600) + 1
        return None, tr(L, "gate_free_used", left=left)
    _free_used[chat_id] = now
    if _durable_ok:
        try:
            from datetime import datetime, timezone
            await _rest(
                "POST", "/bot_free_drafts",
                params={"on_conflict": "telegram_id"},
                json={"telegram_id": telegram_id,
                      "last_used_at": datetime.now(timezone.utc).isoformat()},
                headers={**_RH, "Prefer": "resolution=merge-duplicates"},
            )
        except Exception as e:
            logger.warning("bot free-gate save failed: %s", e)
    return None, ""


async def _generate(stars, chat_id: int, telegram_id: int, platform: str,
                    lang: str = DEFAULT_LANG) -> None:
    L = norm(lang)
    s = await _get_session(chat_id)
    if not s or not s.get("idea"):
        await stars.send_message(chat_id, tr(L, "session_expired"), reply_markup=_menu_keyboard(L))
        return
    await _save_session(chat_id, s)
    s["platform"] = platform
    await stars.send_message(chat_id, tr(L, "gen_wait"))
    user_id, gate_err = await _gate(stars, chat_id, telegram_id, L)
    if gate_err:
        await stars.send_message(
            chat_id, gate_err,
            reply_markup=_kb([[(tr(L, "menu_buy"), "bl_buy", None)],
                              [(tr(L, "menu_open"), None, WEB_URL)]]),
        )
        return
    label = _PLATFORM_RU.get(platform, platform)
    if L == "en":
        prompt = (
            f"Write a post for {label} in English.\n\n"
            f"Raw idea from the author:\n“{s['idea']}”\n\n"
            f"Format requirements:\n{PLATFORM_STRUCTURE_EN.get(platform, PLATFORM_STRUCTURE_EN['telegram'])}\n\n"
            "Keep the meaning and facts of the idea, add structure and a hook, cut the fluff. "
            "Write only the post itself."
        )
        system_prompt = SYSTEM_PROMPT_EN
    else:
        prompt = (
            f"Напиши пост для {label} на русском языке.\n\n"
            f"Сырая идея от автора:\n«{s['idea']}»\n\n"
            f"Требования к формату:\n{PLATFORM_STRUCTURE.get(platform, PLATFORM_STRUCTURE['telegram'])}\n\n"
            "Сохрани смысл и факты идеи, добавь структуру и крючок, убери воду. "
            "Пиши только сам пост."
        )
        system_prompt = SYSTEM_PROMPT
    try:
        text = await generate_text(prompt, DEFAULT_MODEL, system=system_prompt)
    except Exception as e:
        logger.error("bot draft generation failed: %s", e)
        if user_id:
            await stars.credits.add(user_id, 1, reason="refund:bot_draft")
        await stars.send_message(chat_id, tr(L, "gen_fail"))
        return
    s["step"] = "draft_ready"
    await _save_session(chat_id, s)
    note = "" if user_id else tr(L, "gen_note_free")
    await stars.send_message(
        chat_id,
        tr(L, "draft_header", platform=label) + f"\n\n{text[:3500]}{note}",
        reply_markup=_draft_keyboard(L),
    )


async def _save_draft(stars, chat_id: int, telegram_id: int,
                      lang: str = DEFAULT_LANG) -> None:
    L = norm(lang)
    s = await _get_session(chat_id)
    if not s or not s.get("idea"):
        await stars.send_message(chat_id, tr(L, "session_expired_short"), reply_markup=_menu_keyboard(L))
        return
    user_id = await stars.credits.user_for_telegram(telegram_id)
    if not user_id:
        await stars.send_message(
            chat_id,
            tr(L, "save_link_needed", url=WEB_URL),
            reply_markup=_kb([[(tr(L, "menu_open"), None, WEB_URL)]]),
        )
        return
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            f"{os.environ['SUPABASE_URL'].rstrip('/')}/rest/v1/posts",
            headers={
                "apikey": os.environ["SUPABASE_SERVICE_ROLE_KEY"],
                "Authorization": f"Bearer {os.environ['SUPABASE_SERVICE_ROLE_KEY']}",
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            json={
                "user_id": user_id,
                "content": s["idea"],
                "platform": s.get("platform") or "telegram",
                "status": "draft",
            },
        )
    if resp.status_code >= 300:
        logger.error("bot draft save failed: %s %s", resp.status_code, resp.text[:200])
        await stars.send_message(chat_id, tr(L, "save_fail"))
        return
    await _clear_session(chat_id)
    await stars.send_message(
        chat_id,
        tr(L, "save_done"),
        reply_markup=_kb([[(tr(L, "open_drafts_btn"), None, WEB_URL + "/drafts")]]),
    )


async def lang_menu(stars, chat_id: int, telegram_id: int) -> None:
    """🌐 /lang — language picker: Русский / English (kept bilingual on purpose,
    since the user may not understand the current language)."""
    L = norm(await _load_user_lang(telegram_id) or DEFAULT_LANG)
    await stars.send_message(
        chat_id,
        tr(L, "lang_menu"),
        reply_markup=_kb([
            [("Русский", "bl_lang:ru", None)],
            [("English", "bl_lang:en", None)],
        ]),
    )


async def handle_callback(stars, data: str, chat_id: int, telegram_id: int,
                          lang: str = DEFAULT_LANG) -> bool:
    """Handle bl_* callbacks. Returns True if consumed."""
    if not data.startswith("bl_"):
        return False
    action, _, arg = data.partition(":")

    if action == "bl_voice":
        await _start_flow(stars, chat_id, "awaiting_voice", lang)
    elif action == "bl_text":
        await _start_flow(stars, chat_id, "awaiting_text", lang)
    elif action == "bl_demo":
        await _demo(stars, chat_id, lang)
    elif action == "bl_n8n":
        await _n8n_kit(stars, chat_id, lang)
    elif action == "bl_webinar":
        await webinar_register(stars, chat_id, telegram_id, lang=lang)
    elif action == "bl_help":
        await _help(stars, chat_id, telegram_id, lang)
    elif action == "bl_lang_menu":
        await lang_menu(stars, chat_id, telegram_id)
    elif action == "bl_lang":
        # /lang choice — persist and confirm in the NEW language.
        new_lang = await set_user_lang(telegram_id, arg)
        await stars.send_message(
            chat_id, tr(new_lang, "lang_set"), reply_markup=_menu_keyboard(new_lang),
        )
    elif action == "bl_buy":
        await stars._show_buy(chat_id, telegram_id, lang)
    elif action == "bl_balance":
        await stars._show_balance(chat_id, telegram_id, lang)
    elif action == "bl_retry_text":
        await _start_flow(stars, chat_id, "awaiting_text", lang)
    elif action == "bl_confirm":
        await stars.send_message(chat_id, tr(lang, "choose_platform"), reply_markup=_platform_keyboard(lang))
    elif action == "bl_again":
        await stars.send_message(chat_id, tr(lang, "choose_platform"), reply_markup=_platform_keyboard(lang))
    elif action == "bl_platform":
        await _generate(stars, chat_id, telegram_id, PLATFORMS.get(arg, {}).get("id", "telegram"), lang)
    elif action == "bl_save":
        await _save_draft(stars, chat_id, telegram_id, lang)
    else:
        return False
    return True
