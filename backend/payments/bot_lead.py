"""Lead-magnet flows for @VyudPublisherBot.

Turns the bot from a payment terminal into an informative product entry point:

  🎙 Idea → post (voice) — user sends a voice note, we transcribe it (Groq
    Whisper), show the transcript for confirmation, then generate a draft post
    for the chosen platform with the existing LLM stack.
  📝 Idea → post (text)  — same flow with a typed idea.
  👀 Example             — canned before/after demo, no LLM call.
  💎 / 📊 / ↗            — existing billing, balance and web workspace.

State is a small in-memory session map (single-worker uvicorn). Unlinked users
get one free draft per 24h (in-memory gate); linked users pay 1 text credit
per draft via the existing CreditsService (refunded if generation fails).

Everything is RU-first: this bot is the top-of-funnel for publisher.vyud.tech.
"""

from __future__ import annotations

import logging
import os
import tempfile
import time

import httpx

from services.ai import generate_text

logger = logging.getLogger(__name__)

WEB_URL = os.environ.get("PUBLIC_WEB_URL", "https://publisher.vyud.tech")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_TRANSCRIBE_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
WHISPER_MODEL = os.environ.get("BOT_WHISPER_MODEL", "whisper-large-v3-turbo")
DEFAULT_MODEL = "llama-3.3-70b-versatile"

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


def _session(chat_id: int) -> dict | None:
    s = _sessions.get(chat_id)
    if s and time.time() - s.get("ts", 0) > SESSION_TTL:
        _sessions.pop(chat_id, None)
        return None
    return s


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
    s = _session(chat_id)
    if not s or s.get("step") not in ("awaiting_voice",):
        return False  # voice outside the flow — ignore
    _touch(s)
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
    _touch(s)
    await stars.send_message(
        chat_id,
        "<b>🎙 Расшифровка:</b>\n\n" + transcript[:2000] +
        "\n\nВсё верно? Или исправьте текстом:",
        reply_markup=_idea_keyboard(),
    )
    return True


async def handle_message_text(stars, chat_id: int, telegram_id: int, text: str) -> bool:
    s = _session(chat_id)
    if not s or s.get("step") != "awaiting_text":
        return False
    _touch(s)
    s["idea"] = text.strip()
    s["step"] = "platform"
    await stars.send_message(
        chat_id,
        "📝 Принял идею:\n\n<i>" + text.strip()[:1000] + "</i>\n\nДля какой площадки готовим пост?",
        reply_markup=_platform_keyboard(),
    )
    return True


async def _start_flow(stars, chat_id: int, step: str) -> None:
    _sessions[chat_id] = {"step": step, "idea": "", "platform": "", "ts": time.time()}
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
    if now - last < FREE_COOLDOWN:
        left = int((FREE_COOLDOWN - (now - last)) / 3600) + 1
        return None, (
            f"Бесплатный черновик уже использован — следующий примерно через {left} ч.\n"
            "Привяжите аккаунт VYUD Publisher (Настройки → Connect Telegram), чтобы "
            "генерировать без ограничений и сохранять черновики в кабинете."
        )
    _free_used[chat_id] = now
    return None, ""


async def _generate(stars, chat_id: int, telegram_id: int, platform: str) -> None:
    s = _session(chat_id)
    if not s or not s.get("idea"):
        await stars.send_message(chat_id, "Сессия истекла — отправьте идею заново 👇", reply_markup=_menu_keyboard())
        return
    _touch(s)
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
    _touch(s)
    note = "" if user_id else "\n\n<i>Бесплатный черновик. Привяжите аккаунт, чтобы сохранять его в кабинете.</i>"
    await stars.send_message(
        chat_id,
        f"<b>✍️ Черновик · {_PLATFORM_RU.get(platform, platform)}</b>\n\n{text[:3500]}{note}",
        reply_markup=_draft_keyboard(),
    )
async def _save_draft(stars, chat_id: int, telegram_id: int) -> None:
    s = _session(chat_id)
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
    _sessions.pop(chat_id, None)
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
