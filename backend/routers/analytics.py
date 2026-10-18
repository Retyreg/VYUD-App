"""Analytics router — post performance metrics via platform APIs."""

import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, BackgroundTasks, Header, HTTPException

# Analytics rows have no user_id of their own; they hang off a post via the
# analytics.post_id -> posts.id FK. We scope every read to the caller by
# inner-joining posts and filtering on posts.user_id, reusing the trusted
# service-role helpers so the join is evaluated under a deterministic identity.
from routers.api_keys import _get_user_id, _service_headers

from errors import INTERNAL_ERROR_DETAIL, UPSTREAM_ERROR_DETAIL

logger = logging.getLogger(__name__)

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
TGSTAT_API_KEY = os.getenv("TGSTAT_API_KEY")


@router.get("/", response_model=List[Dict[str, Any]])
async def get_analytics(
    platform: Optional[str] = None,
    authorization: Optional[str] = Header(None),
):
    """Return analytics records from DB, enriched by the scheduler every 30 minutes."""
    user_id = await _get_user_id(authorization)
    params = {
        "order": "updated_at.desc",
        "limit": "200",
        # Inner-join posts so only the caller's rows come back.
        "select": "*,posts!inner(user_id)",
        "posts.user_id": f"eq.{user_id}",
    }
    if platform:
        params["platform"] = f"eq.{platform}"

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/analytics",
                headers=_service_headers(),
                params=params,
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("Supabase error fetching analytics: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        logger.error("Error fetching analytics: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)


@router.post("/refresh")
async def trigger_refresh(
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None),
):
    """Manually trigger an analytics refresh in the background.

    The scheduler runs this automatically every 30 minutes; this
    endpoint allows on-demand refresh from the UI.
    """
    await _get_user_id(authorization)  # require a valid session
    from services.scheduler import refresh_analytics

    background_tasks.add_task(refresh_analytics)
    return {"status": "refresh started"}


@router.get("/summary")
async def get_summary(authorization: Optional[str] = Header(None)):
    """Return aggregated totals across the caller's posts."""
    user_id = await _get_user_id(authorization)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/analytics",
                headers=_service_headers(),
                params={
                    "select": "views,likes,comments,shares,subscribers,platform,posts!inner(user_id)",
                    "posts.user_id": f"eq.{user_id}",
                },
            )
        resp.raise_for_status()
        rows = resp.json()
    except Exception as e:
        logger.error("Error fetching analytics summary: %s", e)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)

    totals: Dict[str, Any] = {
        "total_posts": len(rows),
        "total_views": sum(r.get("views", 0) or 0 for r in rows),
        "total_likes": sum(r.get("likes", 0) or 0 for r in rows),
        "total_comments": sum(r.get("comments", 0) or 0 for r in rows),
        "total_shares": sum(r.get("shares", 0) or 0 for r in rows),
        "total_subscribers": max((r.get("subscribers", 0) or 0 for r in rows), default=0),
        "by_platform": {},
    }

    for row in rows:
        p = row.get("platform", "unknown")
        if p not in totals["by_platform"]:
            totals["by_platform"][p] = {
                "posts": 0, "likes": 0, "comments": 0, "shares": 0, "subscribers": 0,
                "views": 0,
            }
        totals["by_platform"][p]["posts"] += 1
        totals["by_platform"][p]["likes"] += row.get("likes", 0) or 0
        totals["by_platform"][p]["comments"] += row.get("comments", 0) or 0
        totals["by_platform"][p]["shares"] += row.get("shares", 0) or 0
        totals["by_platform"][p]["views"] += row.get("views", 0) or 0
        totals["by_platform"][p]["subscribers"] = max(
            totals["by_platform"][p]["subscribers"],
            row.get("subscribers", 0) or 0,
        )

    return totals


# ─── Собственная TG-статистика (сборщик collectors/tg_stats, MTProto) ────────
#
# Таблицы tg_channel_snapshots / tg_post_stats глобальные (публичные метрики
# каналов, без user_id) — авторизация требуется, но выдача не скоупится по
# пользователю. Отдаётся в MCP-инструменты vyud_channel_stats / vyud_post_stats.

_TG_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


async def _tg_fetch_all(table: str, params: Dict[str, str]) -> List[Dict[str, Any]]:
    """Полная выборка с Range-пагинацией: PostgREST молча режет ответ на 1000 строк."""
    rows: List[Dict[str, Any]] = []
    page, start = 1000, 0
    async with httpx.AsyncClient(timeout=_TG_TIMEOUT) as client:
        while True:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/{table}",
                headers={
                    **_service_headers(),
                    "Range-Unit": "items",
                    "Range": f"{start}-{start + page - 1}",
                },
                params=params,
            )
            resp.raise_for_status()
            batch = resp.json()
            rows.extend(batch)
            if len(batch) < page:
                return rows
            start += page


