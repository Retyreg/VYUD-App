# VYUD Publisher — project rules for Claude Code

AI-powered social media automation: generate, schedule, and publish content to
Telegram, LinkedIn, and VK. Live at https://publisher.vyud.tech.

## Architecture
- **Frontend**: SvelteKit + TailwindCSS (`frontend~/`). Fonts Syne / DM Sans,
  brand blue `#0D7EFF`. Full EN / RU localization.
- **Backend**: FastAPI (Python 3.11) + APScheduler (`backend/`).
- **Database**: Supabase (Postgres + Row Level Security).
- **Auth**: Supabase JWT (auto-refresh on 401/expiry).
- **AI**: OpenAI, Anthropic, Google AI, Groq, HuggingFace (11 models).
- **Platforms**: Telegram Bot API, LinkedIn UGC API, VK API.
- **Infra**: Ubuntu VPS, Nginx reverse proxy, systemd. Migrations run in the
  Supabase SQL Editor. The active monetization migration is
  `backend/migrations/001_credits.sql`; the archived billing migration
  `_archive/billing/migrations/20260615_publisher_billing.sql` must NOT be run.

## Monetization (Telegram Stars credits)
One-time credit packs paid in Telegram Stars (XTR). Three packs: Start / Pro /
Agency (`backend/payments/credits_config.py`). Credits are spent on AI generation,
publishing/scheduling, and analytics refresh. Files: `credits.py`,
`credits_config.py`, `telegram_stars.py`, `deps.py`, `routes_credits.py`,
`auth.py`; SQL in `migrations/001_credits.sql`. **Canonical context doc:
[`docs/MONETIZATION.md`](docs/MONETIZATION.md)** — read it first for the full
picture (packages, architecture, payment flow, auth, gotchas, branch status,
deploy). Code under `backend/payments/*` is the source of truth.

## Hard rules (apply to every agent)
- **No prod actions.** Never deploy, never run migrations on the live DB, never
  set the Telegram webhook yourself. Prepare the code/SQL/commands; the human
  runs them. Always label manual steps.
- **Secrets only from env.** Never hardcode or print tokens/keys. The Supabase
  service-role key and `SUPABASE_JWT_SECRET` are backend-only and must never
  reach the frontend or any response.
- **Minimally invasive.** Don't break existing endpoints, API contracts, routes,
  or the auth flow.
- **Credits are money.** All credit changes go through the security-definer SQL
  functions; purchases stay idempotent on `telegram_payment_charge_id`; charge
  before work and auto-refund on error.
- **One commit per logical change**, clear message, easy to review.
- **Localize.** Any new user-facing string ships in both EN and RU.

## Ownership boundaries
- `backend-fastapi` → `backend/`, `migrations/`.
- `frontend-svelte` → `frontend~/`.
- `qa-tests` → `backend/tests/`, CI config (reads everything, changes no app logic).
Coordinate contract changes between backend and frontend; don't guess across the
boundary.

## How to verify locally
- Backend: `python -m py_compile <files>`; `pytest -q` (mocks only, no live
  Supabase/Telegram). Health: `curl -s http://localhost:8000/health`.
- Frontend: `cd frontend~ && npm run build`.

## Commands (reference — run on the server, by the human)
```
# Backend restart / logs
systemctl restart publisher-api
journalctl -u publisher-api -n 50 --no-pager
# Frontend rebuild
cd frontend~ && npm run build && systemctl restart publisher-frontend
```
