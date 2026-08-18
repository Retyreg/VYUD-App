# CLAUDE.md

> Контекст-файл для Claude Code / агентов AI при работе с VYUD Publisher.
> Автоматически читается в начале каждой сессии.
>
> **Правило номер ноль: источник истины — код и `git log`, а не этот файл.**
> Любая таблица здесь — пересказ, который устаревает первым. Если документ
> и код разошлись — прав код, документ нужно поправить в том же PR.
> Последняя сверка с деревом: **2026-08-18**, `origin/main` @ `d6ac519`.

---

## 📌 Проект

**VYUD Publisher** — внутренний SaaS для автоматизации создания, планирования и
публикации контента в соцсетях с помощью AI.

- **URL:** https://publisher.vyud.tech
- **Репозиторий:** https://github.com/Retyreg/VYUD-AI-Scheduler
- **Сервер:** `38.180.108.141` (SSH-алиас `aistack-root`, вход под `root`)
- **Путь приложения:** `/home/deploy/apps/publisher_app`, все юниты под `User=deploy`
- **Часть экосистемы:** VYUD AI (vyud.tech, app.vyud.online, crm.vyud.online)

> **Версии не сходятся, и это известно.** Последний git-тег — `v2.3.0`,
> `FastAPI(version=...)` в `backend/main.py` (и `/health`) отдаёт `2.1.0`.
> Никто их не сверял. Ориентируйся на `git log`, а не на версию из строки.
>
> Старый сервер `188.116.20.174` / `/root/publisher_app` выведен из эксплуатации
> **2026-08-10**. Если он ещё встречается в доках или скриптах — это баг.

### Целевые платформы постинга
Реализация — `backend/services/providers/`, реестр — `providers/__init__.py::_REGISTRY`.

| Платформа | Статус | Примечание |
|---|---|---|
| Telegram | ✅ | Bot API, каналы; единственный, кто умеет `send_attachments()` и видео |
| LinkedIn | ✅ | OAuth + авто-refresh токена; **аналитика недоступна** (partner-gated API) |
| VK | ✅ | numeric group ID; два токена — сообщества и пользователя (`upload_token`) |
| Instagram | ✅ | Graph API, только business-аккаунты, **пост без картинки невозможен** |
| X / Twitter | ✅ | OAuth 2.0 + refresh; треды → `PartialPublishError` |
| OK.ru | ✅ код в проде | ждёт заполнения `OK_APP_*` в prod `.env`, см. `backend/OK_SETUP.md` |

### Конкурентное преимущество vs Postiz/Buffer
1. **Мультимодельный AI** — 22 модели, 6 провайдеров (Anthropic, OpenAI, Google, Groq, HuggingFace, OpenRouter)
2. **Русский рынок первым** — Telegram-каналы + VK приоритетнее Twitter/Threads
3. **Reels Studio на своём железе** — faster-whisper + FFmpeg, без платных видео-API
4. **Интеграция с VYUD AI** — курсы из документов → автопромо в соцсетях

---

## 🏗️ Архитектура

```
┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│   SvelteKit     │     │    FastAPI       │     │   Supabase       │
│  127.0.0.1:3003 │────▶│  127.0.0.1:8010  │────▶│  PostgREST +     │
│   (adapter-node)│◀────│  (uvicorn)       │◀────│  Auth + RLS +    │
└─────────────────┘     └──────────────────┘     │  Storage         │
        ▲                        │               └──────────────────┘
        │                        ├──▶ APScheduler (4 задачи, см. ниже)
        │                        ├──▶ services/ai.py     (22 модели, 6 провайдеров)
        │                        ├──▶ services/providers/ (6 соцсетей, SocialProvider)
        │                        └──▶ payments/          (Telegram Stars, кредиты)
        │
   [nginx :443] ── / → :3003,  /api → :8010,  SSL Let's Encrypt

  reels_worker.py — ОТДЕЛЬНЫЙ процесс (systemd vyud-reels-worker):
  faster-whisper + ffmpeg, тянет очередь reel_jobs из той же Supabase
```

Nginx-конфига **нет в репозитории** — она живёт только на сервере
(`/etc/nginx/sites-available/publisher.vyud.tech`). Юниты systemd, наоборот,
версионируются в [`scripts/systemd/`](scripts/systemd/README.md).

### Технологический стек (ОБЯЗАТЕЛЬНЫЙ)

**Frontend** — SvelteKit + `@sveltejs/adapter-node`, TailwindCSS (только utility-классы,
никакого Bootstrap), TypeScript. systemd `publisher-frontend`, `127.0.0.1:3003`.
Свой i18n (RU/EN) — `frontend~/src/lib/i18n.ts`, без библиотек.

**Backend** — FastAPI (Python 3.10 на проде), Uvicorn, systemd `publisher-api`,
`127.0.0.1:8010`. Supabase **через прямые HTTP-запросы к PostgREST**, не через SDK.
APScheduler для автопостинга. Зависимости — `backend/requirements.txt`
(SDK провайдеров там нет намеренно: `services/ai.py` ходит во все шесть
провайдеров сырым httpx).

**База** — Supabase (PostgreSQL + GoTrue Auth + RLS + Storage).

**AI-провайдеры** (источник истины — `AVAILABLE_MODELS` в `backend/services/ai.py`):

