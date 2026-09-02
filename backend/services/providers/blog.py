"""Канал `blog` — публикация статьи на сайт (vatyutov.com).

От остальных провайдеров отличается двумя вещами.

Во-первых, ему нужен весь пост, а не только его текст: у статьи есть title,
slug и locale, которых в плоском `posts.content` нет. Они лежат в
`posts.blog_meta`, поэтому провайдер строится через `from_account(account,
post)` — see services/providers/__init__.py.

Во-вторых, «платформа» здесь — наша же база: статья пишется прямо в
`blog.posts` сервисным ключом, а сайт подхватывает её после вызова
`/api/revalidate`. Никакого внешнего API, но и никаких поблажек: и запись, и
ревалидация могут упасть, и обе должны попадать в обычную машину ретраев
шедулера.
"""

import logging
import os
import re
from typing import Any, Optional

import httpx

from services.providers.base import PostResult, SocialProvider, StatsResult

logger = logging.getLogger(__name__)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

SUPPORTED_LOCALES = ("ru", "en")

# Схема, в которой живёт блог. В `public` у него нет ни одной таблицы —
# прод Publisher и сайт делят базу, но не пространство имён.
_BLOG_SCHEMA = "blog"

# Тот же расчёт, что и на сайте, чтобы «6 мин чтения» не расходилось между
# лентой и карточкой поста в Publisher.
_WORDS_PER_MINUTE = 200

# Slug уезжает в URL: латиница, цифры и дефисы. Валидируем здесь, а не
# полагаемся на БД, потому что в БД ограничения на формат нет — там только
# уникальность пары (locale, slug).
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


def reading_time_minutes(body_md: str) -> int:
    """Время чтения в минутах, минимум одна."""
    words = len([w for w in (body_md or "").split() if w])
    return max(1, round(words / _WORDS_PER_MINUTE))


class BlogValidationError(ValueError):
    """Пост нельзя опубликовать как статью: не хватает обязательных полей.

    Отдельный тип, чтобы отличать «автор не дозаполнил пост» от сетевой
    ошибки. Ретраить такое бессмысленно — данные сами не появятся, — но
    шедулер всё равно проведёт пост через свои три попытки: специального
    терминального пути для «невалидных» постов в нём нет, а заводить его
    ради одной платформы значит менять общий контракт.
    """


