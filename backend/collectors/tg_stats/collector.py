"""Сборщик статистики Telegram-каналов через MTProto (Telethon, user-аккаунт).

Зачем: Bot API не отдаёт просмотры постов, превью t.me/s/ кэшируется неделями,
а stats.GetBroadcastStats работает только от 500 подписчиков. Читающий
user-аккаунт (Дима — админ всех каналов) видит всё то же, что приложение.

Запускается systemd-таймером vyud-tg-stats раз в 6 часов (oneshot):

    cd backend && python -m collectors.tg_stats            # обычный сбор
    cd backend && python -m collectors.tg_stats --dry-run  # печать без записи
    cd backend && python -m collectors.tg_stats --login    # первичный логин (интерактивно)

Только чтение из Telegram: GetFullChannelRequest -> participants_count,
iter_messages(limit=TG_STATS_POST_LIMIT) -> id/date/views/forwards/replies/reactions.
Пишет в Supabase (tg_channel_snapshots, tg_post_stats) сервис-ключом через
PostgREST — тот же паттерн, что reels_worker.

Защита от бана: не больше 1 запроса в секунду (пауза между каналами и между
страницами истории), FloodWaitError -> sleep на указанное время и переход
к следующему каналу, без повторов в цикле.

Env (backend/.env + /etc/vyud/tg-stats/tg-stats.env, см. docs/tg-stats-collector.md):
    TG_API_ID, TG_API_HASH  — с my.telegram.org, только на VPS
    TG_STATS_SESSION        — путь к .session (default /etc/vyud/tg-stats/tg-stats.session)
    TG_STATS_CHANNELS       — список каналов через запятую (default: 7 каналов Димы)
    TG_STATS_POST_LIMIT     — сколько последних сообщений канала снимать (default 100)
    SUPABASE_URL, SUPABASE_SERVICE_KEY — как у остального backend

Коды выхода: 0 — успех (записан хотя бы один канал); 1 — настроено, но сбор
не удался (умершая сессия, все каналы с ошибками); 78 (EX_CONFIG) — не настроено
(нет TG_API_ID/TG_API_HASH или файла сессии). Ненулевой код -> Result=exit-code
у юнита -> алерт в scheduled_jobs_status, а не тихий «успех» без единой записи.
"""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from collectors.tg_stats.parse import message_row, normalize_channel, parse_channels

logger = logging.getLogger("tg_stats")

DEFAULT_CHANNELS = (
    "solo_ai_founder,vatyutov_ai,vyud_ai,vyud_en,bobovyud,ai_v_specovke,aistackca"
)
DEFAULT_SESSION = "/etc/vyud/tg-stats/tg-stats.session"
# ≤1 rps к Telegram: пауза между любыми последовательными запросами.
REQUEST_DELAY_SEC = 1.1
# FloodWait длиннее этого не пересиживаем в oneshot-юните — канал пропускается,
# добор случится следующим тиком таймера через 6 часов.
FLOOD_WAIT_MAX_SEC = 900
_DB_TIMEOUT = httpx.Timeout(20.0, connect=10.0)
# sysexits.h EX_CONFIG: отличим «не настроено» от «сбор упал» (1) в журнале юнита.
EXIT_NOT_CONFIGURED = 78

# Ошибки Telethon, означающие «сессия мертва, нужен новый --login».
_DEAD_SESSION_ERRORS = (
    "AuthKeyUnregistered",
    "AuthKeyInvalid",
    "AuthKeyDuplicated",
    "SessionRevoked",
    "SessionExpired",
    "UserDeactivated",
)


@dataclass
class Config:
    api_id: int
    api_hash: str
    session_path: str
    channels: list[str]
    post_limit: int
    supabase_url: str
    supabase_key: str


class NotConfigured(Exception):
    """TG_API_ID/TG_API_HASH/сессии ещё нет — не ошибка, а «ждём первичную настройку»."""


