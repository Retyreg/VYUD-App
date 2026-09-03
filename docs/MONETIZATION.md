# VYUD Publisher — монетизация (контекст проекта)

> Единый документ контекста по монетизации. Источник истины — **код**
> (`backend/payments/*`, `backend/migrations/001_credits.sql`, `frontend~/`).
> Если код и этот документ разойдутся — прав код, документ нужно поправить.
> Вся монетизация живёт в ветке `feature/automation`; в `main` не смержено,
> в прод не выкачено (см. §7–8).

---

## 1. Обзор

Монетизация VYUD Publisher построена на **Telegram Stars (валюта `XTR`)** по модели
**«кредиты / пакеты»** — это разовые покупки кредитов (НЕ подписка: счёт выставляется
без `subscription_period`). Пользователь покупает пакет кредитов за Stars, кредиты
списываются за платные действия.

### Пакеты (`backend/payments/credits_config.py` → `PACKAGES`)

| id | Название | Кредиты | Цена | Описание |
|--------|----------|--------:|------:|----------|
| `start`  | Start  | 100  | 150 ⭐  | «to try things out» |
| `pro`    | Pro    | 500  | 600 ⭐  | «best for regular posting» |
| `agency` | Agency | 2000 | 2000 ⭐ | «for heavy / multi-client use» |

Старшие тарифы дают лучший курс кредитов за звезду (объёмная скидка). Цены меняются
только правкой этих чисел.

### Стоимость действий (`credits_config.py` → `CREDIT_COSTS`)

| Действие (ключ)      | Кредитов | Где списывается |
|----------------------|---------:|-----------------|
| `ai_generate`        | 1        | генерация поста ИИ |
| `content_plan_day`   | 1        | за **каждый день** контент-плана |
| `publish`            | 1        | публикация поста сейчас |
| `schedule`           | 1        | планирование поста |
| `analytics_refresh`  | 2        | live-обновление метрик |

`WELCOME_CREDITS = 0` — бесплатных стартовых кредитов нет (фримиум выключен).

---

## 2. Архитектура

### Backend — пакет `backend/payments/`

| Модуль | Роль |
|--------|------|
| `auth.py` | FastAPI-зависимость `get_current_user_id` — верификация Supabase JWT (JWKS ES256/RS256 + HS256-фолбэк). Возвращает `sub` (Supabase user id). |
| `credits.py` | `CreditsService` — работа с Supabase через **service_role** по PostgREST. Все мутации кредитов идут через security-definer RPC. Методы: `balance`, `transactions`, `add`, `consume`, `record_purchase`, `mark_refunded`, `telegram_id_for_charge`, привязка аккаунта (`create_link_token`, `redeem_link_token`, `user_for_telegram`). |
| `credits_config.py` | Конфиг цен: `PACKAGES`, `CREDIT_COSTS`, `WELCOME_CREDITS`, `package_or_none()`. Единственное место с цифрами тарифов. |
| `deps.py` | Общие зависимости: `get_credits`, `get_stars` (берут сервисы из `app.state`) и **`require_credits(action)`** — списывает кредит ДО эндпоинта и **авто-рефандит**, если эндпоинт упал; при нехватке кидает `402` со списком пакетов. |
| `routes_credits.py` | FastAPI-роутер: эндпоинты `/api/credits/*` и `/api/telegram/webhook`. |
| `telegram_stars.py` | `TelegramStars` — тонкая обёртка над Bot API + диспетчер апдейтов: `/start <token>` (привязка), `/buy`·`/credits` (пакеты), `/balance`, `/refund` (админ), `sendInvoice`, `pre_checkout`, `successful_payment`, `refundStarPayment`. Работает **через вебхук на том же FastAPI-процессе**, без bot-фреймворка. |

### БД — `backend/migrations/001_credits.sql`

Идемпотентная миграция (запускается один раз в Supabase SQL Editor).

**Таблицы:**
- `credit_balances` — текущий баланс (одна строка на пользователя, `balance >= 0`).
- `credit_transactions` — append-only леджер каждого изменения (аудит): `delta`, `balance_after`, `reason`, `ref`.
- `star_purchases` — по строке на успешную покупку; `telegram_payment_charge_id` **UNIQUE** ⇒ идемпотентность начисления; флаг `refunded`.
- `telegram_links` — связка `telegram_id → user_id` (Supabase auth).
- `telegram_link_tokens` — одноразовые deep-link токены привязки (с `expires_at`, `used`).

