"""User-facing strings for the VYUD Telegram bot: ru + en dictionaries.

The bot stays RU-first (vyud.app top-of-funnel), but English-speaking users
get English messages. `lang_from_code` maps a Telegram `language_code` to a
UI language: only `en*` selects English — everything else (ru, uk, be, kk,
uz, …) keeps Russian for now. The user's choice is stored in
`bot_user_lang` (007_bot_user_lang.sql) and wins over detection.

`tr(lang, key, **vars)` renders a message; `{placeholders}` are filled from
vars. All texts are HTML-safe for the bot's parse_mode=HTML (no raw <>&).
"""

from __future__ import annotations

DEFAULT_LANG = "ru"
LANGS = ("ru", "en")


def lang_from_code(language_code: str | None) -> str:
    """Map a Telegram language_code ('en-US', 'ru', None, …) to 'ru' | 'en'.

    Per product decision: only English locales get English; Russian and all
    other locales (including kk / uz CIS audiences) get Russian for now.
    """
    if not language_code:
        return DEFAULT_LANG
    prefix = str(language_code).split("-", 1)[0].split("_", 1)[0].strip().lower()
    return "en" if prefix == "en" else DEFAULT_LANG


def norm(lang: str | None) -> str:
    """Clamp any incoming lang value to a supported one."""
    return lang if lang in LANGS else DEFAULT_LANG


