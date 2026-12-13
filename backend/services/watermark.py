"""Водяной знак бесплатного тарифа для публикуемых постов.

Бесплатному пользователю (нет активной подписки pro/business и нет купленных
пак-кредитов) в конец публикуемого текста добавляется пустая строка и строка
«🤖 created with VYUD Publisher → publisher.vyud.tech». Платные тарифы выходят
без метки.

Как биллинг понимает «бесплатный» (см. services/billing.py и миграцию 002):
  * подписки sub_pro / sub_business — grant_subscription() создаёт активную
    строку в `subscriptions` и тем же RPC синхронно выставляет users.tier
    ('pro' | 'business'); cancel_subscription() возвращает users.tier = 'free'.
    То есть users.tier и есть флаг активной подписки (на нём же строит
    платность services/limits.py);
  * паки (pack_plan_30 «Quick Start Pack», packs кредитов) — это НЕ тир:
    покупка кладёт платные кредиты на строку users (extra_text_credits /
    extra_plan_credits / extra_image_credits) — см. BillingService._add_credits
    и web_billing.grant_product. Приветственные кредиты (WELCOME_CREDITS)
    живут в отдельном ledger credit_balances и «платными» не считаются.

Вызов встроен в ЕДИНЫЙ путь публикации — services.scheduler._publish_post
(через него идут и шедулер, и «опубликовать сейчас» из routers/posts.py),
поэтому в каждом провайдере ничего дублировать не нужно.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger(__name__)

# Текст метки: добавляется отдельной строкой после пустой строки.
WATERMARK_LINE = "🤖 created with VYUD Publisher → publisher.vyud.tech"

# Платные тиры users.tier (миграция 002: check (tier in ('free','pro','business'))).
PAID_TIERS = frozenset({"pro", "business"})

# Платные кредиты пак-покупок на строке users — признак купленного пака.
PACK_CREDIT_FIELDS = ("extra_text_credits", "extra_plan_credits", "extra_image_credits")

# Платформы, в чей ТЕКСТОВЫЙ пост добавляется метка. Instagram исключён
# (медиа-платформа — подпись там не читается), blog — собственная площадка
# проекта, ok — вне списка.
WATERMARK_PLATFORMS = frozenset({"telegram", "linkedin", "vk", "x", "dzen"})


def has_watermark(content: str) -> bool:
    """True, если метка уже в тексте (например, пост сохранён с ней до ретрая)."""
    return bool(content) and WATERMARK_LINE in content


async def _fetch_user_billing_row(user_id: str) -> Optional[Dict[str, Any]]:
    """Строка users с биллинг-полями или None, если пользователя нет/не прочесть.

    Отдельная функция — её подменяют в тестах, чтобы не ходить по сети.
    """
    supabase_url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not key:
        logger.warning(
            "Водяной знак: SUPABASE_URL/ключ не заданы — тариф пользователя %s не прочитать", user_id
        )
        return None
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                f"{supabase_url.rstrip('/')}/rest/v1/users",
                headers=headers,
                params={
                    "id": f"eq.{user_id}",
                    "select": "tier,extra_text_credits,extra_plan_credits,extra_image_credits",
                    "limit": "1",
                },
            )
            resp.raise_for_status()
            rows = resp.json()
    except Exception as e:  # noqa: BLE001 — сбой биллинга не должен ронять публикацию
        logger.warning("Водяной знак: не удалось прочитать тариф пользователя %s: %s", user_id, e)
        return None
    return rows[0] if rows else None


def _row_is_paid(row: Dict[str, Any]) -> bool:
    """Платный ли пользователь по строке users (см. services/billing.py):

    * подписка — users.tier в ('pro', 'business'): grant_subscription() ставит
      этот тир вместе с активной строкой в `subscriptions`, cancel_subscription()
      возвращает 'free' (миграция 002);
    * купленный пак — платные кредиты extra_text/plan/image_credits на строке
      users, их кладут BillingService._add_credits и web_billing.grant_product.
      Приветственные кредиты (ledger credit_balances) платными не считаются.
    """
    if (row.get("tier") or "").strip().lower() in PAID_TIERS:
        return True
    return any(int(row.get(field) or 0) > 0 for field in PACK_CREDIT_FIELDS)


async def _is_paid_user(user_id: Optional[str]) -> bool:
    """True, только когда платность ДОКАЗАНА по строке users.

    Нет пользователя / сбой чтения → False («платность не доказана»); сама
    метка в этом случае тоже не ставится — см. _apply_watermark: на сбой
    биллинга отвечаем отказом от метки, а не меткой.
    """
    if not user_id:
        return False
    row = await _fetch_user_billing_row(user_id)
    return row is not None and _row_is_paid(row)


async def _apply_watermark(user_id: Optional[str], content: str) -> str:
    """Добавить метку бесплатного тарифа в конец текста.

    Бесплатному пользователю (tier 'free' и ни одного купленного пака)
    добавляются пустая строка и строка WATERMARK_LINE. Платному
    (подписка pro/business или купленный пак) текст уходит без изменений.

    Идемпотентно: текст, где метка уже есть, возвращается как есть —
    повторная публикация того же поста (ретрай) метку не дублирует.

    Если строку users прочесть не удалось (Supabase недоступен, пользователя
    нет) метка НЕ ставится: ошибочно проставленная метка под платным постом —
    видимый пользователю ущерб, который ретрай уже не исправит, а у
    бесплатного поста метка встанет при следующей публикации.
    """
    if not content or has_watermark(content):
        return content
    if not user_id:
        # Пост без владельца (легаси-строки с null user_id): тариф не
        # определить — метку не ставим, чтобы не ометкать неизвестный текст.
        return content
    row = await _fetch_user_billing_row(user_id)
    if row is None or _row_is_paid(row):
        return content
    # Пустая строка + строка метки: хвостовые переводы строк схлопываем,
    # чтобы между текстом и меткой всегда была ровно одна пустая строка.
    return f"{content.rstrip()}\n\n{WATERMARK_LINE}"