def load_config(require_session: bool = True) -> Config:
    api_id = os.getenv("TG_API_ID")
    api_hash = os.getenv("TG_API_HASH")
    if not api_id or not api_hash:
        raise NotConfigured(
            "TG_API_ID/TG_API_HASH не заданы. Первичная настройка: docs/tg-stats-collector.md"
        )
    session_path = os.getenv("TG_STATS_SESSION", DEFAULT_SESSION)
    if require_session and not os.path.exists(session_path):
        raise NotConfigured(
            f"Файл сессии {session_path} не найден. Выполни первый логин: "
            "python -m collectors.tg_stats --login (docs/tg-stats-collector.md)"
        )
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_KEY")
    if not supabase_url or not supabase_key:
        raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_KEY are required")
    return Config(
        api_id=int(api_id),
        api_hash=api_hash,
        session_path=session_path,
        channels=parse_channels(os.getenv("TG_STATS_CHANNELS"), DEFAULT_CHANNELS),
        post_limit=int(os.getenv("TG_STATS_POST_LIMIT", "100")),
        supabase_url=supabase_url.rstrip("/"),
        supabase_key=supabase_key,
    )


def _service_headers(cfg: Config) -> dict:
    return {
        "apikey": cfg.supabase_key,
        "Authorization": f"Bearer {cfg.supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
    }


async def _store_channel(cfg: Config, snapshot: dict, post_rows: list[dict]) -> None:
    async with httpx.AsyncClient(timeout=_DB_TIMEOUT) as client:
        resp = await client.post(
            f"{cfg.supabase_url}/rest/v1/tg_channel_snapshots",
            headers=_service_headers(cfg),
            json=snapshot,
        )
        resp.raise_for_status()
        if post_rows:
            # Последний замер за сутки: та же (channel, message_id, captured_on)
            # перезаписывается, а не дублируется.
            headers = {
                **_service_headers(cfg),
                "Prefer": "resolution=merge-duplicates,return=minimal",
            }
            resp = await client.post(
                f"{cfg.supabase_url}/rest/v1/tg_post_stats",
                headers=headers,
                params={"on_conflict": "channel,message_id,captured_on"},
                json=post_rows,
            )
            resp.raise_for_status()


async def _collect_channel(client, cfg: Config, channel: str) -> tuple[dict, list[dict]]:
    """Один канал: подписчики + метрики последних постов. Только чтение."""
    from telethon.tl.functions.channels import GetFullChannelRequest

    entity = await client.get_entity(channel)
    await asyncio.sleep(REQUEST_DELAY_SEC)
    full = await client(GetFullChannelRequest(entity))
    subscribers = int(full.full_chat.participants_count or 0)

    now = datetime.now(timezone.utc)
    captured_at = now.isoformat()
    captured_on = now.date().isoformat()

    rows: list[dict] = []
    seen = 0
    async for message in client.iter_messages(entity, limit=cfg.post_limit):
        row = message_row(channel, message, captured_at, captured_on)
        if row:
            rows.append(row)
        seen += 1
        # iter_messages ходит в API страницами по 100 — держим ≤1 rps и здесь.
        if seen % 100 == 0:
            await asyncio.sleep(REQUEST_DELAY_SEC)

    snapshot = {"channel": channel, "captured_at": captured_at, "subscribers": subscribers}
    return snapshot, rows


def _is_dead_session(exc: Exception) -> bool:
    name = type(exc).__name__
    return any(marker in name for marker in _DEAD_SESSION_ERRORS)


