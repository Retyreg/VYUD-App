# Reconcile Report — billing v3.0 (main) vs credits module (feature/automation)

> Read-only анализ. Ничего не закоммичено/смержено. Файл оставлен **untracked**.
> Сравнение ссылок после `git fetch origin`:
> - `origin/main` = `53d66bf` — *feat(billing): Telegram Stars billing, quotas, sales bot, landing (v3.0)*
> - `feature/automation` = `1df8797` (= `origin/feature/automation`) — credits-модуль
> - merge-base = `87f3186`; расхождение: main +9 коммитов / feature +21 коммит.

---

## 1. Что такое billing v3.0 на `main`

**Модель:** полноценный фримиум — **подписки (recurring) + тарифные квоты + разовые доп-пакеты** как upsell сверх квоты. Это НЕ просто разовые покупки.

**Тарифы (`services/limits.py → TARIFFS`)** — месячные квоты:

| Тариф | Каналы | Текст/мес | Картинки/мес | Модели |
|-------|-------:|----------:|-------------:|--------|
| free | 3 | 30 | 0 | только дешёвые (Flash/Groq/HF) |
| pro | 7 | 500 | 30 | все 11 |
| business | 20 | ∞ | 150 | все 11 |

**Продукты (`services/billing.py → PRODUCTS`)** — оплата только в Stars:
- `sub_pro` — 450 ⭐/мес (recurring), `sub_business` — 1300 ⭐/мес (recurring);
- разовые паки сверх квоты: `credits_text_100` (100⭐), `credits_image_50` (200⭐), `content_plan_30` (150⭐).

**Файлы, добавленные/изменённые на main (since merge-base):**
- новые: `backend/routers/billing.py`, `backend/services/billing.py`, `backend/services/limits.py`, `backend/migrations/20260615_publisher_billing.sql`, `bot/main.py`, `frontend~/src/routes/lp/+page.svelte`;
- правки: `backend/main.py` (монтаж роутера), `backend/routers/ai.py` (enforcement квот), `backend/services/analytics.py`, `backend/services/linkedin.py` (LinkedIn REST API), `backend/.env.example`, `CLAUDE.md` (399 строк).

**Таблицы/RPC:** миграция **переиспользует общие экосистемные таблицы** `users_credits`, `payments_log`, `generation_logs`, `publisher_accounts` (НЕ создаёт свои). Добавляет: уникальный индекс на `payments_log.telegram_payment_id` (идемпотентность), колонки `status`/`refunded_at` в `payments_log`, `tg_subscription_charge_id`/`subscription_is_recurring` в `users_credits`. RPC: `apply_stars_payment(...)`, `consume_credits(bigint, int)`, `refund_stars_payment(varchar)` — SECURITY DEFINER, REVOKE от anon/authenticated.

**Идентификация:** по **`telegram_id` (bigint)**. Квоты считаются из `generation_logs` по telegram_id.

**Платёжный провайдер:** **только Telegram Stars** (`currency="XTR"`, `subscription_period=2592000`). Карт/ЮKassa/Stripe **нет**.

**Авторизация:** **JWT/JWKS отсутствует**. Бэкенд ходит в Supabase под service_key; пользователь идентифицируется параметром `telegram_id`. Эндпоинты `GET /api/billing/usage?telegram_id=...` и `/subscription` **без аутентификации** — кто угодно может запросить чужой telegram_id (⚠️ дыра).

**Точки входа (две):**
1. отдельный **aiogram-бот** `bot/main.py` (long polling, systemd `publisher-bot`, `PUBLISHER_BOT_TOKEN`);
2. вебхук `POST /api/billing/telegram-webhook` (секрет-заголовок).

