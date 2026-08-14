# VYUD Publisher

**AI-powered social media automation platform** — create, schedule, and publish content across Telegram, LinkedIn and VK using 11 language models.

[![Version](https://img.shields.io/badge/version-2.3.0-blue.svg)](https://github.com/Retyreg/VYUD-AI-Scheduler/releases/tag/v2.3.0)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Live](https://img.shields.io/badge/live-publisher.vyud.tech-blueviolet.svg)](https://publisher.vyud.tech)

Part of the **VYUD AI ecosystem** — [vyud.tech](https://vyud.tech)

---

## ✨ What's New in v2.3

| Feature | Details |
|---------|---------|
| 🤖 **AI → Publish in one flow** | After generating a post, immediately draft / schedule / publish to a channel |
| 📋 **Content plan → Supabase** | Save AI content plan items as scheduled posts with auto-calculated dates |
| 📊 **Real analytics** | Live metrics from Telegram (`getChatMemberCount`) and LinkedIn (`socialMetadata`) |
| 🌐 **EN / RU localization** | Full interface toggle — all pages, nav, toasts, labels |
| 🎨 **Brand identity** | SVG favicon, logo mark, Syne + DM Sans fonts, VYUD blue `#0D7EFF` |
| 🧠 **Educational tone** | New "Scientific / Educational" tone of voice added to AI generation |
| 📝 **Larger topic field** | Topic / Idea textarea expanded to 5 rows |

---

## 🏗️ Stack

| Layer | Technology |
|-------|------------|
| **Frontend** | SvelteKit + TailwindCSS, Syne / DM Sans fonts |
| **Backend** | FastAPI (Python 3.11), APScheduler |
| **Database** | Supabase (PostgreSQL) + Row Level Security |
| **Auth** | Supabase JWT — auto-refresh on 401 / expiry |
| **AI** | OpenAI, Anthropic, Google AI, Groq, HuggingFace (11 models) |
| **Platforms** | Telegram Bot API, LinkedIn UGC API, VK API |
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

> 🔒 **Pulling on the server is currently blocked.** The remote is
> `git@github-publisher:Retyreg/VYUD-AI-Scheduler.git`, but the `deploy` user has no SSH key
> for the `github-publisher` alias — fetch fails with `git@github.com: Permission denied
> (publickey)`. A **read-only GitHub deploy key** for this repo has to be added by Dima
> before steps 1–2 below will work. Until then code is shipped manually (rsync/scp).
> Verified 2026-08-14.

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
curl -s https://publisher.vyud.tech/api/ai/models        # 200 once routers are up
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

### AI Generation

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/ai/models` | List available LLM models (11 total) |
| `POST` | `/api/ai/generate-post` | Generate post (`topic`, `platform`, `tone`, `language`, `model`) |
| `POST` | `/api/ai/content-plan` | Generate content plan (`days` 1–30) |

### Analytics

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/analytics/` | All analytics rows |
| `GET` | `/api/analytics/summary` | Totals + per-platform breakdown |
| `POST` | `/api/analytics/refresh` | Trigger background metrics refresh |

### Accounts

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/accounts/telegram` | Connect Telegram channel |
| `POST` | `/api/accounts/linkedin` | Connect LinkedIn profile |
| `POST` | `/api/accounts/vk` | Connect VK group |

---

## 🗄️ Database Migrations

Run once in **Supabase SQL Editor**:

```bash
# Analytics table + platform_post_id column
scripts/analytics_migration.sql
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

### v2.4 (Q2 2026)
- [ ] Instagram integration via Graph API
- [ ] VK publishing support
- [ ] Advanced analytics charts
- [ ] Team collaboration (multi-user)

### v2.5 (Q3 2026)
- [ ] AI image generation (DALL-E, Midjourney)
- [ ] Content A/B testing
- [ ] Webhook integrations
- [ ] Mobile app (React Native)

---

## 🏢 VYUD AI Ecosystem

| Product | Link |
|---------|------|
| VYUD AI | [vyud.online](https://vyud.online) — documents → interactive courses |
| VYUD Bot | [t.me/VyudAiBot](https://t.me/VyudAiBot) — Telegram AI assistant |
| VYUD CRM | [crm.vyud.online](https://crm.vyud.online) — AI-powered CRM |

**Issues / feedback:** [GitHub Issues](https://github.com/Retyreg/VYUD-AI-Scheduler/issues) · support@vyud.tech

---

Built with ❤️ by [VYUD AI](https://vyud.tech)
