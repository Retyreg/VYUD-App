# Сборщик статистики Telegram-каналов (MTProto)

Publisher сам снимает подписчиков и просмотры постов своих Telegram-каналов
и отдаёт их через MCP (`vyud_channel_stats`, `vyud_post_stats`). Появился,
потому что внешних источников не осталось: превью `t.me/s/<канал>` отдаёт
многонедельный кэш, Bot API не отдаёт просмотры постов, TGStat требует
платную подписку, а `stats.GetBroadcastStats` работает только от 500
подписчиков. MTProto под читающим user-аккаунтом (Дима — админ всех каналов)
видит ровно то же, что приложение Telegram.

## Архитектура

```
systemd timer (каждые 6 ч)
  └─ vyud-tg-stats.service (oneshot, User=deploy)
       └─ python -m collectors.tg_stats
            ├─ Telethon (user-сессия, ТОЛЬКО чтение, ≤1 rps)
            │    ├─ GetFullChannelRequest → participants_count
            │    └─ iter_messages(limit=100) → views/forwards/replies/reactions
            └─ Supabase PostgREST (сервис-ключ)
                 ├─ tg_channel_snapshots  (append: замер подписчиков)
                 └─ tg_post_stats         (upsert: последний замер поста за сутки)

backend /api/analytics/tg/{status,channels,posts}  ← агрегация (services/tg_stats.py)
  └─ MCP: vyud_channel_stats, vyud_post_stats, vyud_health.tg_stats
```

Каналы по умолчанию: `solo_ai_founder`, `vatyutov_ai`, `vyud_ai`, `vyud_en`,
`bobovyud`, `ai_v_specovke`, `aistackca` (меняется через `TG_STATS_CHANNELS`).

## Файлы

| Файл | Назначение |
|---|---|
| `backend/collectors/tg_stats/collector.py` | Сам сборщик (Telethon + запись в БД) |
| `backend/collectors/tg_stats/parse.py` | Чистые помощники (нормализация, строки БД) — без Telethon |
| `backend/services/tg_stats.py` | Агрегация для API: сводка по каналам, freshness |
| `backend/routers/analytics.py` | Эндпоинты `/api/analytics/tg/*` |
| `backend/requirements-tgstats.txt` | `telethon` (ставится вручную, deploy.sh его не ставит) |
| `scripts/systemd/vyud-tg-stats.{service,timer}` | Юнит и таймер (раз в 6 часов) |
| `migrations/2026-09-24_tg_stats.sql` | Таблицы `tg_channel_snapshots`, `tg_post_stats` |

## ENV

Секреты Telethon живут **только на VPS** в `/etc/vyud/tg-stats/tg-stats.env`
(права 600, владелец deploy) и в git не попадают. Юнит читает два env-файла:
`backend/.env` (SUPABASE_*) и этот.

| Переменная | Где | Значение |
|---|---|---|
| `TG_API_ID`, `TG_API_HASH` | `/etc/vyud/tg-stats/tg-stats.env` | С https://my.telegram.org → API development tools |
| `TG_STATS_SESSION` | там же (опционально) | Путь к `.session`, default `/etc/vyud/tg-stats/tg-stats.session` |
| `TG_STATS_CHANNELS` | там же (опционально) | Каналы через запятую, default — 7 каналов выше |
| `TG_STATS_POST_LIMIT` | там же (опционально) | Сколько последних сообщений снимать, default 100 |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | `backend/.env` | Уже настроены у API |

> Файл `.session` — это авторизация user-аккаунта Димы. Он не копируется с
> сервера, не кладётся в git (в `.gitignore` есть `*.session`) и не читается
> ничем, кроме сборщика. При компрометации — Telegram → Settings → Devices →
> завершить сессию, затем повторить первый логин.

## Первичная настройка (один раз, руками Димы)

Шаги 1 и 4 требуют кода из Telegram, поэтому их делает человек. Остальное
(каталог, юниты, миграция) Claude готовит сам — если каталог уже существует,
шаг 2 пропускается.

1. **my.telegram.org** → вход по номеру телефона → *API development tools* →
   создать приложение (название/платформа любые, например `vyud-stats` /
   Desktop). Забрать `api_id` и `api_hash`.

2. На VPS создать каталог секретов (если ещё нет):

```bash
ssh aistack-root 'mkdir -p /etc/vyud/tg-stats && chown deploy:deploy /etc/vyud/tg-stats && chmod 700 /etc/vyud/tg-stats'
```

3. Положить ключи (подставить свои значения; файл получит права 600):

