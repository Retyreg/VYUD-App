# systemd-юниты VYUD Publisher

Юниты продакшна под контролем версий. Сервер — `38.180.108.141`
(SSH-алиас `aistack-root`), приложение — `/home/deploy/apps/publisher_app`.

| Файл | Назначение |
|---|---|
| `publisher-api.service` | FastAPI/uvicorn, `User=deploy`, `127.0.0.1:8010` |
| `publisher-frontend.service` | SvelteKit/node, `User=deploy`, `127.0.0.1:3003` |
| `publisher-watchdog.service` | Разовая проверка `/health` + рестарт API при зависании |
| `publisher-watchdog.timer` | Запускает watchdog каждые 5 минут |
| `vyud-reels-worker.service` | Reels Studio: транскрипция (faster-whisper) + рендер (ffmpeg) |
| `vyud-tg-stats.service` | Сборщик TG-статистики (MTProto/Telethon), oneshot; настройка — `docs/tg-stats-collector.md` |
| `vyud-tg-stats.timer` | Запускает сборщик каждые 6 часов |
| `vyud-dzen-stats.service` | Сборщик статистики каналов Дзена (публичная страница канала), oneshot; см. `docs/dzen-integration.md` |
| `vyud-dzen-stats.timer` | Запускает сборщик Дзена каждые 3 часа |

Правило простое: **юнит, которого нет в этом каталоге, теряется при переезде.**
Ровно так пропал watchdog при миграции на `38.180.108.141` — он жил только
в `/etc/systemd/system/` старой машины.

Обратный случай тоже был: `vyud-reels-worker` при переезде **перенесли
правильно** (работает с 2026-08-10, `User=deploy`, новые пути), а вот копия
в репозитории осталась со старыми путями и старыми лимитами памяти. Прежде
чем объявлять юнит мёртвым, проверяй по имени самого юнита, а не по маске
`publisher*` — этот под неё не попадает.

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
  install -m 644 publisher-api.service publisher-frontend.service vyud-reels-worker.service /etc/systemd/system/ && \
  install -m 644 vyud-tg-stats.service vyud-tg-stats.timer /etc/systemd/system/ && \
  install -m 644 vyud-dzen-stats.service vyud-dzen-stats.timer /etc/systemd/system/ && \
  systemctl daemon-reload && \
  systemctl enable --now publisher-watchdog.timer vyud-tg-stats.timer vyud-dzen-stats.timer && \
  systemctl list-timers publisher-watchdog.timer --no-pager
'
```

`publisher-api.service` и `publisher-frontend.service` копируются без рестарта
сервисов: `daemon-reload` подхватывает изменения (для API это новый
`TimeoutStopSec`) к следующей остановке. Сверить перед копированием, что в репо
и на сервере одно и то же:

```bash
ssh aistack-root 'for u in publisher-api publisher-frontend vyud-reels-worker; do
  diff -u /etc/systemd/system/$u.service \
          /home/deploy/apps/publisher_app/scripts/systemd/$u.service && echo "$u: совпадает"
done'
```

`vyud-reels-worker` копируется тоже без рестарта: `daemon-reload` не трогает
запущенный процесс, а лимиты памяти в файле совпадают с действующими.
Рестартовать воркер посреди рендера незачем — он подхватит изменения сам
при следующем перезапуске.

Разовый прогон watchdog вручную (ничего не сломает — на здоровом API просто
выйдет с кодом 0):

```bash
ssh aistack-root 'systemctl start publisher-watchdog.service && journalctl -u publisher-watchdog -n 20 --no-pager'
```

## Проверка, что watchdog реально работает

Симулируем именно зависание, а не падение: поднимаем сокет, который принимает
соединения и молчит, и натравливаем на него watchdog. `MAX_RESTARTS=0` гарантирует,
что до рестарта дело не дойдёт, — боевой `publisher-api` не трогается.

```bash
ssh aistack-root '
python3 -c "
import socket
s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind((\"127.0.0.1\", 9999)); s.listen(16)
import threading; threading.Thread(target=lambda: [s.accept() for _ in iter(int, 1)], daemon=True).start()
import time; time.sleep(60)
" &
sleep 1
HEALTH_URL=http://127.0.0.1:9999/health MAX_RESTARTS=0 STATE_FILE=/tmp/wd-test \
  /home/deploy/apps/publisher_app/scripts/publisher-watchdog.sh
'
```

Ожидаемо: три `health check FAILED`, отказ рестартовать из-за `MAX_RESTARTS=0`,
выход с кодом 1 — и всё это за ~30 секунд, а не «навсегда».

`SERVICE` в этом примере подменять не нужно: до `systemctl restart` выполнение
не доходит.
