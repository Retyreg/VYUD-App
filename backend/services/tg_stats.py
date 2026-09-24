"""Агрегация статистики Telegram-каналов из tg_channel_snapshots / tg_post_stats.

Чистые функции без I/O: роутер analytics отдаёт их результат по API
(/api/analytics/tg/*), юнит-тесты гоняют на фикстурах. Данные пишет сборщик
collectors/tg_stats (systemd-таймер vyud-tg-stats, раз в 6 часов).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


def parse_since(raw: Optional[str], default_days: int = 7) -> datetime:
    """'2026-09-17' / ISO-8601 -> aware datetime (UTC); default — default_days назад."""
    if raw:
        value = raw.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    from datetime import timedelta

    return datetime.now(timezone.utc) - timedelta(days=default_days)


def _ts(value: Any) -> datetime:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def latest_per_post(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Свежий замер каждого поста: из всех строк (channel, message_id) — с max captured_at."""
    best: Dict[Tuple[str, int], Dict[str, Any]] = {}
    for row in rows:
        key = (row["channel"], int(row["message_id"]))
        current = best.get(key)
        if current is None or _ts(row["captured_at"]) > _ts(current["captured_at"]):
            best[key] = row
    return sorted(best.values(), key=lambda r: str(r.get("posted_at") or ""), reverse=True)


def aggregate_channels(
    snapshots: List[Dict[str, Any]],
    post_rows: List[Dict[str, Any]],
    since: datetime,
) -> List[Dict[str, Any]]:
    """Сводка по каналам за период [since, now].

    Подписчики: первый и последний снапшот внутри периода (снапшоты до since
    в выборку не попадают — сборщик живёт с <=6-часовым шагом, поэтому «начало
    периода» = первый замер после since). Посты: считаются по свежему замеру
    каждого поста с posted_at >= since.
    """
    by_channel: Dict[str, Dict[str, Any]] = {}

    for snap in sorted(snapshots, key=lambda s: _ts(s["captured_at"])):
        if _ts(snap["captured_at"]) < since:
            continue
        ch = by_channel.setdefault(snap["channel"], _empty_channel(snap["channel"]))
        subs = int(snap["subscribers"])
        if ch["subscribers_start"] is None:
            ch["subscribers_start"] = subs
            ch["first_snapshot_at"] = snap["captured_at"]
        ch["subscribers_end"] = subs
        ch["last_snapshot_at"] = snap["captured_at"]

    for row in latest_per_post(post_rows):
        if row.get("posted_at") is None or _ts(row["posted_at"]) < since:
            continue
        ch = by_channel.setdefault(row["channel"], _empty_channel(row["channel"]))
        ch["posts_in_period"] += 1
        ch["views_sum"] += int(row.get("views") or 0)
        ch["forwards_sum"] += int(row.get("forwards") or 0)
        ch["reactions_sum"] += int(row.get("reactions") or 0)

    for ch in by_channel.values():
        if ch["subscribers_start"] is not None:
            ch["subscribers_delta"] = ch["subscribers_end"] - ch["subscribers_start"]

    return sorted(by_channel.values(), key=lambda c: c["channel"])


def _empty_channel(channel: str) -> Dict[str, Any]:
    return {
        "channel": channel,
        "subscribers_start": None,
        "subscribers_end": None,
        "subscribers_delta": None,
        "first_snapshot_at": None,
        "last_snapshot_at": None,
        "posts_in_period": 0,
        "views_sum": 0,
        "forwards_sum": 0,
        "reactions_sum": 0,
    }


def freshness(snapshots: List[Dict[str, Any]], max_age_hours: float = 24.0) -> Dict[str, Any]:
    """Жив ли сборщик: последний успешный замер по каждому каналу и в целом."""
    per_channel: Dict[str, str] = {}
    for snap in snapshots:
        ch = snap["channel"]
        if ch not in per_channel or _ts(snap["captured_at"]) > _ts(per_channel[ch]):
            per_channel[ch] = snap["captured_at"]

    if not per_channel:
        return {
            "ok": False,
            "last_capture_at": None,
            "hours_since": None,
            "stale": True,
            "channels": {},
            "warning": "Ни одного успешного сбора: сборщик не настроен или не запускался "
                       "(docs/tg-stats-collector.md)",
        }

    last = max(per_channel.values(), key=_ts)
    hours = (datetime.now(timezone.utc) - _ts(last)).total_seconds() / 3600
    result: Dict[str, Any] = {
        "ok": hours <= max_age_hours,
        "last_capture_at": last,
        "hours_since": round(hours, 1),
        "stale": hours > max_age_hours,
        "channels": dict(sorted(per_channel.items())),
    }
    if result["stale"]:
        result["warning"] = (
            f"Последний успешный сбор был {result['hours_since']} ч назад (> {max_age_hours:g} ч). "
            "Проверь таймер vyud-tg-stats и журнал: journalctl -u vyud-tg-stats"
        )
    return result