MESSAGES: dict[str, dict[str, str]] = {
    # ---- main menu / keyboards ---------------------------------------------
    "menu_voice": {"ru": "🎙 Пост из голосового", "en": "🎙 Post from a voice note"},
    "menu_text": {"ru": "📝 Пост из текста", "en": "📝 Post from text"},
    "menu_demo": {"ru": "👀 Посмотреть пример", "en": "👀 See an example"},
    "menu_n8n": {"ru": "🎁 Стартовый набор n8n", "en": "🎁 n8n starter kit"},
    "menu_webinar": {"ru": "🗓 Вебинар 22 декабря", "en": "🗓 Webinar Dec 22"},
    "menu_buy": {"ru": "💎 Тарифы и кредиты", "en": "💎 Pricing & credits"},
    "menu_balance": {"ru": "📊 Мой баланс", "en": "📊 My balance"},
    "menu_lang": {"ru": "🌐 Язык", "en": "🌐 Language"},
    "menu_open": {"ru": "↗ Открыть кабинет", "en": "↗ Open dashboard"},
    "platform_retry": {"ru": "✏️ Изменить идею", "en": "✏️ Edit the idea"},
    "draft_save": {"ru": "💾 Сохранить в кабинете", "en": "💾 Save to dashboard"},
    "draft_again": {"ru": "🔁 Попробовать другую площадку", "en": "🔁 Try another platform"},
    "draft_buy": {"ru": "💎 Пополнить кредиты", "en": "💎 Top up credits"},
    "idea_confirm": {"ru": "✅ Всё верно, генерируй", "en": "✅ Looks good — generate"},
    "idea_retry": {"ru": "✏️ Переписать текстом", "en": "✏️ Rewrite as text"},
    "demo_voice_btn": {"ru": "🎙 Голосом", "en": "🎙 By voice"},
    "demo_text_btn": {"ru": "📝 Текстом", "en": "📝 As text"},
    "voice_retry_btn": {"ru": "📝 Написать текстом", "en": "📝 Type it instead"},
    "open_drafts_btn": {"ru": "↗ Открыть черновики", "en": "↗ Open drafts"},
    "n8n_cta_btn": {"ru": "🚀 Бесплатный тест VYUD", "en": "🚀 Try VYUD for free"},

    # ---- welcome / help ------------------------------------------------------
    "balance_line": {
        "ru": "💎 Кредитов на балансе: <b>{balance}</b>",
        "en": "💎 Credits on balance: <b>{balance}</b>",
    },
    "welcome": {
        "ru": ("👋 <b>VYUD</b> — AI-фабрика контента для Telegram, LinkedIn и Instagram.\n\n"
               "🎙 Пришлите голосовое или 📝 текст с идеей — верну готовый пост под выбранную площадку.\n"
               "Без вашего подтверждения ничего не публикуется.\n"
               "{balance}\n\nВыберите действие:"),
        "en": ("👋 <b>VYUD</b> — an AI content factory for Telegram, LinkedIn and Instagram.\n\n"
               "🎙 Send a voice note or 📝 type an idea — I'll return a finished post for the platform you pick.\n"
               "Nothing is published without your confirmation.\n"
               "{balance}\n\nChoose an action:"),
    },
    "help": {
        "ru": ("<b>Что я умею</b>\n\n"
               "🎙 /voice — наговорите идею голосом, я расшифрую и сделаю пост\n"
               "📝 /draft — то же самое текстом\n"
               "👀 /demo — пример «заметка → готовый пост»\n"
               "🗓 /webinar — регистрация на вебинар 22 декабря (18:00 Алматы)\n"
               "💎 /buy — тарифы и кредиты (Telegram Stars)\n"
               "📊 /balance — баланс кредитов\n"
               "🌐 /lang — язык бота (русский / английский)\n"
               "↗ Кабинет: {url}\n\n"
               "Посты сохраняются как черновики — публикация всегда под вашим контролем в кабинете."),
        "en": ("<b>What I can do</b>\n\n"
               "🎙 /voice — record your idea as a voice note, I'll transcribe it and draft a post\n"
               "📝 /draft — the same, but typed\n"
               "👀 /demo — a «note → finished post» example\n"
               "🗓 /webinar — sign up for the Dec 22 webinar (18:00 Almaty)\n"
               "💎 /buy — pricing and credits (Telegram Stars)\n"
               "📊 /balance — credit balance\n"
               "🌐 /lang — bot language (Russian / English)\n"
               "↗ Dashboard: {url}\n\n"
               "Posts are saved as drafts — publishing always stays under your control in the dashboard."),
    },

    # ---- language switching (/lang) ------------------------------------------
    # Shown before a choice is made, so this one stays bilingual on purpose.
    "lang_menu": {
        "ru": "🌐 Язык сообщений бота / Bot message language:",
        "en": "🌐 Язык сообщений бота / Bot message language:",
    },
    "lang_set": {
        "ru": "✅ Язык сообщений: русский.",
        "en": "✅ Message language: English.",
    },

    # ---- 👀 demo --------------------------------------------------------------
    "demo": {
        "ru": ("<b>👀 Пример: заметка → пост</b>\n\n"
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
               "А что вас держит от честных сроков в договорах? 💬"),
        "en": ("<b>👀 Example: note → post</b>\n\n"
               "<b>Voice note:</b>\n"
               "“The client asked why we don't promise sales growth within a month. "
               "I explained: we fix the funnel first, and only then scale the traffic. "
               "He was upset, but two months later he saw the difference himself.”\n\n"
               "<b>→ Finished post (Telegram):</b>\n"
               "“Why we don't promise sales growth within a month”\n\n"
               "At the first meeting the client asked point-blank: “So when will sales grow?”\n\n"
               "The honest answer: fix the funnel first, then scale the traffic. In the "
               "reverse order you pay for leads the system can't digest.\n\n"
               "Two months later he saw the numbers himself — and the “within a month” "
               "question went away.\n\n"
               "What keeps you from putting honest timelines into your contracts? 💬"),
    },
    "demo_cta": {"ru": "Попробуйте со своей идеей 👇", "en": "Try it with your own idea 👇"},

    # ---- 🎁 n8n starter kit ----------------------------------------------------
    "n8n_intro": {
        "ru": ("<b>🎁 Стартовый набор n8n</b>\n\n"
               "Внутри — готовый воркфлоу: AI-агент пишет черновик поста по расписанию, "
               "проверяет длину и тему уже на выходе, а при любом сбое шлёт вам алерт в "
               "Telegram вместо тихой ошибки. Импортируется за минуту — свой ключ модели "
               "подставите в один узел.\n\n"
               "Сначала чеклист из 5 рамок, чтобы агент не наделал бед, затем сам файл 👇"),
        "en": ("<b>🎁 n8n starter kit</b>\n\n"
               "Inside is a ready-made workflow: an AI agent drafts a post on a schedule, "
               "checks length and topic on the way out, and sends you a Telegram alert on "
               "any failure instead of failing silently. Imports in a minute — you plug "
               "your model key into a single node.\n\n"
               "First the 5-guardrail checklist so the agent stays out of trouble, then "
               "the file itself 👇"),
    },
    "n8n_caption": {
        "ru": "Импорт: n8n → Workflow → Import from File. Внутри — 5 рамок для агента и fallback-алерт.",
        "en": "Import: n8n → Workflow → Import from File. Inside: 5 agent guardrails and a fallback alert.",
    },
    "n8n_fail": {
        "ru": "😔 Файл воркфлоу не улетел — попробуйте ещё раз через минуту.",
        "en": "😔 The workflow file didn't go through — try again in a minute.",
    },

    # ---- 🗓 webinar 22 Dec -------------------------------------------------------
    "webinar_reg": {
        "ru": ("<b>🗓 {title}</b>\n\n"
               "📅 <b>{when}</b>\n\n"
               "Что вы получите:\n"
               "• 🔗 Ссылка на Google Meet придёт сюда за 15 минут до старта\n"
               "• 🎁 Бонус — чеклист «Стартовый набор n8n» и рабочий воркфлоу уже сейчас, "
               "чтобы вы успели импортировать их до вебинара\n\n"
               "Воркфлоу с чеклистом отправляю сразу 👇"),
        "en": ("<b>🗓 {title}</b>\n\n"
               "📅 <b>{when}</b>\n\n"
               "What you get:\n"
               "• 🔗 The Google Meet link arrives here 15 minutes before the start\n"
               "• 🎁 Bonus — the “n8n starter kit” checklist and a working workflow right "
               "now, so you can import them before the webinar\n\n"
               "Sending the workflow and the checklist right away 👇"),
    },
    "webinar_already": {
        "ru": ("✅ Вы уже записаны на «{title}» — {when}.\n"
               "Напоминание со ссылкой Google Meet придёт за 15 минут до старта."),
        "en": ("✅ You're already signed up for “{title}” — {when}.\n"
               "A reminder with the Google Meet link will arrive 15 minutes before the start."),
    },
    "webinar_reminder": {
        "ru": ("🔔 <b>Уже через 15 минут — {title}!</b>\n\n"
               "📅 {when}\n"
               "🔗 Ссылка Google Meet: {url}\n\n"
               "До встречи!"),
        "en": ("🔔 <b>Starting in 15 minutes — {title}!</b>\n\n"
               "📅 {when}\n"
               "🔗 Google Meet link: {url}\n\n"
               "See you there!"),
    },

    # ---- 🎙/📝 idea → post flow ---------------------------------------------------
    "voice_transcribing": {"ru": "🎙 Расшифровываю голосовое…", "en": "🎙 Transcribing the voice note…"},
    "voice_fail": {
        "ru": "😔 Не получилось расшифровать аудио. Попробуйте ещё раз или напишите идею текстом:",
        "en": "😔 Couldn't transcribe the audio. Try again, or type your idea instead:",
    },
    "voice_empty": {"ru": "Пустая расшифровка — попробуйте ещё раз 🙏", "en": "The transcript came back empty — please try again 🙏"},
    "voice_confirm": {
        "ru": "<b>🎙 Расшифровка:</b>\n\n{transcript}\n\nВсё верно? Или исправьте текстом:",
        "en": "<b>🎙 Transcript:</b>\n\n{transcript}\n\nAll good? Or fix it as text:",
    },
    "text_accepted": {
        "ru": "📝 Принял идею:\n\n<i>{idea}</i>\n\nДля какой площадки готовим пост?",
        "en": "📝 Got the idea:\n\n<i>{idea}</i>\n\nWhich platform should the post be for?",
    },
    "flow_voice_prompt": {
        "ru": ("🎙 Надиктуйте голосовое (до 60 секунд) — расскажите идею, наблюдение "
               "или историю клиента своими словами. Я расшифрую и соберу пост.\n\n"
               "Голосовое можно отправить прямо сейчас."),
        "en": ("🎙 Record a voice note (up to 60 seconds) — tell the idea, an observation "
               "or a client story in your own words. I'll transcribe it and build the post.\n\n"
               "You can send the voice note right now."),
    },
    "flow_text_prompt": {
        "ru": ("📝 Напишите идею в свободной форме: наблюдение, история клиента, "
               "вывод недели — что угодно. 2–5 предложений достаточно.\n\n"
               "Жду ваше следующее сообщение."),
        "en": ("📝 Type your idea in free form: an observation, a client story, this "
               "week's takeaway — anything. 2–5 sentences is enough.\n\n"
               "I'm waiting for your next message."),
    },
    "choose_platform": {
        "ru": "Для какой площадки готовим пост?",
        "en": "Which platform should the post be for?",
    },
    "session_expired": {
        "ru": "Сессия истекла — отправьте идею заново 👇",
        "en": "Session expired — send your idea again 👇",
    },
    "session_expired_short": {
        "ru": "Сессия истекла — начните заново 👇",
        "en": "Session expired — let's start again 👇",
    },
    "gen_wait": {"ru": "⏳ Собираю пост…", "en": "⏳ Drafting the post…"},
    "gen_fail": {
        "ru": "😔 Генерация не удалась, кредит вернул. Попробуйте ещё раз чуть позже.",
        "en": "😔 Generation failed — your credit was refunded. Please try again a bit later.",
    },
    "gen_note_free": {
        "ru": "\n\n<i>Бесплатный черновик. Привяжите аккаунт, чтобы сохранять его в кабинете.</i>",
        "en": "\n\n<i>Free draft. Link your account to save it in the dashboard.</i>",
    },
    "draft_header": {
        "ru": "<b>✍️ Черновик · {platform}</b>",
        "en": "<b>✍️ Draft · {platform}</b>",
    },
    "gate_no_credits": {
        "ru": "💎 Кредиты закончились. Пополните баланс Telegram Stars или в кабинете — и возвращайтесь: идея сохранена.",
        "en": "💎 You're out of credits. Top up with Telegram Stars or in the dashboard — then come back: your idea is saved.",
    },
    "gate_free_used": {
        "ru": ("Бесплатный черновик уже использован — следующий примерно через {left} ч.\n"
               "Привяжите аккаунт VYUD (Настройки → Connect Telegram), чтобы "
               "генерировать без ограничений и сохранять черновики в кабинете."),
        "en": ("The free draft has already been used — the next one is available in about {left} h.\n"
               "Link your VYUD account (Settings → Connect Telegram) to generate without "
               "limits and save drafts to the dashboard."),
    },
    "save_link_needed": {
        "ru": ("Чтобы сохранять черновики в кабинете, привяжите аккаунт:\n\n"
               "1. Откройте {url}\n"
               "2. Настройки → Connect Telegram\n"
               "3. Вернитесь сюда по ссылке-приглашению\n\n"
               "После привязки черновики будут ждать вас в разделе «Черновики»."),
        "en": ("To save drafts to the dashboard, link your account:\n\n"
               "1. Open {url}\n"
               "2. Settings → Connect Telegram\n"
               "3. Come back here via the invite link\n\n"
               "Once linked, your drafts will be waiting in the Drafts section."),
    },
    "save_fail": {
        "ru": "😔 Не удалось сохранить черновик. Попробуйте позже.",
        "en": "😔 Couldn't save the draft. Please try again later.",
    },
    "save_done": {
        "ru": ("💾 Черновик сохранён — он уже в разделе «Черновики» кабинета. "
               "Отредактируйте и поставьте в календарь, когда будете готовы."),
        "en": ("💾 Draft saved — it's already in the dashboard's Drafts section. "
               "Edit it and put it on the calendar whenever you're ready."),
    },

    # ---- billing / balance / workspace (telegram_stars.py) ----------------------
    "buy_gate": {
        "ru": "Сначала привяжите аккаунт VYUD: кабинет → Настройки → Connect Telegram.",
        "en": "Link your VYUD account first: dashboard → Settings → Connect Telegram.",
    },
    "buy_choose": {"ru": "Выберите пакет кредитов:", "en": "Pick a credit pack:"},
    "balance_gate": {
        "ru": "Сначала привяжите аккаунт VYUD (Настройки → Connect Telegram).",
        "en": "Link your VYUD account first (Settings → Connect Telegram).",
    },
    "balance_show": {
        "ru": "📊 Баланс: <b>{balance}</b> кредитов.",
        "en": "📊 Balance: <b>{balance}</b> credits.",
    },
    "workspace": {
        "ru": "↗ Кабинет VYUD — календарь, черновики и автопостинг:",
        "en": "↗ VYUD dashboard — calendar, drafts and auto-posting:",
    },
    "start_link_invalid": {
        "ru": "❌ Ссылка недействительна или устарела. Сгенерируйте новую в кабинете VYUD (Настройки → Connect Telegram).",
        "en": "❌ The link is invalid or expired. Generate a new one in the VYUD dashboard (Settings → Connect Telegram).",
    },
    "start_linked": {
        "ru": "✅ Аккаунт привязан! Теперь можно покупать кредиты и создавать посты прямо здесь.",
        "en": "✅ Account linked! You can now buy credits and create posts right here.",
    },
    "precheckout_fail": {
        "ru": "Аккаунт не привязан или пакет недоступен.",
        "en": "Account not linked or the pack is unavailable.",
    },
    "payment_ok": {
        "ru": "✅ Оплата получена: +{credits} кредитов.\nБаланс: <b>{balance}</b> кредитов.",
        "en": "✅ Payment received: +{credits} credits.\nBalance: <b>{balance}</b> credits.",
    },
    "payment_unlinked": {
        "ru": ("⚠️ Оплата получена, но аккаунт не привязан. Привяжите аккаунт в VYUD "
               "(Настройки → Connect Telegram) и напишите в поддержку."),
        "en": ("⚠️ Payment received, but the account is not linked. Link your account in "
               "VYUD (Settings → Connect Telegram) and contact support."),
    },
}


def tr(lang: str, key: str, **vars) -> str:
    """Render message `key` in `lang` ('ru' | 'en'), filling {placeholders}.

    Unknown keys return the key itself (a loud failure is worse than a broken
    flow); unknown langs fall back to the default.
    """
    msg = MESSAGES.get(key)
    if msg is None:
        return key
    text = msg.get(norm(lang)) or msg[DEFAULT_LANG]
    if vars:
        text = text.format(**vars)
    return text
