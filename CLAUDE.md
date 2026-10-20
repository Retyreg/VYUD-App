# CLAUDE.md

> Контекст-файл для Claude Code / агентов AI при работе с VYUD Publisher. Автоматически читается в начале каждой сессии.

---

## 📌 Проект

**VYUD Publisher** — внутренний SaaS для автоматизации создания, планирования и публикации контента в соцсетях с помощью AI.

- **URL:** https://publisher.vyud.tech
- **Репозиторий:** https://github.com/Retyreg/VYUD-AI-Scheduler
- **Версия:** v2.1
- **Сервер:** `38.180.108.141` (SSH-алиас `aistack-root`, вход под `root`)
- **Путь приложения:** `/home/deploy/apps/publisher_app`, все юниты под `User=deploy`
- **Часть экосистемы:** VYUD AI (vyud.tech, app.vyud.online, crm.vyud.online)

> Старый сервер `188.116.20.174` / `/root/publisher_app` выведен из эксплуатации
> **2026-08-10**. Если где-то в доках или скриптах он ещё встречается — это баг.

### Целевые платформы постинга
- ✅ Telegram (каналы через Bot API) — работает
- ✅ LinkedIn (OAuth) — работает
- ✅ VK (API, group numeric IDs) — работает
- ✅ Instagram (Graph API, business-аккаунты) — работает
- ✅ X / Twitter (OAuth 2.0) — работает
- ✅ OK.ru (Odnoklassniki) — код в проде, ждёт заполнения `OK_APP_*` в prod `.env`
- 🟡 Дзен — RSS-лента, которую забирает сам Дзен (без логина в Дзен-Студию) + сборщик статистики канала; ждёт миграции `2026-10-18_dzen.sql` и деплоя, см. [`docs/dzen-integration.md`](docs/dzen-integration.md)

### Конкурентное преимущество vs Postiz/Buffer
1. **Мультимодельный AI** — 22 модели, 6 провайдеров (Anthropic, OpenAI, Google, Groq, HuggingFace, OpenRouter)
2. **Русский рынок первым** — Telegram-каналы + VK приоритетнее Twitter/Threads
3. **Интеграция с VYUD AI** — курсы из документов → автопромо в соцсетях

---

## 🏗️ Архитектура

### Высокоуровневая схема

```
┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│   SvelteKit     │────▶│    FastAPI       │────▶│   Supabase       │
│   (port 3003)   │     │   (port 8010)    │     │   (PostgreSQL)   │
│   Frontend      │◀────│    Backend       │◀────│   + Auth + RLS   │
└─────────────────┘     └──────────────────┘     └──────────────────┘
        │                        │                        
        │                        ├──▶ APScheduler (автопостинг)
        │                        ├──▶ AI Service (22 модели, 6 провайдеров)
        │                        ├──▶ Telegram Bot API
        │                        └──▶ LinkedIn API
        │
        └──▶ Nginx (SSL, reverse proxy)
```

### Технологический стек (ОБЯЗАТЕЛЬНЫЙ)

**Frontend:**
- SvelteKit + `@sveltejs/adapter-node`
- TailwindCSS (только utility-классы, никакого Bootstrap)
- systemd сервис `publisher-frontend` (`User=deploy`, `127.0.0.1:3003`)

**Backend:**
- FastAPI (Python 3.10+)
- Uvicorn + systemd сервис `publisher-api` (`User=deploy`, `127.0.0.1:8010`)
- Supabase REST API (HTTP, **НЕ SDK** — см. ниже "Критические решения")
- APScheduler для автопостинга

**База данных:**
- Supabase (PostgreSQL + GoTrue Auth + RLS)
- Доступ через прямые HTTP-запросы к REST API с JWT
- Для конфликтов RLS (settings/accounts) — service role key

