#!/usr/bin/env bash
# publisher-watchdog.sh — рестартит publisher-api, если процесс жив, но API
# не отвечает на /health (мёртвый event loop uvicorn).
#
# Зачем отдельно от systemd: в publisher-api.service стоит Restart=on-failure,
# но он ловит только падение процесса. Наш реальный сценарий другой — процесс
# на месте, порт слушается, а запросы не обслуживаются. systemd такое не видит.
#
# Ставится как publisher-watchdog.service + .timer, см. scripts/systemd/
# и раздел «Watchdog» в CLAUDE.md.
#
# Запускается от root: нужен systemctl restart. Рабочего дерева и git не
# касается, root-owned файлов после себя не оставляет.

set -uo pipefail

HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8010/health}"
SERVICE="${SERVICE:-publisher-api}"
# StateDirectory= в юните создаёт каталог и выставляет $STATE_DIRECTORY
# (=/var/lib/publisher-watchdog). Берём его оттуда, чтобы путь в юните и в
# скрипте не могли разъехаться; хардкод — только для запуска вручную.
STATE_FILE="${STATE_FILE:-${STATE_DIRECTORY:-/var/lib/publisher-watchdog}/restarts}"

# --max-time ОБЯЗАТЕЛЕН. При мёртвом event loop сокет принимает соединение и
# молчит: без таймаута curl висит вечно — ровно в том сценарии, ради которого
# этот скрипт написан. В старой версии watchdog таймаута не было.
CURL_TIMEOUT="${CURL_TIMEOUT:-10}"

ATTEMPTS="${ATTEMPTS:-3}"           # столько проверок подряд перед рестартом
RETRY_DELAY="${RETRY_DELAY:-5}"     # пауза между проверками
MAX_RESTARTS="${MAX_RESTARTS:-3}"   # не больше стольких рестартов...
WINDOW="${WINDOW:-3600}"            # ...за столько секунд
# Сколько ждём восстановления после рестарта — опросом, а не одной проверкой
# после фиксированной паузы.
#
# Замеры на проде: `systemctl restart` синхронный, он возвращается уже после
# того, как юнит поднят. Здоровый publisher-api отвечает через 2.3с после
# возврата; зависший (не реагирует на SIGTERM, systemd досиживает
# TimeoutStopSec=15 и убивает) — примерно так же, просто сам restart блокирует
# ~15с. То есть прежняя фиксированная пауза в 15с сервис бы застала.
#
# Опрос всё равно лучше: выходим сразу после восстановления вместо того чтобы
# всегда спать 15с, пишем в журнал реальное время подъёма, и порог перестаёт
# быть константой, которую однажды перерастёт потяжелевший старт приложения.
RECOVER_TIMEOUT="${RECOVER_TIMEOUT:-60}"
RECOVER_POLL="${RECOVER_POLL:-2}"

# stdout/stderr уходят в journald: journalctl -u publisher-watchdog
log() { printf '%s\n' "$*"; }

healthy() {
    curl -sf --max-time "$CURL_TIMEOUT" "$HEALTH_URL" 2>/dev/null \
        | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"'
}

for (( attempt = 1; attempt <= ATTEMPTS; attempt++ )); do
    if healthy; then
        (( attempt > 1 )) && log "OK on attempt ${attempt}/${ATTEMPTS} (была разовая осечка)"
        exit 0
    fi
    log "health check FAILED (${attempt}/${ATTEMPTS}): ${HEALTH_URL}"
    (( attempt < ATTEMPTS )) && sleep "$RETRY_DELAY"
done

# Защита от бесконечного цикла рестартов: если сервис не «завис», а сломан
# (битый деплой, отсутствующая переменная в .env), перезапуск не поможет,
# а маскировать это рестартом каждые 5 минут — хуже, чем упасть громко.
now=$(date +%s)
cutoff=$(( now - WINDOW ))
recent=()
if [[ -f "$STATE_FILE" ]]; then
    while read -r ts; do
        [[ "$ts" =~ ^[0-9]+$ ]] || continue
        (( ts > cutoff )) && recent+=( "$ts" )
    done < "$STATE_FILE"
fi

if (( ${#recent[@]} >= MAX_RESTARTS )); then
    log "НЕ рестартую: уже ${#recent[@]} рестарт(ов) за последние $(( WINDOW / 60 )) мин."
    log "Это похоже на сломанный сервис, а не на зависший. Нужен человек:"
    log "  journalctl -u ${SERVICE} -n 100 --no-pager"
    exit 1
fi

# Счётчик пишем ДО рестарта и через временный файл с mv: прямой `>` сначала
# обрежет файл, и если запись не пройдёт (например, кончилось место на диске —
# у нас это штатный сценарий поломки, journald уже ломал uvicorn), история
# рестартов потеряется, защита от цикла обнулится и watchdog начнёт долбить
# сломанный сервис каждые 5 минут. Не смогли записать — не рестартуем.
recent+=( "$now" )
tmp="${STATE_FILE}.tmp.$$"
if ! { printf '%s\n' "${recent[@]}" > "$tmp" && mv -f "$tmp" "$STATE_FILE"; }; then
    rm -f "$tmp"
    log "НЕ рестартую: не смог записать ${STATE_FILE} (кончилось место?)."
    log "Без него защита от цикла рестартов не работает. Нужен человек:"
    log "  df -h && journalctl -u ${SERVICE} -n 100 --no-pager"
    exit 1
fi

log "рестартую ${SERVICE} после ${ATTEMPTS} неудачных проверок подряд"
systemctl restart "$SERVICE"

restarted_at=$(date +%s)
deadline=$(( restarted_at + RECOVER_TIMEOUT ))
while (( $(date +%s) < deadline )); do
    if healthy; then
        log "${SERVICE} снова отвечает на /health (через $(( $(date +%s) - restarted_at ))с)"
        exit 0
    fi
    sleep "$RECOVER_POLL"
done

log "${SERVICE} НЕ поднялся за ${RECOVER_TIMEOUT}с после рестарта — смотри логи сервиса:"
log "  journalctl -u ${SERVICE} -n 100 --no-pager"
exit 1
