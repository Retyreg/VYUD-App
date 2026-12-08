#!/usr/bin/env python3
"""VYUD Publisher Bot - Telegram Stars monetization bot for @VyudPublisherBot."""

import asyncio
import logging
import os
from datetime import datetime, timezone

from aiogram import Bot, Dispatcher, F, Router, types
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

import httpx

load_dotenv()

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "https://publisher.vyud.tech")

API_HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()

PRODUCTS = {
    "sub_pro": {
        "title": "Expert / Pro (500 ⭐/мес)",
        "description": "5 каналов, 300 AI-постов/мес, безлимит контент-планов, все 400+ моделей",
        "stars": 500,
        "is_subscription": True,
    },
    "sub_business": {
        "title": "Business (1500 ⭐/мес)",
        "description": "20 каналов, безлимит текстов, 150 картинок/мес, все 400+ моделей",
        "stars": 1500,
        "is_subscription": True,
    },
    "pack_plan_30": {
        "title": "Quick Start Pack — контент-план на месяц + 30 AI-постов (200 ⭐)",
        "description": "30 AI-постов + 3 контент-плана, все модели",
        "stars": 200,
        "is_subscription": False,
    },
    "credits_text_100": {
        "title": "+100 AI-текстов (120 ⭐)",
        "description": "100 генераций текстов/планов любой модели",
        "stars": 120,
        "is_subscription": False,
    },
    "credits_img_50": {
        "title": "+50 AI-картинок (250 ⭐)",
        "description": "50 генераций картинок (FLUX/Gemini)",
        "stars": 250,
        "is_subscription": False,
    },
}

async def get_user_profile(telegram_id: int) -> dict | None:
    async with httpx.AsyncClient(base_url=f"{SUPABASE_URL}/rest/v1", headers=API_HEADERS, timeout=10) as client:
        resp = await client.get(
            "/telegram_links",
            params={"telegram_id": f"eq.{telegram_id}", "select": "user_id"},
        )
        resp.raise_for_status()
        rows = resp.json()
        if not rows:
            return None
        user_id = rows[0]["user_id"]
        resp = await client.get(
            "/users",
            params={"id": f"eq.{user_id}", "select": "id,tier,extra_text_credits,extra_image_credits,lead_magnet_claimed"},
        )
        resp.raise_for_status()
        rows = resp.json()
        if not rows:
            return None
        return rows[0]

async def grant_lead_magnet(user_id: str) -> bool:
    async with httpx.AsyncClient(base_url=f"{SUPABASE_URL}/rest/v1", headers=API_HEADERS, timeout=10) as client:
        resp = await client.get("/users", params={"id": f"eq.{user_id}", "select": "lead_magnet_claimed"})
        resp.raise_for_status()
        rows = resp.json()
        if rows and rows[0].get("lead_magnet_claimed"):
            return False
        resp = await client.patch(
            "/users",
            params={"id": f"eq.{user_id}"},
            json={"lead_magnet_claimed": True, "extra_text_credits": 7},
        )
        resp.raise_for_status()
        return True

async def create_invoice_link(user_id: str, product_id: str, telegram_id: int) -> str:
    async with httpx.AsyncClient(base_url=PUBLIC_BASE_URL, timeout=20) as client:
        resp = await client.post(
            "/api/billing/invoice",
            headers={"Authorization": f"Bearer {SERVICE_KEY}", "Content-Type": "application/json"},
            json={"product_id": product_id},
        )
        resp.raise_for_status()
        return resp.json()["invoice_link"]

def main_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✨ Сгенерировать пост / план", callback_data="generate")
    builder.button(text="💎 Тарифы и Кредиты (Stars)", callback_data="pricing")
    builder.button(text="📊 Мой баланс и подписка", callback_data="balance")
    builder.button(text="🔗 Веб-кабинет publisher.vyud.tech", url=PUBLIC_BASE_URL)
    builder.adjust(1)
    return builder.as_markup()