**AI-провайдеры:**
| Провайдер | Модели | Назначение |
|-----------|--------|------------|
| Anthropic | claude-opus-5, claude-sonnet-5, claude-haiku-4-5 | Сложная генерация + дешёвый массовый контент |
| OpenAI | gpt-4o, gpt-4o-mini | Качественный текст |
| Google AI | gemini-2.0-flash, gemini-2.5-flash | Быстрый текст |
| Groq | llama-3.3-70b, llama-3.1-8b, gemma2-9b | Быстрая генерация (free tier) |
| HuggingFace | qwen-2.5-72b, llama-3.1-70b | Open-source |
| OpenRouter | ~10 моделей из каталога + Unified Image API | Один ключ на всё; генерация изображений |

> Источник истины по списку моделей — `AVAILABLE_MODELS` в `backend/services/ai.py`.
> Эта таблица его пересказывает и устаревает первой. Replicate удалён в PR #53.

**Системные промты живут в БД, не в репозитории.** Таблица `prompts`,
`is_system = true` (19 строк). Снимок для отката и сравнения —
`prompts/_archive/`, пересоздаётся через `scripts/export_system_prompts.py`.
Правя промт в БД, обнови снимок в том же PR.

**Верификация выходов LLM** — `backend/services/llm_verify.py`. Цикл
«сгенерировал → проверил → исправил» в `routers/ai.py::_generate_verified`,
максимум 2 попытки починки, дальше результат помечается `needs_review`.
Добавляя новый генерирующий эндпоинт, подключай его через `_generate_verified`,
а не вызывай `generate_text_with_meta` напрямую.

**Инфраструктура:**
- Nginx + Let's Encrypt SSL
- Systemd watchdog (`publisher-watchdog.timer`, каждые 5 мин) → рестарт `publisher-api`
  при мёртвом event loop. Юниты и скрипт — в [`scripts/systemd/`](scripts/systemd/README.md)
- UptimeRobot для внешнего health-мониторинга
- Journald capped at 100MB

---

## 📂 Структура проекта

```
/home/deploy/apps/publisher_app/     # владелец — deploy:deploy
├── backend/
│   ├── main.py                 # FastAPI entrypoint (v2.1.0)
│   ├── .env                    # API ключи (НИКОГДА не в Git)
│   ├── venv/                   # Python venv
│   ├── routers/
│   │   ├── posts.py            # CRUD постов + расписание
│   │   ├── accounts.py         # Подключение TG/LinkedIn
│   │   ├── ai.py               # AI генерация (мультипровайдер)
│   │   └── analytics.py        # Аналитика постов
│   └── services/
│       ├── scheduler.py        # APScheduler + статусная машина
│       ├── telegram.py         # Telegram Bot API
│       ├── linkedin.py         # LinkedIn API
│       ├── ai.py               # Универсальный AI-клиент
│       └── supabase_client.py  # HTTP-клиент к Supabase REST
├── frontend~/
│   ├── src/
│   │   └── routes/
│   │       ├── +layout.svelte          # Навигация
│   │       ├── +page.svelte            # Календарь постов
│   │       ├── create/+page.svelte     # Создание с превью
│   │       ├── generate/+page.svelte   # AI + контент-план
│   │       ├── analytics/+page.svelte  # Аналитика
│   │       └── settings/+page.svelte   # Аккаунты
│   ├── svelte.config.js
│   └── package.json
└── nginx/
    └── publisher.vyud.tech.conf
```

---

## 🔑 Критические архитектурные решения (ПРОЧИТАЙ ОБЯЗАТЕЛЬНО)

1. **Supabase Python SDK не используем.** Был конфликт websockets с Python 3.10 — перешли на прямые HTTP-запросы к REST API. НЕ предлагай вернуться к SDK без явного запроса.

2. **Service role key используется только в backend и только для операций с конфликтом RLS** (settings, accounts). Для user-facing операций — JWT пользователя.

