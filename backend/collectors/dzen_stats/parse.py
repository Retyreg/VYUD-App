"""Разбор публичной страницы канала Дзена — без сети и без сторонних импортов.

API статистики у Дзена для сторонних нет, логиниться в Дзен-Студию мы не
стали принципиально. Остаётся то, что видит любой анонимный посетитель:
страница канала `https://dzen.ru/<канал>`. На ней есть число подписчиков и
счётчики просмотров у карточек публикаций.

Разметка Дзена не документирована и меняется без предупреждения, поэтому
парсер двухступенчатый и честный:

1. Данные из встроенного JSON (`<script type="application/json">`,
   `window.__SOMETHING__ = {...}`) — обход дерева в поисках ключей с
   подписчиками и просмотрами. Это устойчивее к смене вёрстки.
2. Если JSON не дал подписчиков — текст страницы: «12,3 тыс. подписчиков».

Каждый результат несёт `source` — откуда взяты числа, чтобы в БД было видно,
когда сработал запасной путь. Страница с капчей — отдельная ошибка
`Blocked`, а не «0 подписчиков».

Фикстуры в tests/fixtures/dzen/ — синтетические (из песочницы разработки
dzen.ru недоступен). Первым делом на VPS снять настоящую страницу:
`python -m collectors.dzen_stats --dry-run --save-html /tmp/dzen` — и
положить её в фикстуры, см. docs/dzen-integration.md.
"""

from __future__ import annotations

import html as html_lib
import json
import re
from dataclasses import dataclass
from typing import Any, Iterator, Optional

# Ключи, под которыми в JSON страницы встречалось число подписчиков.
_SUBSCRIBER_KEYS = ("subscribersCount", "subscribers_count", "subscribers", "subscribersNumber")
# Ключи просмотров у публикации.
_VIEW_KEYS = ("viewsCount", "views_count", "views", "viewCount")
# Ключи идентификатора публикации — чтобы не посчитать одну карточку дважды,
# если она лежит в JSON в двух местах (лента + «популярное»).
_ID_KEYS = ("publicationId", "publication_id", "id", "itemId")

_CAPTCHA_MARKERS = ("showcaptcha", "smartcaptcha", "captcha-page", "checkbox-captcha")

_MULTIPLIERS = {
    "тыс": 1_000,
    "k": 1_000,
    "к": 1_000,
    "млн": 1_000_000,
    "m": 1_000_000,
    "м": 1_000_000,
}

# «12,3 тыс.», «1 234», «5.6K», «987»
_NUMBER = r"(\d[\d\s  ]*(?:[.,]\d+)?)\s*(тыс\.?|млн\.?|[kKкКmMмМ](?![а-яa-z]))?"
_SUBSCRIBERS_TEXT = re.compile(_NUMBER + r"\s*подписчик", re.IGNORECASE)
_VIEWS_TEXT = re.compile(_NUMBER + r"\s*просмотр", re.IGNORECASE)

_SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.IGNORECASE | re.DOTALL)
_ASSIGN_RE = re.compile(r"^\s*(?:window\.)?[A-Za-z_$][\w$.]*\s*=\s*(\{.*\})\s*;?\s*$", re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")


class Blocked(Exception):
    """Дзен отдал капчу/заглушку вместо страницы канала."""


class NotParsed(Exception):
    """Страница пришла, но подписчиков на ней найти не удалось — сменилась разметка."""


@dataclass
class ChannelStats:
    subscribers: int
    # Сумма просмотров по карточкам, видимым на странице канала (последние
    # публикации, не весь архив). None — если счётчиков просмотров нет вовсе.
    views: Optional[int]
    publications_seen: int
    source: str  # "json" | "text"


def parse_count(number: str, suffix: Optional[str] = None) -> int:
    """'12,3' + 'тыс.' -> 12300; '1 234' -> 1234; '5.6' + 'K' -> 5600."""
    value = re.sub(r"[\s  ]", "", number).replace(",", ".")
    mult = 1
    if suffix:
        mult = _MULTIPLIERS.get(suffix.lower().rstrip("."), 1)
    if mult == 1 and "." in value:
        # Без множителя точка/запятая — разделитель тысяч («1.234»), а не дробь.
        value = value.replace(".", "")
    return int(round(float(value) * mult))


def _as_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float) and value >= 0:
        return int(value)
    if isinstance(value, str):
        m = re.fullmatch(r"\s*" + _NUMBER + r"\s*", value)
        if m:
            return parse_count(m.group(1), m.group(2))
    return None


def _walk(node: Any) -> Iterator[dict]:
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _json_blobs(page: str) -> Iterator[Any]:
    for attrs, body in _SCRIPT_RE.findall(page):
        body = body.strip()
        if not body:
            continue
        candidate = None
        if "json" in attrs.lower():
            candidate = body
        else:
            m = _ASSIGN_RE.match(body)
            if m:
                candidate = m.group(1)
        if candidate is None:
            continue
        try:
            yield json.loads(candidate)
        except ValueError:
            continue


