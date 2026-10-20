"""Канал `dzen` — публикация через RSS-ленту, которую забирает сам Дзен.

API публикации у Дзена для сторонних нет, а автоматизировать Дзен-Студию мы
не стали. Поэтому «опубликовать» здесь значит перевести пост в published:
лента `GET /api/dzen/feed/<токен>.xml` (routers/dzen.py) отдаёт все
опубликованные посты аккаунта, и Дзен подтягивает новые при следующем обходе
ленты. В момент publish() наружу не уходит ни одного запроса.

Как и блогу, провайдеру нужен весь пост, а не только текст: формат, заголовок
и обложка лежат в `posts.dzen_meta`. Проверка — та же normalize_dzen_meta,
что и на входе в API, чтобы правила не разъехались.

Подробности и ручная часть настройки — docs/dzen-integration.md.
"""

import os
from typing import Optional

from services.dzen_meta import DzenMetaError, normalize_dzen_meta
from services.providers.base import PostResult, SocialProvider, StatsResult


def public_base_url() -> str:
    return os.getenv("PUBLIC_BASE_URL", "https://publisher.vyud.tech").rstrip("/")


def post_link(post_id: str, meta: dict) -> str:
    """Адрес оригинала публикации — <link> в ленте и platform_post_id поста.

    Свой адрес автора (canonical_url) важнее: если статья уже лежит на сайте,
    Дзен должен ссылаться туда, а не на копию в Publisher.
    """
    return meta.get("canonical_url") or f"{public_base_url()}/api/dzen/p/{post_id}"


def feed_url(token: str) -> str:
    return f"{public_base_url()}/api/dzen/feed/{token}.xml"


class DzenValidationError(DzenMetaError):
    """Пост нельзя положить в ленту Дзена: dzen_meta или текст не годятся."""


class DzenProvider(SocialProvider):
    def __init__(self, account: dict, post: Optional[dict] = None) -> None:
        self.account = account
        self.post = post or {}

    @classmethod
    def from_account(cls, account: dict, post: Optional[dict] = None) -> "DzenProvider":
        return cls(account=account, post=post)

    async def publish(self, content: str, image_url: Optional[str] = None) -> PostResult:
        try:
            meta = normalize_dzen_meta(self.post.get("dzen_meta"), content, image_url)
        except DzenMetaError as e:
            raise DzenValidationError(e.problems) from e
        link = post_link(str(self.post.get("id")), meta)
        # Ссылка — на публикацию в ленте, а не в Дзене: адрес в Дзене
        # появится, только когда Дзен заберёт ленту, и мы его не узнаём.
        return PostResult(
            platform_post_id=link,
            raw={"url": link, "format": meta["format"], "draft": meta["draft"]},
        )

    async def validate(self) -> tuple[bool, str]:
        """Аккаунт годен, если у него выпущена лента и указан адрес канала.

        Забрал ли Дзен ленту, отсюда не видно — это видно только в Дзен-Студии
        и по росту vyud_dzen_channel_stats.
        """
        if not self.account.get("feed_token_hash"):
            return False, "У Дзен-аккаунта не выпущена лента — POST /api/accounts/{id}/dzen-feed/rotate"
        if not (self.account.get("config") or {}).get("channel_url"):
            return False, "Не указан адрес канала (config.channel_url) — статистика не соберётся"
        return True, ""

    async def fetch_stats(self, platform_post_id: Optional[str] = None) -> StatsResult:
        """Статистики по отдельным публикациям нет — только по каналу.

        Её снимает collectors/dzen_stats с публичной страницы канала в
        vyud_dzen_channel_stats. unavailable_reason, а не пустой результат —
        иначе refresh_analytics каждые полчаса писал бы в лог про каждый пост.
        """
        return StatsResult(
            unavailable_reason="Дзен не отдаёт статистику публикаций; по каналу — /api/analytics/dzen/channels"
        )
