# systemd-юниты VYUD Publisher

Юниты продакшна под контролем версий. Сервер — `38.180.108.141`
(SSH-алиас `aistack-root`), приложение — `/home/deploy/apps/publisher_app`.

| Файл | Назначение |
|---|---|
| `publisher-api.service` | FastAPI/uvicorn, `User=deploy`, `127.0.0.1:8010` |
| `publisher-watchdog.service` | Разовая проверка `/health` + рестарт API при зависании |
| `publisher-watchdog.timer` | Запускает watchdog каждые 5 минут |

`publisher-frontend.service` пока живёт только на сервере — добавим отдельно.

## Зачем watchdog, если есть `Restart=on-failure`

`Restart=on-failure` ловит **падение процесса**. Наш реальный сценарий другой:
uvicorn жив, порт слушается, а event loop мёртв — запросы просто не
обслуживаются. Для systemd такой процесс полностью здоров, и без watchdog
сервис висит в этом состоянии до тех пор, пока кто-то не заметит руками.

Логика в [`../publisher-watchdog.sh`](../publisher-watchdog.sh):

- `/health` проверяется **3 раза подряд** с паузой 5с — одиночная осечка
  (например, рестарт во время деплоя) рестарт не вызывает;
- у `curl` стоит `--max-time 10`. Это обязательно: зависший сокет принимает
  соединение и молчит, поэтому `curl` без таймаута висит вечно — ровно в том
  сценарии, ради которого watchdog и нужен (в старой версии скрипта этого
  таймаута не было);
- **не больше 3 рестартов в час.** Если сервис не «завис», а сломан (битый
  деплой, отсутствующая переменная в `.env`), рестарт не поможет, а
  перезапуск каждые 5 минут маскирует поломку. Исчерпав лимит, watchdog
  падает с ненулевым кодом и оставляет в журнале явное «нужен человек»;
- после рестарта проверяет, что API действительно поднялся.

Логи — в journald, а не в файл (`/var/log/publisher-watchdog.log` из старой
версии никто не ротировал):

```bash
ssh aistack-root 'journalctl -u publisher-watchdog --since "1 hour ago" --no-pager'
```

## Установка / обновление

```bash
ssh aistack-root '
  cd /home/deploy/apps/publisher_app/scripts/systemd && \
  install -m 644 publisher-watchdog.service publisher-watchdog.timer /etc/systemd/system/ && \
  install -m 644 publisher-api.service /etc/systemd/system/ && \
  systemctl daemon-reload && \
  systemctl enable --now publisher-watchdog.timer && \
  systemctl list-timers publisher-watchdog.timer --no-pager
'
```

`publisher-api.service` копируется без рестарта API: `daemon-reload`
подхватывает новый `TimeoutStopSec` для следующей остановки сервиса.

Разовый прогон watchdog вручную (ничего не сломает — на здоровом API просто
выйдет с кодом 0):

```bash
ssh aistack-root 'systemctl start publisher-watchdog.service && journalctl -u publisher-watchdog -n 20 --no-pager'
```

## Проверка, что watchdog реально работает

Симулируем именно зависание, а не падение: поднимаем сокет, который принимает
соединения и молчит, и натравливаем на него watchdog (боевой сервис не
трогается — подменяются только `HEALTH_URL` и `SERVICE`).

```bash
HEALTH_URL=http://127.0.0.1:9999/health SERVICE=wd-dummy MAX_RESTARTS=0 \
  STATE_FILE=/tmp/wd-test /home/deploy/apps/publisher_app/scripts/publisher-watchdog.sh
```

Ожидаемо: три `health check FAILED`, отказ рестартовать из-за `MAX_RESTARTS=0`,
выход с кодом 1 — и всё это за секунды, без зависания.