def pricing_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="💎 Expert / Pro — 500 ⭐/мес", callback_data="buy:sub_pro")
    builder.button(text="🚀 Business — 1500 ⭐/мес", callback_data="buy:sub_business")
    builder.button(text="📅 Контент-план на месяц + 30 AI-постов — 200 ⭐", callback_data="buy:pack_plan_30")
    builder.button(text="📝 +100 AI-текстов — 120 ⭐", callback_data="buy:credits_text_100")
    builder.button(text="🖼 +50 AI-картинок — 250 ⭐", callback_data="buy:credits_img_50")
    builder.button(text="◀️ Назад", callback_data="main_menu")
    builder.adjust(1)
    return builder.as_markup()

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    args = message.text.split(maxsplit=1)
    deep_link_code = args[1] if len(args) > 1 else None
    
    telegram_id = message.from_user.id
    username = message.from_user.username
    
    if deep_link_code and deep_link_code.startswith("link_"):
        async with httpx.AsyncClient(base_url=f"{SUPABASE_URL}/rest/v1", headers=API_HEADERS, timeout=10) as client:
            resp = await client.get(
                "/users",
                params={"link_code": f"eq.{deep_link_code}", "select": "id"},
            )
            resp.raise_for_status()
            rows = resp.json()
            if rows:
                user_id = rows[0]["id"]
                await client.post(
                    "/telegram_links",
                    params={"on_conflict": "telegram_id"},
                    headers={**API_HEADERS, "Prefer": "resolution=merge-duplicates"},
                    json={"telegram_id": telegram_id, "user_id": user_id, "username": username},
                )
                await client.patch(
                    "/users",
                    params={"id": f"eq.{user_id}"},
                    json={"link_code": None},
                )
                await message.answer(
                    "✅ Аккаунт успешно привязан к @VyudPublisherBot!\n"
                    "Теперь вы можете покупать тарифы и кредиты прямо здесь.",
                    reply_markup=main_keyboard(),
                )
            else:
                await message.answer("❌ Неверная или устаревшая ссылка для привязки.")
            return
    
    profile = await get_user_profile(telegram_id)
    
    if profile is None:
        await message.answer(
            "👋 Привет! Я бот VYUD Publisher для покупки тарифов и кредитов через Telegram Stars.\n\n"
            "Чтобы пользоваться ботом, нужно привязать ваш аккаунт с publisher.vyud.tech.\n"
            "Откройте веб-кабинет → Настройки → Connect Telegram и следуйте инструкции.",
            reply_markup=main_keyboard(),
        )
        return
    
    if not profile.get("lead_magnet_claimed"):
        user_id = profile["id"]
        granted = await grant_lead_magnet(user_id)
        if granted:
            await message.answer("🎁 <b>Лид-магнит получен!</b> +7 бесплатных генераций текстов активированы.", parse_mode="HTML")
    
    tier = profile.get("tier", "free")
    extra_text = profile.get("extra_text_credits", 0)
    extra_image = profile.get("extra_image_credits", 0)
    
    tier_names = {"free": "Free", "pro": "Pro", "business": "Business"}
    
    await message.answer(
        f"👋 <b>VYUD Publisher Bot</b>\n\n"
        f"Ваш тариф: <b>{tier_names.get(tier, tier)}</b>\n"
        f"📝 Доп. текстов: <b>{extra_text}</b>\n"
        f"🖼 Доп. картинок: <b>{extra_image}</b>\n\n"
        f"Выберите действие:",
        reply_markup=main_keyboard(),
        parse_mode="HTML",
    )

@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "👋 <b>VYUD Publisher Bot</b>\n\nВыберите действие:",
        reply_markup=main_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()