**RPC (security definer, `search_path = public`):**
- `add_credits(p_user, p_amount, p_reason, p_ref)` — атомарно начислить, вернуть новый баланс.
- `consume_credits(p_user, p_cost, p_reason, p_ref)` — атомарно списать; вернуть новый баланс или **-1** при нехватке.
- `apply_purchase(p_user, p_telegram_id, p_package, p_credits, p_stars, p_charge_id)` — вставить покупку (по уникальному charge_id) и начислить в одной транзакции; вернуть баланс или **NULL**, если charge уже обработан (ретрай вебхука).
- `reverse_purchase(p_charge_id)` — пометить `refunded`, списать кредиты (не ниже нуля), записать в леджер; вернуть баланс или **NULL**, если уже возвращено / не найдено.

**RLS:** включён на всех пяти таблицах. Политики `select` «свой ряд» (`auth.uid() = user_id`)
на `credit_balances`, `credit_transactions`, `star_purchases`, `telegram_links`.
У `telegram_link_tokens` **политик нет намеренно** — токены доступны только service_role,
через Data API наружу не отдаются. Запись везде — только через security-definer RPC или service_role.

**GRANT'ы service_role** (в конце миграции — обязательны при выключенном «expose new tables», см. §6):
```sql
grant usage on schema public to service_role;
grant all privileges on all tables    in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;
grant execute       on all functions  in schema public to service_role;
```

**REVOKE у всех остальных — обязателен, а не гигиена.** Функции выше —
`security definer`, то есть внутри работают правами владельца и обходят RLS,
а проверки вызывающего в них нет: `user_id` и сумма приходят аргументами.
Postgres при этом выдаёт `EXECUTE` роли `PUBLIC` на любую новую функцию
по умолчанию. Без отзыва прав `POST /rest/v1/rpc/add_credits` открыт под
публичным anon-ключом, и любой рисует себе баланс. Отозвано в
`002_revoke_public_execute.sql` (прод — 03.09.2026), там же разбор:

```sql
revoke execute on function public.add_credits(uuid, integer, text, text)
    from public, anon, authenticated;
-- то же для consume_credits, apply_purchase, reverse_purchase
alter default privileges for role postgres in schema public
    revoke execute on functions from public;
```

Проверка, что дыра закрыта:
`select has_function_privilege('anon','public.add_credits(uuid,integer,text,text)','execute');`
— должно быть `false`.

### Эндпоинты

| Метод + путь | Доступ | Назначение |
|--------------|--------|------------|
| `GET  /api/credits/packages` | публично | список пакетов |
| `GET  /api/credits/balance` | JWT | баланс текущего пользователя |
| `GET  /api/credits/transactions` | JWT | последние записи леджера |
| `POST /api/credits/link-token` | JWT | выдать токен + `deep_link` `t.me/<bot>?start=<token>` |
| `POST /api/telegram/webhook` | секрет-заголовок | апдейты Telegram (вебхук) |
| `POST /api/admin/refund` | admin (см. ниже) | рефанд покупки Stars + реверс кредитов |

Роутеры монтируются в `backend/main.py`: `credits_router` без префикса; `admin.router`
с префиксом `/api/admin`.

### Гейтинг (списание кредитов на платных эндпоинтах)

- `POST /api/ai/generate-post` — через зависимость `Depends(require_credits("ai_generate"))`.
- `POST /api/analytics/refresh` — через `Depends(require_credits("analytics_refresh"))`.
- `POST /api/posts` (publish/schedule) — списывает **напрямую** через `CreditsService.consume`
  (ключ `publish` или `schedule` по статусу поста), с тем же паттерном «списать до работы / рефанд при ошибке».
- `POST /api/ai/content-plan` — списывает **напрямую**: `content_plan_day × days`
  (диапазон `days` 1..30 валидируется ДО списания), рефанд при ошибке.

> Нюанс: единый паттерн один и тот же (charge-before-work + auto-refund-on-error),
> но `ai/generate-post` и `analytics/refresh` используют зависимость `require_credits`,
> а `posts` и `content-plan` — ручной `consume`/`add` через `CreditsService` (нужен
> переменный размер списания / доступ к телу запроса). Все списания и при нехватке
> возвращают `402` с телом `{error:"insufficient_credits", needed, action, packages}`.

### Фиче-флаг `MONETIZATION_ENABLED` (kill-switch гейтинга)

Глобальный переключатель монетизации. Читается **в момент запроса** функцией
`payments/credits_config.py → monetization_enabled()`, поэтому **выключить гейтинг
на проде можно одним рестартом — без передеплоя логики**.

- Парсинг: `"1" / "true" / "yes"` (без учёта регистра, с обрезкой пробелов) → **включено**.
  Любое другое значение (`0`, `false`, `no`, пусто) → **выключено**. Переменная не задана → **включено** (default `True`).
