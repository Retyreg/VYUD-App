# Archived: legacy `/api/billing` monetization draft

This directory holds an **abandoned** monetization draft (the "billing v3.0"
attempt). It is kept for reference only. **It must NOT be activated as-is.**
The canonical, active monetization is the Telegram Stars credits module under
`backend/payments/` with the migration `backend/migrations/001_credits.sql`.

## Why this draft was archived

- **Router was never wired up.** `backend/routers/billing.py` is never mounted
  in `backend/main.py` — none of its endpoints (`/api/billing/*`) are reachable.

- **The migration is a STUB.** `migrations/20260615_publisher_billing.sql` adds
  some indexes/columns but the actual RPC function bodies
  (`apply_stars_payment`, `consume_credits(bigint, int)`, `refund_stars_payment`)
  are **not in the file** — it only carries the placeholder comment
  "See repo for canonical definitions". Running it would `REVOKE` on functions
  that do not exist and leave the money path non-functional.

- **Divergent schema (no web-login bridge).** This draft is `telegram_id`
  (bigint)-centric over tables `users_credits` / `payments_log` /
  `generation_logs`. The canonical Stars module is `auth.users.id`
  (uuid)-centric over `credit_balances` / `credit_transactions` /
  `star_purchases` / `telegram_links` / `telegram_link_tokens`. There is no
  bridge between a Telegram user and a logged-in web user here.

- **Webhook conflict (only one delivery method per bot).** A Telegram bot can
  use **either** long-polling **or** a single webhook URL, never both.
  `bot/main.py` long-polls the bot, and this draft also exposes
  `POST /api/billing/telegram-webhook`. The canonical Stars module owns the
  webhook at `POST /api/telegram/webhook`. They cannot all run against the same
  bot token at the same time.

- **`consume_credits` name overload clash.** This draft defines
  `consume_credits(p_telegram_id bigint, p_cost int) -> bool`, while the Stars
  module defines `consume_credits(p_user uuid, p_cost int, p_reason text,
  p_ref text) -> int`. Same name, different signatures, different ledger and
  semantics — activating both would be ambiguous and dangerous.

- **Env-var divergence.** This draft reads `PUBLISHER_BOT_TOKEN` and
  `SUPABASE_SERVICE_KEY`. The canonical Stars module reads `TELEGRAM_BOT_TOKEN`
  and `SUPABASE_SERVICE_ROLE_KEY`.

- **`bot/` was part of this same draft.** The whole `bot/` directory (only
  `bot/main.py`) is archived here too: it long-polls the same bot token and
  imports `services.billing` / `services.limits`, so it belongs to this legacy
  draft and conflicts with the canonical Stars webhook.

## Do NOT run the migration

`migrations/20260615_publisher_billing.sql` must **NOT** be run on any database
(it is an incomplete stub and targets a divergent schema). The active
monetization migration is `backend/migrations/001_credits.sql`.

## Ideas worth keeping

The genuinely useful ideas from this draft (subscriptions, monthly quotas,
premium-model weighting, credit fallback) are captured — re-keyed onto the
canonical schema — in `docs/monetization-ideas.md`.
