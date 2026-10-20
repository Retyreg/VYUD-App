"""Сборщик статистики каналов Дзена: подписчики и просмотры с публичной страницы.

Зачем так: у Дзена нет открытого API статистики, а логиниться в Дзен-Студию
и автоматизировать её мы не стали — это и хрупко, и против правил площадки.
Анонимная страница канала показывает подписчиков и просмотры карточек, этого
достаточно, чтобы видеть рост канала.

Какие каналы: все publisher_accounts с platform=dzen, адрес канала —
`config.channel_url`. Отдельного списка в env нет: подключил канал в
Publisher — он начал собираться.

Запускается systemd-таймером vyud-dzen-stats (oneshot, раз в 3 часа):

    cd backend && python -m collectors.dzen_stats                          # обычный сбор
    cd backend && python -m collectors.dzen_stats --dry-run                # печать без записи
    cd backend && python -m collectors.dzen_stats --dry-run --save-html DIR # + сохранить страницы

Пишет в vyud_dzen_channel_stats сервис-ключом через PostgREST.

Вежливость: один запрос на канал, пауза между каналами, без повторов в цикле.
Капча — канал пропускается до следующего тика.

Коды выхода: 0 — успех, или нет ни одного Дзен-аккаунта; 1 — каналы есть, но
ни один не собрался (капча, сменилась разметка, недоступен Дзен).
"""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx

from collectors.dzen_stats.parse import (
    Blocked,
    NotParsed,
    channel_key,
    normalize_channel_url,
    parse_channel_page,
    stats_row,
)

logger = logging.getLogger("dzen_stats")

# Пауза между каналами. Каналов единицы, спешить некуда.
REQUEST_DELAY_SEC = 3.0
_HTTP_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
# Обычный браузерный UA: на «python-httpx» Дзен отвечает капчей заметно охотнее.
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/129.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "ru-RU,ru;q=0.9",
}


@dataclass
class Config:
    supabase_url: str
    supabase_key: str


def load_config() -> Config:
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_KEY")
    if not supabase_url or not supabase_key:
        raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_KEY are required")
    return Config(supabase_url=supabase_url.rstrip("/"), supabase_key=supabase_key)


def _service_headers(cfg: Config) -> dict:
    return {
        "apikey": cfg.supabase_key,
        "Authorization": f"Bearer {cfg.supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
    }


async def _load_channels(cfg: Config) -> list[dict]:
    """Дзен-аккаунты с валидным адресом канала: [{account_id, channel_url}]."""
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as client:
        resp = await client.get(
            f"{cfg.supabase_url}/rest/v1/publisher_accounts",
            headers=_service_headers(cfg),
            params={"platform": "eq.dzen", "select": "id,name,config"},
        )
    resp.raise_for_status()
    channels = []
    for row in resp.json():
        url = normalize_channel_url(((row.get("config") or {}).get("channel_url")) or "")
        if not url:
            logger.warning("Дзен-аккаунт %s (%s): нет валидного config.channel_url — пропущен",
                           row.get("id"), row.get("name"))
            continue
        channels.append({"account_id": row["id"], "channel_url": url})
    return channels


async def run_collect(dry_run: bool = False, save_html: Optional[str] = None) -> int:
    cfg = load_config()
    channels = await _load_channels(cfg)
    if not channels:
        logger.warning("Нет ни одного Дзен-аккаунта с адресом канала — собирать нечего")
        return 0

    ok, failed = 0, 0
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT, headers=_HEADERS, follow_redirects=True) as web:
        for n, ch in enumerate(channels):
            if n:
                await asyncio.sleep(REQUEST_DELAY_SEC)
            url = ch["channel_url"]
            try:
                resp = await web.get(url)
                resp.raise_for_status()
                page = resp.text
                if save_html:
                    Path(save_html).mkdir(parents=True, exist_ok=True)
                    target = Path(save_html) / (channel_key(url).replace("/", "_") + ".html")
                    target.write_text(page, encoding="utf-8")
                    logger.info("%s: страница сохранена в %s", url, target)
                stats = parse_channel_page(page)
            except Blocked as e:
                failed += 1
                logger.error("%s: %s — пропускаем до следующего тика", url, e)
                continue
            except NotParsed as e:
                failed += 1
                logger.error("%s: %s. Сними страницу через --save-html и обнови парсер", url, e)
                continue
            except httpx.HTTPError as e:
                failed += 1
                logger.error("%s: запрос не удался: %s", url, type(e).__name__)
                continue

            row = stats_row(ch["account_id"], url, stats, datetime.now(timezone.utc).isoformat())
            if dry_run:
                logger.info("[dry-run] %s: %s (не пишем в БД)", url, row)
                ok += 1
                continue
            try:
                async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as db:
                    resp = await db.post(
                        f"{cfg.supabase_url}/rest/v1/vyud_dzen_channel_stats",
                        headers=_service_headers(cfg),
                        json=row,
                    )
                resp.raise_for_status()
            except httpx.HTTPError as e:
                failed += 1
                logger.error("%s: запись в БД не удалась: %s", url, e)
                continue
            ok += 1
            logger.info("%s: subscribers=%s views=%s (%s) — записано",
                        url, row["subscribers"], row["views"], row["source"])

    logger.info("Сбор завершён: %d ok, %d failed из %d каналов", ok, failed, len(channels))
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    parser = argparse.ArgumentParser(prog="collectors.dzen_stats", description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="собрать и напечатать, в БД не писать")
    parser.add_argument("--save-html", metavar="DIR", help="сохранить скачанные страницы каналов в DIR")
    args = parser.parse_args(argv)
    return asyncio.run(run_collect(dry_run=args.dry_run, save_html=args.save_html))
