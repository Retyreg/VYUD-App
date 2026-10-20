"""RSS-лента для импорта в Дзен и проверка её по требованиям Дзена.

Как это работает: Дзен сам раз в какое-то время забирает RSS по URL, который
владелец канала один раз вставил в Дзен-Студии. Мы в Дзен не логинимся и
ничего туда не отправляем — «опубликовать в Дзен» значит «положить пост в
ленту». Полное описание и требования — docs/dzen-integration.md.

Модуль чистый (только stdlib): роутер `routers/dzen.py` достаёт строки из БД
и отдаёт сюда, юнит-тесты гоняют те же функции на фикстурах.

XML собирается строками, а не через ElementTree: Дзен ждёт конкретный набор
xmlns на <rss>, а ElementTree объявляет только реально использованные
пространства имён и делает это по-своему.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any, Callable, Iterable, Optional
from xml.etree import ElementTree as ET

from services.dzen_meta import (
    ARTICLE_MIN_CHARS,
    POST_MAX_CHARS,
    DzenMetaError,
    char_count,
    normalize_dzen_meta,
)

NS_CONTENT = "http://purl.org/rss/1.0/modules/content/"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_MEDIA = "http://search.yahoo.com/mrss/"
NS_ATOM = "http://www.w3.org/2005/Atom"
NS_GEORSS = "http://www.georss.org/georss"

# Пространства имён из примера разметки Дзена. Объявляем все, даже
# неиспользуемые: лишнее объявление безвредно, а недостающее валидатор
# Дзен-Студии считает ошибкой.
REQUIRED_NAMESPACES = {
    "content": NS_CONTENT,
    "dc": NS_DC,
    "media": NS_MEDIA,
    "atom": NS_ATOM,
    "georss": NS_GEORSS,
}

# Сколько последних публикаций отдаём. Дзен смотрит на свежие материалы, а
# лента без лимита рано или поздно станет многомегабайтной.
FEED_LIMIT = 50

# HTML внутри content:encoded, который мы генерируем сами. Дзен просит
# вырезать всё, что не описано в его рекомендациях, поэтому белый список
# держим узким: только то, во что превращается текст поста.
ALLOWED_HTML_TAGS = frozenset(
    {"p", "br", "a", "b", "strong", "i", "em", "u", "s", "h2", "h3", "h4",
     "blockquote", "ul", "ol", "li", "figure", "img", "figcaption"}
)

# Символы, запрещённые в XML 1.0. Пользовательский текст (копипаст из Word,
# вывод LLM) иногда их содержит, и один такой символ делает невалидной всю
# ленту — Дзен перестаёт забирать вообще всё.
_XML_INVALID = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")

_IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}

# Заголовок короткого поста, если автор его не задал: первая строка текста.
_POST_TITLE_CHARS = 100


def clean_text(text: Optional[str]) -> str:
    """Убрать запрещённые в XML символы и привести переводы строк к \\n."""
    value = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    return _XML_INVALID.sub("", value)


def content_to_html(text: Optional[str]) -> str:
    """Плоский текст поста -> HTML для content:encoded.

    Текст считается текстом, а не разметкой: `<script>` из поста станет
    видимыми символами `&lt;script&gt;`, а не тегом. Абзацы — по пустой
    строке, одиночный перевод строки — <br>.
    """
    value = clean_text(text).strip()
    if not value:
        return ""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", value) if p.strip()]
    return "".join(
        "<p>" + "<br>".join(html.escape(line, quote=False) for line in p.split("\n")) + "</p>"
        for p in paragraphs
    )


def post_title(meta: dict, content: str) -> str:
    """Заголовок item: из dzen_meta, а у поста без заголовка — первая строка."""
    if meta.get("title"):
        return clean_text(meta["title"]).strip()
    first_line = clean_text(content).strip().split("\n", 1)[0].strip()
    if len(first_line) > _POST_TITLE_CHARS:
        first_line = first_line[: _POST_TITLE_CHARS - 1].rstrip() + "…"
    return first_line


def image_mime(url: str) -> str:
    path = url.split("?", 1)[0].split("#", 1)[0].lower()
    for ext, mime in _IMAGE_TYPES.items():
        if path.endswith(ext):
            return mime
    # У сгенерированных картинок расширения часто нет; jpeg — самый
    # безопасный вариант, Дзен всё равно определяет формат по содержимому.
    return "image/jpeg"


def rfc822(value: Any) -> str:
    """ISO-строка/datetime из БД -> дата в формате RFC 822, как ждёт pubDate."""
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return format_datetime(dt.astimezone(timezone.utc))


def _esc(value: str) -> str:
    return html.escape(clean_text(value), quote=True)


def _cdata(value: str) -> str:
    # "]]>" внутри CDATA закрыл бы секцию раньше времени. Пользовательский
    # текст до сюда доходит уже экранированным, так что это страховка.
    return "<![CDATA[" + value.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def build_item(post: dict, meta: dict, link: str) -> str:
    """Один <item>. ``meta`` — уже нормализованный dzen_meta."""
    content = post.get("content") or ""
    body = content_to_html(content)
    categories = [
        f"format-{meta['format']}",
        "index-index" if meta["index"] else "index-noindex",
        f"comment-{meta['comments']}",
    ]
    if meta["draft"]:
        categories.append("native-draft")

    parts = [
        "<item>",
        f"<title>{_esc(post_title(meta, content))}</title>",
        f"<link>{_esc(link)}</link>",
        f'<guid isPermaLink="false">{_esc(str(post["id"]))}</guid>',
        f"<pubDate>{rfc822(post['published_at'])}</pubDate>",
        f'<media:rating scheme="urn:simple">{"adult" if meta["adult"] else "nonadult"}</media:rating>',
    ]
    parts += [f"<category>{c}</category>" for c in categories]
    if meta.get("cover_url"):
        url = meta["cover_url"]
        parts.append(f'<enclosure url="{_esc(url)}" type="{image_mime(url)}"/>')
    if meta.get("description"):
        parts.append(f"<description>{_cdata(html.escape(clean_text(meta['description']), quote=False))}</description>")
    parts.append(f"<content:encoded>{_cdata(body)}</content:encoded>")
    parts.append("</item>")
    return "".join(parts)


def build_feed(
    channel: dict,
    posts: Iterable[dict],
    link_for: Callable[[dict, dict], str],
    on_skip: Optional[Callable[[dict, Exception], None]] = None,
) -> str:
    """Собрать ленту.

    Args:
        channel: {"title", "link", "description", "self_url"?, "language"?}.
        posts: строки posts (id, content, image_url, dzen_meta, published_at),
            уже отфильтрованные: платформа dzen, опубликованы, свежие первыми.
        link_for: (post, meta) -> публичный адрес публикации.
        on_skip: вызывается для поста, который в ленту не попал (битый
            dzen_meta у старой строки). Один такой пост не должен ломать
            ленту целиком — Дзен перестал бы забирать и все остальные.
    """
    items: list[str] = []
    for post in posts:
        if len(items) >= FEED_LIMIT:
            break
        try:
            meta = normalize_dzen_meta(post.get("dzen_meta"), post.get("content"), post.get("image_url"))
            if not post.get("published_at"):
                raise ValueError("у поста нет published_at")
            items.append(build_item(post, meta, link_for(post, meta)))
        except (DzenMetaError, ValueError) as e:
            if on_skip:
                on_skip(post, e)

    xmlns = " ".join(f'xmlns:{prefix}="{uri}"' for prefix, uri in REQUIRED_NAMESPACES.items())
    head = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<rss version="2.0" {xmlns}>',
        "<channel>",
        f"<title>{_esc(channel['title'])}</title>",
        f"<link>{_esc(channel['link'])}</link>",
        f"<description>{_esc(channel.get('description') or channel['title'])}</description>",
        f"<language>{_esc(channel.get('language') or 'ru')}</language>",
    ]
    if channel.get("self_url"):
        head.append(
            f'<atom:link href="{_esc(channel["self_url"])}" rel="self" type="application/rss+xml"/>'
        )
    return "\n".join(head + items + ["</channel>", "</rss>", ""])


def render_post_page(post: dict, meta: dict, channel_name: str) -> str:
    """Публичная страница публикации — то, на что указывает <link> в ленте.

    Дзен требует у каждого материала адрес оригинала. У постов Publisher
    своего сайта нет, поэтому оригинал живёт здесь, если автор не задал
    canonical_url на своём сайте.
    """
    content = post.get("content") or ""
    title = post_title(meta, content)
    cover = ""
    if meta.get("cover_url"):
        cover = f'<figure><img src="{_esc(meta["cover_url"])}" alt=""></figure>'
    return (
        "<!doctype html>"
        '<html lang="ru"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{_esc(title)} — {_esc(channel_name)}</title>"
        '<meta name="robots" content="noindex">'
        "<style>body{max-width:720px;margin:0 auto;padding:16px;font:18px/1.6 system-ui,sans-serif}"
        "img{max-width:100%;height:auto}</style>"
        "</head><body>"
        f"<article><h1>{_esc(title)}</h1>{cover}{content_to_html(content)}</article>"
        "</body></html>"
    )


# ───────────────────────── проверка ленты по требованиям ─────────────────────


class _TagCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: set[str] = set()
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)

    def handle_startendtag(self, tag, attrs):
        self.tags.add(tag)

    def handle_data(self, data):
        self.text.append(data)


def check_feed(xml_text: str) -> list[str]:
    """Проверить ленту по требованиям Дзена (docs/dzen-integration.md).

    Возвращает список проблем; пустой список — лента годится. Это автотест
    на обязательные теги, а не замена валидатору в Дзен-Студии: тот смотрит
    ещё и на контент (уникальность, качество картинок, число публикаций).
    """
    problems: list[str] = []
    # ElementTree не отдаёт объявления xmlns, поэтому смотрим на сам тег <rss>.
    # До разбора: без объявления xmlns:media лента и не распарсится, и
    # «unbound prefix» без этой строки было бы непонятно, что чинить.
    rss_open = re.search(r"<rss\b[^>]*>", xml_text)
    rss_tag = rss_open.group(0) if rss_open else ""
    for prefix, uri in REQUIRED_NAMESPACES.items():
        if f'xmlns:{prefix}="{uri}"' not in rss_tag:
            problems.append(f"на <rss> не объявлено пространство имён xmlns:{prefix}")

    try:
        root = ET.fromstring(xml_text.encode("utf-8"))
    except ET.ParseError as e:
        return problems + [f"лента не парсится как XML: {e}"]

    if root.tag != "rss" or root.get("version") != "2.0":
        problems.append('корневой элемент должен быть <rss version="2.0">')

    channel = root.find("channel")
    if channel is None:
        return problems + ["нет <channel>"]
    for tag in ("title", "link", "description", "language"):
        if not (channel.findtext(tag) or "").strip():
            problems.append(f"у <channel> пустой или отсутствует <{tag}>")

    guids: set[str] = set()
    for n, item in enumerate(channel.findall("item"), start=1):
        where = f"item #{n}"
        for tag in ("title", "link", "guid", "pubDate"):
            if not (item.findtext(tag) or "").strip():
                problems.append(f"{where}: нет обязательного <{tag}>")

        link = (item.findtext("link") or "").strip()
        if link and (not link.startswith(("https://", "http://")) or "?" in link):
            problems.append(f"{where}: <link> должен быть абсолютным адресом без параметров")

        guid = (item.findtext("guid") or "").strip()
        if guid in guids:
            problems.append(f"{where}: guid {guid!r} повторяется")
        guids.add(guid)

        pub = (item.findtext("pubDate") or "").strip()
        if pub:
            try:
                if parsedate_to_datetime(pub).tzinfo is None:
                    raise ValueError
            except (TypeError, ValueError):
                problems.append(f"{where}: pubDate {pub!r} не в формате RFC 822 с часовым поясом")

        rating = item.find(f"{{{NS_MEDIA}}}rating")
        if rating is None or (rating.text or "").strip() not in ("adult", "nonadult"):
            problems.append(f"{where}: нужен <media:rating> adult|nonadult")
        elif rating.get("scheme") != "urn:simple":
            problems.append(f'{where}: у <media:rating> должен быть scheme="urn:simple"')

        categories = [(c.text or "").strip() for c in item.findall("category")]
        formats = [c for c in categories if c.startswith("format-")]
        if len(formats) != 1 or formats[0] not in ("format-article", "format-post"):
            problems.append(f"{where}: нужна ровно одна категория format-article|format-post")
        for prefix, allowed in (
            ("index-", {"index-index", "index-noindex"}),
            ("comment-", {"comment-all", "comment-subscribers", "comment-none"}),
        ):
            found = [c for c in categories if c.startswith(prefix)]
            if len(found) > 1 or (found and found[0] not in allowed):
                problems.append(f"{where}: категория {prefix}* задана неверно: {found}")

        for enclosure in item.findall("enclosure"):
            if not (enclosure.get("url") or "").startswith("https://"):
                problems.append(f"{where}: у <enclosure> нужен абсолютный https url")
            if not (enclosure.get("type") or "").startswith("image/"):
                problems.append(f"{where}: <enclosure> должен быть картинкой (type=image/*)")

        body = item.findtext(f"{{{NS_CONTENT}}}encoded")
        if not (body or "").strip():
            problems.append(f"{where}: нет <content:encoded> с полным текстом")
            continue
        collector = _TagCollector()
        collector.feed(body)
        extra = sorted(collector.tags - ALLOWED_HTML_TAGS)
        if extra:
            problems.append(f"{where}: недопустимые HTML-теги в content:encoded: {extra}")
        text_len = char_count(" ".join(collector.text))
        if "format-article" in formats and text_len < ARTICLE_MIN_CHARS:
            problems.append(f"{where}: статья короче {ARTICLE_MIN_CHARS} знаков ({text_len})")
        if "format-post" in formats and text_len > POST_MAX_CHARS:
            problems.append(f"{where}: пост длиннее {POST_MAX_CHARS} знаков ({text_len})")

    return problems