def _from_json(page: str) -> tuple[Optional[int], dict[str, int]]:
    subscribers: Optional[int] = None
    views_by_pub: dict[str, int] = {}
    for blob in _json_blobs(page):
        for node in _walk(blob):
            for key in _SUBSCRIBER_KEYS:
                count = _as_int(node.get(key)) if key in node else None
                # Несколько вхождений (шапка, сайдбар) — берём максимум:
                # меньшие числа бывают у похожих каналов в рекомендациях
                # реже, чем у самого канала. Неидеально, поэтому source в БД.
                if count is not None and (subscribers is None or count > subscribers):
                    subscribers = count
            view_key = next((k for k in _VIEW_KEYS if k in node), None)
            if view_key is None:
                continue
            views = _as_int(node.get(view_key))
            pub_id = next((str(node[k]) for k in _ID_KEYS if node.get(k) is not None), None)
            if views is None or pub_id is None:
                continue
            views_by_pub[pub_id] = max(views, views_by_pub.get(pub_id, 0))
    return subscribers, views_by_pub


def _visible_text(page: str) -> str:
    without_scripts = _SCRIPT_RE.sub(" ", page)
    without_styles = re.sub(r"<style\b.*?</style>", " ", without_scripts, flags=re.I | re.S)
    return html_lib.unescape(_TAG_RE.sub(" ", without_styles))


def parse_channel_page(page: str) -> ChannelStats:
    """Подписчики и просмотры со страницы канала.

    Raises:
        Blocked: пришла капча вместо страницы.
        NotParsed: подписчиков не нашлось ни в JSON, ни в тексте.
    """
    lowered = page.lower()
    if any(marker in lowered for marker in _CAPTCHA_MARKERS):
        raise Blocked("Дзен отдал капчу вместо страницы канала")

    subscribers, views_by_pub = _from_json(page)
    if subscribers is not None:
        return ChannelStats(
            subscribers=subscribers,
            views=sum(views_by_pub.values()) if views_by_pub else None,
            publications_seen=len(views_by_pub),
            source="json",
        )

    text = _visible_text(page)
    m = _SUBSCRIBERS_TEXT.search(text)
    if not m:
        raise NotParsed("не нашёл число подписчиков ни в JSON, ни в тексте страницы")
    view_counts = [parse_count(v.group(1), v.group(2)) for v in _VIEWS_TEXT.finditer(text)]
    return ChannelStats(
        subscribers=parse_count(m.group(1), m.group(2)),
        views=sum(view_counts) if view_counts else None,
        publications_seen=len(view_counts),
        source="text",
    )


_CHANNEL_URL = re.compile(
    r"^https://dzen\.ru/(?:id/[0-9a-f]{24}|[a-z0-9][a-z0-9_.\-]{1,63})/?$", re.IGNORECASE
)


# Адрес канала в Дзен-Студии: /profile/editor/<имя> или /profile/editor/id/<hex>.
# Его копируют чаще всего, но страница открывается только под логином —
# сборщик увидел бы там вход, а не подписчиков. Сводим к публичному адресу.
_STUDIO_PREFIX = re.compile(r"^(?:https?://)?(?:www\.)?dzen\.ru/profile/editor/", re.IGNORECASE)

# Первые сегменты пути, которые у Дзена заняты служебными страницами и
# каналом быть не могут.
_RESERVED = frozenset({"profile", "help", "news", "video", "media", "search", "about"})


def normalize_channel_url(raw: str) -> Optional[str]:
    """'dzen.ru/granestetica' / 'https://dzen.ru/granestetica/' -> 'https://dzen.ru/granestetica'.

    Адрес из Дзен-Студии ('https://dzen.ru/profile/editor/granestetica')
    сводится к публичному. None — если это не адрес канала Дзена. Строгая
    проверка, потому что адрес уходит в HTTP-запрос сборщика: никаких чужих
    хостов.
    """
    value = (raw or "").strip()
    if not value:
        return None
    value = _STUDIO_PREFIX.sub("dzen.ru/", value)
    for prefix in ("http://", "https://"):
        if value.lower().startswith(prefix):
            value = value[len(prefix):]
            break
    if value.lower().startswith("www."):
        value = value[4:]
    value = "https://" + value.split("?", 1)[0].split("#", 1)[0]
    if not _CHANNEL_URL.match(value):
        return None
    value = value.rstrip("/")
    path = value[len("https://dzen.ru/"):].lower()
    if path in _RESERVED:
        return None
    return "https://dzen.ru/" + path


def channel_key(channel_url: str) -> str:
    """'https://dzen.ru/granestetica' -> 'granestetica' (ключ в vyud_dzen_channel_stats)."""
    return channel_url[len("https://dzen.ru/"):]


def stats_row(account_id: str, channel_url: str, stats: ChannelStats, captured_at: str) -> dict:
    """Строка vyud_dzen_channel_stats из результата разбора."""
    return {
        "account_id": str(account_id),
        "channel": channel_key(channel_url),
        "captured_at": captured_at,
        "subscribers": stats.subscribers,
        "views": stats.views,
        "publications_seen": stats.publications_seen,
        "source": stats.source,
    }