- **Включён** (по умолчанию): текущее поведение — списание кредитов + авто-возврат при ошибке + `402` при нуле.
- **Выключен:** все гейтнутые эндпоинты отрабатывают **бесплатно** — ничего не списывается,
  `402` не возникает, возвращать нечего. Это касается обоих стилей гейтинга:
  - зависимость `require_credits` (`ai/generate-post`, `analytics/refresh`) отдаёт no-op `CreditHold(cost=0)`;
  - прямые списания (`posts` publish/schedule, `ai/content-plan`) пропускаются.
- **Авторизация и валидация не меняются:** JWT по-прежнему обязателен; например, валидация
  `days` 1..30 у контент-плана срабатывает независимо от флага.
- **`GET /api/credits/packages` и баланс работают всегда**, при любом значении флага.

> Как выключить монетизацию на проде: в `backend/.env` задать `MONETIZATION_ENABLED=0`
> → `systemctl restart publisher-api`. Включить обратно: убрать переменную (или `=1`) → рестарт.

### Frontend (`frontend~/`)

- **Settings → «Подписка и кредиты»** (`src/routes/settings/+page.svelte`): баланс
  (`GET /api/credits/balance`), список пакетов (`GET /api/credits/packages`), кнопка
  **Connect Telegram** (берёт `link-token` и открывает бота через `$lib/credits → openBot`).
- **Paywall-модалка** (`src/lib/PaywallModal.svelte` + стор `src/lib/stores/paywall.ts`):
  открывается глобально при `402`.
- **Перехват в `src/lib/api.ts`**: на `402` с телом `insufficient_credits` (на верхнем
  уровне или под `detail`) вызывает `openPaywall(packages)`; оригинальный `Response`
  не меняется, чтобы вызывающий код продолжал работать.
- **Публичный `/lp`** (`src/routes/lp/+page.svelte`): лендинг; в гварде
  `src/routes/+layout.svelte` маршрут в `PUBLIC_ROUTES = ['/login','/register','/lp']`.

---

## 3. Платёжный поток

**Покупка (разовый пакет кредитов):**
1. `/buy` (или `/credits`) в боте → показываем 3 пакета кнопками.
2. Кнопка → `sendInvoice(currency="XTR", provider_token="")` **без** `subscription_period`;
   `payload="pkg:<id>"` возвращается нам обратно.
3. Telegram → `pre_checkout_query` → отвечаем `answerPreCheckoutQuery(ok=True)`
   **в пределах 10 секунд**; перед этим проверяем, что пакет существует и аккаунт привязан.
4. Telegram → `message.successful_payment` → `apply_purchase` начисляет кредиты.
   **Идемпотентно** по `telegram_payment_charge_id` (повторный вебхук не задваивает).

**Рефанд (админ):** `refundStarPayment` (Bot API) → затем `reverse_purchase`
(реверс кредитов, не ниже нуля). Источник идемпотентности — `reverse_purchase`
(повтор по уже возвращённому charge → no-op, `reversed=false`).

**Привязка аккаунта:** веб выдаёт одноразовый токен (`POST /api/credits/link-token`) →
открывается `https://t.me/<bot>?start=<token>` → `/start <token>` связывает `telegram_id`
с Supabase-пользователем. Покупка возможна только с привязанным аккаунтом
(проверяется и на `pre_checkout`, и в `/buy`). TTL токена — `LINK_TOKEN_TTL_MIN` (по умолчанию 15 мин).

