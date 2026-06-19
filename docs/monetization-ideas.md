# Monetization ideas — backlog

Status: **backlog only.** Not an implementation and not a commitment. These are
ideas salvaged from the archived `/api/billing` draft (see
`_archive/billing/README.md`), reframed as a **future layer on top of** the
canonical Telegram Stars credit wallet (`credit_balances`, in
`backend/migrations/001_credits.sql`).

> Important: the legacy draft was `telegram_id` (bigint)-centric. Every idea
> below must be **re-keyed onto `auth.users.id` (uuid)** and resolved through
> `telegram_links` — never onto the legacy `telegram_id`-only tables.

## Ideas

- **Tiered 30-day subscriptions** (`sub_pro`, `sub_business`), in addition to
  the existing one-time credit packs, paid in Telegram Stars via recurring
  subscriptions (`subscription_period` on the invoice). Cancellation through
  `editUserStarSubscription`. Rationale: predictable recurring revenue and a
  clearer upgrade path than one-off packs alone.

- **Monthly quotas per tariff**, tracked in a `generation_logs`-style usage
  table keyed by `auth.users.id`, counted per resource (text / image /
  content-plan). Rationale: lets a subscription grant "N of X per month"
  instead of, or alongside, a raw credit balance.

- **Premium-model weighting.** Higher-cost models (e.g. larger LLMs, image gen)
  consume more credits and/or count more heavily against the monthly quota.
  Rationale: aligns price with our actual provider cost across the 11 models.

- **Fallback to purchased credits.** Once a tariff's monthly quota is
  exhausted, spend from the user's purchased `credit_balances` wallet instead
  of hard-blocking. Rationale: subscribers keep working past their quota and we
  capture incremental revenue.

## Integration notes

- A subscription tier sits **above** the wallet: it grants/refreshes quota,
  while `credit_balances` remains the unit of truth for overflow spend.
- All Stars payment writes still go through the canonical security-definer SQL
  functions and stay idempotent on `telegram_payment_charge_id`.
- A web user <-> Telegram user mapping already exists via `telegram_links` /
  `telegram_link_tokens`; reuse it rather than reintroducing a `telegram_id`
  primary key.
