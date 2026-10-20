"""`posts.dzen_meta` — что Дзену нужно знать о публикации сверх плоского текста.

Одна функция на два места: проверка на входе в API (`routers/posts.py`, 400
при постановке в расписание) и проверка при публикации
(`services/providers/dzen.py`). Правила должны совпадать, иначе пост пройдёт
API и упадёт уже в шедулере, после пропущенного слота и трёх ретраев.

Модуль без сторонних импортов: его гоняют юнит-тесты и импортирует генератор
ленты.

Схема (все ключи, кроме format, необязательны):

    format         "article" | "post"           — статья или короткий пост
    title          str                          — обязателен для статьи
    cover_url      https-URL картинки            — обложка; для статьи обязательна
                                                  (или image_url самого поста)
    description    str                          — лид для карточки в ленте
    index          bool, default True           — index-index / index-noindex
    comments       "all" | "subscribers" | "none", default "all"
    adult          bool, default False          — media:rating adult / nonadult
    draft          bool, default False          — native-draft: Дзен кладёт в черновики
    canonical_url  https-URL без query          — свой адрес оригинала вместо
                                                  страницы Publisher

Лимиты — из требований Дзена, см. docs/dzen-integration.md.
"""

from __future__ import annotations

import re
from typing import Any, Optional

FORMATS = ("article", "post")
COMMENT_MODES = ("all", "subscribers", "none")

# Дзен не принимает статьи короче 300 знаков в content:encoded.
ARTICLE_MIN_CHARS = 300
# Пост длиннее 4000 знаков Дзен молча превращает в статью — лучше сказать
# об этом автору заранее, чем получить в канале не тот формат.
POST_MAX_CHARS = 4000
# Наши предохранители, а не правила Дзена: заголовок и лид уходят в XML как
# есть, и мегабайт текста в <title> никому не нужен.
TITLE_MAX_CHARS = 250
DESCRIPTION_MAX_CHARS = 1000

ALLOWED_KEYS = frozenset(
    {
        "format",
        "title",
        "cover_url",
        "description",
        "index",
        "comments",
        "adult",
        "draft",
        "canonical_url",
    }
)

# Абсолютный https-адрес без пробелов. Дзен ходит за картинкой сам, поэтому
# относительные пути и http-ссылки на наш же сервер бессмысленны.
_HTTPS_URL = re.compile(r"^https://[^\s/$.?#][^\s]*$", re.IGNORECASE)


class DzenMetaError(ValueError):
    """dzen_meta не годится для публикации. В сообщении — все проблемы сразу."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


def char_count(text: str) -> int:
    """Длина текста в знаках, как её считаем и здесь, и при проверке ленты.

    Пробельные последовательности считаются одним знаком: в HTML ленты
    переводы строк превращаются в теги, и без этого статья ровно на границе
    в 300 знаков проходила бы здесь и не проходила бы проверку ленты.
    """
    return len(re.sub(r"\s+", " ", text).strip())


def _is_https_url(value: Any) -> bool:
    return isinstance(value, str) and bool(_HTTPS_URL.match(value.strip()))


def normalize_dzen_meta(
    meta: Optional[dict],
    content: Optional[str],
    image_url: Optional[str] = None,
) -> dict:
    """Проверить dzen_meta вместе с текстом поста и вернуть его с умолчаниями.

    Raises:
        DzenMetaError: со списком всех найденных проблем — автору удобнее
            поправить всё за один заход, чем ловить ошибки по одной.
    """
    problems: list[str] = []

    if meta is None:
        raise DzenMetaError(["для Дзена нужен dzen_meta, минимум {\"format\": \"article\"|\"post\"}"])
    if not isinstance(meta, dict):
        raise DzenMetaError(["dzen_meta должен быть объектом"])

    unknown = sorted(set(meta) - ALLOWED_KEYS)
    if unknown:
        problems.append(f"неизвестные поля dzen_meta: {', '.join(unknown)}")

    fmt = meta.get("format")
    if fmt not in FORMATS:
        problems.append(f"format должен быть одним из: {', '.join(FORMATS)}")

    title = meta.get("title")
    if title is not None and not isinstance(title, str):
        problems.append("title должен быть строкой")
        title = None
    title = (title or "").strip()
    if fmt == "article" and not title:
        problems.append("у статьи обязателен title")
    if len(title) > TITLE_MAX_CHARS:
        problems.append(f"title длиннее {TITLE_MAX_CHARS} знаков")

    description = meta.get("description")
    if description is not None and not isinstance(description, str):
        problems.append("description должен быть строкой")
        description = None
    description = (description or "").strip()
    if len(description) > DESCRIPTION_MAX_CHARS:
        problems.append(f"description длиннее {DESCRIPTION_MAX_CHARS} знаков")

    # Обложка: явно указанная в dzen_meta, иначе картинка самого поста (туда
    # пишет generate_image).
    cover_url = meta.get("cover_url") or image_url or None
    if cover_url is not None and not _is_https_url(cover_url):
        problems.append("cover_url должен быть абсолютным https-адресом картинки")
        cover_url = None
    if fmt == "article" and not cover_url:
        problems.append("у статьи нужна обложка: cover_url в dzen_meta или картинка поста")

    canonical_url = meta.get("canonical_url")
    if canonical_url is not None:
        if not _is_https_url(canonical_url):
            problems.append("canonical_url должен быть абсолютным https-адресом")
        elif "?" in canonical_url or "#" in canonical_url:
            # Дзен требует ЧПУ: без UTM-меток и прочих параметров.
            problems.append("canonical_url должен быть без параметров и якоря (?…, #…)")

    flags: dict[str, bool] = {}
    for key, default in (("index", True), ("adult", False), ("draft", False)):
        value = meta.get(key, default)
        if not isinstance(value, bool):
            problems.append(f"{key} должен быть true или false")
            value = default
        flags[key] = value

    comments = meta.get("comments", "all")
    if comments not in COMMENT_MODES:
        problems.append(f"comments должен быть одним из: {', '.join(COMMENT_MODES)}")

    text = (content or "").strip()
    if not text:
        problems.append("текст публикации пустой")
    elif fmt == "article" and char_count(text) < ARTICLE_MIN_CHARS:
        problems.append(
            f"статья короче {ARTICLE_MIN_CHARS} знаков ({char_count(text)}) — Дзен её не примет; "
            "сделай format=post"
        )
    elif fmt == "post" and char_count(text) > POST_MAX_CHARS:
        problems.append(
            f"пост длиннее {POST_MAX_CHARS} знаков ({char_count(text)}) — Дзен превратит его в статью; "
            "сделай format=article"
        )

    if problems:
        raise DzenMetaError(problems)

    return {
        "format": fmt,
        "title": title,
        "cover_url": cover_url.strip() if cover_url else None,
        "description": description,
        "index": flags["index"],
        "comments": comments,
        "adult": flags["adult"],
        "draft": flags["draft"],
        "canonical_url": canonical_url.strip() if canonical_url else None,
    }
