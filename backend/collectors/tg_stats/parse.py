"""Чистые помощники сборщика TG-статистики — без Telethon в импортах.

Работают с message-объектами утиной типизацией, чтобы юнит-тесты гоняли их
на простых стабах, а модуль импортировался в окружении без telethon
(например, в тестовом venv или внутри API-процесса).
"""

from __future__ import annotations

import re
from typing import Any, Optional

# Username Telegram: латиница/цифры/подчёркивание. Официальный минимум — 5
# символов, но валидатор чуть мягче (3..64): его задача — отсечь мусор и
# спецсимволы PostgREST-фильтров (скобки, запятые), а не повторить правила TG.
_VALID_CHANNEL = re.compile(r"^[a-z0-9_]{3,64}$")


def is_valid_channel(name: str) -> bool:
    return bool(_VALID_CHANNEL.match(name))


def normalize_channel(raw: str) -> str:
    """'@Vyud_AI' / 'https://t.me/vyud_ai' / 'vyud_ai' -> 'vyud_ai'.

    Канонический вид в БД: username без '@', в нижнем регистре — так join
    с publisher_accounts.channel_id (там '@username' как ввёл пользователь)
    делается одним lower/strip с обеих сторон.
    """
    value = (raw or "").strip()
    for prefix in ("https://t.me/", "http://t.me/", "t.me/"):
        if value.lower().startswith(prefix):
            value = value[len(prefix):]
            break
    return value.lstrip("@").strip().strip("/").lower()


def parse_channels(raw: Optional[str], default: str) -> list[str]:
    """Разбирает TG_STATS_CHANNELS (запятые/пробелы) в список username'ов."""
    source = raw if raw and raw.strip() else default
    seen: list[str] = []
    for part in source.replace(";", ",").split(","):
        name = normalize_channel(part)
        # Невалидные имена молча не пропускаем в PostgREST-фильтры и Telethon.
        if name and is_valid_channel(name) and name not in seen:
            seen.append(name)
    return seen


def sum_reactions(message: Any) -> Optional[int]:
    """Сумма всех реакций поста; None, если реакций у сообщения нет вовсе."""
    reactions = getattr(message, "reactions", None)
    results = getattr(reactions, "results", None) if reactions else None
    if not results:
        return None
    return sum(int(getattr(r, "count", 0) or 0) for r in results)


def message_row(channel: str, message: Any, captured_at: str, captured_on: str) -> Optional[dict]:
    """Строка tg_post_stats из Telethon-сообщения; None для служебных сообщений.

    У обычных постов канала всегда есть счётчик просмотров; у сервисных
    сообщений (закрепы, смена фото и т.п.) ``views`` отсутствует — их не пишем.
    """
    views = getattr(message, "views", None)
    if views is None:
        return None
    replies = getattr(message, "replies", None)
    date = getattr(message, "date", None)
    return {
        "channel": channel,
        "message_id": int(message.id),
        "posted_at": date.isoformat() if date else None,
        "captured_at": captured_at,
        "captured_on": captured_on,
        "views": int(views),
        "forwards": int(getattr(message, "forwards", None) or 0),
        "replies": int(getattr(replies, "replies", None) or 0) if replies else None,
        "reactions": sum_reactions(message),
    }