| Провайдер | Моделей | Назначение |
|-----------|---------|------------|
| OpenAI | 2 | `gpt-4o`, `gpt-4o-mini` |
| Anthropic | 3 | `claude-opus-5`, `claude-sonnet-5`, `claude-haiku-4-5` |
| Google AI | 2 | `gemini-2.0-flash`, `gemini-2.5-flash` |
| Groq | 3 | llama-3.3-70b / llama-3.1-8b / gemma2-9b (free tier) |
| HuggingFace | 2 | Qwen 2.5 72B, Llama 3.1 70B |
| OpenRouter | 10 | один ключ на всё + Unified Image API (генерация картинок) |

Всего 22. Replicate удалён в PR #53 — не предлагать обратно.

**Инфраструктура** — Nginx + Let's Encrypt, systemd watchdog
(`publisher-watchdog.timer`, каждые 5 мин), UptimeRobot, journald capped at 100MB.

---

## 📂 Структура проекта

```
/home/deploy/apps/publisher_app/         # владелец — deploy:deploy
├── backend/
│   ├── main.py                  # FastAPI entrypoint, lifespan, подключение роутеров
│   ├── reels_worker.py          # ОТДЕЛЬНЫЙ процесс: whisper + ffmpeg
│   ├── requirements.txt         # зависимости API
│   ├── requirements-reels.txt   # зависимости ТОЛЬКО воркера (faster-whisper)
│   ├── .env                     # секреты (НИКОГДА не в Git), .env.example — шаблон
│   ├── OK_SETUP.md              # пошаговое подключение OK.ru
│   ├── routers/                 # HTTP-слой
│   │   ├── auth.py              #   /api/auth/*      login/register/me через GoTrue
│   │   ├── posts.py             #   /api/posts/*     CRUD + расписание + publish now
│   │   ├── accounts.py          #   /api/accounts/*  подключение 6 платформ + OAuth callbacks
│   │   ├── ai.py                #   /api/ai/*        генерация (+ кредиты, + верификация)
│   │   ├── prompts.py           #   /api/prompts/*   редактор промптов
│   │   ├── api_keys.py          #   /api/api-keys/*  BYOK-ключи пользователя
│   │   ├── media.py             #   /api/media/*     загрузка картинок и документов
│   │   ├── reels.py             #   /api/reels/*     Reels Studio (лёгкие ручки)
│   │   ├── analytics.py         #   /api/analytics/* метрики
│   │   └── admin.py             #   /api/admin/*     возврат Stars-платежа
│   ├── services/
│   │   ├── ai.py                # мультипровайдерный клиент, fallback-цепочка, retry
│   │   ├── llm_verify.py        # проверка выхода LLM (hard/soft issues)
│   │   ├── prompt_renderer.py   # Jinja2-рендер шаблонов промптов
│   │   ├── scheduler.py         # APScheduler + статусная машина + ретраи
│   │   ├── encryption.py        # Fernet: шифрование токенов и BYOK-ключей
│   │   ├── media_urls.py        # MEDIA_BUCKET + проверка «наш ли это URL»
│   │   ├── {linkedin,vk,x,ok}_oauth.py   # OAuth-обвязка платформ
│   │   ├── providers/           # SocialProvider: base + telegram/linkedin/vk/
│   │   │                        #   instagram/x/ok + get_provider()
│   │   └── reels/               # jobs, pipeline, transcribe, ass_builder,
│   │                            #   ffmpeg_cmd, highlight, theme, storage
│   ├── payments/                # монетизация (Telegram Stars → кредиты)
│   │   ├── auth.py              #   get_current_user_id — верификация Supabase JWT
│   │   ├── credits.py           #   CreditsService (service_role + RPC)
│   │   ├── credits_config.py    #   PACKAGES, CREDIT_COSTS, monetization_enabled()
│   │   ├── deps.py              #   require_credits(action) — списание с авто-рефандом
│   │   ├── telegram_stars.py    #   инвойсы, webhook, refund
│   │   └── routes_credits.py    #   /api/credits/* + /api/telegram/webhook
│   ├── migrations/001_credits.sql   # ⚠️ миграции монетизации живут ЗДЕСЬ
│   ├── scripts/                 # encrypt_existing_tokens.py, ok_smoketest.py
│   └── tests/                   # 31 файл pytest + conftest.py
├── frontend~/                   # ⚠️ тильда — часть имени каталога
│   └── src/
│       ├── lib/                 # api.ts (fetch+401/402), i18n.ts, PostModal,
│       │                        #   PaywallModal, credits.ts, stores/
│       └── routes/
│           ├── +layout.svelte   # навигация, языковой переключатель, бейдж кредитов
│           ├── +page.svelte     # календарь постов
│           ├── create/  generate/  drafts/  reels/  analytics/  settings/  login/
├── migrations/                  # ⚠️ остальные миграции живут ЗДЕСЬ (по дате)
├── prompts/_archive/            # снимок системных промтов из БД
├── scripts/                     # deploy.sh, setup_venv.sh, publisher-watchdog.sh,
│                                #   export_system_prompts.py, systemd/
└── docs/                        # ADMIN_ONBOARDING, MONETIZATION, REELS_STUDIO, SPRINT_PRD
```

### ⚠️ Легаси в корне репозитория

`app.py` (Flask), `streamlit_app.py`, `telegram_poster.py`, `linkedin_poster.py`,
корневой `requirements.txt` (flask/streamlit/psycopg2), `.streamlit/`,
`.devcontainer/` — это **прототип v1** (Flask + Streamlit + SQLite). В прод не
идёт, ничем из v2 не используется. Не чини его «заодно» и не тащи оттуда паттерны.