3. **APScheduler + watchdog.** Uvicorn event loop может «умереть» при работающем процессе: `Restart=on-failure` такое не ловит — для systemd процесс здоров. Решение: `publisher-watchdog.timer` каждые 5 мин проверяет `/health`, при трёх неудачах подряд рестартует сервис. `TimeoutStopSec=15` в unit-файле — без него `systemctl restart` зависшего процесса ждёт дефолтные 90с. Всё под контролем версий в [`scripts/systemd/`](scripts/systemd/README.md), там же — почему у `curl` обязателен `--max-time` и откуда лимит «не больше 3 рестартов в час».

4. **Localstorage ключ для access_token — это `'access_token'`**, не `'supabase_session'`. Частая ошибка.

5. **Nginx `proxy_read_timeout` расширен до 180s** для долгих AI-запросов. Не уменьшать.

6. **Double-prefix routing gotcha.** Если роутер объявлен с `prefix="/x"` и `main.py` подключает его с `prefix="/api/x"`, роуты резолвятся в `/api/x/x/...`. Проверяй префиксы при добавлении роутеров.

7. **VK API требует numeric group ID** (например `-235903023`), а не текстовый username. Всегда резолвим через `groups.getById` при подключении.

8. **`.gitignore` обязан покрывать `.env`.** Один раз были утечки API-ключей через git — все ключи были ротированы. Перед коммитом — проверяй `git status`.

9. **Git на сервере — только через `sudo -u deploy`.** Мы заходим по SSH под `root`, а рабочая копия принадлежит `deploy:deploy` и юниты крутятся под `User=deploy`. Голый `git` из-под root оставляет root-owned файлы в рабочем дереве, после чего `publisher-api` не может ни собраться, ни обновиться. И вместо `git pull` — `git fetch origin main && git merge --ff-only origin/main`: если на сервере оказались локальные коммиты или расхождение с `main`, merge упадёт громко, а не сделает молча merge-коммит в проде.

10. **Порт 8000 на этом сервере занят чужим приложением.** Publisher — это `127.0.0.1:8010`. На `127.0.0.1:8000` слушает `vyud-api.service` (VYUD Studio API, тоже FastAPI/uvicorn). `curl localhost:8000/health` вернёт бодрый 200 **не от Publisher** — не используй его как проверку деплоя. Сервер общий, юниты соседей не трогаем.

---

## 🎯 Стандарты кода

### Безопасность (приоритет №1)

```python
# ✅ Правильно
from dotenv import load_dotenv
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    raise RuntimeError("OPENAI_API_KEY not set")

# ❌ Никогда
api_key = "sk-proj-..."
```

### Обработка ошибок

**Backend (FastAPI):**
```python
from fastapi import HTTPException
import logging

logger = logging.getLogger(__name__)

try:
    result = await ai.generate(prompt, model, system)
except ProviderError as e:
    logger.error(f"AI provider failed: {e}")
    raise HTTPException(status_code=502, detail=f"AI provider error: {e}")
except Exception as e:
    logger.exception("Unexpected error in ai.generate")
    raise HTTPException(status_code=500, detail="Internal server error")
```

**Frontend (SvelteKit):**
```svelte
<script>
  let error = null;
  let loading = false;

  async function submit() {
    loading = true;
    error = null;
    try {
      const res = await fetch('/api/posts/', { method: 'POST', ... });
      if (!res.ok) throw new Error((await res.json()).detail);
    } catch (e) {
      error = e.message;
    } finally {
      loading = false;
    }
  }
</script>

{#if error}
  <div class="text-red-400 bg-red-900/20 p-3 rounded">{error}</div>
{/if}
```

### Типизация

- Python: `from pydantic import BaseModel` для всех DTO и API-моделей
- TypeScript/Svelte: строгая типизация, никаких `any` без комментария-обоснования

---

## 🚀 API-эндпоинты (текущие)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/health` | Healthcheck (`publisher-watchdog.timer` + UptimeRobot) |
| GET | `/api/posts/` | Список постов |
| POST | `/api/posts/` | Создать пост |
| GET | `/api/posts/{id}` | Получить пост |
| PATCH | `/api/posts/{id}` | Обновить пост |
| DELETE | `/api/posts/{id}` | Удалить пост |
| GET | `/api/accounts/` | Список аккаунтов |
| POST | `/api/accounts/telegram` | Подключить Telegram |
| POST | `/api/accounts/linkedin` | Подключить LinkedIn |
| GET | `/api/ai/models` | Список доступных LLM |
| POST | `/api/ai/generate-post` | Сгенерировать пост |
| POST | `/api/ai/content-plan` | Сгенерировать контент-план |
| GET | `/api/analytics/` | Аналитика постов |

