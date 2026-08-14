# Reels Studio

Пользователь загружает запись экрана или длинное видео → получает вертикальный
Reels 1080×1920 с выжженными караоке-субтитрами (RU/EN автоопределение) и
хук-плашкой → одной кнопкой отправляет его черновиком в существующий
composer/автопостинг.

Всё считается на своём железе: **faster-whisper** (word-level timestamps) +
**FFmpeg/libass**. Никаких платных видео-API.

## Архитектура

```
Браузер ──POST /api/reels/upload──► API (создаёт reel_jobs, подписывает URL)
Браузер ──PUT (signed URL)────────► Supabase Storage (post-media/reels/...)
Браузер ──POST /api/reels/:id/ingest──► API (status: uploaded)

reels_worker (отдельный процесс, systemd):
  uploaded ──claim──► transcribing ──► range        (ffprobe + faster-whisper + подсказка «сильный момент»)
  render_queued ──claim──► rendering ──► done       (ASS + FFmpeg: 9:16, караоке, хук, thumbnail)
  сбой ──► retry (макс 2) ──► failed;  зависшие джобы сбрасывает stale-sweep
```

- Claim атомарный — PATCH с фильтром статуса в PostgREST (тот же паттерн, что
  у поста-шедулера), двойная обработка исключена.
- HTTP-ручки лёгкие: тяжёлая работа только в воркере.
- `POST /api/reels/:id/to-post` создаёт черновик поста с `image_url` =
  публичный URL MP4 — стандартный механизм привязки медиа. TelegramProvider
  распознаёт видео-URL и шлёт `sendVideo` (V1: видео поддержано в Telegram;
  VK/LinkedIn-видео — Phase 2).

## Файлы

| Что | Где |
| --- | --- |
| Миграция | `migrations/2026-07-03_reel_jobs.sql` |
| Роутер | `backend/routers/reels.py` (`/api/reels/*`) |
| Воркер (entrypoint) | `backend/reels_worker.py` |
| Пайплайн стадий | `backend/services/reels/pipeline.py` |
| ASS-караоке билдер | `backend/services/reels/ass_builder.py` |
| FFmpeg-команды | `backend/services/reels/ffmpeg_cmd.py` |
| Транскрипция | `backend/services/reels/transcribe.py` |
| Эвристика «сильный момент» | `backend/services/reels/highlight.py` |
| Тема субтитров (бренд-дефолты) | `backend/services/reels/theme.py` |
| Frontend | `frontend~/src/routes/reels/+page.svelte` |

## ENV

| Переменная | Дефолт | Назначение |
| --- | --- | --- |
| `WHISPER_MODEL` | `small` | `small`/`medium` на CPU VPS, `large-v3` на GPU |
| `WHISPER_DEVICE` | `cpu` | `cuda` при наличии GPU |
| `WHISPER_COMPUTE_TYPE` | `int8` | `float16` на GPU |
| `REELS_POLL_SEC` | `5` | период опроса очереди воркером |
| `REELS_STALE_MINUTES` | `45` (мин. render-timeout+15) | таймаут зависших in-flight джобов |
| `REELS_MAX_SOURCE_MB` | `500` | лимит исходника |
| `REELS_RENDER_TIMEOUT_SEC` | `1800` | таймаут ffmpeg |
| `FFMPEG_BIN` / `FFPROBE_BIN` | `ffmpeg`/`ffprobe` | переопределение бинарников |

Воркеру нужны `SUPABASE_URL` и `SUPABASE_SERVICE_KEY` (как шедулеру).

## Деплой на VPS

```bash
# 1. Системные пакеты: ffmpeg с libass + шрифты
apt install -y ffmpeg fonts-dejavu-core fonts-noto-color-emoji
ffmpeg -filters | grep " ass "   # убедиться, что фильтр ass есть

# 2. Python-зависимости воркера (в venv приложения)
pip install -r backend/requirements-reels.txt
# первая транскрипция скачает модель (~500MB для small) в ~/.cache

# 3. Миграция — выполнить migrations/2026-07-03_reel_jobs.sql в Supabase SQL editor
#    (бакет post-media уже существует и публичный)

# 4. systemd-юнит: scripts/systemd/vyud-reels-worker.service
install -m 644 scripts/systemd/vyud-reels-worker.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now vyud-reels-worker
journalctl -u vyud-reels-worker -f
```

> Юнит уже установлен и работает на `38.180.108.141` (с 2026-08-10, `User=deploy`).
> Шаги выше нужны при разворачивании на новой машине; на текущем сервере из них
> актуальна только команда `journalctl` для просмотра логов. Все юниты прода —
> в [`scripts/systemd/`](../scripts/systemd/README.md).

Смоук после деплоя (приёмка): загрузить 60-сек запись экрана → дождаться
`range` → «Собрать Reels» → `done` → проверить MP4 1080×1920, RU-субтитры с
подсветкой `#0D7EFF`, хук-плашку сверху → «В пост» → черновик с видео →
опубликовать в тестовый Telegram-канал.

## V1 скоуп и точки расширения (Phase 2)

Сейчас: караоке-субтитры RU/EN, `blur_pad`/`crop` 9:16, хук-плашка,
in/out-диапазон с подсказкой по плотности речи, фоновая музыка (поле есть,
UI-загрузка музыки — позже).

Phase 2 добавляется как новые стадии пайплайна (`pipeline.py`) и опции темы
(`theme.py`): авто-зум/punch-in, вырезание пауз, авто-нарезка на N клипов,
пресеты тем субтитров, перевод дорожек. Статусная модель и claim-механика
уже это позволяют.