`.github/copilot-instructions.md` — **устаревший** аналог этого файла
(11 LLM, `claude-3.5-sonnet`, VK/Instagram «в роадмапе»). Правя CLAUDE.md,
либо обнови его, либо не ссылайся на него как на истину.

---

## 🔑 Критические архитектурные решения (ПРОЧИТАЙ ОБЯЗАТЕЛЬНО)

1. **Supabase Python SDK не используем.** Был конфликт websockets с Python 3.10 —
   перешли на прямые HTTP-запросы к PostgREST через `httpx`. Никакого
   `services/supabase_client.py` не существует: каждый модуль строит
   `f"{SUPABASE_URL}/rest/v1/<table>"` и свои `_service_headers()` сам.
   НЕ предлагай вернуться к SDK без явного запроса.

2. **`service_role` в бэкенде + явный фильтр по `user_id`.** Читаем и пишем под
   service-ключом (он обходит RLS), но **всегда** добавляем `user_id=eq.<uuid>`
   в параметры запроса. Причина: legacy-строки с `user_id IS NULL` при опоре на
   одну лишь RLS протекали бы в чужую ленту. Владелец резолвится из JWT
   (`payments.auth.get_current_user_id`), а не из тела запроса.

3. **Аутентификация — Supabase JWT, проверяется ЛОКАЛЬНО.**
   `payments/auth.py` принимает и HS256 (legacy `SUPABASE_JWT_SECRET`),
   и RS256/ES256 через JWKS (`{SUPABASE_URL}/auth/v1/.well-known/jwks.json`) —
   Supabase мигрирует на асимметричные ключи, окно совместимости открыто.
   Новый эндпоинт авторизуй через `Depends(get_current_user_id)` или
   `routers.api_keys._get_user_id`, а не своим походом в `/auth/v1/user`.

4. **APScheduler + watchdog.** Uvicorn event loop может «умереть» при живом
   процессе: для systemd такой процесс здоров, `Restart=on-failure` его не ловит.
   `publisher-watchdog.timer` каждые 5 мин дёргает `/health` (3 попытки подряд,
   `curl --max-time 10` обязателен), при неудаче рестартует сервис, но **не чаще
   3 раз в час**. `TimeoutStopSec=15` в юните — без него `systemctl restart`
   зависшего процесса ждёт дефолтные 90с. Всё в [`scripts/systemd/`](scripts/systemd/README.md).

5. **Localstorage ключ для access_token — это `'access_token'`**, не
   `'supabase_session'`. Частая ошибка.

6. **Весь фронтовый fetch идёт через `apiFetch()`** (`frontend~/src/lib/api.ts`).
   Он подкладывает Bearer, ловит истёкший JWT, редиректит на `/login` при 401,
   открывает paywall при 402 c `insufficient_credits` и обновляет бейдж кредитов
   после мутаций. Сырой `fetch` к `/api/*` — регресс, а не «упрощение».
   Исключение уже учтено: для `FormData` он снимает `Content-Type`.

7. **Nginx `proxy_read_timeout` расширен до 180s** для долгих AI-запросов. Не уменьшать.

8. **Double-prefix routing gotcha.** Если роутер объявлен с `prefix="/x"` и
   `main.py` подключает его с `prefix="/api/x"`, роуты резолвятся в `/api/x/x/...`.
   В проекте роутеры объявляют `APIRouter()` без префикса — префикс задаётся
   только в `main.py`. Исключение — `payments/routes_credits.py`: он подключается
   без префикса и объявляет полные пути сам.

9. **VK API требует numeric group ID** (например `-235903023`), а не текстовый
   username. Всегда резолвим через `groups.getById` при подключении. У VK два
   токена: сообщества (постинг) и пользователя (`upload_token`, загрузка
   картинок) — см. `docs/ADMIN_ONBOARDING.md` §2.

10. **Токены платформ и BYOK-ключи шифруются Fernet** (`services/encryption.py`,
    `ENCRYPTION_KEY` в `.env`). Чтение — через `decrypt_or_plaintext()`: старые
    строки лежат в открытом виде и дошифровываются при следующей правке.
    Никогда не логируй расшифрованное значение.

11. **httpx залогинен на WARNING намеренно** (`main.py`). На INFO он печатает
    полный URL запроса, а Telegram Bot API несёт токен прямо в пути
    (`/bot<token>/method`) — это утекло бы в journald. Не поднимай уровень.

12. **`.gitignore` обязан покрывать `.env`.** Один раз были утечки API-ключей
    через git — все ключи ротированы. Перед коммитом — проверяй `git status`.

13. **Git на сервере — только через `sudo -u deploy`.** Заходим по SSH под `root`,
    рабочая копия принадлежит `deploy:deploy`, юниты крутятся под `User=deploy`.
    Голый `git` из-под root оставляет root-owned файлы, после чего
    `publisher-api` не может ни собраться, ни обновиться. И вместо `git pull` —
    `git fetch origin main && git merge --ff-only origin/main`: при расхождении
    merge упадёт громко, а не сделает молча merge-коммит в проде.
    `scripts/deploy.sh` всё это уже делает правильно — пользуйся им.

14. **Порт 8000 на этом сервере занят чужим приложением.** Publisher — это
    `127.0.0.1:8010`. На `127.0.0.1:8000` слушает `vyud-api.service`
    (VYUD Studio API, тоже FastAPI/uvicorn). `curl localhost:8000/health` вернёт
    бодрый 200 **не от Publisher** — не используй его как проверку деплоя.
    Сервер общий, юниты соседей не трогаем.

