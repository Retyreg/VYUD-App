#!/usr/bin/env python3
"""One-shot server patch for VYUD Publisher self-serve + web billing.

Applies idempotent text edits to:
  - backend/migrations/002_v3_monetization.sql  (corrupted $$ delimiters)
  - backend/main.py                             (include web billing router)
  - backend/payments/telegram_stars.py          (/approve_payment command)
  - bot/main.py                                 (webhook-conflict fix)
  - frontend/src/routes/+page.svelte            (onboarding checklist)

Every edit is applied only if its anchor is present; the script is safe to
re-run and reports what it changed.
"""
import io
import os
import re
import sys

ROOT = "/home/deploy/apps/publisher_app"
changed, skipped = [], []


def patch(path, fn, label):
    full = os.path.join(ROOT, path)
    with io.open(full, "r", encoding="utf-8") as f:
        src = f.read()
    new = fn(src)
    if new is None:
        skipped.append(f"{label}: anchor not found")
        return
    if new == src:
        skipped.append(f"{label}: already applied")
        return
    with io.open(full, "w", encoding="utf-8") as f:
        f.write(new)
    changed.append(label)


# 1. Fix corrupted dollar-quoting in migration 002 (as 6667 -> as $$) --------
def fix_002(src):
    if "as $$" in src:
        return src
    new = re.sub(r"as 6667\b", "as $$", src)
    new = re.sub(r"^6667;$", "$$;", new, flags=re.M)
    return new


patch("backend/migrations/002_v3_monetization.sql", fix_002, "002: $$ delimiters fixed")


# 2. main.py — include web billing router ------------------------------------
def patch_main(src):
    anchor = "app.include_router(billing.router)  # /api/billing/*"
    if "routers.web_billing" in src:
        return src
    if anchor not in src:
        return None
    add = (
        "from routers.web_billing import router as web_billing_router  # noqa: E402\n"
        "app.include_router(web_billing_router)  # /api/billing/web/*, /request-invoice\n"
    )
    return src.replace(anchor, anchor + "\n" + add, 1)


patch("backend/main.py", patch_main, "main.py: web billing router included")


# 3. telegram_stars.py — /approve_payment admin command -----------------------
def patch_stars(src):
    if "/approve_payment" in src:
        return src
    anchor = '        elif text.startswith("/refund"):\n            await self._on_refund_command(chat_id, from_id, text)\n'
    if anchor not in src:
        return None
    add = (
        anchor
        + '        elif text.startswith("/approve_payment"):\n'
        + "            from services.web_billing import admin_approve_payment\n"
        + "            await self.send_message(chat_id, await admin_approve_payment(from_id, text))\n"
    )
    return src.replace(anchor, add, 1)


patch("backend/payments/telegram_stars.py", patch_stars, "telegram_stars: /approve_payment added")



# 4. bot/main.py — webhook-conflict fix --------------------------------------
NEW_MAIN = '''async def main():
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
'''


def patch_bot(src):
    idx = src.find("async def main():")
    if idx == -1:
        return None
    return src[:idx] + NEW_MAIN


patch("bot/main.py", patch_bot, "bot/main.py: webhook-conflict fix (standby mode)")


# 5. Home page — onboarding checklist for users with 0 accounts ---------------
ONBOARD = '''	{#if !loading && accounts.length === 0}
		<div class="bg-violet-950/40 border border-violet-800 rounded-2xl p-6 mb-2 w-full">
			<h2 class="text-lg font-semibold text-white mb-4">🚀 Быстрый старт — 3 шага до первого поста</h2>
			<div class="grid grid-cols-1 md:grid-cols-3 gap-4">
				<a href="/settings" class="bg-gray-900 border border-gray-800 rounded-xl p-5 hover:border-violet-600 transition-colors block">
					<div class="text-2xl mb-2">1️⃣</div>
					<h3 class="font-semibold text-white mb-1">Подключите канал</h3>
					<p class="text-sm text-gray-400">Добавьте @VyudPublisherBot администратором в ваш Telegram-канал, затем укажите @username канала в Настройках.</p>
				</a>
				<a href="/generate" class="bg-gray-900 border border-gray-800 rounded-xl p-5 hover:border-violet-600 transition-colors block">
					<div class="text-2xl mb-2">2️⃣</div>
					<h3 class="font-semibold text-white mb-1">Сгенерируйте контент-план</h3>
					<p class="text-sm text-gray-400">Опишите свою нишу — AI составит план постов на 2–4 недели. Бесплатные генерации уже на вашем счёте.</p>
				</a>
				<a href="/create" class="bg-gray-900 border border-gray-800 rounded-xl p-5 hover:border-violet-600 transition-colors block">
					<div class="text-2xl mb-2">3️⃣</div>
					<h3 class="font-semibold text-white mb-1">Поставьте посты в расписание</h3>
					<p class="text-sm text-gray-400">Выберите даты и время — автопостинг опубликует их в ваш канал по расписанию.</p>
				</a>
			</div>
		</div>
	{/if}
'''
HOME_ANCHOR = '<div class="max-w-screen-2xl mx-auto px-4 py-6 flex gap-6 flex-col xl:flex-row">\n'


def patch_home(src):
    if "Быстрый старт — 3 шага" in src:
        return src
    if HOME_ANCHOR not in src:
        return None
    return src.replace(HOME_ANCHOR, HOME_ANCHOR + ONBOARD, 1)


patch("frontend/src/routes/+page.svelte", patch_home, "home: onboarding checklist added")


print("CHANGED:")
for c in changed:
    print("  +", c)
print("SKIPPED:")
for s in skipped:
    print("  -", s)
if "--check" in sys.argv and changed:
    sys.exit(1)
