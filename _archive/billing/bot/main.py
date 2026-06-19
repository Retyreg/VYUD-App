"""
VYUD Publisher — Telegram sales bot (v3.0).

Funnel:  /start -> lead magnet (7 free posts) -> paywall -> Stars payment -> unlock.

Run as systemd service `publisher-bot` (long polling). Reuses backend billing/limits
services and the shared Supabase DB. Payment effects are idempotent (DB-enforced).

Deps:  pip install aiogram>=3.4 httpx
Env (backend/.env or bot env):
    PUBLISHER_BOT_TOKEN   - bot token (same one billing uses for Stars)
    API_BASE             - backend base URL, e.g. http://localhost:8000
    SUPABASE_URL / SUPABASE_SERVICE_KEY  - for billing/limits imports
"""
from __future__ import annotations

import asyncio
import os

import httpx
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    PreCheckoutQuery,
)

# Backend services (same repo). Money logic lives in the DB; these are thin wrappers.
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
from services import billing, limits  # noqa: E402

BOT_TOKEN = os.environ["PUBLISHER_BOT_TOKEN"]
API_BASE = os.getenv("API_BASE", "http://localhost:8000")
LEAD_MAGNET_COUNT = 7

router = Router()


class Flow(StatesGroup):
    awaiting_topic = State()


# --- Keyboards ------------------------------------------------------------
def paywall_kb() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"⭐ Pro — {billing.PRODUCTS['sub_pro']['stars']}",
                              callback_data="buy:sub_pro")],
        [InlineKeyboardButton(text=f"⭐ Business — {billing.PRODUCTS['sub_business']['stars']}",
                              callback_data="buy:sub_business")],
        [InlineKeyboardButton(text=f"📅 Контент-план 30 постов — {billing.PRODUCTS['content_plan_30']['stars']} ⭐",
                              callback_data="buy:content_plan_30")],
        [InlineKeyboardButton(text=f"➕ 100 генераций — {billing.PRODUCTS['credits_text_100']['stars']} ⭐",
                              callback_data="buy:credits_text_100")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def start_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✍️ Сгенерировать 7 постов бесплатно",
                              callback_data="lead_magnet")]
    ])


# --- Lead magnet generation ----------------------------------------------
async def generate_posts(telegram_id: int, topic: str, count: int) -> list[str]:
    """Ask the backend AI endpoint for a small content plan. Free quota covers it."""
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"{API_BASE}/api/ai/content-plan",
            json={"telegram_id": telegram_id, "topic": topic, "count": count},
        )
    if r.status_code == 402:
        return []  # quota exhausted -> caller shows paywall
    r.raise_for_status()
    data = r.json()
    # Adapt to your content-plan response shape:
    return data.get("posts") or data.get("plan") or []


# --- Handlers -------------------------------------------------------------
@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Привет! Я <b>VYUD Publisher</b> — AI-генерация и автопостинг в Telegram и LinkedIn.\n\n"
        "Покажу на деле: пришли тему — и я сгенерирую <b>7 готовых постов бесплатно</b>.",
        parse_mode="HTML",
        reply_markup=start_kb(),
    )


@router.callback_query(F.data == "lead_magnet")
async def cb_lead_magnet(call: CallbackQuery, state: FSMContext):
    await state.set_state(Flow.awaiting_topic)
    await call.message.answer("О чём твой блог/бизнес? Напиши тему одним сообщением "
                              "(например: «онлайн-курсы по дизайну»).")
    await call.answer()


@router.message(Flow.awaiting_topic, F.text)
async def on_topic(message: Message, state: FSMContext):
    topic = message.text.strip()
    await state.clear()
    await message.answer("Генерирую 7 постов… ⏳")
    try:
        posts = await generate_posts(message.from_user.id, topic, LEAD_MAGNET_COUNT)
    except Exception:
        await message.answer("Упс, генерация временно недоступна. Попробуй ещё раз чуть позже.")
        return

    if not posts:
        await message.answer(
            "🎁 Бесплатные генерации на сегодня закончились.\n"
            "Оформи подписку или докупи генерации — и продолжим:",
            reply_markup=paywall_kb(),
        )
        return

    for i, post in enumerate(posts, 1):
        text = post if isinstance(post, str) else str(post.get("content", post))
        await message.answer(f"<b>Пост {i}</b>\n\n{text}", parse_mode="HTML")

    await message.answer(
        "Понравилось? 🚀 На платном тарифе — автопостинг по расписанию, "
        "все 11 AI-моделей, картинки и аналитика. Выбирай:",
        reply_markup=paywall_kb(),
    )


@router.callback_query(F.data.startswith("buy:"))
async def cb_buy(call: CallbackQuery):
    product_id = call.data.split(":", 1)[1]
    try:
        link = await billing.create_invoice_link(product_id)
    except Exception:
        await call.answer("Не удалось создать счёт, попробуй ещё раз", show_alert=True)
        return
    p = billing.PRODUCTS[product_id]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"Оплатить {p['stars']} ⭐", url=link)]
    ])
    await call.message.answer(f"<b>{p['title']}</b>\n{p['description']}",
                              parse_mode="HTML", reply_markup=kb)
    await call.answer()


@router.pre_checkout_query()
async def on_pre_checkout(pcq: PreCheckoutQuery):
    # Approve so Telegram charges the user. Must be within 10s.
    await pcq.answer(ok=True)


@router.message(F.successful_payment)
async def on_paid(message: Message):
    sp = message.successful_payment
    payment = {
        "invoice_payload": sp.invoice_payload,
        "telegram_payment_charge_id": sp.telegram_payment_charge_id,
        "total_amount": sp.total_amount,
        "is_recurring": getattr(sp, "is_recurring", False),
    }
    # Idempotent: a retried/duplicate update is a no-op in the DB.
    result = await billing.apply_successful_payment(message.from_user.id, payment)
    if result == "duplicate":
        return
    p = billing.PRODUCTS.get(sp.invoice_payload, {})
    if p.get("type") == "subscription":
        await message.answer(
            f"✅ Подписка <b>{p['title']}</b> активна! Открывай приложение: "
            "https://publisher.vyud.tech", parse_mode="HTML")
    else:
        await message.answer(
            f"✅ Оплачено! Начислено: <b>{p.get('title', 'кредиты')}</b>. "
            "Продолжай генерировать 🚀", parse_mode="HTML")


@router.message(Command("status"))
async def cmd_status(message: Message):
    u = await limits.usage_summary(message.from_user.id)
    text = u["resources"]["text_gen"]
    img = u["resources"]["image_gen"]

    def fmt(r):
        return "∞" if r["limit"] is None else f"{r['remaining']}/{r['limit']}"

    await message.answer(
        f"Тариф: <b>{u['tariff']}</b>\n"
        f"Кредиты: <b>{u['credits']}</b>\n"
        f"Текст в этом месяце: {fmt(text)}\n"
        f"Картинки: {fmt(img)}",
        parse_mode="HTML",
        reply_markup=paywall_kb(),
    )


@router.message(Command("buy"))
async def cmd_buy(message: Message):
    await message.answer("Выбери тариф или пакет:", reply_markup=paywall_kb())


async def main() -> None:
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