---

## 📊 Схема БД (Supabase)

**Основные таблицы:**
- `posts` — посты (id, content, platform, status, scheduled_at, published_at, platform_post_id, user_id)
- `accounts` — подключённые соцсети (id, platform, credentials_encrypted, user_id)
- `post_analytics` — аналитика (post_id, views, likes, shares, clicks, fetched_at)
- `prompts` — AI-шаблоны (планируется)

**RLS:**
- Все таблицы имеют RLS-политики на `auth.uid() = user_id`
- `service_role` может обходить RLS — используется только в backend

**Статусная машина поста:**
```
draft → scheduled → publishing → published
                 ↓              ↓
              cancelled      failed → retrying → published
```

---

## 🛠️ Команды деплоя

Хост — `38.180.108.141`, SSH-алиас `aistack-root` (вход под `root`).
Приложение — `/home/deploy/apps/publisher_app`, владелец `deploy:deploy`.

> **Доступ к GitHub с сервера.** Remote — `git@github-publisher:Retyreg/VYUD-AI-Scheduler.git`,
> ключ `~deploy/.ssh/github_publisher_ed25519`, алиас `github-publisher` описан
> в `~deploy/.ssh/config`. Публичная часть зарегистрирована в репозитории как
> **read-only deploy key** — проверено, `sudo -u deploy git fetch origin main`
> проходит (2026-08-14).
> Если fetch вдруг падает с `git@github.com: Permission denied (publickey)` —
> значит deploy key убрали из настроек репозитория или потеряли приватный ключ;
> добавить его обратно может только человек, у агента доступа в GitHub UI нет.

### Backend
```bash
ssh aistack-root '
  cd /home/deploy/apps/publisher_app && \
  sudo -u deploy git fetch origin main && \
  sudo -u deploy git merge --ff-only origin/main && \
  systemctl restart publisher-api && \
  sleep 5 && \
  systemctl status publisher-api --no-pager | head -20
'
```

### Frontend
```bash
ssh aistack-root '
  cd /home/deploy/apps/publisher_app && \
  sudo -u deploy git fetch origin main && \
  sudo -u deploy git merge --ff-only origin/main && \
  cd /home/deploy/apps/publisher_app/frontend~ && \
  sudo -u deploy npm run build && \
  systemctl restart publisher-frontend
'
```

> **Почему `sudo -u deploy`, а не голый git:** по SSH мы под `root`, а рабочая
> копия принадлежит `deploy`. Git из-под root оставит root-owned файлы в дереве,
> и следующая сборка/обновление под `deploy` сломается.
> **Почему `fetch` + `merge --ff-only`, а не `git pull`:** если на сервере
> появилось расхождение с `main`, ff-only упадёт с ошибкой, а `pull` молча
> сделает merge-коммит прямо в проде.

### Healthcheck
```bash
# ВАЖНО: путь /health, НЕ /api/health (последний отдаёт 404 {"detail":"Not Found"} — так и задумано)
sleep 5 && curl -s https://publisher.vyud.tech/health          # → {"status":"ok","version":...}
curl -s https://publisher.vyud.tech/api/ai/models | jq         # 200 — роутеры поднялись
curl -s -o /dev/null -w '%{http_code}\n' https://publisher.vyud.tech/api/accounts/   # 401 — тоже признак живого API
```
> ⚠️ **Не проверяй деплой через порт 8000.** Publisher слушает `127.0.0.1:8010`;
> на `:8000` этого же сервера живёт `vyud-api.service` (VYUD Studio API)
> и бодро отвечает 200 — легко принять чужой сервис за свой.
> После `systemctl restart publisher-api` uvicorn+APScheduler поднимаются несколько
> секунд — немедленный curl может словить временный nginx **502**. Дай `sleep 5`.
> Frontend: команды деплоя выполняй **из любой папки** через абсолютный путь
> `cd /home/deploy/apps/publisher_app/frontend~` — если ты уже внутри `frontend~`,
> голый `cd frontend~` падает и рвёт цепочку `&&` (сборка молча не выполняется).

