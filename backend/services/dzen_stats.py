"""Сводка по каналам Дзена из vyud_dzen_channel_stats — чистые функции без I/O.

Данные пишет collectors/dzen_stats (таймер vyud-dzen-stats, раз в 3 часа),
отдаёт роутер analytics (/api/analytics/dzen/channels).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# Таймер ходит раз в 3 часа; сутки без замера — значит, что-то сломалось
# (капча, сменилась разметка), а не «ещё не дошла очередь».
STALE_AFTER_HOURS = 24.0


def _ts(value: Any) -> datetime:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _delta(start: Optional[int], end: Optional[int]) -> Optional[int]:
    if start is None or end is None:
        return None
    return end - start


def aggregate(
    accounts: List[Dict[str, Any]],
    rows: List[Dict[str, Any]],
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """По каждому Дзен-аккаунту: первый и последний замер периода и разница.

    ``rows`` — замеры за период (account_id, captured_at, subscribers, views,
    publications_seen, source). Аккаунт без замеров тоже попадает в ответ —
    с пустыми числами и предупреждением, чтобы «сборщик молчит» было видно.
    """
    now = now or datetime.now(timezone.utc)
    by_account: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        by_account.setdefault(str(row["account_id"]), []).append(row)

    result = []
    for acc in accounts:
        acc_rows = sorted(by_account.get(str(acc["id"]), []), key=lambda r: _ts(r["captured_at"]))
        item: Dict[str, Any] = {
            "account_id": acc["id"],
            "name": acc.get("name"),
            "channel_url": (acc.get("config") or {}).get("channel_url"),
            "subscribers_start": None,
            "subscribers_end": None,
            "subscribers_delta": None,
            "views_start": None,
            "views_end": None,
            "views_delta": None,
            "publications_seen": None,
            "last_capture_at": None,
            "source": None,
            "stale": True,
            # Ряд замеров за период — для графика в интерфейсе.
            "points": [
                {
                    "captured_at": r["captured_at"],
                    "subscribers": r.get("subscribers"),
                    "views": r.get("views"),
                }
                for r in acc_rows
            ],
        }
        if acc_rows:
            first, last = acc_rows[0], acc_rows[-1]
            hours = (now - _ts(last["captured_at"])).total_seconds() / 3600
            item.update(
                subscribers_start=first.get("subscribers"),
                subscribers_end=last.get("subscribers"),
                subscribers_delta=_delta(first.get("subscribers"), last.get("subscribers")),
                views_start=first.get("views"),
                views_end=last.get("views"),
                # Просмотры — сумма по видимым на странице карточкам, а не по
                # всему каналу: когда старые публикации уезжают из выдачи,
                # разница может быть и отрицательной. Смотреть как тренд.
                views_delta=_delta(first.get("views"), last.get("views")),
                publications_seen=last.get("publications_seen"),
                last_capture_at=last["captured_at"],
                source=last.get("source"),
                stale=hours > STALE_AFTER_HOURS,
            )
        if item["stale"]:
            item["warning"] = (
                "Нет свежих замеров больше суток: проверь таймер vyud-dzen-stats и журнал "
                "(journalctl -u vyud-dzen-stats), docs/dzen-integration.md"
            )
        result.append(item)
    return result