def _parse_since_or_400(since: Optional[str], default_days: int = 7):
    from services.tg_stats import parse_since

    try:
        return parse_since(since, default_days=default_days)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Bad 'since' date: {since!r} (want YYYY-MM-DD or ISO-8601)")


def _tg_upstream_502(e: Exception) -> HTTPException:
    # Полный текст ошибки Supabase — только в лог, наружу не отдаём (P1 из аудита).
    logger.error("TG stats: Supabase fetch failed: %s", e)
    return HTTPException(status_code=502, detail="Upstream error fetching TG stats")


@router.get("/tg/status")
async def tg_stats_status(authorization: Optional[str] = Header(None)):
    """Жив ли сборщик TG-статистики: последний замер по каналам, stale при >24 ч."""
    await _get_user_id(authorization)
    from services.tg_stats import freshness

    try:
        # Одна страница PostgREST (1000) — при 7 каналах и шаге 6 часов это
        # больше месяца истории; свежий замер каждого канала точно внутри.
        snapshots = await _tg_fetch_all(
            "tg_channel_snapshots",
            {"select": "channel,captured_at", "order": "captured_at.desc,id.desc", "limit": "1000"},
        )
    except httpx.HTTPError as e:
        raise _tg_upstream_502(e)
    return freshness(snapshots)


@router.get("/tg/channels")
async def tg_channel_stats(
    since: Optional[str] = None,
    channels: Optional[str] = None,
    authorization: Optional[str] = Header(None),
):
    """Сводка по каналам за период: подписчики начало/конец/Δ, посты и просмотры.

    ``since`` — YYYY-MM-DD или ISO-8601, по умолчанию 7 дней назад.
    ``channels`` — список username'ов через запятую (без @), по умолчанию все.
    """
    await _get_user_id(authorization)
    from collectors.tg_stats.parse import parse_channels
    from services.tg_stats import aggregate_channels

    since_dt = _parse_since_or_400(since)
    # Стабильный ORDER BY обязателен: _tg_fetch_all листает Range-страницами,
    # без него Postgres может отдать строку дважды или пропустить на границе.
    snap_params = {
        "select": "channel,captured_at,subscribers",
        "captured_at": f"gte.{since_dt.isoformat()}",
        "order": "captured_at.asc,id.asc",
    }
    post_params = {
        "select": "channel,message_id,posted_at,captured_at,views,forwards,replies,reactions",
        "posted_at": f"gte.{since_dt.isoformat()}",
        "order": "id.asc",
    }
    # parse_channels валидирует username'ы ([a-z0-9_]) — мусор и символы
    # PostgREST-синтаксиса в in.() не попадают.
    wanted = parse_channels(channels, "") if channels else []
    if wanted:
        chan_filter = f"in.({','.join(wanted)})"
        snap_params["channel"] = chan_filter
        post_params["channel"] = chan_filter

    try:
        snapshots = await _tg_fetch_all("tg_channel_snapshots", snap_params)
        post_rows = await _tg_fetch_all("tg_post_stats", post_params)
    except httpx.HTTPError as e:
        raise _tg_upstream_502(e)

    return {
        "since": since_dt.isoformat(),
        "channels": aggregate_channels(snapshots, post_rows, since_dt),
    }


# ─── Статистика каналов Дзена (сборщик collectors/dzen_stats) ────────────────
#
# В отличие от TG, выдача скоупится по пользователю: замеры привязаны к
# publisher_accounts.account_id, и чужие каналы вызывающий не видит.


@router.get("/dzen/channels")
async def dzen_channel_stats(since: Optional[str] = None, authorization: Optional[str] = Header(None)):
    """Подписчики и просмотры каналов Дзена вызывающего за период (по умолчанию 7 дней)."""
    user_id = await _get_user_id(authorization)
    from services.dzen_stats import aggregate

    since_dt = _parse_since_or_400(since)
    try:
        accounts = await _tg_fetch_all(
            "publisher_accounts",
            {"user_id": f"eq.{user_id}", "platform": "eq.dzen", "select": "id,name,config", "order": "id.asc"},
        )
        rows: List[Dict[str, Any]] = []
        if accounts:
            ids = ",".join(str(a["id"]) for a in accounts)
            rows = await _tg_fetch_all(
                "vyud_dzen_channel_stats",
                {
                    "account_id": f"in.({ids})",
                    "captured_at": f"gte.{since_dt.isoformat()}",
                    "select": "account_id,captured_at,subscribers,views,publications_seen,source",
                    "order": "captured_at.asc,id.asc",
                },
            )
    except httpx.HTTPError as e:
        logger.error("Dzen stats: Supabase fetch failed: %s", e)
        raise HTTPException(status_code=502, detail="Upstream error fetching Dzen stats")
    return {"since": since_dt.isoformat(), "channels": aggregate(accounts, rows)}


