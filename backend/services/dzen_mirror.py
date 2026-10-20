"""Кросспостинг Telegram → Дзен.

Дзен-аккаунт может «слушать» Telegram-аккаунты того же пользователя: список
их id лежит в `publisher_accounts.config.mirror_from_account_ids` дзен-аккаунта
(ставится через PUT /api/accounts/{id}/dzen-mirror). Когда пост в такой
Telegram-канал успешно вышел, шедулер зовёт mirror_to_dzen(), и тот создаёт
копию поста на платформе dzen со статусом scheduled и временем «сейчас» —
дальше её публикует обычный шедулер, то есть кладёт в RSS-ленту.

Почему копия, а не «тот же пост в двух местах»: у постов одна платформа и
один аккаунт, а у дзен-поста своя судьба — свой статус, свой dzen_meta, его
можно поправить или заархивировать, не трогая Telegram.

Идемпотентность — уникальный индекс (mirrored_from_post_id, account_id):
повторный вызов для того же поста получает 409 и ничего не создаёт.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional

from services.dzen_meta import POST_MAX_CHARS, DzenMetaError, char_count, normalize_dzen_meta

logger = logging.getLogger(__name__)

MIRROR_KEY = "mirror_from_account_ids"
# Платформы, с которых умеем копировать. Telegram — потому что его текст уже
# плоский (провайдер экранирует HTML), ровно как ждёт лента Дзена.
MIRROR_SOURCES = ("telegram",)


def mirror_sources(dzen_account: dict) -> list[str]:
    """Id аккаунтов, посты которых копируются в этот дзен-аккаунт."""
    ids = (dzen_account.get("config") or {}).get(MIRROR_KEY) or []
    return [str(i) for i in ids if i]


def build_mirror_post(source_post: dict, dzen_account: dict, now_iso: str) -> Optional[dict]:
    """Строка posts для копии в Дзен, или None, если копировать нечего/нельзя.

    Копия — всегда короткий пост (format=post): у Telegram-поста нет ни
    заголовка, ни обложки, которых требует статья. Длиннее 4000 знаков Дзен
    превратил бы пост в статью, а статье без заголовка нужен ручной труд —
    такой пост не копируем, а пишем об этом в журнал.
    """
    content = (source_post.get("content") or "").strip()
    if not content:
        return None
    meta = {"format": "post"}
    try:
        normalize_dzen_meta(meta, content, source_post.get("image_url"))
    except DzenMetaError as e:
        logger.warning(
            "Кросспостинг в Дзен: пост %s не скопирован (%s; длина %d, предел %d)",
            source_post.get("id"), e, char_count(content), POST_MAX_CHARS,
        )
        return None
    row: dict[str, Any] = {
        "content": content,
        "platform": "dzen",
        "account_id": dzen_account["id"],
        "user_id": source_post.get("user_id"),
        "status": "scheduled",
        "scheduled_at": now_iso,
        "dzen_meta": meta,
        "mirrored_from_post_id": str(source_post["id"]),
    }
    if source_post.get("image_url"):
        row["image_url"] = source_post["image_url"]
    return row


async def mirror_to_dzen(source_post: dict) -> int:
    """Скопировать вышедший Telegram-пост во все слушающие дзен-аккаунты.

    Возвращает число созданных копий. Никогда не бросает: исходный пост к
    этому моменту уже опубликован, и сбой кросспостинга не должен отправить
    его в ретрай.
    """
    import httpx

    if source_post.get("platform") not in MIRROR_SOURCES:
        return 0
    source_account = source_post.get("account_id")
    user_id = source_post.get("user_id")
    if not source_account or not user_id or not source_post.get("id"):
        return 0

    supabase_url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")
    headers = {
        "apikey": key or "",
        "Authorization": f"Bearer {key or ''}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
    }
    created = 0
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{supabase_url}/rest/v1/publisher_accounts",
                headers=headers,
                params={"user_id": f"eq.{user_id}", "platform": "eq.dzen", "select": "id,config"},
            )
            resp.raise_for_status()
            targets = [a for a in resp.json() if str(source_account) in mirror_sources(a)]
            now_iso = datetime.now(timezone.utc).isoformat()
            for account in targets:
                row = build_mirror_post(source_post, account, now_iso)
                if row is None:
                    continue
                ins = await client.post(f"{supabase_url}/rest/v1/posts", headers=headers, json=row)
                if ins.status_code == 409:
                    logger.info("Кросспостинг в Дзен: пост %s уже скопирован в %s", source_post["id"], account["id"])
                    continue
                ins.raise_for_status()
                created += 1
                logger.info("Кросспостинг в Дзен: пост %s → дзен-аккаунт %s", source_post["id"], account["id"])
    except Exception as e:  # noqa: BLE001 — см. докстринг
        logger.error("Кросспостинг в Дзен для поста %s не удался: %s", source_post.get("id"), e)
    return created
