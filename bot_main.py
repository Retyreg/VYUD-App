#!/usr/bin/env python3
"""VYUD Publisher Bot — Telegram Stars monetization bot for @VyudPublisherBot."""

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

# Product catalog
PRODUCTS = {
    "sub_pro": {
        "title": "Pro (500 ⭐/мес)",
        "description": "7 каналов, 500 текстов/мес, 30 картинок/мес, все 11 LLM",
        "stars": 500,
        "is_subscription": True,
    },
    "sub_business": {
        "title": "Business (1500 ⭐/мес)",
        "description": "20 каналов, безлимит текстов, 150 картинок/мес, все 11 LLM",
        "stars": 1500,
        "is_subscription": True,
    },
    "pack_plan_30": {
        "title": "Контент-план на месяц (200 ⭐)",
        "description": "+30 генераций контент-плана/постов со всеми моделями",
LEAD_MAGNET_GRANTED = "lead_magnet_granted"


async def get_user_profile(telegram_id: int) -> dict | None:
    """Get user profile by telegram_id."""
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
    builder.button(text="💎 Pro — 500 ⭐/мес", callback_data="buy:sub_pro")
    builder.button(text="🚀 Business — 1500 ⭐/мес", callback_data="buy:sub_business")
    builder.button(text="📅 Контент-план на месяц — 200 ⭐", callback_data="buy:pack_plan_30")
    builder.button(text="📝 +100 AI-текстов — 120 ⭐", callback_data="buy:credits_text_100")
    builder.button(text="🖼 +50 AI-картинок — 250 ⭐", callback_data="buy:credits_img_50")
    builder.button(text="◀️ Назад", callback_data="main_menu")
    builder.adjust(1)
    return builder.as_markup()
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
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    args = message.text.split(maxsplit=1)
    deep_link_code = args[1] if len(args) > 1 else None
    
    telegram_id = message.from_user.id
    username = message.from_user.username
    
    if deep_link_code and deep_link_code.startswith(link_):
        async with httpx.AsyncClient(base_url=f{SUPABASE_URL}/rest/v1, headers=API_HEADERS, timeout=10) as client:
            resp = await client.get(
                /users,
                params={link_code: feq.{deep_link_code}, select: id},
            )
            resp.raise_for_status()
            rows = resp.json()
            if rows:
                user_id = rows[0][id]
                await client.post(
                    /telegram_links,
                    params={on_conflict: telegram
