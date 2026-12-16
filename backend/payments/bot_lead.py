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
  💎 / 📊 / ↗            — existing billing, balance and web workspace.

State is a small in-memory session map (single-worker uvicorn). Unlinked users
get one free draft per 24h (in-memory gate); linked users pay 1 text credit
per draft via the existing CreditsService (refunded if generation fails).

Everything is RU-first: this bot is the top-of-funnel for vyud.app.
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

logger = logging.getLogger(__name__)

WEB_URL = os.environ.get("PUBLIC_WEB_URL", "https://vyud.app")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_TRANSCRIBE_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
WHISPER_MODEL = os.environ.get("BOT_WHISPER_MODEL", "whisper-large-v3-turbo")
DEFAULT_MODEL = "gpt-4o-mini"

# 🎁 Стартовый набор n8n — assets shipped next to this file, sent on request.
_ASSET_DIR = os.path.dirname(os.path.abspath(__file__))
N8N_WORKFLOW_PATH = os.path.join(_ASSET_DIR, "assets_n8n_workflow.json")
N8N_CHECKLIST_PATH = os.path.join(_ASSET_DIR, "assets_n8n_checklist.md")
N8N_WORKFLOW_NAME = "n8n_starter_workflow.json"  # name the checklist tells users to import
N8N_CAPTION = (
    "Импорт: n8n → Workflow → Import from File. Внутри — 5 рамок для агента и fallback-алерт."
)

# 🗓 Вебинар 22 декабря 2026 — registration + reminder scenario. 18:00 по
# Алматы (UTC+5) == 13:00 UTC; ссылка Meet уходит за 15 минут до старта
# (12:45 UTC). Регистрация: /webinar или deep-link ?start=webinar_22dec_ahub.
WEBINAR_TITLE = "Год с AI-агентами в проде: что работает, что нет — 60 мин разбора + 15 Q&A"
WEBINAR_DATETIME_ALMATY = "22 декабря, 18:00 (Алматы)"
WEBINAR_MEET_URL = "https://meet.google.com/mmr-xjea-zxp"
WEBINAR_START_PAYLOAD = "webinar_22dec_ahub"  # t.me/<bot>?start=webinar_22dec_ahub
WEBINAR_SOURCE_DIRECT = "direct"              # /webinar без deep-link
WEBINAR_START_AT_UTC = datetime(2026, 12, 22, 13, 0, tzinfo=timezone.utc)
WEBINAR_REMINDER_AT_UTC = WEBINAR_START_AT_UTC - timedelta(minutes=15)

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

