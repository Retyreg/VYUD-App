"""Telegram Stars (XTR) payments for VYUD.

Thin async wrapper over the Bot API plus an update handler that turns a paid
Stars invoice into credits in Supabase. No bot framework required — this runs
off the existing FastAPI process via a webhook (see routes_credits.py).

Payment flow (one-time credit packs):
  1. /buy  -> show the 3 packages as buttons
  2. button -> send_invoice(currency="XTR", no subscription_period)
  3. Telegram -> pre_checkout_query  -> we answer ok=True within 10s
  4. Telegram -> message.successful_payment -> we credit the balance (idempotent)

Account linking:
  The web app issues a one-time token (POST /api/credits/link-token) and opens
  https://t.me/<bot>?start=<token>. The bot's /start <token> binds telegram_id
  to the Supabase user. Purchases require a linked account.

Language: every update resolves the user's language first — stored preference
(bot_user_lang, switchable via /lang) wins, otherwise the Telegram
`language_code` decides (en* → EN, everything else → RU) and is persisted.
Admin /refund replies stay English on purpose (operator-facing; see
tests/test_admin_refund.py).
"""

from __future__ import annotations

import logging
import os
import httpx

from .bot_i18n import DEFAULT_LANG, norm, tr
from .credits_config import PACKAGES, package_or_none, WELCOME_CREDITS
from .credits import CreditsService
from .bot_lead import (
    welcome,
    _help,
    _demo,
    _kb,
    _start_flow,
    _menu_keyboard,
    handle_callback,
    handle_message_text,
    handle_voice,
    lang_menu,
    resolve_user_lang,
    webinar_register,
    WEBINAR_START_PAYLOAD,
    WEB_URL,
)

logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"


