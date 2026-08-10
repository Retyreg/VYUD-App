# Deploy — VYUD Publisher

Production-хост — **Studio** (is\*hosting, `38.180.108.141`, Ubuntu 22.04).
Переехали сюда с `188.116.20.174` 10.08.2026 (у старого VPS списание 18.08).

**CI нет.** В репозитории нет workflow деплоя, поэтому обновление — ручное, по
шагам ниже.

| Что | Где |
|---|---|
| Каталог | `/home/deploy/apps/publisher_app`, владелец `deploy` |
| API | `publisher-api.service` → **`127.0.0.1:8010`** |
| Фронт (SvelteKit, adapter-node) | `publisher-frontend.service` → **`127.0.0.1:3003`** |
| Воркер рилсов | `vyud-reels-worker.service` |
| nginx | хостовый, `/etc/nginx/sites-available/publisher.vyud.tech` |
| Доступ | `ssh aistack-root` (root) |

Порты изменились относительно старого сервера: там API занимал `0.0.0.0:8000`, а
фронт `3000`. На Studio `8000` занят `vyud-api`, а `3002` — лендингом
aistackca.com, поэтому Publisher переехал на `8010`/`3003`. **Наружу оба сервиса
не смотрят вообще** — единственный вход через хостовый nginx.

---

## ⚠️ Инвариант, который легко сломать

`backend/main.py` вызывает `load_dotenv()` **без аргумента** — файл `.env`
ищется относительно текущего каталога. Поэтому в юните
`publisher-api.service` обязано стоять:

```
WorkingDirectory=/home/deploy/apps/publisher_app/backend
```

Если поменять на корень репозитория, API поднимется, отдаст `200 OK` на
`/health` — и при этом не увидит ни одной переменной, а все обращения к Supabase
начнут отдавать 401. Отказ тихий. Проверять после рестарта не только `/health`,
но и эндпоинт, который реально читает конфиг.

Обрати внимание: API берёт конфиг через `load_dotenv()`, а `vyud-reels-worker` —
через `EnvironmentFile=`. Два разных механизма читают один и тот же файл. Если
будешь это унифицировать — меняй оба сразу, иначе получишь «воркер конфиг видит,
API нет».

---

## Обновление кода

```bash
ssh aistack-root
cd /home/deploy/apps/publisher_app
sudo -u deploy git pull            # см. «Git на сервере» ниже
```

Бэкенд (если менялись зависимости):

```bash
cd /home/deploy/apps/publisher_app/backend
sudo -u deploy ./venv/bin/pip install -r requirements.txt
# воркер рилсов дополнительно:
sudo -u deploy ./venv/bin/pip install -r requirements-reels.txt
```

Фронтенд (каталог с тильдой — **всегда в кавычках**):

```bash
cd "/home/deploy/apps/publisher_app/frontend~"
sudo -u deploy npm ci --no-audit --no-fund
sudo -u deploy npm run build
```

Рестарт и проверка:

```bash
systemctl restart publisher-api publisher-frontend vyud-reels-worker
curl -s http://127.0.0.1:8010/health          # {"status":"ok","version":"..."}
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3003/
```

### Git на сервере

Каталог развёрнут `rsync`-ом с рабочей машины, `.git` не переносился. Чтобы
включить `git pull`, нужно один раз инициализировать репозиторий и добавить
deploy-key пользователю `deploy` (у него уже есть ключ для `aistack-landing` —
для этого репозитория нужен отдельный, либо тот же ключ добавить вторым
deploy-key). До этого обновление — тем же `rsync` с рабочей машины.

---

## Системные зависимости

`ffmpeg` + `ffprobe` (для рилсов, нужен libass). На Studio уже стоят,
версия совпадает со старым сервером — `4.4.2-0ubuntu0.22.04.1`.

---

## Окружение

Два файла, оба `chmod 600`, владелец `deploy`, в git не хранятся:

- `backend/.env` — 37 переменных (Supabase, LLM-провайдеры, соцсети, шифрование);
- `.env` в корне — 3 переменные X (`X_CLIENT_ID`, `X_CLIENT_SECRET`, `X_REDIRECT_URI`).

OAuth redirect URI завязаны на домен (`https://publisher.vyud.tech/api/...`), а не
на IP, поэтому переезд их не ломает и перерегистрировать приложения не нужно.

---

## База данных

Не трогалась при переезде: `SUPABASE_URL` смотрит туда же, куда и раньше.
На 10.08.2026 проект Supabase на паузе (неоплаченные счета), поэтому API отдаёт
401 на всё, что требует БД, а воркер рилсов пишет в лог
`Worker loop error: [Errno -2] Name or service not known` — это ожидаемо и
одинаково вело себя на старом сервере.

---

## TLS

Сертификат выпускается хостовым certbot после переключения DNS:

```bash
certbot --nginx -d publisher.vyud.tech --agree-tos --no-eff-email --redirect
certbot renew --dry-run
```

Cloudflare — режим **DNS only** (серое облако).