SYSTEM_PROMPT = (
    "Ты — опытный SMM-специалист и копирайтер с 10+ годами опыта. Ты превращаешь "
    "сырые идеи предпринимателя в живые посты, которые читают до конца. Никогда "
    "не пишешь шаблонный AI-контент: конкретика, честный тон, никакого пафоса. "
    "Пиши только сам пост, без пояснений и преамбулы."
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
# date-level idempotency: past 13:00 UTC on Dec 22 the send never fires again).
_webinar_reminder_sent = False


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
def _menu_keyboard() -> dict:
    return _kb([
        [("🎙 Пост из голосового", "bl_voice", None)],
        [("📝 Пост из текста", "bl_text", None)],
        [("👀 Посмотреть пример", "bl_demo", None)],
        [("🎁 Стартовый набор n8n", "bl_n8n", None)],
        [("🗓 Вебинар 22 декабря", "bl_webinar", None)],
        [("💎 Тарифы и кредиты", "bl_buy", None)],
        [("📊 Мой баланс", "bl_balance", None)],
        [("↗ Открыть кабинет", None, WEB_URL)],
    ])


def _platform_keyboard() -> dict:
    return _kb(
        [[(v["label"], f"bl_platform:{k}", None)] for k, v in PLATFORMS.items()]
        + [[("✏️ Изменить идею", "bl_retry_text", None)]]
    )


def _draft_keyboard() -> dict:
    return _kb([
        [("💾 Сохранить в кабинете", "bl_save", None)],
        [("🔁 Попробовать другую площадку", "bl_again", None)],
        [("💎 Пополнить кредиты", "bl_buy", None)],
    ])


def _idea_keyboard() -> dict:
    return _kb([
        [("✅ Всё верно, генерируй", "bl_confirm", None)],
        [("✏️ Переписать текстом", "bl_retry_text", None)],
    ])


async def welcome(stars, chat_id: int, telegram_id: int, username: str | None) -> None:
    linked = await stars.credits.user_for_telegram(telegram_id)
    balance_line = ""
    if linked:
        balance = await stars.credits.balance(linked)
        balance_line = f"\n💎 Кредитов на балансе: <b>{balance}</b>"
    await stars.send_message(
        chat_id,
        "👋 <b>VYUD Publisher</b> — AI-фабрика контента для Telegram, LinkedIn и Instagram.\n\n"
        "🎙 Пришлите голосовое или 📝 текст с идеей — верну готовый пост под выбранную площадку.\n"
        "Без вашего подтверждения ничего не публикуется.\n"
        f"{balance_line}\n\nВыберите действие:",
        reply_markup=_menu_keyboard(),
    )


async def _help(stars, chat_id: int, telegram_id: int) -> None:
    await stars.send_message(
        chat_id,
        "<b>Что я умею</b>\n\n"
        "🎙 /voice — наговорите идею голосом, я расшифрую и сделаю пост\n"
        "📝 /draft — то же самое текстом\n"
        "👀 /demo — пример «заметка → готовый пост»\n"
        "🗓 /webinar — регистрация на вебинар 22 декабря (18:00 Алматы)\n"
        "💎 /buy — тарифы и кредиты (Telegram Stars)\n"
        "📊 /balance — баланс кредитов\n"
        "↗ Кабинет: " + WEB_URL + "\n\n"
        "Посты сохраняются как черновики — публикация всегда под вашим контролем в кабинете.",
        reply_markup=_menu_keyboard(),
    )


async def _demo(stars, chat_id: int) -> None:
    await stars.send_message(
        chat_id,
        "<b>👀 Пример: заметка → пост</b>\n\n"
        "<b>Голосовая заметка:</b>\n"
        "«Клиент спросил, почему мы не обещаем рост продаж за месяц. Объяснил: "
        "мы сначала чиним воронку, а только потом ускоряем трафик. Он расстроился, "
        "но через два месяца сам увидел разницу».\n\n"
        "<b>→ Готовый пост (Telegram):</b>\n"
        "«Почему мы не обещаем рост продаж за месяц»\n\n"
        "Клиент на первой встрече спросил прямо: «Так когда продажи вырастут?»\n\n"
        "Честный ответ: сначала чиним воронку, потом ускоряем трафик. В обратном "
        "порядке вы платите за лиды, которые система не переваривает.\n\n"
        "Через два месяца он увидел цифры сам — и вопрос про «за месяц» пропал.\n\n"
        "А что вас держит от честных сроков в договорах? 💬",
    )
    await stars.send_message(
        chat_id,
        "Попробуйте со своей идеей 👇",
        reply_markup=_kb([[("🎙 Голосом", "bl_voice", None)], [("📝 Текстом", "bl_text", None)]]),
    )


def _checklist_text() -> str:
    """assets_n8n_checklist.md as a Telegram-friendly message.

    Telegram renders neither markdown headings nor `---` rules, so '#' lines
    become bold, inline `code` becomes <code>…</code> and rules are dropped.
    Everything is HTML-escaped first (send_message always uses HTML).
    """
    with open(N8N_CHECKLIST_PATH, "r", encoding="utf-8") as f:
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


async def _n8n_kit(stars, chat_id: int) -> None:
    """🎁 Стартовый набор n8n — free lead magnet: no credit gate, identical
    for new and linked users. Intro → checklist → workflow.json document."""
    await stars.send_message(
        chat_id,
        "<b>🎁 Стартовый набор n8n</b>\n\n"
        "Внутри — готовый воркфлоу: AI-агент пишет черновик поста по расписанию, "
        "проверяет длину и тему уже на выходе, а при любом сбое шлёт вам алерт в "
        "Telegram вместо тихой ошибки. Импортируется за минуту — свой ключ модели "
        "подставите в один узел.\n\n"
        "Сначала чеклист из 5 рамок, чтобы агент не наделал бед, затем сам файл 👇",
    )
    await stars.send_message(chat_id, _checklist_text())
    cta = _kb([[("🚀 Бесплатный тест VYUD Publisher", None, WEB_URL)]])
    try:
        with open(N8N_WORKFLOW_PATH, "rb") as f:
            await _bot_api(
                "sendDocument",
                data={
                    "chat_id": chat_id,
                    "caption": N8N_CAPTION,
                    "reply_markup": json.dumps(cta, ensure_ascii=False),
                },
                files={"document": (N8N_WORKFLOW_NAME, f, "application/json")},
            )
    except Exception as e:
        # The kit is already delivered; never drop the CTA because the upload
        # hiccuped — surface the failure and keep the button visible.
        logger.warning("n8n workflow upload failed: %s", e)
        await stars.send_message(
            chat_id,
            "😔 Файл воркфлоу не улетел — попробуйте ещё раз через минуту.",
            reply_markup=cta,
        )


# ---- 🗓 Вебинар 22 декабря -------------------------------------------------

def _webinar_registration_text() -> str:
    return (
        f"<b>🗓 {WEBINAR_TITLE}</b>\n\n"
        f"📅 <b>{WEBINAR_DATETIME_ALMATY}</b>\n\n"
        "Что вы получите:\n"
        "• 🔗 Ссылка на Google Meet придёт сюда за 15 минут до старта\n"
        "• 🎁 Бонус — чеклист «Стартовый набор n8n» и рабочий воркфлоу уже сейчас, "
        "чтобы вы успели импортировать их до вебинара\n\n"
        "Воркфлоу с чеклистом отправляю сразу 👇"
    )


async def webinar_register(
    stars, chat_id: int, telegram_id: int, source: str = WEBINAR_SOURCE_DIRECT
) -> None:
    """Регистрация на вебинар. Idempotent: повторный вызов не создаёт вторую
    строку и отвечает «вы уже записаны».

    source: значение payload из /start (например webinar_22dec_ahub — кампания
    AstanaHub) или 'direct' для команды /webinar.
    """
    global _durable_ok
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
            f"✅ Вы уже записаны на «{WEBINAR_TITLE}» — {WEBINAR_DATETIME_ALMATY}.\n"
            f"Напоминание со ссылкой Google Meet придёт за 15 минут до старта.",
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
    await stars.send_message(chat_id, _webinar_registration_text())
    await stars.send_message(chat_id, _checklist_text())
    cta = _kb([[(f"🗓 {WEBINAR_TITLE}", "bl_webinar", None)]])
    try:
        with open(N8N_WORKFLOW_PATH, "rb") as f:
            await _bot_api(
                "sendDocument",
                data={
                    "chat_id": chat_id,
                    "caption": N8N_CAPTION,
                    "reply_markup": json.dumps(cta, ensure_ascii=False),
                },
                files={"document": (N8N_WORKFLOW_NAME, f, "application/json")},
            )
    except Exception as e:
        # Registration + checklist already delivered; never drop everything
        # because the upload hiccuped.
        logger.warning("n8n workflow upload failed: %s", e)
        await stars.send_message(
            chat_id,
            "😔 Файл воркфлоу не улетел — попробуйте ещё раз через минуту.",
            reply_markup=cta,
        )


def _now_utc() -> datetime:
    """Indirection so tests can freeze 'now'."""
    return datetime.now(timezone.utc)


async def webinar_reminder_tick() -> None:
    """Рассылка ссылки Meet за 15 минут до старта (12:45 UTC, 22 декабря).

    Idempotent по дате: сообщение уходит только внутри окна
    [12:45 UTC, 13:00 UTC) 22 декабря 2026 — если сервис стартует позже,
    рассылки не будет. Внутри окна повторные тики подавляются флагом
    _webinar_reminder_sent, чтобы рестарт не задвоил рассылку.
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
    text = (
        f"🔔 <b>Уже через 15 минут — {WEBINAR_TITLE}!</b>\n\n"
        f"📅 {WEBINAR_DATETIME_ALMATY}\n"
        f"🔗 Ссылка Google Meet: {WEBINAR_MEET_URL}\n\n"
        "До встречи!"
    )
    for row in rows:
        tid = row.get("telegram_id")
        if tid is None:
            continue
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


async def handle_voice(stars, message: dict) -> bool:
    chat_id = message["chat"]["id"]
    s = await _get_session(chat_id)
    if not s or s.get("step") not in ("awaiting_voice",):
        return False  # voice outside the flow — ignore
    await _save_session(chat_id, s)
    await stars.send_message(chat_id, "🎙 Расшифровываю голосовое…")
    try:
        transcript = await _transcribe_voice(message["voice"]["file_id"])
    except Exception as e:
        logger.warning("voice transcription failed: %s", e)
        await stars.send_message(
            chat_id,
            "😔 Не получилось расшифровать аудио. Попробуйте ещё раз или напишите идею текстом:",
            reply_markup=_kb([[("📝 Написать текстом", "bl_retry_text", None)]]),
        )
        return True
    if not transcript:
        await stars.send_message(chat_id, "Пустая расшифровка — попробуйте ещё раз 🙏")
        return True
    s["idea"] = transcript
    s["step"] = "confirm"
    await _save_session(chat_id, s)
    await stars.send_message(
        chat_id,
        "<b>🎙 Расшифровка:</b>\n\n" + transcript[:2000] +
        "\n\nВсё верно? Или исправьте текстом:",
        reply_markup=_idea_keyboard(),
    )
    return True


async def handle_message_text(stars, chat_id: int, telegram_id: int, text: str) -> bool:
    s = await _get_session(chat_id)
    if not s or s.get("step") != "awaiting_text":
        return False
    s["idea"] = text.strip()
    s["step"] = "platform"
    await _save_session(chat_id, s)
    await stars.send_message(
        chat_id,
        "📝 Принял идею:\n\n<i>" + text.strip()[:1000] + "</i>\n\nДля какой площадки готовим пост?",
        reply_markup=_platform_keyboard(),
    )
    return True


async def _start_flow(stars, chat_id: int, step: str) -> None:
    state = {"step": step, "idea": "", "platform": "", "ts": time.time()}
    await _save_session(chat_id, state)
    if step == "awaiting_voice":
        prompt = (
            "🎙 Надиктуйте голосовое (до 60 секунд) — расскажите идею, наблюдение "
            "или историю клиента своими словами. Я расшифрую и соберу пост.\n\n"
            "Голосовое можно отправить прямо сейчас."
        )
    else:
        prompt = (
            "📝 Напишите идею в свободной форме: наблюдение, история клиента, "
            "вывод недели — что угодно. 2–5 предложений достаточно.\n\n"
            "Жду ваше следующее сообщение."
        )
    await stars.send_message(chat_id, prompt)
async def _gate(stars, chat_id: int, telegram_id: int) -> tuple[str | None, str]:
    """Charge/quota gate. Returns (user_id, error_message). user_id None = free use."""
    global _durable_ok
    user_id = await stars.credits.user_for_telegram(telegram_id)
    if user_id:
        new_balance = await stars.credits.consume(user_id, 1, reason="bot_draft")
        if new_balance < 0:
            return None, (
                "💎 Кредиты закончились. Пополните баланс Telegram Stars или в кабинете — "
                "и возвращайтесь: идея сохранена."
            )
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
        return None, (
            f"Бесплатный черновик уже использован — следующий примерно через {left} ч.\n"
            "Привяжите аккаунт VYUD Publisher (Настройки → Connect Telegram), чтобы "
            "генерировать без ограничений и сохранять черновики в кабинете."
        )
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


async def _generate(stars, chat_id: int, telegram_id: int, platform: str) -> None:
    s = await _get_session(chat_id)
    if not s or not s.get("idea"):
        await stars.send_message(chat_id, "Сессия истекла — отправьте идею заново 👇", reply_markup=_menu_keyboard())
        return
    await _save_session(chat_id, s)
    s["platform"] = platform
    await stars.send_message(chat_id, "⏳ Собираю пост…")
    user_id, gate_err = await _gate(stars, chat_id, telegram_id)
    if gate_err:
        await stars.send_message(
            chat_id, gate_err,
            reply_markup=_kb([[("💎 Тарифы и кредиты", "bl_buy", None)], [("↗ Кабинет", None, WEB_URL)]]),
        )
        return
    try:
        prompt = (
            f"Напиши пост для {_PLATFORM_RU.get(platform, platform)} на русском языке.\n\n"
            f"Сырая идея от автора:\n«{s['idea']}»\n\n"
            f"Требования к формату:\n{PLATFORM_STRUCTURE.get(platform, PLATFORM_STRUCTURE['telegram'])}\n\n"
            "Сохрани смысл и факты идеи, добавь структуру и крючок, убери воду. "
            "Пиши только сам пост."
        )
        text = await generate_text(prompt, DEFAULT_MODEL, system=SYSTEM_PROMPT)
    except Exception as e:
        logger.error("bot draft generation failed: %s", e)
        if user_id:
            await stars.credits.add(user_id, 1, reason="refund:bot_draft")
        await stars.send_message(chat_id, "😔 Генерация не удалась, кредит вернул. Попробуйте ещё раз чуть позже.")
        return
    s["step"] = "draft_ready"
    await _save_session(chat_id, s)
    note = "" if user_id else "\n\n<i>Бесплатный черновик. Привяжите аккаунт, чтобы сохранять его в кабинете.</i>"
    await stars.send_message(
        chat_id,
        f"<b>✍️ Черновик · {_PLATFORM_RU.get(platform, platform)}</b>\n\n{text[:3500]}{note}",
        reply_markup=_draft_keyboard(),
    )
async def _save_draft(stars, chat_id: int, telegram_id: int) -> None:
    s = await _get_session(chat_id)
    if not s or not s.get("idea"):
        await stars.send_message(chat_id, "Сессия истекла — начните заново 👇", reply_markup=_menu_keyboard())
        return
    user_id = await stars.credits.user_for_telegram(telegram_id)
    if not user_id:
        await stars.send_message(
            chat_id,
            "Чтобы сохранять черновики в кабинете, привяжите аккаунт:\n\n"
            "1. Откройте " + WEB_URL + "\n"
            "2. Настройки → Connect Telegram\n"
            "3. Вернитесь сюда по ссылке-приглашению\n\n"
            "После привязки черновики будут ждать вас в разделе «Черновики».",
            reply_markup=_kb([[("↗ Открыть кабинет", None, WEB_URL)]]),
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
        await stars.send_message(chat_id, "😔 Не удалось сохранить черновик. Попробуйте позже.")
        return
    await _clear_session(chat_id)
    await stars.send_message(
        chat_id,
        "💾 Черновик сохранён — он уже в разделе «Черновики» кабинета. "
        "Отредактируйте и поставьте в календарь, когда будете готовы.",
        reply_markup=_kb([[("↗ Открыть черновики", None, WEB_URL + "/drafts")]]),
    )


async def handle_callback(stars, data: str, chat_id: int, telegram_id: int) -> bool:
    """Handle bl_* callbacks. Returns True if consumed."""
    if not data.startswith("bl_"):
        return False
    action, _, arg = data.partition(":")

    if action == "bl_voice":
        await _start_flow(stars, chat_id, "awaiting_voice")
    elif action == "bl_text":
        await _start_flow(stars, chat_id, "awaiting_text")
    elif action == "bl_demo":
        await _demo(stars, chat_id)
    elif action == "bl_n8n":
        await _n8n_kit(stars, chat_id)
    elif action == "bl_webinar":
        await webinar_register(stars, chat_id, telegram_id)
    elif action == "bl_help":
        await _help(stars, chat_id, telegram_id)
    elif action == "bl_buy":
        await stars._show_buy(chat_id, telegram_id)
    elif action == "bl_balance":
        await stars._show_balance(chat_id, telegram_id)
    elif action == "bl_retry_text":
        await _start_flow(stars, chat_id, "awaiting_text")
    elif action == "bl_confirm":
        await stars.send_message(chat_id, "Для какой площадки готовим пост?", reply_markup=_platform_keyboard())
    elif action == "bl_again":
        await stars.send_message(chat_id, "Для какой площадки готовим пост?", reply_markup=_platform_keyboard())
    elif action == "bl_platform":
        await _generate(stars, chat_id, telegram_id, PLATFORMS.get(arg, {}).get("id", "telegram"))
    elif action == "bl_save":
        await _save_draft(stars, chat_id, telegram_id)
    else:
        return False
    return True