15. **Тяжёлое видео — только в отдельном процессе.** faster-whisper и ffmpeg
    держат CPU минутами; в event loop uvicorn им делать нечего. Ручки
    `/api/reels/*` только ставят задачи в `reel_jobs`, работу делает
    `reels_worker.py` (systemd `vyud-reels-worker`). Не «оптимизируй» это
    обратно в API-процесс.

---

## 🤖 LLM-слой: как добавлять генерацию

**Системные промты живут в БД, не в репозитории.** Таблица `prompts`,
`is_system = true` (19 строк на момент снимка). Снимок для отката и сравнения —
`prompts/_archive/`, пересоздаётся через `scripts/export_system_prompts.py`.
**Правя промт в БД, обнови снимок в том же PR.**

Разрешение промта в `routers/ai.py` идёт по цепочке:
`prompt_id` из запроса (с проверкой прав) → системный промт платформы×цели из БД
(выбор по `is_default`, а не «кто новее») → хардкод-фоллбэк.

**Верификация выходов LLM** — `backend/services/llm_verify.py`. Цикл
«сгенерировал → проверил → исправил» в `routers/ai.py::_generate_verified`:

- **hard** (пустой ответ, ```-обёртка, преамбула «Вот ваш пост:», превышение
  лимита платформы из `PLATFORM_HARD_LIMITS`) → попытка починки, максимум 2,
  дальше результат помечается `needs_review: true` и всё равно отдаётся —
  кривой черновик, который можно поправить, лучше чем 500;
- **soft** (объём мимо брифа, markdown там, где он не рендерится) → уходят
  в `warnings`, лишнего вызова модели не стоят.

Добавляя новый генерирующий эндпоинт, подключай его через `_generate_verified`,
а не вызывай `generate_text_with_meta` напрямую.

**Одно действие пользователя = одно списание кредитов**, сколько бы починок
ни потребовалось.

---

## 💳 Монетизация (Telegram Stars → кредиты)

Код — `backend/payments/`, схема — `backend/migrations/001_credits.sql`,
подробный контекст — [`docs/MONETIZATION.md`](docs/MONETIZATION.md).

> ⚠️ `docs/MONETIZATION.md` местами отстал: он утверждает, что монетизация
> живёт в ветке `feature/automation` и не смержена (она в `main` и импортируется
> из `main.py`), и что `WELCOME_CREDITS = 0` (в коде `10`). Цифры бери из
> `credits_config.py`.

- **Пакеты** — `PACKAGES` в `credits_config.py`: start / pro / agency.
- **Цены действий** — `CREDIT_COSTS`: `ai_generate`, `content_plan_day`,
  `image`, `publish`, `schedule`, `analytics_refresh`.
- **Флаг** — `MONETIZATION_ENABLED` читается **при каждом вызове**, не при
  импорте: гейт выключается рестартом сервиса, без правки кода. Выключенный
  гейт = эндпоинты работают бесплатно, но авторизация всё равно нужна.
- **BYOK бесплатен.** `routers/ai.py::_charge_or_402` списывает кредиты только
  если генерим на НАШИХ ключах. Есть ключ пользователя под провайдера
  модели — генерация не стоит ничего.
- **Списание ДО работы + авто-рефанд при ошибке.** Либо через
  `Depends(require_credits(action))` (`payments/deps.py`), либо через пару
  `_charge_or_402` / `_refund` в `routers/ai.py`. Не хватает кредитов → **402**
  с телом `{"error": "insufficient_credits", "packages": [...]}`, фронт
  открывает paywall. Провалившийся рефанд логируется как `CRITICAL` — юзер
  заплатил и ничего не получил, это чинится руками.
- **Возврат платежа** — `POST /api/admin/refund`, доступ по списку uuid в
  `ADMIN_USER_IDS` (роли в проекте нет). Идемпотентен.

---

## 🎬 Reels Studio

Полное описание — [`docs/REELS_STUDIO.md`](docs/REELS_STUDIO.md).

Длинное видео → вертикальный 1080×1920 с выжженными караоке-субтитрами
(RU/EN автоопределение) + хук-плашка → черновик поста одной кнопкой.
Считается на своём железе: faster-whisper (word-level timestamps) + FFmpeg/libass.

```
Браузер → POST /api/reels/upload        → API создаёт reel_jobs, подписывает URL
Браузер → PUT (signed URL)              → Supabase Storage (post-media/reels/...)
Браузер → POST /api/reels/:id/ingest    → status: uploaded

reels_worker:  uploaded      → transcribing → range
               render_queued → rendering    → done
               сбой → retry (макс 2) → failed;  зависшие сбрасывает stale-sweep
```

Claim джобы атомарный — PATCH с фильтром по статусу в PostgREST (тот же паттерн,
что у пост-шедулера). На хосте нужны `ffmpeg` с фильтром `ass` и шрифты
(`fonts-dejavu-core`, `fonts-noto-color-emoji`).

---

## 🚀 API-эндпоинты

Источник истины — `backend/main.py` (подключение роутеров) + декораторы в `routers/`.

| Префикс | Что внутри |
|---|---|
| `GET /health` | healthcheck (watchdog + UptimeRobot + deploy.sh). **Не `/api/health`** — тот 404 по замыслу |
| `/api/auth` | `POST /login`, `POST /register`, `GET /me` |
| `/api/posts` | `GET /`, `POST /`, `GET|PATCH|DELETE /{id}`, `POST /{id}/publish`, `POST /{id}/draft` |
| `/api/accounts` | `GET /`, `POST /{telegram,linkedin,vk,instagram,x,ok}`, `PATCH|DELETE /{id}`, `POST /{id}/check`, `POST /check-all`, OAuth `GET /{linkedin,vk,x,ok}/oauth/start` + `/callback` |
| `/api/ai` | `GET /models`, `POST /generate-post`, `/content-plan`, `/generate-image`, `/refine-post`, `/expand-plan-item` |
| `/api/prompts` | `GET /`, `POST /`, `PATCH /{id}`, `DELETE /{id}`, `POST /preview` |
| `/api/api-keys` | `GET /`, `POST /`, `DELETE /{id}`, `POST /{id}/test` (BYOK) |
| `/api/media` | `POST /upload` (картинки ≤10MB), `POST /upload-document` (≤20MB) |
| `/api/reels` | `POST /upload`, `/{id}/ingest`, `/{id}/configure`, `/{id}/render`, `/{id}/to-post`; `GET /`, `/presets`, `/{id}` |
| `/api/analytics` | `GET /`, `GET /summary`, `POST /refresh`, `GET /tgstat/{channel_id}` |
| `/api/admin` | `POST /refund` (только `ADMIN_USER_IDS`) |
| `/api/credits` | `GET /packages`, `/balance`, `/transactions`, `POST /link-token` |
| `/api/telegram/webhook` | вебхук Stars-платежей (регистрируется на старте, `TELEGRAM_WEBHOOK_SECRET`) |

---

## 📊 Схема БД (Supabase)

Имена таблиц ниже — реальные (не `accounts`, а `publisher_accounts`; не
`post_analytics`, а `analytics`). Проверяются грепом `rest/v1/` по коду.

| Таблица | Назначение |
|---|---|
| `posts` | content, platform, status, scheduled_at, published_at, platform_post_id, image_url, `attachments` (jsonb), `retry_count` / `next_retry_at` / `last_error`, `prompt_id`, `generation_context`, utm_params, user_id |
| `publisher_accounts` | platform, name, channel_id, token (Fernet), refresh_token, token_expires_at, `upload_token` (VK), last_checked_at / last_check_ok / last_check_error, expiry_alerted_at, user_id |
| `analytics` | post_id (unique), platform, views/likes/comments/shares/subscribers, updated_at |
| `prompts` | шаблоны AI: platform, goal, `is_system`, `is_default`, template (Jinja2) |
| `user_api_keys` | BYOK: provider, зашифрованный ключ, key_last4, результаты теста |
| `reel_jobs` | Reels Studio: status, retry_count, пути в Storage, настройки рендера |
| `credit_balances`, `credit_transactions`, `star_purchases` | монетизация |
| `telegram_links`, `telegram_link_tokens` | привязка Telegram-аккаунта к пользователю (оплата и алерты) |

**Storage:** публичный бакет `post-media` (`services/media_urls.py::MEDIA_BUCKET`),
reels лежат там же под `reels/<user_id>/<job_id>/...`.

**RLS:** политики на `auth.uid() = user_id`. `service_role` их обходит —
используется только в бэкенде и всегда вместе с явным фильтром по `user_id` (см. решение №2).

**Миграции применяются вручную** через Supabase SQL Editor, автоматики нет.
Лежат в **двух** каталогах — это не ошибка, а исторически сложившееся:

- `migrations/` — по дате (`2026-07-28_post_attachments.sql` и т.п.)
- `backend/migrations/001_credits.sql` — вся схема монетизации
- `scripts/analytics_migration.sql` — таблица `analytics`

Все миграции написаны идемпотентно (`IF NOT EXISTS`) — повторный прогон безопасен.

### Статусная машина поста

```
draft ⇄ scheduled → publishing → published
                             ↓
                          failed → retrying → publishing → …
                     (MAX_RETRIES=3, backoff 5/15/45 мин, дальше failed терминально)
```

Статуса `cancelled` **не существует** — старые версии этого файла его выдумали.
Отмена — это возврат в `draft` через `POST /api/posts/{id}/draft` либо удаление.
Реальный набор: `draft`, `scheduled`, `publishing`, `published`, `failed`, `retrying`.

- Правки/перенос/удаление разрешены только в `draft` и `scheduled`
  (`EDITABLE_STATUSES` в `routers/posts.py`), иначе **409**.
- Claim поста атомарный: PATCH с фильтром `status=in.(draft,scheduled,retrying,failed)`
  → `publishing`. Двойная публикация исключена даже при перекрытии тиков.
- `publishing` дольше 15 минут разгребает `reconcile_stuck_publishing`.
- `PartialPublishError` (тред в X опубликовался наполовину) **нельзя** чинить
  повторным `publish()` — контент перечитается из БД и уйдёт заново.

### Задачи APScheduler (`services/scheduler.py::start_scheduler`)

| Задача | Период | Что делает |
|---|---|---|
| `auto_publish` | 1 мин | публикует наступившие посты и ретраи |
| `analytics_refresh` | 30 мин | подтягивает метрики опубликованных постов |
| `reconcile_stuck_publishing` | 5 мин | разгребает залипшие в `publishing` |
| `token_expiry_alerts` | 24 ч | алерт в Telegram о протухающих токенах |

Без `SUPABASE_URL` / `SUPABASE_SERVICE_KEY` шедулер молча не стартует —
API при этом поднимется. Если «посты не публикуются», это первое, что смотрим.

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

Секреты не логируем — ни целиком, ни «только начало». Токены на отдачу наружу
маскируем (`services/encryption.py::mask`).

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

Ошибка PostgREST — это не наша 500: транслируй её статус (см. PR #74),
а сырое тело ответа наружу не отдавай.

**Каждый await во внешний мир — с таймаутом.** В шедулере это правило жёсткое
(`_DB_TIMEOUT`): именно неограниченный await в корутине APScheduler способен
подвесить event loop — тот самый сценарий, ради которого существует watchdog.

**Frontend (SvelteKit):**
```svelte
<script>
  import { apiFetch } from '$lib/api';
  let error = null;
  let loading = false;

  async function submit() {
    loading = true;
    error = null;
    try {
      const res = await apiFetch('/api/posts/', { method: 'POST', ... });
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

Новые пользовательские строки — через `$t('...')` из `$lib/i18n`, с ключами
в обеих локалях (`ru` и `en`).

### Типизация

- Python: `from pydantic import BaseModel` для всех DTO и API-моделей
- TypeScript/Svelte: строгая типизация, никаких `any` без комментария-обоснования

---

## 🧪 Тесты

31 файл в `backend/tests/`, pytest. Ни `pytest.ini`, ни `pyproject.toml` нет —
конфигурация целиком в `tests/conftest.py`.

```bash
cd backend
python3 -m venv .venv-test && .venv-test/bin/pip install -r requirements.txt
.venv-test/bin/pip install pytest pytest-asyncio
.venv-test/bin/python -m pytest tests/ -q          # запускать ИЗ backend/
```

Запускать нужно из `backend/` — импорты в тестах абсолютные (`from main import app`,
`from services...`), рассчитанные на этот CWD. `.venv-test/` в `.gitignore`.

Что важно знать про `conftest.py`:

- он выставляет фиктивные env **до** `from main import app` — `payments`
  читает окружение на импорте;
- `TestClient` создаётся **без** `with`, то есть lifespan не запускается: ни
  реального шедулера, ни Supabase, ни Telegram-клиента;
- `app.state.credits` подменяется на stateful `FakeCredits`, а
  `get_current_user_id` — на `lambda: "test-user"` через `dependency_overrides`;
- если `apscheduler` не установлен, подставляется фейковый модуль
  `services.scheduler`.

Внешние API в тестах не дёргаются — всё замокано. Асинхронные тесты помечены
`@pytest.mark.asyncio` явно.

CI в репозитории **нет** (`.github/` содержит только `copilot-instructions.md`) —
тесты гоняются руками перед PR.

---

## 🛠️ Деплой

Хост — `38.180.108.141`, SSH-алиас `aistack-root` (вход под `root`).
Приложение — `/home/deploy/apps/publisher_app`, владелец `deploy:deploy`.

> **Доступ к GitHub с сервера.** Remote — `git@github-publisher:Retyreg/VYUD-AI-Scheduler.git`,
> ключ `~deploy/.ssh/github_publisher_ed25519`, алиас `github-publisher` в
> `~deploy/.ssh/config`. Публичная часть зарегистрирована как **read-only deploy key** —
> проверено, `sudo -u deploy git fetch origin main` проходит (2026-08-14).
> Если fetch падает с `Permission denied (publickey)` — deploy key убрали из
> настроек репозитория или потеряли приватный ключ; вернуть его может только
> человек, у агента доступа в GitHub UI нет.

### Штатный путь — `scripts/deploy.sh`

```bash
ssh aistack-root 'cd /home/deploy/apps/publisher_app && bash scripts/deploy.sh'
ssh aistack-root 'cd /home/deploy/apps/publisher_app && bash scripts/deploy.sh --with-frontend'
ssh aistack-root 'cd /home/deploy/apps/publisher_app && bash scripts/deploy.sh --setup-venv'
```

Скрипт запускается **под root** (рестарт юнитов требует root) и сам сбрасывает
привилегии до `deploy` для всего, что трогает рабочее дерево. Что он делает
и почему это лучше ручных команд:

0. падает, если в дереве есть файлы не от `deploy`, или есть незакоммиченные правки;
1. `git fetch` + `git merge --ff-only` (не `pull`);
2. ставит зависимости (или пересоздаёт venv);
3. рестарт `publisher-api` и **ожидание живого `/health` до 60с** — деплой
   считается провальным с ненулевым кодом, если API не поднялся;
4. опционально `npm install && npm run build` + рестарт `publisher-frontend`;
5. печатает статус.

### Ручной путь (если скрипт недоступен)

```bash
ssh aistack-root '
  cd /home/deploy/apps/publisher_app && \
  sudo -u deploy git fetch origin main && \
  sudo -u deploy git merge --ff-only origin/main && \
  systemctl restart publisher-api && \
  sleep 5 && \
  systemctl status publisher-api --no-pager | head -20
'
# фронтенд — абсолютным путём, а не `cd frontend~` из текущего каталога:
ssh aistack-root '
  sudo -u deploy npm --prefix /home/deploy/apps/publisher_app/frontend~ run build && \
  systemctl restart publisher-frontend
'
```

Reels-воркер после изменений в `backend/services/reels/` или `reels_worker.py`
надо рестартовать отдельно — `deploy.sh` его не трогает:

```bash
ssh aistack-root 'systemctl restart vyud-reels-worker && systemctl status vyud-reels-worker --no-pager | head -10'
```

### Healthcheck

```bash
# ВАЖНО: путь /health, НЕ /api/health (последний отдаёт 404 {"detail":"Not Found"} — так и задумано)
sleep 5 && curl -s https://publisher.vyud.tech/health          # → {"status":"ok","version":...}
curl -s https://publisher.vyud.tech/api/ai/models | jq         # 200 — роутеры поднялись
curl -s -o /dev/null -w '%{http_code}\n' https://publisher.vyud.tech/api/accounts/   # 401 — тоже признак живого API
```
> ⚠️ **Не проверяй деплой через порт 8000.** Publisher слушает `127.0.0.1:8010`;
> на `:8000` живёт `vyud-api.service` (VYUD Studio API) и бодро отвечает 200 —
> легко принять чужой сервис за свой.
> После рестарта uvicorn+APScheduler поднимаются несколько секунд — немедленный
> curl может словить временный nginx **502**. Дай `sleep 5`.

### Логи

```bash
ssh aistack-root 'journalctl -u publisher-api -f --since "5 min ago"'
ssh aistack-root 'journalctl -u publisher-frontend -f --since "5 min ago"'
ssh aistack-root 'journalctl -u vyud-reels-worker -f --since "5 min ago"'
ssh aistack-root 'journalctl -u publisher-watchdog --since "1 hour ago" --no-pager'
```

### Экстренный рестарт

```bash
ssh aistack-root 'systemctl restart publisher-api publisher-frontend nginx'
```
> Сервер общий с основным стеком VYUD AI — рестартуем только `publisher-*`
> и `vyud-reels-worker`. `systemctl restart nginx` затрагивает соседей, но
> безопасен; всё остальное чужое — не трогаем.

---

## 🔐 Переменные окружения

Шаблон — `backend/.env.example` (корневой `.env.example` относится к легаси-прототипу
и к Reels-воркеру). Ключевое:

| Переменная | Зачем |
|---|---|
| `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY` | БД, Auth, Storage. Без service-ключа шедулер не стартует |
| `SUPABASE_JWT_SECRET` | только для legacy HS256-токенов |
| `ENCRYPTION_KEY` | Fernet-ключ для токенов и BYOK. Потеря = все сохранённые токены нечитаемы |
| `OPENAI_/ANTHROPIC_/GOOGLE_AI_/GROQ_/HUGGINGFACE_/OPENROUTER_API_KEY` | наши ключи провайдеров |
| `OPENROUTER_IMAGE_MODEL` | опционально; дефолт `google/gemini-2.5-flash-image` |
| `LLM_MAX_OUTPUT_TOKENS` | дефолт 4096 (не 1024: у Opus 5 / Sonnet 5 thinking включён по умолчанию и делит бюджет с ответом) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBHOOK_SECRET`, `PUBLIC_BASE_URL` | постинг, Stars-платежи, авторегистрация вебхука на старте |
| `OK_APP_ID/KEY/SECRET`, `OK_REDIRECT_URI` | OK.ru — **не заполнены в проде** |
| `X_CLIENT_ID/SECRET`, `X_REDIRECT_URI` | X OAuth 2.0 |
| `TGSTAT_API_KEY` | просмотры постов Telegram (Bot API их не даёт) |
| `MONETIZATION_ENABLED` | гейт кредитов, читается при каждом вызове |
| `ADMIN_USER_IDS` | список uuid для `/api/admin/*` |
| `ALLOWED_ORIGINS` | CORS |
| `WHISPER_*`, `REELS_*`, `FFMPEG_BIN`/`FFPROBE_BIN` | только для `reels_worker.py` |

---

## 📌 Текущий функционал

| Функция | Статус |
|---------|--------|
| Календарь постов, черновики, создание с превью | ✅ |
| Автопостинг: Telegram, LinkedIn, VK, Instagram, X | ✅ |
| OK.ru | ✅ код, ⏳ ключи в проде |
| Статусная машина + ретраи с backoff | ✅ |
| AI генерация постов (22 модели, 6 провайдеров) | ✅ |
| Верификация выходов LLM + авто-починка | ✅ |
| AI контент-план + разворачивание пункта в пост | ✅ |
| Генерация изображений (OpenRouter Unified Image API) | ✅ |
| Редактор промптов (CRUD + preview) | ✅ |
| Медиа: картинки и документы в Supabase Storage | ✅ |
| Reels Studio (whisper + ffmpeg, караоке-субтитры) | ✅ |
| BYOK — свои ключи провайдеров | ✅ |
| Монетизация: Telegram Stars → кредиты, paywall | ✅ |
| Health-check аккаунтов + алерты о протухших токенах | ✅ |
| Аналитика постов (Telegram через TGStat) | ✅ |
| Аналитика LinkedIn | ❌ partner-gated API, 403 ACCESS_DENIED |
| Локализация RU/EN | ✅ |
| SSL, watchdog, версионированные systemd-юниты | ✅ |

---

## 🗺️ Что ещё не сделано

Всё, что было в старом роадмапе как «высокий приоритет» (SocialProvider,
VK, статусная машина, промпт-редактор, медиа, генерация изображений), —
**отгружено** (PR #49–#75). Открытое:

| Фича | Приоритет | Описание |
|------|-----------|----------|
| Public REST API + API-keys для интеграций | Средний | N8N / Make.com. Таблица `user_api_keys` сейчас про BYOK, а не про доступ к нашему API |
| Аналитика для VK / Instagram / X | Средний | бесплатные API платформ; LinkedIn закрыт партнёрским гейтом |
| Rich text редактор | Средний | Tiptap для Svelte или Editor.js |
| Видео в VK / LinkedIn | Средний | Reels V1 умеет только Telegram |
| CI (прогон pytest на PR) | Средний | сейчас тесты гоняются руками |
| Сжатие изображений при загрузке | Низкий | меньше storage и трафика |
| Browser extension | Низкий | Chrome MV3 |
| Отдельный SaaS с тарифами / Stripe | Низкий | сейчас только Telegram Stars |

---

## 🤝 Связь с экосистемой VYUD

| Продукт | URL / Адрес | Назначение |
|---------|-------------|------------|
| **VYUD AI** (web) | app.vyud.online | Основное приложение (Streamlit) — курсы из документов |
| **VYUD Bot** | @VyudAiBot | Telegram-бот для генерации тестов |
| **VYUD Publisher** | publisher.vyud.tech | AI-контент + автопостинг (этот проект) |
| **VYUD CRM** | crm.vyud.online | CRM для экспертов (Streamlit, порт 8502) |
| **VYUD HIRE** | @VyudHireBot | AI-платформа управления талантами |
| **B2B лендинг** | vyud.tech | Корпоративные клиенты |
| **B2C лендинг** | vyud.online | Индивидуальные пользователи |
| **Админ-панель** | :8503 | Аналитика пользователей |

- **VPS Publisher:** `38.180.108.141`, SSH-алиас `aistack-root`
- **VPS основной VYUD AI:** `38.180.229.254` (app.vyud.online, crm.vyud.online) — отдельная машина
- **VPS VYUD HIRE:** `78.140.246.158`

---

## 📚 Документация в репозитории

| Файл | О чём |
|---|---|
| `README.md` | обзор, стек, деплой, API-справочник |
| `docs/ADMIN_ONBOARDING.md` | подключение каналов, два токена VK, разбор частых проблем (RU) |
| `docs/MONETIZATION.md` | контекст по кредитам и Stars (частично отстал — см. выше) |
| `docs/REELS_STUDIO.md` | архитектура Reels, ENV, деплой воркера |
| `docs/SPRINT_PRD.md` | PRD ночного спринта 2026-06-24, историческая справка |
| `backend/OK_SETUP.md` | пошаговое создание приложения OK.ru |
| `scripts/systemd/README.md` | юниты, зачем watchdog, лимиты рестартов |
| `llm-audit-report.md`, `PR_DESCRIPTION.md` | аудит LLM-слоя 2026-07-27 |
| `prompts/_archive/` | снимок системных промтов из БД |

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

Комментарии в этом проекте объясняют **почему**, а не «что» — посмотри
`services/providers/base.py` или `scripts/systemd/*.service` и держи ту же
плотность. Комментарий, фиксирующий грабли («без `--max-time` curl висит вечно»),
ценнее трёх, пересказывающих сигнатуру.

### При дебаге
```
1. Симптом: [что сломалось]
2. Вероятная причина: [гипотеза]
3. Диагностика: [команды для проверки]
4. Решение: [конкретные шаги]
```
Начинай всегда с: `/health` → `systemctl status` → `journalctl` → `curl` эндпоинта → код.

### При ревью идеи
- Идея хорошая → поддержи и предложи реализацию
- Есть риски → назови прямо + альтернатива
- Идея плохая → скажи честно, объясни почему, дай лучший путь

### Ветки и база кода (ПРОЧИТАЙ ПЕРЕД ЛЮБОЙ ФИЧЕЙ)
Источник правды один — **`origin/main`**. На машинах лежат устаревшие клоны и
ветки (`~/vyud-backend`, `feature/automation`, `feat/prod-uncommitted-wip`,
workbench-снапшоты в `~/Claude/Projects/`) — они **НЕ прод** и расходятся с trunk;
один такой чекаут отставал на 144 коммита.

1. Всегда: `git fetch origin` → ветку режь от `origin/main`.
2. Перед тем как строить или деплоить — сверь реальный прод:
   `ssh aistack-root 'cd /home/deploy/apps/publisher_app && sudo -u deploy git log --oneline -1'`.
   Сервер может отставать от `origin/main` на пару коммитов — это норм, но база
   для работы = `origin/main`.
3. Прежде чем реализовывать фичу — проверь, нет ли её УЖЕ на trunk (грепни
   эндпоинт/компонент). Половина «новой» работы может быть уже в проде.

### Чего НЕ делать
- ❌ НЕ ветвиться от локальных копий репо — только от `origin/main` после `git fetch`
- ❌ НЕ предлагать Prisma, Next.js, Temporal или NestJS — стек зафиксирован
- ❌ НЕ возвращаться к Supabase Python SDK без явного запроса
- ❌ НЕ трогать легаси в корне (`app.py`, `streamlit_app.py`, `*_poster.py`) при работе над v2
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
- OpenRouter: https://openrouter.ai/docs
- Telegram Bot API: https://core.telegram.org/bots/api
- Telegram Stars / Payments: https://core.telegram.org/bots/payments-stars
- LinkedIn API: https://learn.microsoft.com/en-us/linkedin/
- VK API: https://dev.vk.com/ru/method
- OK API: https://apiok.ru/