class TelegramStars:
    def __init__(self, credits: CreditsService):
        self.credits = credits
        self._client = httpx.AsyncClient(base_url=API, timeout=20)

    async def close(self) -> None:
        await self._client.aclose()

    # ---- Bot API primitives -------------------------------------------------

    async def _call(self, method: str, **payload) -> dict:
        r = await self._client.post(f"/{method}", json=payload)
        r.raise_for_status()
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method} failed: {data}")
        return data.get("result", {})

    async def send_message(self, chat_id: int, text: str, reply_markup: dict | None = None) -> dict:
        payload: dict = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return await self._call("sendMessage", **payload)

    async def answer_pre_checkout(self, query_id: str, ok: bool, error_message: str | None = None) -> dict:
        payload: dict = {"pre_checkout_query_id": query_id, "ok": ok}
        if not ok and error_message:
            payload["error_message"] = error_message
        return await self._call("answerPreCheckoutQuery", **payload)

    async def set_webhook(self, base_url: str, secret: str) -> dict:
        """Register this bot's webhook with Telegram.

        Idempotent: Telegram overwrites any previous registration, so it is
        safe to call on every startup. Called from the app lifespan so a token
        rotation or redeploy never silently leaves the bot unreachable (which
        is exactly what happened once — a revoked token meant getMe returned
        401 and no updates were delivered).
        """
        url = f"{base_url.rstrip('/')}/api/telegram/webhook"
        return await self._call(
            "setWebhook",
            url=url,
            secret_token=secret,
            allowed_updates=["message", "callback_query", "pre_checkout_query"],
        )

    async def send_invoice(self, chat_id: int, package_id: str) -> dict:
        pkg = package_or_none(package_id)
        if not pkg:
            raise ValueError(f"unknown package {package_id}")
        # currency XTR => Stars. provider_token MUST be empty for Stars.
        # payload carries the package id back to us in successful_payment.
        return await self._call(
            "sendInvoice",
            chat_id=chat_id,
            title=f"VYUD — {pkg.title}",
            description=pkg.description,
            payload=f"pkg:{pkg.id}",
            provider_token="",
            currency="XTR",
            prices=[{"label": f"{pkg.credits} credits", "amount": pkg.stars}],
        )

    async def refund(self, telegram_id: int, charge_id: str) -> int | None:
        """Refund a Stars payment (admin action) and reverse the credits.

        Returns the buyer's new balance after reversal, or None when
        reverse_purchase found nothing to reverse (already refunded / unknown
        charge) — i.e. an idempotent no-op. Telegram's refundStarPayment is
        called first; reverse_purchase remains the idempotency authority.
        """
        await self._call(
            "refundStarPayment",
            user_id=telegram_id,
            telegram_payment_charge_id=charge_id,
        )
        return await self.credits.mark_refunded(charge_id)

    # ---- UI -----------------------------------------------------------------

    def _packages_keyboard(self) -> dict:
        rows = [
            [{"text": f"{p.title} — {p.credits} credits · {p.stars} ⭐",
              "callback_data": f"buy:{p.id}"}]
            for p in PACKAGES.values()
        ]
        return {"inline_keyboard": rows}

    # ---- Update dispatch ----------------------------------------------------

    async def handle_update(self, update: dict) -> None:
        if "pre_checkout_query" in update:
            await self._on_pre_checkout(update["pre_checkout_query"])
        elif "callback_query" in update:
            await self._on_callback(update["callback_query"])
        elif "message" in update:
            await self._on_message(update["message"])

    async def _on_message(self, message: dict) -> None:
        chat_id = message["chat"]["id"]
        from_id = message["from"]["id"]
        username = message["from"].get("username")
        # 🌐 Language first: stored preference wins, otherwise the Telegram
        # language_code decides (en* → EN, rest → RU) and gets persisted.
        lang = norm(await resolve_user_lang(from_id, message["from"].get("language_code")))

        if "successful_payment" in message:
            await self._on_successful_payment(from_id, message["successful_payment"], lang)
            return

        # Lead-magnet flows first: voice notes inside an active idea session.
        if message.get("voice") or message.get("audio"):
            if await handle_voice(self, message, lang):
                return

        text = (message.get("text") or "").strip()
        low = text.lower()

        if text.startswith("/start"):
            parts = text.split(maxsplit=1)
            token = parts[1].strip() if len(parts) > 1 else ""
            await self._on_start(chat_id, from_id, username, token, lang)
        elif low.startswith(("/voice", "/idea")):
            await _start_flow(self, chat_id, "awaiting_voice", lang)
        elif low.startswith("/draft") or low.startswith("/text"):
            await _start_flow(self, chat_id, "awaiting_text", lang)
        elif low.startswith("/demo"):
            await _demo(self, chat_id, lang)
        elif low.startswith("/webinar"):
            # 🗓 Регистрация на вебинар (source='direct' — команда без deep-link).
            await webinar_register(self, chat_id, from_id, lang=lang)
        elif low.startswith("/lang"):
            # 🌐 Переключение языка бота (Русский / English).
            await lang_menu(self, chat_id, from_id)
        elif low.startswith("/help"):
            await _help(self, chat_id, from_id, lang)
        elif low.startswith("/workspace"):
            await self.send_message(
                chat_id,
                tr(lang, "workspace"),
                reply_markup=_kb([[(tr(lang, "menu_open"), None, WEB_URL)]]),
            )
        elif text.startswith("/buy") or text.startswith("/credits"):
            await self._show_buy(chat_id, from_id, lang)
        elif text.startswith("/balance"):
            await self._show_balance(chat_id, from_id, lang)
        elif text.startswith("/refund"):
            await self._on_refund_command(chat_id, from_id, text)
        elif text.startswith("/approve_payment"):
            from services.web_billing import admin_approve_payment
            await self.send_message(chat_id, await admin_approve_payment(from_id, text))
        else:
            # Free-form text may belong to an active idea session.
            if await handle_message_text(self, chat_id, from_id, text, lang):
                return
            await welcome(self, chat_id, from_id, username, lang)

    async def _on_start(self, chat_id: int, telegram_id: int, username: str | None,
                        token: str, lang: str = DEFAULT_LANG) -> None:
        if token == WEBINAR_START_PAYLOAD:
            # Deep link t.me/<bot>?start=webinar_22dec_ahub — это не link-token,
            # а регистрация на вебинар. source хранит значение payload
            # (кампания AstanaHub), чтобы отличать её от 'direct'.
            await webinar_register(self, chat_id, telegram_id, source=token, lang=lang)
            return
        if not token:
            await welcome(self, chat_id, telegram_id, username, lang)
            return
        user_id = await self.credits.redeem_link_token(token, telegram_id, username)
        if not user_id:
            await self.send_message(chat_id, tr(lang, "start_link_invalid"))
            return
        if WELCOME_CREDITS > 0:
            # Idempotent: a web-signup user already got their welcome credits,
            # so linking Telegram must not grant a second batch.
            await self.credits.grant_welcome(user_id, WELCOME_CREDITS)
        await self.send_message(
            chat_id,
            tr(lang, "start_linked"),
            reply_markup=_menu_keyboard(lang),
        )

    async def _show_buy(self, chat_id: int, telegram_id: int,
                        lang: str = DEFAULT_LANG) -> None:
        user_id = await self.credits.user_for_telegram(telegram_id)
        if not user_id:
            await self.send_message(chat_id, tr(lang, "buy_gate"))
            return
        await self.send_message(
            chat_id,
            tr(lang, "buy_choose"),
            reply_markup=self._packages_keyboard(),
        )

    async def _show_balance(self, chat_id: int, telegram_id: int,
                            lang: str = DEFAULT_LANG) -> None:
        user_id = await self.credits.user_for_telegram(telegram_id)
        if not user_id:
            await self.send_message(chat_id, tr(lang, "balance_gate"))
            return
        balance = await self.credits.balance(user_id)
        await self.send_message(chat_id, tr(lang, "balance_show", balance=balance))

    async def _on_refund_command(self, chat_id: int, telegram_id: int, text: str) -> None:
        # Admin-only, and the replies stay English on purpose: this is an
        # operator command (ADMIN_TELEGRAM_IDS), not user-facing copy — locked
        # by tests/test_admin_refund.py.
        admins = {int(x) for x in os.environ.get("ADMIN_TELEGRAM_IDS", "").split(",") if x.strip()}
        if telegram_id not in admins:
            await self.send_message(chat_id, "Not authorized.")
            return
        parts = text.split(maxsplit=1)
        charge_id = parts[1].strip() if len(parts) > 1 else ""
        if not charge_id:
            await self.send_message(chat_id, "Format: /refund <charge_id>")
            return
        buyer_id = await self.credits.telegram_id_for_charge(charge_id)
        if buyer_id is None:
            await self.send_message(chat_id, "No purchase found for that charge id.")
            return
        result = await self.refund(buyer_id, charge_id)
        await self.send_message(
            chat_id,
            f"Refunded. Credits reversed (new balance {result})."
            if result is not None
            else "Already refunded — no change.",
        )

    async def _on_callback(self, query: dict) -> None:
        data = query.get("data", "")
        chat_id = query["message"]["chat"]["id"]
        from_id = query["from"]["id"]
        lang = norm(await resolve_user_lang(from_id, query["from"].get("language_code")))
        try:
            await self._call("answerCallbackQuery", callback_query_id=query["id"])
        except Exception as e:
            # Expired/unknown query id (e.g. Telegram retries) — the callback
            # payload itself is still valid, so keep processing the flow.
            logger.warning("answerCallbackQuery failed: %s", e)
        if await handle_callback(self, data, chat_id, from_id, lang):
            return
        if data.startswith("buy:"):
            package_id = data.split(":", 1)[1]
            user_id = await self.credits.user_for_telegram(from_id)
            if not user_id:
                await self.send_message(chat_id, tr(lang, "balance_gate"))
                return
            await self.send_invoice(chat_id, package_id)

    async def _on_pre_checkout(self, query: dict) -> None:
        # Must answer within 10 seconds. Validate the package still exists and
        # the buyer is linked; otherwise reject so Stars are not charged.
        payload = query.get("invoice_payload", "")
        package_id = payload.split(":", 1)[1] if payload.startswith("pkg:") else ""
        telegram_id = query["from"]["id"]
        lang = norm(await resolve_user_lang(telegram_id, query["from"].get("language_code")))
        ok = bool(package_or_none(package_id)) and bool(await self.credits.user_for_telegram(telegram_id))
        await self.answer_pre_checkout(
            query["id"], ok,
            error_message=None if ok else tr(lang, "precheckout_fail"),
        )

    async def _on_successful_payment(self, telegram_id: int, payment: dict,
                                     lang: str = DEFAULT_LANG) -> None:
        payload = payment.get("invoice_payload", "")
        package_id = payload.split(":", 1)[1] if payload.startswith("pkg:") else ""
        pkg = package_or_none(package_id)
        if not pkg:
            return
        charge_id = payment["telegram_payment_charge_id"]
        # Idempotent: record_purchase returns None if charge_id was already
        # processed (e.g. Telegram retried the webhook), so we never double-credit.
        new_balance = await self.credits.record_purchase(
            telegram_id=telegram_id,
            package_id=pkg.id,
            credits=pkg.credits,
            stars=pkg.stars,
            charge_id=charge_id,
        )
        if new_balance is not None:
            await self.send_message(
                telegram_id,
                tr(lang, "payment_ok", credits=pkg.credits, balance=new_balance),
            )
        elif await self.credits.user_for_telegram(telegram_id) is None:
            # None can mean an idempotent webhook retry (fine) OR the account is
            # not linked — in which case the user paid but got nothing. Alert so
            # a lost payment is never silent.
            logger.critical(
                "Stars payment %s from telegram_id=%s could not be credited "
                "(account not linked) — manual reconciliation needed",
                charge_id, telegram_id,
            )
            await self.send_message(telegram_id, tr(lang, "payment_unlinked"))
