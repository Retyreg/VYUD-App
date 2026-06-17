# VYUD Publisher — Telegram Stars credits: integration guide

Adds a **credits / packages** monetization layer to VYUD Publisher, paid with
**Telegram Stars (XTR)**. Users buy one-time credit packs in your Telegram bot;
credits are spent on AI generation, publishing/scheduling, and analytics refresh.

This is a drop-in module for your existing FastAPI + Supabase stack. Nothing here
auto-deploys to your VPS — you run the steps below on the server you control.

## What's in this folder

```
migrations/001_credits.sql      Supabase tables + atomic credit functions + RLS
backend/credits_config.py       Packages (Start/Pro/Agency) + per-action costs  ← tune prices here
backend/credits.py              Credits service (Supabase service-role client)
backend/telegram_stars.py       Bot API + Stars invoice flow + webhook handler
backend/auth.py                 Supabase JWT dependency (or reuse your own)
backend/deps.py                 require_credits() gating dependency
backend/routes_credits.py       /api/credits/* + /api/telegram/webhook
backend/app_wiring_example.py   Snippets to paste into your main.py
backend/requirements-credits.txt
.env.example                    Required environment variables
```

## How it works

1. User opens your bot from the web app (Settings → Connect Telegram). The app
   calls `POST /api/credits/link-token` and opens `https://t.me/<bot>?start=<token>`.
   `/start <token>` binds their Telegram id to their VYUD (Supabase) account.
2. `/buy` shows the three packs. Tapping one sends a Stars invoice
   (`sendInvoice`, `currency="XTR"`, empty `provider_token`, **no**
   `subscription_period` — these are one-time packs).
3. Telegram sends `pre_checkout_query` → we answer OK within 10s → on
   `successful_payment` we credit the balance **atomically and idempotently**
   (the unique charge id prevents double-crediting on webhook retries).
4. Paid endpoints use `Depends(require_credits("..."))`, which deducts credits
   before the work and **auto-refunds if the endpoint errors**. No credits →
   HTTP 402 with the package list for the frontend paywall.

## Setup steps

### 1. Database
Open Supabase → SQL Editor → run `migrations/001_credits.sql` once.

### 2. Bot (BotFather)
- Create/choose your bot, copy its token.
- Send `/mybots → <bot> → Payments`. Stars need **no provider** — they work out
  of the box. (No Stripe/PSP required.)
- Note the bot username for `TELEGRAM_BOT_USERNAME`.

### 3. Environment
Copy `.env.example` values into your backend env (systemd unit / `.env`):
`TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBHOOK_SECRET`,
`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`.

> The service-role key and JWT secret are server-side only. Never ship them to
> the SvelteKit frontend.

### 4. Code
- Copy the `backend/*.py` files next to your app (same import path), or into a
  `payments/` package and adjust imports.
- Add deps: `pip install -r backend/requirements-credits.txt`.
- Wire into `main.py` using `backend/app_wiring_example.py` (lifespan + router).
- Add `Depends(require_credits("<action>"))` to these existing endpoints:
  - `POST /api/ai/generate-post` → `ai_generate`
  - `POST /api/ai/content-plan` → charge `content_plan_day` × days (see note in the wiring file)
  - `POST /api/posts/` → `publish` or `schedule` (pick by the `status` field)
  - `POST /api/analytics/refresh` → `analytics_refresh`

### 5. Register the webhook (run once)
```
curl "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" \
  --data-urlencode "url=https://publisher.vyud.tech/api/telegram/webhook" \
  --data-urlencode "secret_token=<TELEGRAM_WEBHOOK_SECRET>" \
  --data-urlencode 'allowed_updates=["message","callback_query","pre_checkout_query"]'
```
Your Nginx already terminates TLS for `publisher.vyud.tech`, so just make sure
`/api/telegram/webhook` is proxied to the FastAPI app like your other `/api` routes.

### 6. Frontend (SvelteKit)
- Add a "Connect Telegram" button → `POST /api/credits/link-token` → open `deep_link`.
- Show balance from `GET /api/credits/balance`; render packs from
  `GET /api/credits/packages`.
- On a `402` response, show the paywall with the returned `packages` and a
  "Buy credits" button that opens the bot.

## Pricing & economics

Defaults (edit in `credits_config.py`): Start 100 cr / 150 ⭐ · Pro 500 cr / 600 ⭐
· Agency 2000 cr / 2000 ⭐. Per-action cost defaults to 1 credit (analytics 2).

Keep in mind Telegram's economics when pricing: when users buy Stars on **mobile**,
Apple/Google take ~30%; on **desktop** the effective cost is ~3–4%. Price packs
so your margin survives the mobile case, and consider nudging power users to buy
Stars on desktop.

## Refunds
Telegram allows refunding Stars within a window. To refund and reverse credits:
```python
await app.state.stars.refund(telegram_id, telegram_payment_charge_id)
```
Wire this to an admin-only endpoint or a bot admin command. `reverse_purchase`
marks the purchase refunded and subtracts the credits (never below zero).

## Testing checklist
- Link flow: web app → deep link → `/start <token>` → "Account linked".
- `/buy` → pick a pack → Stars payment sheet → pay → balance increases once.
- Re-deliver the same `successful_payment` (Telegram retry) → balance unchanged.
- Call a gated endpoint with 0 credits → HTTP 402 with packages.
- Force an error inside a gated endpoint → credit is refunded.