```bash
ssh aistack-root 'umask 177 && printf "TG_API_ID=НОМЕР\nTG_API_HASH=ХЕШ\n" > /etc/vyud/tg-stats/tg-stats.env && chown deploy:deploy /etc/vyud/tg-stats/tg-stats.env'
```

4. **Первый логин** (интерактивно: спросит телефон, затем код из Telegram;
   если включена облачная 2FA — ещё пароль):

```bash
ssh -t aistack-root 'sudo -u deploy bash -c "set -a; . /home/deploy/apps/publisher_app/backend/.env; . /etc/vyud/tg-stats/tg-stats.env; set +a; cd /home/deploy/apps/publisher_app/backend && venv/bin/python -m collectors.tg_stats --login"'
```

5. Проверить сбор без записи в БД (`--dry-run` печатает и ничего не пишет):

```bash
ssh aistack-root 'sudo -u deploy bash -c "set -a; . /home/deploy/apps/publisher_app/backend/.env; . /etc/vyud/tg-stats/tg-stats.env; set +a; cd /home/deploy/apps/publisher_app/backend && venv/bin/python -m collectors.tg_stats --dry-run"'
```

6. Запустить боевой тик и убедиться, что таймер взведён:

```bash
ssh aistack-root 'systemctl start vyud-tg-stats.service && journalctl -u vyud-tg-stats -n 20 --no-pager && systemctl list-timers vyud-tg-stats.timer --no-pager'
```

Без `TG_API_ID`/`TG_API_HASH` или файла сессии сборщик выходит с кодом **78**
и ошибкой «Сборщик не настроен» — юнит получает `Result=exit-code`, и
`scheduled_jobs_status` поднимает алерт. Не включай таймер, пока не пройдены
шаги 1–4.

> Раньше в этом случае был код 0 «чтобы не сыпать алертами». Итог (октябрь
> 2026): таймер две недели «успешно» отрабатывал, а в `tg_channel_snapshots` и
> `tg_post_stats` не было ни одной строки — сборщик просто ни разу не был
> настроен. Тихий успех без записей хуже громкого падения.

## Эксплуатация

- **Живость**: `vyud_health` в MCP показывает блок `tg_stats` — время
  последнего успешного замера; при паузе больше 24 часов там warning.
  То же руками: `GET /api/analytics/tg/status`.
- **Журнал**: `ssh aistack-root 'journalctl -u vyud-tg-stats -n 50 --no-pager'`.
- **Коды выхода**: `0` — записан хотя бы один канал; `1` — настроено, но сбор
  не удался (сессия, все каналы с ошибками, FloodWait); `78` — не настроено
  (нет ключей или `.session`). Код виден в `systemctl status vyud-tg-stats`
  и в `scheduled_jobs_status`.
- **Умершая сессия** (`AuthKeyUnregistered` и родня): сборщик выходит с кодом 1
  с текстом «нужен новый логин», таймер показывает `Result=failure`,
  `vyud_health.tg_stats` через сутки станет stale. Лечение — повторить шаг 4.
- **FloodWait**: одну паузу (до 900 с) сборщик пересиживает и пропускает канал;
  второй FloodWait подряд или слишком длинный обрывает прогон целиком —
  добор следующим тиком. Повторов в цикле нет, тише 1 запроса в секунду
  сборщик и так не выходит.
- **Нюанс freshness**: `tg/status` смотрит на снапшоты подписчиков. Если
  снапшот записался, а upsert метрик постов упал, канал в этом тике считается
  неуспешным (`failed` в журнале), но общий freshness может остаться зелёным
  за счёт снапшота — при подозрении смотри журнал юнита.
- **Деплой**: `scripts/deploy.sh` ставит только `requirements.txt`; telethon
  ставится вручную один раз:
  `sudo -u deploy /home/deploy/apps/publisher_app/backend/venv/bin/pip install -r /home/deploy/apps/publisher_app/backend/requirements-tgstats.txt`.

## Что отдаёт MCP

- `vyud_channel_stats(channels?, since?)` — по каждому каналу: подписчики на
  начало/конец периода, Δ, число постов и сумма просмотров за период.
- `vyud_post_stats(since?, channel?, post_ids?)` — посты со свежими
  views/forwards/replies/reactions и ссылкой `t.me/...`; если пост опубликован
  через Publisher — приложен его `post_id` (связь
  `posts.account_id → publisher_accounts.channel_id` + `platform_post_id`).
- Оба инструмента только на чтение (`readOnlyHint=true`) — их можно разрешать
  плановым прогонам без ручного подтверждения.