**Смонтирован ли роутер?** **ДА.** В `origin/main:backend/main.py`:
```python
from routers import accounts, ai, analytics, auth, billing, posts, prompts
app.include_router(billing.router)  # prefix "/api/billing"
```
То есть на ветке `main` billing **активен (не черновик)**. Миграция по своему заголовку **уже применена к боевому проекту VyudAI 15.06.2026**. (Факт деплоя кода на сервер из репозитория не подтверждается — в заметках проходит как «server deploy pending SSH»; в репо не проверяемо.) **Тестов нет** — на `main` каталога `backend/tests/` не существует.

---

## 2. Что в `feature/automation` (наш credits-модуль)

Кратко (полностью — `docs/MONETIZATION.md`):
- **Модуль `backend/payments/`**: `auth.py` (JWKS), `credits.py` (CreditsService), `credits_config.py` (PACKAGES/CREDIT_COSTS/`monetization_enabled`), `deps.py` (`require_credits`), `routes_credits.py`, `telegram_stars.py`.
- **Модель:** только **разовые пакеты** (Start 150⭐/100, Pro 600⭐/500, Agency 2000⭐/2000). Подписок/квот нет.
- **Таблицы (`001_credits.sql`, свои):** `credit_balances`, `credit_transactions`, `star_purchases`, `telegram_links`, `telegram_link_tokens`. **RPC:** `add_credits`, `consume_credits(uuid,…)`, `apply_purchase`, `reverse_purchase`. RLS + GRANT'ы service_role.
- **Идентификация:** по **Supabase `auth.users.uuid`**; связь telegram→uuid через `telegram_links` (одноразовые deep-link токены).
- **Auth:** **JWKS ES256/RS256 + HS256-фолбэк** (`PyJWT[crypto]`).
- **Kill-switch:** `MONETIZATION_ENABLED` (рестарт, без передеплоя).
- **Тесты:** 50 (gating ON/OFF, идемпотентность, рефанд, парсинг флага).
- Вебхук `POST /api/telegram/webhook` на **том же FastAPI-процессе**, без отдельного бота.

---

## 3. Конфликты при слиянии

### Файловые (по `git merge-tree origin/main feature/automation`)
| Файл | Тип |
|------|-----|
| `CLAUDE.md` | CONFLICT (add/add) — обе ветки переписали |
| `backend/main.py` | CONFLICT (content) — разные импорты/монтаж роутеров |
| `backend/routers/ai.py` | CONFLICT (content) — billing-квоты vs credits-гейтинг |
| `frontend~/src/routes/lp/+page.svelte` | CONFLICT (add/add) — два разных лендинга |

