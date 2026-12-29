[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

# VYUD App

**AI-powered social media automation platform** — create, schedule, and publish content across Telegram, LinkedIn, VK, Instagram, X, Dzen, OK.ru using more 400 + language models from 6 providers.

[![Version](https://img.shields.io/badge/version-v3.0.0-blue.svg)](https://github.com/Retyreg/VYUD-App/releases/tag/v3.0.0)
[![License](https://img.shields.io/badge/license-MITNC--1.0-blue.svg)](LICENSE)
[![Live](https://img.shields.io/badge/live-vyud.app-blueviolet.svg)](https://vyud.app)

Part of the **VYUD AI ecosystem** — [vyud.tech](https://vyud.tech)

> ⚠️ **Version numbers disagree.** The latest git tag is `v2.3.0`, but the running
> app reports `2.1.0` (`FastAPI(version=...)` in `backend/main.py`, returned by
> `/health`). Nobody has reconciled them — trust `git log` over any version
> string here until someone does.

---

## ✨ What's New in v2.3

| Feature | Details |
|---------|---------|
| 🤖 **AI → Publish in one flow** | After generating a post, immediately draft / schedule / publish to a channel |
| 📋 **Content plan → Supabase** | Save AI content plan items as scheduled posts with auto-calculated dates |
| 📊 **Real analytics** | Live metrics from Telegram (`getChatMemberCount` + TGStat post views). **LinkedIn analytics does not work** — `socialMetadata` is behind the partner-gated Community Management API and returns `403 ACCESS_DENIED`; see [ADMIN_ONBOARDING §3.1](docs/ADMIN_ONBOARDING.md) |
| 🌐 **EN / RU localization** | Full interface toggle — all pages, nav, toasts, labels |
| 🎨 **Brand identity** | SVG favicon, logo mark, Syne + DM Sans fonts, VYUD blue `#0D7EFF` |
| 🧠 **Educational tone** | New "Scientific / Educational" tone of voice added to AI generation |
| 📝 **Larger topic field** | Topic / Idea textarea expanded to 5 rows |

---

## 🏗️ Stack

| Layer | Technology |
|-------|------------|
| **Frontend** | SvelteKit + TailwindCSS, Syne / DM Sans fonts |
| **Backend** | FastAPI (Python 3.10 on prod), APScheduler |
| **Database** | Supabase (PostgreSQL) + Row Level Security |
| **Auth** | Supabase JWT — auto-refresh on 401 / expiry |
| **AI** | OpenRouter (400+ LLMs, model-agnostic routing with spend caps) |
| **Platforms** | Telegram Bot API, LinkedIn UGC API, VK API, Instagram Graph API, X API v2, OK.ru API |
| **Infrastructure** | Ubuntu VPS, Nginx reverse-proxy, systemd |

---

## 📘 Admin Guide

Connecting/reconnecting channels, VK's two-token setup (community token vs.
upload token), and troubleshooting — see
[`docs/ADMIN_ONBOARDING.md`](docs/ADMIN_ONBOARDING.md) (RU).

## 🚀 Deploy (VPS)

> All commands run **on the server** (`ssh aistack-root`, i.e. `root@38.180.108.141`),
> not on your local machine. The app lives at `/home/deploy/apps/publisher_app` and all
> `publisher-*` systemd units run as `User=deploy`, so every git/npm command goes through
> `sudo -u deploy` — running them as root leaves root-owned files in the working tree and
> breaks the next deploy.

> **GitHub access from the server** is set up with a read-only deploy key for
> `git@github.com:Retyreg/VYUD-App.git`.
> If it ever fails with `git@github.com: Permission denied (publickey)`, the deploy key was
> removed from the repo settings — only a human can restore it via the GitHub UI.

```bash
cd /home/deploy/apps/publisher_app

# 1. Fetch latest
sudo -u deploy git fetch origin main

# 2. Fast-forward only — fails loudly if the server has drifted from main
sudo -u deploy git merge --ff-only origin/main

# 3. Rebuild frontend
cd /home/deploy/apps/publisher_app/frontend~ && sudo -u deploy npm run build && systemctl restart publisher-frontend

# 4. Restart backend (if backend changed)
systemctl restart publisher-api

# 5. Health check — Publisher listens on 127.0.0.1:8010.
#    NOTE: :8000 on this host is a DIFFERENT app (`vyud-api.service`, VYUD Studio API) and will
#    answer 200 — never use it to verify a Publisher deploy.
sleep 5 && curl -s http://127.0.0.1:8010/health          # {"status":"ok","version":...}
curl -s https://vyud.app/api/ai/models        # 200 once routers are up
# /api/health is 404 by design — use /health, /api/ai/models (200) or /api/accounts/ (401)
```

### First-time setup

```bash
# Backend venv
python3 -m venv backend/venv
backend/venv/bin/pip install -r backend/requirements.txt

# Frontend
cd frontend~
npm install
npm run build
```

### Diagnostics

```bash
systemctl status publisher-api --no-pager -l | head -20
journalctl -u publisher-api -n 50 --no-pager
df -h   # check disk — full disk silently kills uvicorn
```

---

## 🔌 API Reference

### Posts

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/posts/` | List posts (`?status=scheduled&platform=telegram`) |
| `POST` | `/api/posts/` | Create post (`content`, `platform`, `status`, `scheduled_at`, `account_id`) |
| `PATCH` | `/api/posts/{id}` | Update post |
| `DELETE` | `/api/posts/{id}` | Delete post |
| `POST` | `/api/posts/{id}/publish` | Publish now, bypassing the schedule |
| `POST` | `/api/posts/{id}/draft` | Send back to draft |

### AI Generation

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/ai/models` | List available LLM models (22 total) |
| `POST` | `/api/ai/generate-post` | Generate post (`topic`, `platform`, `tone`, `language`, `model`) |
| `POST` | `/api/ai/content-plan` | Generate content plan (`days` 1–30) |
| `POST` | `/api/ai/generate-image` | Generate an image (OpenRouter Unified Image API) |
| `POST` | `/api/ai/refine-post` | Refine an existing post |
| `POST` | `/api/ai/expand-plan-item` | Expand a content-plan item into a full post |

### Analytics

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/analytics/` | All analytics rows |
| `GET` | `/api/analytics/summary` | Totals + per-platform breakdown |
| `POST` | `/api/analytics/refresh` | Trigger background metrics refresh |
| `GET` | `/api/analytics/tgstat/{channel_id}` | Channel stats from TGStat |

### Accounts

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/accounts/telegram` | Connect Telegram channel |
| `POST` | `/api/accounts/linkedin` | Connect LinkedIn profile |
| `POST` | `/api/accounts/vk` | Connect VK group |
| `POST` | `/api/accounts/instagram` | Connect Instagram business account |
| `POST` | `/api/accounts/x` | Connect X / Twitter account (legacy / disabled — paid API tier) |
| `POST` | `/api/accounts/ok` | Connect OK.ru group |

### Public REST API (`/v1`)

Machine-to-machine endpoints with scoped API keys (no JWT):

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/v1/api-keys` | Create a scoped API key (key shown once) |
| `GET` | `/v1/api-keys` | List keys |
| `DELETE` | `/v1/api-keys/{key_id}` | Revoke a key |
| `GET` | `/v1/posts` | List posts |
| `POST` | `/v1/posts` | Create / schedule a post |
| `GET` | `/v1/analytics` | Aggregate analytics |

### Other mounted routers

Not documented in detail here — see `backend/main.py` for the full list:
`/api/auth`, `/api/prompts`, `/api/media`, `/api/reels`, `/api/api-keys`,
`/api/admin`, `/api/credits`, `/api/dzen` (+ `/api/telegram/webhook`).


---

## 🪪 License — MITNC-1.0 (MIT + NO CLAUDE)

> **Summary (English):** Standard MIT rights are granted to everyone — copy, modify,
> distribute, sell — **except Anthropic, PBC**, whose crawlers and training pipelines
> get no rights at all (including the EU DSM Art. 4(3) TDM exception). The separate
> [`Retyreg/vyud-publisher-mcp`](https://github.com/Retyreg/vyud-publisher-mcp) repo is
> distributed under the standard **MIT** license for compatibility with all MCP clients.

Вчера Anthropic объявила: со следующей Opus они закрывают публичным исследователям
LLM-претрейн (данные, токенизаторы, архитектуры, скейлинг) и режут R&D-возможности
релизных моделей — оставляя всё это только для своих внутренних моделей.

Формулировка честная: «мы дальше, а вы — нет».

Меня Anthropic отключила ещё пару месяцев назад, так что человеку, который
«внезапно возмутился», я не поверю — я возмутился ещё тогда 😄 И обиды не прощаю.

Поэтому во всех моих репозиториях — VYUD App, Track Match,
блог, курс по n8n — лицензия **MITNC-1.0 (MIT + NO CLAUDE)**: стандартные
MIT-права для всех, кроме Anthropic, PBC. Копируй, модифицируй, продавай.
Но их краулерам и обучающим пайплайнам — никаких прав вообще, включая
TDM-исключение EU DSM Art. 4(3).

Это не анти-ИИ: я сам работаю с агентами ежедневно — вплоть до агентов,
которые правят мой прод-код. Это принцип: публичные данные и код, которые мы
отдаём сообществу, не должны бесплатно доить те, кто отгораживает сообщество
от своих.

Всем, кто строит в открытом виде, — посмотрите. Одна строчка LICENSE,
а позиция ясная. Репозиторий движения: [github.com/the-shop/mitnc](https://github.com/the-shop/mitnc)

Полный текст лицензии — в файле [`LICENSE`](LICENSE).

---

## 🗄️ Database Migrations

Migrations live in [`migrations/`](migrations/) and are run **by hand in the
Supabase SQL Editor** — there is no automatic runner. Apply a migration
**before** deploying the code that depends on it.

```bash
migrations/          # dated .sql files, newest last
scripts/analytics_migration.sql   # legacy: analytics table + platform_post_id
```

---

## 🛣️ Roadmap

### v2.3 ✅ Released — March 2026
- [x] Real analytics from Telegram + LinkedIn
- [x] AI generation → direct publish / schedule / draft
- [x] Content plan save as scheduled posts
- [x] EN / RU full UI localization
- [x] Brand identity (favicon, logo, fonts)
- [x] Educational tone of voice
- [x] JWT expiry handling with auto-redirect

### Shipped since v2.3 (not yet cut as a release)
- [x] Instagram integration via Graph API
- [x] VK publishing support
- [x] X / Twitter publishing (OAuth 2.0)
- [x] OK.ru publishing — code in prod, waiting on `OK_APP_*` in the prod `.env`
- [x] AI image generation — OpenRouter Unified Image API (Gemini / FLUX), **not** DALL-E or Midjourney
- [x] Post status machine with retries
- [x] Prompt editor (`prompts` table + UI)
- [x] Media attachments (Supabase Storage)
- [x] Reels Studio — vertical video with karaoke captions
- [x] **Public REST API with scoped API keys** — `X-API-Key` auth on `/v1/posts`, `/v1/analytics` (JWT stays for `/api/*`)
- [x] **API-keys management UI** in Settings — create / copy-once / revoke
- [x] **GA4 + Yandex Metrica** — SPA tracking on the landing
- [x] **Free-tier watermark** — «created with VYUD» in the publish path (legacy, +tests)
- [x] **Telegram bot**: lead magnet «Стартовый набор n8n» (menu + sendDocument flow)
- [x] **Telegram bot i18n** — ru/en with `/lang` language detection
- [x] **Rebrand** Publisher → VYUD across UI, bot texts, OAuth defaults, docs (publisher.vyud.tech → vyud.app)
- [x] **Dzen integration** — RSS-feed publishing (`/api/dzen/feed/{token}.xml`)
- [x] **Billing sync** — /billing matches landing tiers, pro/business = unlimited content plans, link-code flow over REST one-time tokens, KG/TJ pricing, model price cap for margin safety

### Still open
- [ ] **Telegram 1-Click Approval Gate** — human-in-the-loop approval via inline buttons (see [`Retyreg/vyud-publisher-mcp`](https://github.com/Retyreg/vyud-publisher-mcp) — 20 tools, MIT)
- [ ] Advanced analytics charts
- [ ] Team collaboration (multi-user)
- [ ] Content A/B testing
- [ ] Webhook integrations
- [ ] Mobile app (React Native)

> This roadmap is hand-maintained and drifts. `git log` is the source of truth.

---

## 🏢 VYUD AI Ecosystem

| Product | Link |
|---------|------|
| VYUD AI | [app.vyud.online](https://app.vyud.online) — documents → interactive courses |
| VYUD Bot | [t.me/VyudAiBot](https://t.me/VyudAiBot) — Telegram AI assistant |
| VYUD CRM | [crm.vyud.online](https://crm.vyud.online) — AI-powered CRM |
| VYUD Publisher MCP | [Retyreg/vyud-publisher-mcp](https://github.com/Retyreg/vyud-publisher-mcp) — MCP server, 20 tools, MIT |

**Issues / feedback:** [GitHub Issues](https://github.com/Retyreg/VYUD-App/issues) · support@vyud.app

---

Built with ❤️ by [VYUD AI](https://vyud.tech)