@router.get("/tg/posts")
async def tg_post_stats(
    since: Optional[str] = None,
    channel: Optional[str] = None,
    post_ids: Optional[str] = None,
    limit: int = 200,
    authorization: Optional[str] = Header(None),
):
    """Посты каналов со свежими views/forwards/replies/reactions.

    Если пост опубликован через Publisher, к нему приложен его ``post_id``
    (связь: publisher_accounts.channel_id + posts.platform_post_id) — привязка
    строится только по аккаунтам и постам самого вызывающего.
    ``post_ids`` — id постов Publisher через запятую: вернуть только их; в этом
    случае ``since`` по умолчанию расширяется на всю историю, а не 7 дней.
    """
    user_id = await _get_user_id(authorization)
    from collectors.tg_stats.parse import is_valid_channel, normalize_channel
    from services.tg_stats import latest_per_post

    # post_ids без since означает «найди вот эти посты», а не «за неделю».
    since_dt = _parse_since_or_400(since, default_days=3650 if post_ids else 7)
    params = {
        "select": "channel,message_id,posted_at,captured_at,views,forwards,replies,reactions",
        "posted_at": f"gte.{since_dt.isoformat()}",
        "order": "id.asc",  # стабильная Range-пагинация
    }
    if channel:
        chan = normalize_channel(channel)
        if not is_valid_channel(chan):
            raise HTTPException(status_code=400, detail=f"Bad channel name: {channel!r}")
        params["channel"] = f"eq.{chan}"

    try:
        rows = latest_per_post(await _tg_fetch_all("tg_post_stats", params))

        # Привязка к постам Publisher: channel -> account_id -> platform_post_id.
        # Оба запроса скоуплены по user_id: чужие аккаунты/посты в связку не
        # попадают и наружу не утекают (метрики каналов глобальные, id — нет).
        accounts = await _tg_fetch_all(
            "publisher_accounts",
            {
                "select": "id,channel_id",
                "platform": "eq.telegram",
                "user_id": f"eq.{user_id}",
                "order": "id.asc",
            },
        )
        accounts_by_channel: Dict[str, List[str]] = {}
        for acc in accounts:
            key = normalize_channel(acc.get("channel_id") or "")
            if key:
                accounts_by_channel.setdefault(key, []).append(acc["id"])

        account_ids = [a["id"] for a in accounts]
        post_by_account_msg: Dict[tuple, str] = {}
        if account_ids and rows:
            pub_posts = await _tg_fetch_all(
                "posts",
                {
                    "select": "id,account_id,platform_post_id",
                    "platform": "eq.telegram",
                    "user_id": f"eq.{user_id}",
                    "account_id": f"in.({','.join(account_ids)})",
                    "platform_post_id": "not.is.null",
                    "order": "id.asc",
                },
            )
            for p in pub_posts:
                post_by_account_msg[(p["account_id"], str(p["platform_post_id"]))] = p["id"]
    except httpx.HTTPError as e:
        raise _tg_upstream_502(e)

    result = []
    for row in rows:
        linked = None
        for acc_id in accounts_by_channel.get(row["channel"], []):
            linked = post_by_account_msg.get((acc_id, str(row["message_id"])))
            if linked:
                break
        result.append({
            **row,
            "post_id": linked,
            "link": f"https://t.me/{row['channel']}/{row['message_id']}",
        })

    # Фильтр по post_ids — до limit, чтобы limit не срезал запрошенные посты.
    if post_ids:
        wanted_ids = {p.strip() for p in post_ids.split(",") if p.strip()}
        result = [r for r in result if r["post_id"] in wanted_ids]
    result = result[: max(1, min(limit, 1000))]

    return {"since": since_dt.isoformat(), "count": len(result), "posts": result}


@router.get("/tgstat/{channel_id}")
async def get_tgstat_stats(channel_id: str, authorization: Optional[str] = Header(None)):
    """Fetch channel stats directly from TGStat API (requires TGSTAT_API_KEY)."""
    await _get_user_id(authorization)  # require a valid session
    if not TGSTAT_API_KEY:
        raise HTTPException(status_code=503, detail="TGSTAT_API_KEY not configured")
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.tgstat.ru/channels/stat",
                params={"token": TGSTAT_API_KEY, "channelId": channel_id},
                timeout=15.0,
            )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error("TGStat error fetching stats: %s", e.response.text)
        raise HTTPException(status_code=e.response.status_code, detail=UPSTREAM_ERROR_DETAIL)
    except Exception as e:
        # NB: str(e) for an httpx error embeds the request URL, which carries the
        # TGStat token query param — never log it. Class name only.
        logger.error("TGStat request failed: %s", type(e).__name__)
        raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL)