Новые файлы каждой стороны (billing.py/limits.py/bot/migration 20260615 ↔ payments/*/001_credits.sql/tests/docs) **не дают файловых конфликтов** — их нет на противоположной стороне. Но семантические коллизии серьёзнее файловых:

### Семантические / рантайм-коллизии (не ловятся merge-tree)
1. **Коллизия имени RPC `consume_credits`.** billing: `consume_credits(bigint, int)`; ours: `consume_credits(uuid, int, text, text)`. В Postgres это **разные перегрузки** (по сигнатуре уживутся), но на одной БД получаем две функции с одним именем и противоположной семантикой/идентификатором — источник багов и путаницы. Реальная коллизия.
2. **Расхождение идентичности: `telegram_id bigint` vs `auth.users uuid`.** billing привязывает деньги к telegram_id; ours — к uuid (а telegram_id маппится через `telegram_links`). Это два несовместимых способа отвечать на вопрос «чей это баланс».
3. **Двойной леджер.** billing пишет в `users_credits`/`payments_log` (общие экосистемные); ours — в `credit_balances`/`star_purchases` (свои). Запущенные вместе = два независимых источника правды о балансе.
4. **Один бот — один вебхук.** У токена бота может быть только один `setWebhook` URL. billing слушает `/api/billing/telegram-webhook` (+ ещё отдельный polling-бот), ours — `/api/telegram/webhook`. Одновременно оба активными быть не могут. Операционный конфликт даже без файлового.
5. **`main.py`.** main монтирует `billing.router`; ours — `credits_router` + `admin.router`. Контентный конфликт (см. выше).
6. **`ai.py`.** main вписал quota-enforcement (`limits.check_and_consume` по telegram_id) в generate-post/content-plan; ours — `require_credits`/per-day consume по uuid. Правки тех же хендлеров → конфликт.
7. **Env-переменные.** billing: `SUPABASE_SERVICE_KEY`, `PUBLISHER_BOT_TOKEN`, `BILLING_ADMIN_TOKEN`. ours: `SUPABASE_SERVICE_ROLE_KEY`, `TELEGRAM_BOT_TOKEN`, `ADMIN_USER_IDS`, `SUPABASE_JWT_SECRET`. Общий — только `TELEGRAM_WEBHOOK_SECRET`. (Это и есть техдолг «два имени сервисного ключа» из §6 docs.)
8. **`requirements.txt` — НЕ конфликтует.** main файл не трогал; ours добавил `PyJWT[crypto]>=2.8`. Слияние чистое (просто добавление строки).

---

## 4. Функциональное сравнение

| Критерий | billing v3.0 (`main`) | credits (`feature/automation`) |
|----------|------------------------|--------------------------------|
| Модель оплаты | Подписки (recurring) + тариф-квоты + разовые паки | Только разовые пакеты кредитов |
| Платёжные рельсы | Telegram Stars (XTR) | Telegram Stars (XTR) |
| Не-Telegram оплата (карты/ЮKassa) | ❌ нет | ❌ нет |
| Идентификация | telegram_id (bigint) | Supabase uuid + telegram_links |
| Авторизация ES256/JWKS | ❌ нет (по telegram_id, часть эндпоинтов без auth) | ✅ JWKS ES256/RS256 + HS256 |
| Квоты/freemium | ✅ free/pro/business | ❌ нет |
| Подписки/автопродление | ✅ (editUserStarSubscription) | ❌ нет |
| Лендинг `/lp` | ✅ свой | ✅ свой (другой) |
| Sales-бот | ✅ aiogram, polling | ❌ (вебхук-хендлер вместо бота) |
| Идемпотентность платежей | ✅ unique telegram_payment_id | ✅ unique telegram_payment_charge_id |
| Kill-switch гейтинга | ❌ нет | ✅ MONETIZATION_ENABLED |
| Тесты | ❌ 0 | ✅ 50 |
| Таблицы | переиспользует общие экосистемные | свои изолированные |
| Статус БД-миграции | ✅ применена на проде (15.06) | ⏳ не применялась |
| Роутер активен | ✅ смонтирован на main | смонтирован на feature |
| Готовность к проду | модель готова и мигрирована, но без auth/тестов | покрыт тестами/auth, но проще и не выкачен |

---

## 5. Что ценно и переносимо НЕЗАВИСИМО от выбора

**Из `feature/automation`:**
- **JWKS-auth (`payments/auth.py`)** — главный актив; закрывает дыру billing (эндпоинты без аутентификации). Новые Supabase-проекты подписывают ES256 — без этого логин в принципе сломается.
- **`telegram_links` + deep-link токены** — корректный мост telegram_id ↔ Supabase uuid (именно то, чего не хватает billing для нормальной авторизации).
- **50 тестов** + httpx-mock паттерн (`backend/tests/`, conftest) — переносимы на любую модель.
- **`MONETIZATION_ENABLED`** — выключить монетизацию на проде рестартом.
- **Явные GRANT'ы service_role** в миграции (на случай выключенного «expose new tables»).

**Из billing v3.0:**
- **Подписочно-квотная модель** (`limits.py`, `TARIFFS`, `generation_logs`-счётчик) — более высокий LTV, чем разовые паки; уже мигрирована.
- **Лендинг `/lp`** (более проработанный, RU-маркетинг).
- **Sales-бот `bot/main.py`** (aiogram, FSM-воронка) — то, чего нет в credits.
- **Recurring-подписки** (Stars subscription_period) и **idempotency-инфраструктура** на общих таблицах.

---

## 6. Рекомендация и 3 стратегии

> Выбор по сути — **продуктовое решение**, а не техническое: переносимо почти всё. Решают **два вопроса**, и оба сейчас открыты:
> 1. **Какая модель монетизации нужна бизнесу** — подписки + freemium-квоты (billing) или разовые пакеты (credits)?
> 2. ~~billing реально выкачен в прод или только мигрирована БД?~~ **ЗАКРЫТО (проверено 19.06.2026): billing в проде НЕ активен.** `GET https://publisher.vyud.tech/health` → `{"status":"ok","version":"2.1.0"}` — прод крутит **старый билд 2.1.0** (billing v3.0 в `main:backend/main.py` объявляет `version="3.0.0"`). `GET /api/billing/products` → **404** и `GET /api/credits/packages` → **404**: на работающем сервере **не смонтированы ни billing, ни credits**. То есть БД-миграция billing применена (15.06), но **код v3.0 на сервер не выехал** («deploy pending SSH»). ⇒ аргумент «billing уже живёт, не трогать» для (б) **полностью отпадает**; чистое поле для деплоя любого из подходов. *(Подтверждение на уровне systemd — `ssh root@38.180.243.126 'systemctl status publisher-api; cd /root/publisher_app && git log -1 --oneline'` — за человеком: SSH к боксу из CI/локали недоступен.)*
>
> **Сигнал намерения (важно для веса):** «на main» здесь — это лишь порядок слияния, а не направление продукта. По датам наоборот: billing-миграция — 15.06, а файлы `payments/` — **17–19.06 (новее)**; ветка credits = +21 коммит с тестами/JWKS-auth/RLS/kill-switch, и **весь этот тред был «подготовкой выката монетизации в прод» именно для credits** (включая `docs/MONETIZATION.md` как «канонический документ»). То есть credits похож на **осознанный пивот**, а billing — на более раннюю работу, просто раньше попавшую в main.

### (а) credits — канон, billing убрать/заархивировать  ★ рекомендуемый дефолт
- **Когда:** разовые пакеты как старт монетизации (подписки можно добавить позже, поверх протестированного, безопасного по auth кода). **Условие подтверждено:** billing-код по факту **не** обслуживает прод (мигрирована только БД) — см. §6 вопрос 2.
- **Минусы:** теряются подписки, квоты, sales-бот; **обнуляется уже применённая прод-миграция** billing (две схемы на одной БД); выкинута бóльшая часть v3.0.
- **Git-план:**
  - PR #9 → **смержить в main** (станет каноном).
  - main.py: оставить credits-роутер, убрать `include_router(billing.router)`.
  - billing-файлы → переместить в `_archive/billing/` (как уже заархивирована старая billing-миграция в CLAUDE.md); `bot/main.py` отключить (systemd `publisher-bot` stop/disable).
  - Миграции: применить `001_credits.sql`; миграцию billing не откатывать (аддитивна), но RPC `consume_credits(bigint,int)` пометить deprecated.
  - Один setWebhook → на `/api/telegram/webhook`.

### (б) billing v3.0 — канон, из credits взять только полезное
- **Когда:** подписки/freemium — **подтверждённое** требование на ближайший срок **И** billing-код реально выкачен в прод (оба условия, иначе см. (а)).
- **Что портировать из нашей ветки:** `payments/auth.py` (JWKS) + `telegram_links` как слой аутентификации перед billing-эндпоинтами (закрыть дыру `usage?telegram_id=`); набор тестов под billing; `MONETIZATION_ENABLED` как гейт в `limits.check_and_consume`; `PyJWT[crypto]` в requirements.
- **Минусы:** billing без тестов/auth сейчас — портирование auth нетривиально (привязать telegram_id-логику к uuid через telegram_links); часть работы credits не пригодится.
- **Git-план:**
  - **PR #9 НЕ мержить «как есть»** → перенацелить: закрыть как полный продукт, но из ветки **выбрать (cherry-pick) только** коммиты JWKS-auth, тестов, флага, GRANT'ов; завести новый PR `feat(billing): auth+tests+killswitch` против main.
  - Миграции: billing уже на проде; `001_credits.sql` целиком **не применять** — взять из неё только нужные GRANT'ы/телеграм-линки, если решим маппить uuid.
  - main.py: остаётся billing; добавить JWT-зависимость на billing-роуты.
  - Один setWebhook → на billing (`/api/billing/telegram-webhook`) ИЛИ polling-бот (одно из двух).

### (в) совместить (подписки billing + разовые паки credits на одном балансе)
- **Когда:** хотим и подписки, и разовые паки на едином балансе кредитов.
- **Минусы:** **максимальный риск** — нужно свести две модели идентичности (telegram_id ↔ uuid) и два леджера (`users_credits` ↔ `credit_balances`) в один; унифицировать `consume_credits`; один вебхук. Самый дорогой путь.
- **Git-план:**
  - Сначала **спайк** (design-doc) единой схемы: один баланс (вероятно на uuid с обязательным telegram_links), один `consume_credits`, подписки billing начисляют на тот же баланс.
  - PR #9 заморозить; новый интеграционный branch `feat/unified-billing` от main; переносить credits-auth/tests, переписывать billing-RPC под единый баланс.
  - Миграция-мостик: backfill/маппинг telegram_id→uuid; депрекейт дублирующих RPC. Прогон только после тестов на изолированной БД.

---

## Сжатое резюме

- **billing v3.0** — это фримиум-монетизация VYUD Publisher на Telegram Stars: **подписки (pro 450⭐/business 1300⭐, recurring) + месячные тариф-квоты (free/pro/business) + разовые доп-пакеты**, плюс sales-бот (aiogram) и лендинг. Идентификация по `telegram_id`, переиспользует общие экосистемные таблицы. Карт/ЮKassa нет. **JWT-аутентификации нет** (часть эндпоинтов открыта), **тестов нет**.
- **Активен ли на проде: НЕТ (проверено 19.06.2026).** Роутер смонтирован на ветке `main`, и БД-миграция применена (VyudAI, 15.06.2026), **но код v3.0 на сервер не выехал**: прод `/health` отдаёт `version 2.1.0` (а v3.0 объявляет `3.0.0`), `/api/billing/products` и `/api/credits/packages` → **404**. На сервере работает старый билд, ни billing, ни credits не обслуживают трафик.
- **Рекомендация — остался один открытый вопрос: модель монетизации** (подписки/freemium vs разовые пакеты). Второй (billing в проде?) **закрыт: НЕ в проде** — поле чистое, «не трогать живой billing» больше не сдерживает. **«На main» — не аргумент:** по датам и объёму работы (payments/ новее billing на 2–4 дня, +21 коммит с тестами/JWKS/флагом, весь тред — подготовка credits к проду) credits выглядит как осознанный пивот.
  - **Дефолт → (а): credits канон.** Прод не обслуживает ни один из подходов, credits новее/протестирован/безопасен по auth и уже подготовлен к выкату; billing заархивировать, подписки добавить позже поверх него. Это ближе всего к сигналу намерения и к фактическому состоянию прода.
  - **(б) billing-канон** оправдан, только если подписки/freemium — подтверждённое near-term требование **и** billing уже живёт в проде; тогда из credits портировать JWKS-auth + telegram_links (закрыть дыру billing с эндпоинтами без auth), тесты и `MONETIZATION_ENABLED`.
  - **(в) совмещение** — идеальный, но самый дорогой/рискованный конечный итог (свести telegram_id↔uuid и два леджера в один); оправдан лишь при явной цели «единый баланс: подписки + разовые паки».
  - В любом случае **PR #9 не мержить «как есть»** до этого решения — он несёт всю credits-схему/роуты, которые при выборе (б)/(в) конфликтуют с billing по §3.
