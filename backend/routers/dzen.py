"""Публичные эндпоинты Дзена: RSS-лента и страница публикации.

Оба — без авторизации: ленту забирает робот Дзена, страницу открывает кто
угодно по <link> из ленты. Поэтому доступ к ленте держится на секретном
токене в URL, а любой промах — неизвестный, отозванный или чужой токен —
отвечает одинаковым 404 без подробностей: по ответу нельзя понять, что
аккаунт существует.

Токен в БД не лежит в открытом виде: искать по нему приходится по
`publisher_accounts.feed_token_hash` (sha256), а сам токен зашифрован в
`token`, чтобы владелец мог снова посмотреть URL ленты.
"""

import hashlib
import logging
import os
import re
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, Response

from routers.api_keys import _service_headers
from services.dzen_feed import build_feed, render_post_page
from services.dzen_meta import DzenMetaError, normalize_dzen_meta
from services.providers.dzen import feed_url, post_link, public_base_url

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")

# secrets.token_urlsafe(32) -> 43 символа. Мусор отсекаем до похода в БД.
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,64}$")
# id поста уходит в PostgREST-фильтр: никаких скобок, запятых и точек.
_POST_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")

# Дзен ходит за лентой сам и не чаще раза в несколько минут; короткий кэш
# снимает с нас повторные запросы, не задерживая новые публикации.
_FEED_CACHE = "public, max-age=300"

_NOT_FOUND = HTTPException(status_code=404, detail="Not Found")


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def _get(table: str, params: Dict[str, str]) -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/{table}", headers=_service_headers(), params=params
        )
    resp.raise_for_status()
    return resp.json()


async def _account_by_token(token: str) -> Optional[Dict[str, Any]]:
    if not _TOKEN_RE.match(token):
        return None
    rows = await _get(
        "publisher_accounts",
        {
            "feed_token_hash": f"eq.{token_hash(token)}",
            "platform": "eq.dzen",
            "select": "id,name,user_id,config",
            "limit": "2",
        },
    )
    # Уникальный индекс не даёт двух строк с одним хэшем; если всё же две —
    # не гадаем, чью ленту отдавать.
    return rows[0] if len(rows) == 1 else None


@router.get("/feed/{token}.xml")
async def dzen_feed(token: str):
    try:
        account = await _account_by_token(token)
        if not account:
            raise _NOT_FOUND
        posts = await _get(
            "posts",
            {
                "account_id": f"eq.{account['id']}",
                # Пост чужого пользователя к аккаунту не привязать
                # (_assert_account_owned), но фильтр дешёвый — пусть будет.
                "user_id": f"eq.{account['user_id']}",
                "platform": "eq.dzen",
                "status": "eq.published",
                "published_at": "not.is.null",
                "order": "published_at.desc",
                "limit": "50",
                "select": "id,content,image_url,dzen_meta,published_at",
            },
        )
    except HTTPException:
        raise
    except httpx.HTTPError as e:
        logger.error("Dzen feed: Supabase error: %s", type(e).__name__)
        raise HTTPException(status_code=502, detail="Upstream error")

    def _skip(post: dict, err: Exception) -> None:
        logger.warning("Dzen feed: пост %s пропущен в ленте: %s", post.get("id"), err)

    config = account.get("config") or {}
    xml = build_feed(
        channel={
            "title": account.get("name") or "Дзен",
            "link": config.get("channel_url") or public_base_url(),
            "description": account.get("name") or "Дзен",
            "self_url": feed_url(token),
        },
        posts=posts,
        link_for=lambda post, meta: post_link(str(post["id"]), meta),
        on_skip=_skip,
    )
    return Response(
        content=xml,
        media_type="application/rss+xml; charset=utf-8",
        headers={"Cache-Control": _FEED_CACHE},
    )


@router.get("/p/{post_id}", response_class=HTMLResponse)
async def dzen_post_page(post_id: str):
    """Оригинал публикации, на который ссылается <link> в ленте.

    Отдаём только опубликованные посты платформы dzen: черновик или пост в
    другую соцсеть по этому адресу не прочитать, даже зная его id.
    """
    if not _POST_ID_RE.match(post_id):
        raise _NOT_FOUND
    try:
        rows = await _get(
            "posts",
            {
                "id": f"eq.{post_id}",
                "platform": "eq.dzen",
                "status": "eq.published",
                "select": "id,content,image_url,dzen_meta,account_id",
                "limit": "1",
            },
        )
        if not rows:
            raise _NOT_FOUND
        post = rows[0]
        accounts = await _get(
            "publisher_accounts",
            {"id": f"eq.{post['account_id']}", "select": "name", "limit": "1"},
        ) if post.get("account_id") else []
    except HTTPException:
        raise
    except httpx.HTTPError as e:
        logger.error("Dzen post page: Supabase error: %s", type(e).__name__)
        raise HTTPException(status_code=502, detail="Upstream error")

    try:
        meta = normalize_dzen_meta(post.get("dzen_meta"), post.get("content"), post.get("image_url"))
    except DzenMetaError:
        # В ленту такой пост тоже не попадает (build_feed его пропускает).
        raise _NOT_FOUND
    name = (accounts[0].get("name") if accounts else None) or "Дзен"
    return HTMLResponse(render_post_page(post, meta, name), headers={"Cache-Control": _FEED_CACHE})
