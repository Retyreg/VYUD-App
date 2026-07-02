# VYUD Publisher v3.0 — деплой биллинга, бота и лендинга

> ⚠️ **БД уже мигрирована** (проект `VyudAI`, 15.06.2026). Миграции НЕ запускать повторно.
> Деплой = только код: GitHub → сервер.

Сервер: `root@38.180.243.126` · Репозиторий: `github.com/Retyreg/VYUD-AI-Scheduler` · Путь: `/root/publisher_app`

---

## 0. Новые / изменённые файлы

| Файл | Действие |
|------|----------|
| `backend/services/billing.py` | новый |
| `backend/services/limits.py` | новый |
| `backend/routers/billing.py` | новый |
| `backend/migrations/20260615_publisher_billing.sql` | новый (только для истории — уже применён) |
| `bot/main.py` | новый |
| `frontend~/src/routes/lp/+page.svelte` | новый |
| `backend/main.py` | правка: подключить роутер |
| `backend/routers/ai.py` | правка: enforcement квот |

---

## 1. Секреты в `backend/.env` (на сервере)
```env
PUBLISHER_BOT_TOKEN=<токен бота @VyudPublisherBot из BotFather>
API_BASE=http://localhost:8000
BILLING_ADMIN_TOKEN=<любая длинная случайная строка для /api/billing/refund>
# TELEGRAM_WEBHOOK_SECRET=...   # только если используешь webhook вместо polling (см. §6)
# SUPABASE_URL / SUPABASE_SERVICE_KEY — если ещё не заданы
```

## 2. Правка `backend/main.py`
```python
from routers import billing
app.include_router(billing.router)
```

## 3. Правка `backend/routers/ai.py` (включить лимиты)
Перед генерацией — проверка и списание, после — лог:
```python
from services import limits

# в generate-post:
limits.check_and_consume(req.telegram_id, "text_gen", cost=limits.model_cost(req.model))
# ... после успешной генерации:
supabase.table("generation_logs").insert(
    {"telegram_id": req.telegram_id, "generation_type": "post"}
).execute()
```
Аналогично `content-plan` (`generation_type="content_plan"`) и картинок (`"image_gen"`). На подключении канала — `limits.check_channel_limit(req.telegram_id)`.

---

## 4. Закоммитить и запушить (локально)
```bash
cd "<папка проекта VYUD Publisher>"
git add backend/services/billing.py backend/services/limits.py \
        backend/routers/billing.py backend/migrations/20260615_publisher_billing.sql \
        bot/main.py frontend~/src/routes/lp/+page.svelte
git commit -m "feat(billing): Telegram Stars billing, quotas, sales bot, landing (v3.0)"
git push origin main
```

## 5. Раскатать на сервере
```bash
ssh root@38.180.243.126 '
  cd /root/publisher_app && git pull origin main &&
  # backend deps + bot deps
  backend/venv/bin/pip install aiogram>=3.4 httpx &&
  # systemd-сервис бота
  cat >/etc/systemd/system/publisher-bot.service <<"EOF"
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
EOF
  systemctl daemon-reload &&
  systemctl restart publisher-api &&
  systemctl enable --now publisher-bot &&
  cd /root/publisher_app/frontend~ && npm run build && systemctl restart publisher-frontend &&
  systemctl status publisher-api publisher-bot publisher-frontend --no-pager
'
```

## 6. Бот: BotFather + способ приёма оплаты
1. Создай/настрой бота `@VyudPublisherBot` в @BotFather, включи платежи (Stars доступны без провайдера).
2. **Один способ на токен:** бот работает в **polling** (по умолчанию в `bot/main.py`). НЕ включай одновременно webhook в backend на том же токене.

## 7. Smoke-тесты
```bash
curl -s http://38.180.243.126:8000/health
curl -s http://38.180.243.126:8000/api/billing/products   # должен вернуть тарифы
# В Telegram: /start → тема → 7 постов → кнопка оплаты → тестовый платёж Stars
# Проверка начисления:
curl -s "http://38.180.243.126:8000/api/billing/usage?telegram_id=<твой_id>"
```
Лендинг: открой `https://publisher.vyud.tech/lp`.

## 8. Откат
```bash
ssh root@38.180.243.126 'cd /root/publisher_app && git reset --hard HEAD~1 &&
  systemctl restart publisher-api && systemctl stop publisher-bot &&
  cd frontend~ && npm run build && systemctl restart publisher-frontend'
```
> Схему БД откатывать НЕ нужно — изменения аддитивные и обратносовместимые.

---

## Готовый промт для агента с доступом к серверу
Скопируй и вставь в сессию (Claude Code / терминал-агент) с SSH-ключом к VPS:

```
Задеплой VYUD Publisher v3.0. Файлы уже в репозитории github.com/Retyreg/VYUD-AI-Scheduler.
БД УЖЕ мигрирована — миграции не трогай.

1. В backend/main.py добавь: from routers import billing; app.include_router(billing.router)
2. В backend/routers/ai.py включи лимиты по образцу из BILLING_INTEGRATION.md §4
   (limits.check_and_consume перед генерацией + лог в generation_logs после).
3. Проверь, что в backend/.env есть PUBLISHER_BOT_TOKEN, API_BASE, BILLING_ADMIN_TOKEN.
4. git add/commit/push.
5. На root@38.180.243.126: git pull; backend/venv/bin/pip install aiogram>=3.4 httpx;
   создай systemd publisher-bot (см. DEPLOY.md §5); daemon-reload;
   restart publisher-api; enable --now publisher-bot;
   собери фронт (npm run build в frontend~) и restart publisher-frontend.
6. Smoke: curl /health, curl /api/billing/products, открой /lp, проверь /start в боте.
Покажи вывод systemctl status и curl, при ошибках — логи journalctl -u publisher-api -u publisher-bot.
```