**Два механизма «админ»:**
- HTTP `POST /api/admin/refund` — гейт по `ADMIN_USER_IDS` (Supabase uuid'ы), тело `{telegram_payment_charge_id, telegram_id}`.
- Бот-команда `/refund <charge_id>` — гейт по `ADMIN_TELEGRAM_IDS` (telegram id'ы); `telegram_id` покупателя резолвится из `star_purchases`.

---

## 4. Авторизация

`backend/payments/auth.py` верифицирует Supabase JWT **локально**:
- алгоритм читается из **неверифицированного** заголовка и маршрутизирует проверку;
- `ES256`/`RS256` → асимметричный путь через **JWKS** (`{SUPABASE_URL}/auth/v1/.well-known/jwks.json`),
  ключ выбирается по `kid`, кэшируется (`PyJWKClient`, ленивый синглтон, сеть только при первом асимметричном токене);
- `HS256` → легаси-фолбэк по общему секрету `SUPABASE_JWT_SECRET`;
- подпись всегда проверяется до доверия claim'ам; `aud="authenticated"`; нужен `sub`.

Требуется зависимость **`PyJWT[crypto]`** (cryptography обеспечивает RS/ES). Новые проекты
Supabase подписывают токены **асимметрично (ES256)** — поэтому асимметричный путь обязателен,
а `SUPABASE_JWT_SECRET` нужен только пока в ходу легаси HS256-токены.

---

## 5. Что протестировано end-to-end

Проверено в **изолированной тест-среде** (отдельный проект Supabase + тестовый бот),
не на проде:
- вход по **ES256** (асимметричный JWT через JWKS);
- UI Settings: блок «Подписка и кредиты»;
- отображение **баланса**;
- список **пакетов**;
- **Connect Telegram** (выдача токена → привязка через `/start`);
- **гейтинг → 402 → paywall-модалка** на фронте;
- **реальная оплата 1 ⭐**: начисление кредитов и **идемпотентность** (повторный вебхук не задваивает);
- **рефанд + реверс** (Bot API refund + `reverse_purchase`).

---

## 6. Известные грабли (Gotchas)

- **`SUPABASE_URL` — только базовый** `https://<ref>.supabase.co`, **без** `/rest/v1/`.
  Иначе PostgREST вернёт `PGRST125` (модуль сам добавляет `/rest/v1`).
- **Две переменные сервисного ключа** должны быть заданы и валидны:
  - `SUPABASE_SERVICE_ROLE_KEY` — модуль `payments` (`credits.py`);
  - `SUPABASE_SERVICE_KEY` — планировщик / accounts.
  *Техдолг:* свести к одному имени.
- **`SUPABASE_KEY` (anon)** нужен роуту логина `backend/routers/auth.py`.
- **GRANT'ы service_role** на таблицы кредитов **обязательны**, если в Supabase выключено
  «expose new tables» (Data API). Уже вписаны в конец `001_credits.sql`.
- **Фронт в `api.ts` редиректит на `/login` при ЛЮБОМ `401`** (чистит `access_token`).
  Settings сделан устойчивым к падению загрузки аккаунтов, чтобы один сбойный запрос
  не выкидывал пользователя из настроек.

---

## 7. Статус веток

Вся монетизация — в ветке **`feature/automation`**:
- гейтинг кредитов на ai / posts / analytics;
- `content-plan` × число дней;
- админ-рефанд Stars (HTTP + бот-команда);
- RLS на link-токенах (service-role-only);
- JWKS-аутентификация (ES256/RS256 + HS256-фолбэк);
- `.gitignore` всех `.env*`.

**В `main` не смержено, в прод не выкачено.** PR в `main` — открыт, ждёт ревью.

---

## 8. Деплой (кратко)

Подробный человеческий чеклист (сервер, env, команды, smoke) — в истории работы по
выкату; ниже — сводка шагов. **Все шаги выполняет человек** (правило «No prod actions»).

1. **Merge** `feature/automation` → `main` (после ревью PR).
2. **Миграция:** прогнать `backend/migrations/001_credits.sql` в **Supabase SQL Editor**
   боевого проекта (идемпотентна).
3. **ENV на сервере** (`backend/.env`):
   - `SUPABASE_URL` (базовый, без `/rest/v1`), **оба** ключа `SUPABASE_SERVICE_ROLE_KEY`
     и `SUPABASE_SERVICE_KEY`, `SUPABASE_KEY` (anon), `SUPABASE_JWT_SECRET`;
   - `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBHOOK_SECRET`;
   - `ADMIN_USER_IDS` (HTTP-рефанд), `ADMIN_TELEGRAM_IDS` (бот-рефанд);
   - опц. `LINK_TOKEN_TTL_MIN`;
   - опц. `MONETIZATION_ENABLED` (kill-switch гейтинга, по умолчанию вкл.;
     `0`/`false`/`no` выключает списания без передеплоя — см. §2).
4. **Деплой кода:** `git pull` → `pip install -r requirements.txt` (включая **`PyJWT[crypto]`**)
   → `npm run build` во `frontend~` → рестарт сервисов (`publisher-api`, `publisher-frontend`).
5. **setWebhook** на прод:
   `https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://publisher.vyud.tech/api/telegram/webhook&secret_token=<TELEGRAM_WEBHOOK_SECRET>&allowed_updates=["message","callback_query","pre_checkout_query"]`
6. **Smoke-тест:** `/health`; `GET /api/credits/packages`; в боте `/start <token>` → `/buy`
   → тестовая оплата 1 ⭐ → проверка начисления и идемпотентности; при необходимости — рефанд.

> **Стартовые кредиты не нужны** (`WELCOME_CREDITS = 0`) — пользователей пока нет.
> Откат БД не требуется: изменения схемы аддитивные и обратносовместимые.
