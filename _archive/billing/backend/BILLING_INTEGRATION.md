# VYUD Publisher Billing — интеграция (v3.0)

DB-миграции **уже применены** к проекту `VyudAI` (`vdduyndldbetdhwtilks`) 15.06.2026.
Код ниже нужно положить в репозиторий и задеплоить. Параллельный биллинг НЕ строим — всё на существующих `users_credits` / `payments_log` / `generation_logs`.

## 1. Новые файлы
```
backend/services/limits.py     # квоты по тарифу + атомарное списание кредитов
backend/services/billing.py    # Telegram Stars: инвойсы, оплата, возврат, отмена
backend/routers/billing.py     # /api/billing/*  + telegram-webhook
backend/migrations/20260615_publisher_billing.sql  # запись миграции для истории
```

## 2. Переменные окружения (`backend/.env`)
```
PUBLISHER_BOT_TOKEN=...          # токен бота, через который идёт оплата Stars
TELEGRAM_WEBHOOK_SECRET=...      # секрет вебхука (тот же в setWebhook)
BILLING_ADMIN_TOKEN=...          # токен для /api/billing/refund
# SUPABASE_URL / SUPABASE_SERVICE_KEY — если ещё не используется общий клиент
```
> Если в проекте уже есть синглтон Supabase — замени fallback-импорт в обоих сервисах на `from services.db import supabase`.

## 3. Подключить роутер (`main.py`)
```python
from routers import billing
app.include_router(billing.router)
```

## 4. Включить enforcement квот в AI-эндпоинтах (`routers/ai.py`)
Перед генерацией — проверка и списание, после — лог в `generation_logs`:
```python
from services import limits

@router.post("/generate-post")
async def generate_post(req: GeneratePostRequest):
    tg_id = req.telegram_id                      # пробросить из сессии/бота
    if not limits.model_allowed(tg_id, req.model):
        raise HTTPException(402, "Эта модель доступна на платном тарифе")
    limits.check_and_consume(tg_id, "text_gen")  # 402 с upsell, если лимит исчерпан
    try:
        text = await ai.generate(req.prompt, req.model, req.system)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    # ВАЖНО: лог нужен для корректного подсчёта месячной квоты
    supabase.table("generation_logs").insert(
        {"telegram_id": tg_id, "generation_type": "post"}
    ).execute()
    return {"content": text}
```
Аналогично `content-plan` (`generation_type="content_plan"`) и генерация картинок (`"image_gen"` / `generation_type="image"`). На добавлении канала вызывать `limits.check_channel_limit(tg_id, user_id)`.

## 5. Telegram webhook
```
setWebhook url=https://publisher.vyud.tech/api/billing/telegram-webhook
           secret_token=<TELEGRAM_WEBHOOK_SECRET>
           allowed_updates=["pre_checkout_query","message"]
```
Либо вызывать `billing.answer_pre_checkout` / `billing.apply_successful_payment` прямо из хендлеров бота — оба пути поддержаны.

## 6. Каталог продуктов
В `services/billing.py → PRODUCTS`: подписки `sub_pro` (500⭐), `sub_business` (1500⭐) и кредит-пакеты `credits_text_100`, `credits_image_50`, `content_plan_30`. Цены в ⭐ — плейсхолдеры, финализировать через A/B.

## Гарантии безопасности
- **Идемпотентность**: UNIQUE на `payments_log.telegram_payment_id` + `apply_stars_payment` → повторный вебхук = no-op.
- **Без race conditions**: списание/начисление/возврат — атомарные SQL-функции.
- **RPC закрыты**: `EXECUTE` отозван у `anon`/`authenticated`; функции зовёт только бэкенд (service_role). Самоначисление через публичный API невозможно.
- **Возвраты**: `refund_stars_payment` реверсит ровно один раз; подписки → downgrade в `free`.

## 7. Telegram-бот продаж (`bot/main.py`)
aiogram v3, long-polling. Воронка: `/start` → 7 бесплатных постов → paywall → оплата Stars → разблокировка. Команды: `/status`, `/buy`.
```bash
pip install aiogram>=3.4 httpx
```
Лид-магнит зовёт `POST {API_BASE}/api/ai/content-plan` — подгони ключ ответа (`posts`/`plan`) под реальную схему в `generate_posts()`. Оплата (`pre_checkout_query`, `successful_payment`) обрабатывается ботом и применяется идемпотентно через `billing.apply_successful_payment`.

systemd-сервис `/etc/systemd/system/publisher-bot.service`:
```ini
[Unit]
Description=VYUD Publisher sales bot
After=network.target
[Service]
WorkingDirectory=/root/publisher_app/bot
EnvironmentFile=/root/publisher_app/backend/.env
ExecStart=/root/publisher_app/backend/venv/bin/python /root/publisher_app/bot/main.py
Restart=always
[Install]
WantedBy=multi-user.target
```
```bash
ssh root@38.180.243.126 'systemctl daemon-reload && systemctl enable --now publisher-bot && systemctl status publisher-bot'
```
> ⚠️ Bot polling и backend telegram-webhook нельзя держать на одном токене одновременно — выбери один способ приёма оплаты. Для старта проще polling в боте (webhook в backend можно не включать).

## Цены и маржа
Финальные цены (дешевле всех конкурентов, маржа >50% по worst-case выплате $0.009/⭐): Pro 450⭐, Business 1300⭐, +100 текст 100⭐, +50 картинок 200⭐, контент-план 150⭐. Гарантия маржи — премиум-модели списывают ×3 квоты (`PREMIUM_UNITS` в `limits.py`). Детали — в `MONETIZATION_PLAN.md` §7.

## Известные допущения (проверить под нагрузкой)
- Месячная квота считается по календарному месяцу (UTC) из `generation_logs`, фильтр по Publisher-типам генераций — чтобы не пересекаться с генерациями VYUD AI в общей таблице.
- Годовых подписок в Stars нет (период жёстко 30 дней) — годовой тариф = разовая покупка (Later).
- Идентификатор биллинга — `telegram_id`. Для веб-входа (auth.users) нужен мост telegram_id↔email (следующий шаг).