@router.callback_query(F.data == "pricing")
async def cb_pricing(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "💎 <b>Тарифы и пакеты (оплата Telegram Stars)</b>\n\n"
        "Выберите продукт для покупки:",
        reply_markup=pricing_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()

@router.callback_query(F.data == "balance")
async def cb_balance(callback: types.CallbackQuery):
    telegram_id = callback.from_user.id
    profile = await get_user_profile(telegram_id)
    
    if not profile:
        await callback.answer("Аккаунт не привязан", show_alert=True)
        return
    
    tier = profile.get("tier", "free")
    extra_text = profile.get("extra_text_credits", 0)
    extra_image = profile.get("extra_image_credits", 0)
    
    tier_names = {"free": "Free", "pro": "Pro", "business": "Business"}
    
    async with httpx.AsyncClient(base_url=f"{SUPABASE_URL}/rest/v1", headers=API_HEADERS, timeout=10) as client:
        resp = await client.get(
            "/subscriptions",
            params={
                "user_id": f"eq.{profile['id']}",
                "status": "eq.active",
                "order": "created_at.desc",
                "limit": "1",
                "select": "tier,current_period_end,auto_renew",
            },
        )
        sub_rows = resp.json()
    
    sub_info = ""
    if sub_rows:
        sub = sub_rows[0]
        end = sub["current_period_end"]
        renew = "🔄 Автопродление" if sub["auto_renew"] else "❌ Без автопродления"
        sub_info = f"\nПодписка до: <b>{end[:10]}</b> ({renew})"
    
    await callback.message.edit_text(
        f"📊 <b>Мой баланс</b>\n\n"
        f"Тариф: <b>{tier_names.get(tier, tier)}</b>{sub_info}\n"
        f"📝 Доп. текстов: <b>{extra_text}</b>\n"
        f"🖼 Доп. картинок: <b>{extra_image}</b>\n\n"
        f"Лимиты тарифа обновляются каждый месяц.",
        reply_markup=main_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()

@router.callback_query(F.data.startswith("buy:"))
async def cb_buy(callback: types.CallbackQuery):
    product_id = callback.data.split(":", 1)[1]
    product = PRODUCTS.get(product_id)
    
    if not product:
        await callback.answer("Товар не найден", show_alert=True)
        return
    
    telegram_id = callback.from_user.id
    profile = await get_user_profile(telegram_id)
    
    if not profile:
        await callback.answer("Сначала привяжите аккаунт в веб-кабинете", show_alert=True)
        return
    
    try:
        invoice_link = await create_invoice_link(profile["id"], product_id, telegram_id)
        
        builder = InlineKeyboardBuilder()
        builder.button(text=f"💳 Оплатить {product['stars']} ⭐", url=invoice_link)
        builder.button(text="◀️ Назад", callback_data="pricing")
        builder.adjust(1)
        
        await callback.message.edit_text(
            f"💳 <b>{product['title']}</b>\n\n"
            f"{product['description']}\n\n"
            f"Нажмите кнопку ниже для оплаты через Telegram Stars:",
            reply_markup=builder.as_markup(),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error("Failed to create invoice: %s", e)
        await callback.answer("Ошибка создания инвойса", show_alert=True)
    await callback.answer()

@router.pre_checkout_query()
async def process_pre_checkout(query: PreCheckoutQuery):
    payload = query.invoice_payload
    if not payload.startswith("prod:"):
        await query.answer(ok=False, error_message="Неверный товар")
        return
    
    product_id = payload.split(":", 1)[1]
    if product_id not in PRODUCTS:
        await query.answer(ok=False, error_message="Товар недоступен")
        return
    
    await query.answer(ok=True)

@router.message(F.successful_payment)
async def process_successful_payment(message: Message):
    payment = message.successful_payment
    payload = message.invoice_payload
    
    if not payload.startswith("prod:"):
        return
    
    product_id = payload.split(":", 1)[1]
    product = PRODUCTS.get(product_id)
    
    if not product:
        return
    
    tier_names = {"free": "Free", "pro": "Pro", "business": "Business"}
    
    if product["is_subscription"]:
        tier = "pro" if product_id == "sub_pro" else "business"
        await message.answer(
            f"✅ <b>Подписка {product['title']} активирована!</b>\n\n"
            f"Теперь у вас тариф <b>{tier_names[tier]}</b>.\n"
            f"Лимиты обновлены, автопродление включено.",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            f"✅ <b>Покупка получена: {product['title']}</b>\n\n"
            f"Кредиты зачислены на баланс.",
            parse_mode="HTML",
        )

async def main():
    # The Telegram webhook for @VyudPublisherBot is owned by publisher-api
    # (/api/telegram/webhook, registered in main.py lifespan). Running aiogram
    # polling here conflicts with the active webhook (TelegramConflictError
    # loop that previously killed this service), so this process now only
    # ensures the webhook is registered and stays alive as a standby. All
    # commands and payments are handled by the API webhook handler.
    info = await bot.get_webhook_info()
    if not info.url:
        webhook_secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
        public_base_url = os.environ.get("PUBLIC_BASE_URL", "https://publisher.vyud.tech")
        if webhook_secret:
            url = f"{public_base_url.rstrip('/')}/api/telegram/webhook"
            try:
                await bot.set_webhook(
                    url=url,
                    secret_token=webhook_secret,
                    allowed_updates=["message", "callback_query", "pre_checkout_query"],
                )
                logger.info("Webhook restored to %s", url)
            except Exception as e:
                logger.error("Failed to set webhook: %s", e)
        else:
            logger.warning("TELEGRAM_WEBHOOK_SECRET not set — webhook not registered")
    else:
        logger.info("Webhook already active at %s — updates handled by publisher-api", info.url)

    logger.info("Bot standby started (polling disabled to avoid webhook conflict)")
    while True:
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(main())