async def run_collect(dry_run: bool = False) -> int:
    cfg = load_config()
    from telethon import TelegramClient
    from telethon.errors import FloodWaitError

    client = TelegramClient(cfg.session_path, cfg.api_id, cfg.api_hash)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            logger.error(
                "Сессия %s не авторизована — нужен новый логин: "
                "python -m collectors.tg_stats --login", cfg.session_path,
            )
            return 1

        ok, failed, flood_hits = 0, 0, 0
        for channel in cfg.channels:
            try:
                snapshot, rows = await _collect_channel(client, cfg, channel)
            except FloodWaitError as e:
                # Без повторов: одну паузу пересиживаем и идём дальше,
                # пропущенный канал доберёт следующий тик таймера. FloodWait
                # обычно общий на метод для всего аккаунта, поэтому второй
                # подряд (или слишком длинный) — сигнал прекратить прогон
                # целиком, а не пересиживать час внутри oneshot-юнита.
                failed += 1
                flood_hits += 1
                if int(e.seconds) > FLOOD_WAIT_MAX_SEC or flood_hits >= 2:
                    logger.error(
                        "@%s: FloodWait %ss (hit #%d) — прекращаем прогон, "
                        "добор следующим тиком таймера", channel, e.seconds, flood_hits,
                    )
                    break
                logger.warning("@%s: FloodWait %ss — sleep и канал пропущен", channel, e.seconds)
                await asyncio.sleep(int(e.seconds))
                continue
            except Exception as e:  # noqa: BLE001 — один канал не валит остальные
                if _is_dead_session(e):
                    logger.error(
                        "Сессия умерла (%s) — нужен новый логин: "
                        "python -m collectors.tg_stats --login", type(e).__name__,
                    )
                    return 1
                failed += 1
                logger.error("@%s: сбор не удался: %s", channel, e)
                await asyncio.sleep(REQUEST_DELAY_SEC)
                continue

            try:
                if dry_run:
                    logger.info(
                        "[dry-run] @%s: subscribers=%s, posts=%d (не пишем в БД)",
                        channel, snapshot["subscribers"], len(rows),
                    )
                    for row in rows[:5]:
                        logger.info("[dry-run]   msg %s: views=%s fw=%s re=%s reactions=%s",
                                    row["message_id"], row["views"], row["forwards"],
                                    row["replies"], row["reactions"])
                else:
                    await _store_channel(cfg, snapshot, rows)
                    logger.info("@%s: subscribers=%s, posts=%d — записано",
                                channel, snapshot["subscribers"], len(rows))
            except Exception as e:  # noqa: BLE001 — сбой записи тоже не валит остальные
                failed += 1
                logger.error("@%s: запись в БД не удалась: %s", channel, e)
                await asyncio.sleep(REQUEST_DELAY_SEC)
                continue
            ok += 1
            await asyncio.sleep(REQUEST_DELAY_SEC)

        logger.info("Сбор завершён: %d ok, %d failed из %d каналов", ok, failed, len(cfg.channels))
        return 0 if ok else 1
    finally:
        await client.disconnect()


async def run_login() -> int:
    """Интерактивный первый логин: создаёт .session (код придёт в Telegram)."""
    cfg = load_config(require_session=False)
    from telethon import TelegramClient

    client = TelegramClient(cfg.session_path, cfg.api_id, cfg.api_hash)
    await client.start()  # спросит телефон и код в терминале
    me = await client.get_me()
    logger.info("Залогинен как %s (id=%s), сессия: %s", me.username or me.first_name, me.id, cfg.session_path)
    await client.disconnect()
    try:
        os.chmod(cfg.session_path, 0o600)
    except OSError:
        pass
    return 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    parser = argparse.ArgumentParser(prog="collectors.tg_stats", description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="собрать и напечатать, в БД не писать")
    parser.add_argument("--login", action="store_true", help="интерактивный первый логин (создаёт .session)")
    args = parser.parse_args(argv)

    try:
        if args.login:
            return asyncio.run(run_login())
        return asyncio.run(run_collect(dry_run=args.dry_run))
    except NotConfigured as e:
        # Не 0: таймер включён в проде, и «exit 0 без записей» неделями прятал
        # ненастроенный сборщик от scheduled_jobs_status и vyud_health.
        logger.error("Сборщик не настроен, ничего не собрано: %s", e)
        return EXIT_NOT_CONFIGURED