### Логи
```bash
ssh aistack-root 'journalctl -u publisher-api -f --since "5 min ago"'
ssh aistack-root 'journalctl -u publisher-frontend -f --since "5 min ago"'
```

### Экстренный рестарт
```bash
ssh aistack-root 'systemctl restart publisher-api publisher-frontend nginx'
```
> Сервер общий с основным стеком VYUD AI — рестартуем только юниты `publisher-*`.
> `systemctl restart nginx` затрагивает и соседей, но безопасен; всё остальное чужое — не трогаем.

---

## 📌 Текущий функционал (v2.1)

| Функция | Статус |
|---------|--------|
| Календарь постов | ✅ |
| Создание постов с превью | ✅ |
| Telegram автопостинг | ✅ |
| LinkedIn автопостинг | ✅ |
| AI генерация постов (22 модели, 6 провайдеров) | ✅ |
| AI контент-план | ✅ |
| UTM-метки | ✅ |
| SSL (HTTPS) | ✅ |
| Управление аккаунтами | ✅ |
| Аналитика постов (Telegram через TGStat) | ✅ |

---

## 🗺️ Роадмап

> ⚠️ Таблица ниже отстала от прода: VK, Instagram, X, OK, статусная машина с
> ретраями, редактор промптов, медиа и генерация изображений уже отгружены
> (PR #49–#58). LLM-строки поправлены аудитом 2026-07-27; остальные не
> пересматривались — сверяйся с `git log`, а не с этим списком.

| Фича | Приоритет | Описание |
|------|-----------|----------|
| Рефакторинг провайдеров в `SocialProvider` паттерн | 🔥 Высокий | Единый интерфейс для всех соцсетей (готовит почву для VK/Instagram) |
| VK интеграция | 🔥 Высокий | Автопостинг через API, numeric group IDs |
| Статусная машина постов + ретраи | 🔥 Высокий | `draft → scheduled → publishing → published/failed → retrying` с exponential backoff |
| ~~Редактор промптов~~ | ✅ отгружено | Таблица `prompts` + UI; системные промты — `prompts/_archive/` |
| Instagram интеграция | Средний | Graph API, только business-аккаунты |
| Медиа (картинки/видео) | Средний | Supabase Storage + превью + компрессия |
| Аналитика для LinkedIn/VK | Средний | Бесплатные API платформ |
| Rich text редактор | Средний | Tiptap для Svelte или Editor.js |
| ~~Генерация изображений~~ | ✅ отгружено | OpenRouter Unified Image API (Gemini/FLUX), PR #53 — не Replicate |
| Public REST API + API-keys | Средний | Для интеграций с N8N/Make.com |
| Browser extension | Низкий | Chrome MV3 для быстрого постинга |
| Монетизация Publisher | Низкий | Отдельный SaaS, Stripe, tiers |

---

## 🤝 Связь с экосистемой VYUD

| Продукт | URL / Адрес | Назначение |
|---------|-------------|------------|
| **VYUD AI** (web) | app.vyud.online | Основное приложение (Streamlit) — курсы из документов |
| **VYUD Bot** | @VyudAiBot | Telegram-бот для генерации тестов |
| **VYUD Publisher** | publisher.vyud.tech | AI-контент + автопостинг (этот проект) |
| **VYUD CRM** | crm.vyud.online | CRM для экспертов (Streamlit, порт 8502) |
| **B2B лендинг** | vyud.tech | Корпоративные клиенты |
| **B2C лендинг** | vyud.online | Индивидуальные пользователи |
| **Админ-панель** | :8503 | Аналитика пользователей |
|**VYUD HIRE**| @VyudHireBot | AI-powered платформа управления талантами

**VPS основной VYUD AI:** `38.180.229.254` (app.vyud.online, crm.vyud.online) — отдельная живая машина, не путать с Publisher
**VPS Publisher:** `38.180.108.141`, SSH-алиас `aistack-root` (старый `188.116.20.174` выведен 2026-08-10)
**VPS VYUD HIRE:** 78.140.246.158
---

## ⚖️ Приоритеты при конфликтах

1. **Безопасность** > Скорость (ключи только в `.env`, никогда в Git)
2. **Стабильность** > Новые фичи (сначала чиним, потом добавляем)
3. **Простота** > Элегантность (работающий код лучше красивого неработающего)
4. **Сначала core, потом fancy UI** (нет смысла в Tiptap, если автопостинг иногда молча падает)

---

## 🧭 Правила работы для агента AI

### При написании кода
1. Краткое объяснение (1-2 предложения)
2. Полный рабочий код с комментариями в ключевых местах
3. Инструкция по интеграции (какой файл, куда вставить, как задеплоить)

### При дебаге
Структурный подход:
```
1. Симптом: [что сломалось]
2. Вероятная причина: [гипотеза]
3. Диагностика: [команды для проверки]
4. Решение: [конкретные шаги]
```

Начинай всегда с: health → systemd status → journalctl → curl endpoint → код.

### При ревью идеи
- Если идея хорошая → поддержи и предложи реализацию
- Если есть риски → назови их прямо + альтернатива
- Если идея плохая → скажи честно, объясни почему, дай лучший путь

### Ветки и база кода (ПРОЧИТАЙ ПЕРЕД ЛЮБОЙ ФИЧЕЙ)
Источник правды один — **`origin/main`**. На машине лежит несколько устаревших
клонов/веток (`~/vyud-backend`, `~/VYUD-AI-Scheduler` feature/automation,
`feat/prod-uncommitted-wip` и т.п.) — они **НЕ прод** и расходятся с trunk.
1. Всегда: `git fetch origin` → ветку режь от `origin/main`, не от локальной копии.
2. Перед тем как что-то строить или деплоить — **сверь реальный прод по SSH**:
   `ssh aistack-root 'cd /home/deploy/apps/publisher_app && sudo -u deploy git log --oneline -1 && wc -l backend/services/scheduler.py'`.
   Сервер может отставать от `origin/main` на пару коммитов — это норм, но база для
   работы = `origin/main`, а не случайный локальный чекаут.
3. Прежде чем реализовывать фичу — проверь, нет ли её УЖЕ на trunk (grep по
   эндпоинтам/компонентам). Половина «новой» работы может быть уже в проде.

### Чего НЕ делать
- ❌ НЕ ветвиться от локальных копий репо — только от `origin/main` после `git fetch` (см. выше)
- ❌ НЕ предлагать Prisma, Next.js, Temporal или NestJS — наш стек зафиксирован
- ❌ НЕ возвращаться к Supabase Python SDK без явного запроса
- ❌ НЕ писать маркетинговые тексты / копирайтинг / UX-копи (это зона партнёра)
- ❌ НЕ коммитить `.env` или любые секреты
- ❌ НЕ делать massive refactors за один PR — дробим на маленькие этапы

### Стиль общения
- Прямо, по делу, без воды
- Технически точно — если не уверен, говори «не знаю, нужно проверить»
- Код первым, объяснения вторым (если партнёр знает контекст)

---

## 📚 Полезные ссылки

- Supabase docs: https://supabase.com/docs
- FastAPI: https://fastapi.tiangolo.com
- SvelteKit: https://svelte.dev/docs/kit/introduction
- Anthropic API: https://docs.claude.com
- Telegram Bot API: https://core.telegram.org/bots/api
- LinkedIn API: https://learn.microsoft.com/en-us/linkedin/
- VK API: https://dev.vk.com/ru/method