class BlogProvider(SocialProvider):
    def __init__(
        self,
        site_url: str,
        revalidate_secret: str,
        default_locale: str,
        post: Optional[dict] = None,
    ) -> None:
        self.site_url = site_url.rstrip("/")
        self.revalidate_secret = revalidate_secret
        self.default_locale = default_locale
        self.post = post or {}

    @classmethod
    def from_account(cls, account: dict, post: Optional[dict] = None) -> "BlogProvider":
        from services.encryption import decrypt_or_plaintext

        config = account.get("config") or {}
        # `channel_id` — запасной источник адреса: он же используется для
        # «куда публикуем» у остальных платформ (группа VK, канал Telegram).
        site_url = (config.get("site_url") or account.get("channel_id") or "").strip()
        secret = decrypt_or_plaintext(account.get("token") or "")
        locale = (config.get("default_locale") or "en").strip().lower()

        if not site_url:
            raise BlogValidationError(
                "У blog-аккаунта не задан site_url — добавь его в config аккаунта"
            )
        # Секрет обязателен по устройству таблицы: publisher_accounts.token
        # NOT NULL, так что аккаунт без него просто не создать. Проверка
        # ловит случай, когда токен есть, но расшифровался в пустоту.
        if not secret:
            raise BlogValidationError(
                "У blog-аккаунта не задан секрет /api/revalidate (поле token)"
            )

        return cls(
            site_url=site_url,
            revalidate_secret=secret,
            default_locale=locale if locale in SUPPORTED_LOCALES else "en",
            post=post,
        )

    # ------------------------------------------------------------------ publish

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        """Записать статью в blog.posts и сбросить кэш сайта.

        Идемпотентность держится на `blog.posts.source_post_id` — id поста
        Publisher. Повторная публикация того же поста обновляет ту же строку,
        даже если у неё сменился slug. Конфликт по (locale, slug) для этого не
        годится: правка slug между попытками породила бы вторую статью, а
        первая осталась бы висеть по старому адресу.
        """
        meta = self.post.get("blog_meta") or {}
        source_post_id = self.post.get("id")

        title = (meta.get("title") or "").strip()
        slug = (meta.get("slug") or "").strip().lower()
        locale = (meta.get("locale") or self.default_locale).strip().lower()
        body_md = (content or "").strip()

        self._validate(title=title, slug=slug, locale=locale, body_md=body_md)

        # Узнаём до записи, существует ли уже статья: апсерт этого не скажет, а
        # от ответа зависит, создавать ли черновики анонсов — второй раз о той
        # же статье объявлять не нужно.
        existing = await self._find_existing(source_post_id)

        row: dict[str, Any] = {
            "locale": locale,
            "slug": slug,
            "title": title,
            "body_md": body_md,
            "status": "published",
            "published_at": _now_iso(),
            "reading_time_min": reading_time_minutes(body_md),
            "source_post_id": source_post_id,
        }
        # Обложка: сначала то, что реально прикреплено к посту (туда пишет
        # generate_image), потом то, что автор указал руками в blog_meta.
        cover_url = image_url or meta.get("cover_url")
        if cover_url:
            row["cover_url"] = cover_url
        if meta.get("excerpt"):
            row["excerpt"] = meta["excerpt"]
        if meta.get("seo"):
            row["seo"] = meta["seo"]
        # translation_group передаём, только когда автор явно связывает статью
        # с уже существующим переводом: у колонки есть default, и затирать его
        # пустым значением нельзя.
        if meta.get("translation_group"):
            row["translation_group"] = meta["translation_group"]
        elif existing and existing.get("translation_group"):
            # Апсерт заменяет строку целиком, поэтому уже проставленную группу
            # надо нести с собой — иначе перепубликация разорвала бы связь с
            # переводом, который к статье уже привязан.
            row["translation_group"] = existing["translation_group"]

        blog_post_id = await self._upsert(row)
        article_url = f"{self.site_url}/{locale}/blog/{slug}"

        # Ревалидация — часть публикации, а не приятное дополнение: без неё
        # статья лежит в базе, но посетитель видит её только когда протухнет
        # часовой кэш. Поэтому ошибка здесь роняет попытку и уходит в обычные
        # ретраи шедулера: повтор безопасен, апсерт идемпотентен.
        await self._revalidate([f"/{locale}", f"/{locale}/blog/{slug}"])

        logger.info(
            "Blog: статья %s %s (%s)",
            slug,
            "создана" if existing is None else "обновлена",
            article_url,
        )

        # platform_post_id — публичный URL статьи, а не uuid строки: именно его
        # показывает UI как результат публикации, и по нему можно кликнуть.
        return PostResult(
            platform_post_id=article_url,
            raw={
                "url": article_url,
                "blog_post_id": blog_post_id,
                "created": existing is None,
                "locale": locale,
                "slug": slug,
            },
        )

    def _validate(self, *, title: str, slug: str, locale: str, body_md: str) -> None:
        missing = [
            name
            for name, value in (("title", title), ("slug", slug), ("body", body_md))
            if not value
        ]
        if missing:
            raise BlogValidationError(
                f"Статью нельзя опубликовать: не заполнено — {', '.join(missing)}. "
                "title и slug задаются в blog_meta поста, body — это его текст"
            )
        if locale not in SUPPORTED_LOCALES:
            raise BlogValidationError(
                f"Неизвестная локаль {locale!r}, допустимы: {', '.join(SUPPORTED_LOCALES)}"
            )
        if not _SLUG_RE.match(slug):
            raise BlogValidationError(
                f"Slug {slug!r} не годится для URL: только латиница в нижнем регистре, "
                "цифры и дефисы между ними"
            )

    # ------------------------------------------------------------- supabase

    def _headers(self, *, write: bool) -> dict[str, str]:
        """Заголовки к PostgREST для схемы blog.

        Схема не `public`, поэтому нужен профиль: `Accept-Profile` на чтение и
        `Content-Profile` на запись. Без него запрос уйдёт в public и вернёт
        чужую таблицу posts — ту самую, где живут посты Publisher.
        """
        headers = {
            "apikey": SUPABASE_SERVICE_KEY or "",
            "Authorization": f"Bearer {SUPABASE_SERVICE_KEY or ''}",
            "Content-Type": "application/json",
        }
        headers["Content-Profile" if write else "Accept-Profile"] = _BLOG_SCHEMA
        return headers

    async def _find_existing(self, source_post_id: Optional[str]) -> Optional[dict]:
        if not source_post_id:
            return None
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers=self._headers(write=False),
                params={
                    "source_post_id": f"eq.{source_post_id}",
                    "select": "id,translation_group,slug,locale",
                },
            )
        resp.raise_for_status()
        rows = resp.json()
        return rows[0] if rows else None

    async def _upsert(self, row: dict) -> Optional[str]:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/posts",
                headers={
                    **self._headers(write=True),
                    "Prefer": "resolution=merge-duplicates,return=representation",
                },
                params={"on_conflict": "source_post_id"},
                json=row,
            )
        if not resp.is_success:
            raise RuntimeError(
                f"Не удалось записать статью в blog.posts: {resp.status_code} {resp.text[:300]}"
            )
        rows = resp.json()
        return rows[0].get("id") if rows else None

    # ----------------------------------------------------------- revalidate

    async def _revalidate(self, paths: list[str]) -> None:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{self.site_url}/api/revalidate",
                headers={
                    "x-revalidate-secret": self.revalidate_secret,
                    "Content-Type": "application/json",
                },
                json={"paths": paths},
            )
        if not resp.is_success:
            raise RuntimeError(
                f"Статья записана, но сайт не сбросил кэш: "
                f"{resp.status_code} {resp.text[:200]}"
            )

    # ------------------------------------------------------------- health

    async def validate(self) -> tuple[bool, str]:
        """Проверить, что сайт жив и секрет ревалидации совпадает.

        Дёргаем `/api/revalidate` с пустым списком путей: он различает все три
        интересных состояния — 200 (секрет верный), 403 (разошёлся с сайтом),
        503 (на сайте секрет не настроен). Пустой список ничего не
        перерисовывает, только сбрасывает тег данных, так что проверка стоит
        одного лишнего запроса к Supabase при следующем заходе на страницу.
        """
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.post(
                    f"{self.site_url}/api/revalidate",
                    headers={
                        "x-revalidate-secret": self.revalidate_secret,
                        "Content-Type": "application/json",
                    },
                    json={"paths": []},
                )
        except httpx.HTTPError as e:
            return False, f"Сайт {self.site_url} недоступен: {e}"

        if resp.is_success:
            return True, ""
        if resp.status_code == 403:
            return False, "Секрет ревалидации не совпадает с тем, что задан на сайте"
        if resp.status_code == 503:
            return False, "На сайте не настроен REVALIDATE_SECRET"
        return False, f"Сайт ответил {resp.status_code}: {resp.text[:200]}"

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        """У блога нет API статистики — посещаемость живёт в Vercel Analytics.

        Возвращаем unavailable_reason, а не пустой результат: иначе
        refresh_analytics каждые полчаса писал бы в лог «пустая статистика» по
        каждой статье, хотя брать её неоткуда и никогда не будет.
        """
        return StatsResult(
            unavailable_reason="У блога нет API статистики; смотри Vercel Analytics"
        )


def _now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()
