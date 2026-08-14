#!/usr/bin/env bash
# deploy.sh — deploy VYUD Publisher (v2.1 FastAPI + SvelteKit) on the server.
#
# Usage (run ON THE SERVER, as root, from the repo root):
#   bash scripts/deploy.sh                   # backend only (default)
#   bash scripts/deploy.sh --with-frontend   # backend + frontend rebuild
#   bash scripts/deploy.sh --setup-venv      # recreate backend venv first
#
# Via SSH:
#   ssh aistack-root "cd /home/deploy/apps/publisher_app && bash scripts/deploy.sh"
#
# Why root and not deploy: restarting publisher-* units needs root, and the
# deploy user has no sudo rule for them (only for aistack-bot). So the script
# runs as root and drops to $APP_USER for everything that touches the working
# tree — git, pip, npm, venv. Running those as root would leave root-owned
# files behind and break the next deploy, which runs as deploy.
#
# The deploy is NOT done until the health check passes: this script exits
# non-zero if the API does not come back, so a broken deploy fails loudly
# instead of printing a warning nobody reads.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_DIR="$REPO_DIR/backend"
FRONTEND_DIR="$REPO_DIR/frontend~"
VENV_DIR="$BACKEND_DIR/venv"
BACKEND_SERVICE="${BACKEND_SERVICE:-publisher-api}"
FRONTEND_SERVICE="${FRONTEND_SERVICE:-publisher-frontend}"
APP_USER="${APP_USER:-deploy}"

# Publisher слушает 8010. НЕ трогай 8000: на этом же хосте там vyud-api.service
# (VYUD Studio API), он ответит бодрым 200 и деплой «пройдёт» независимо от того,
# поднялся Publisher или нет.
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8010/health}"
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-60}"

WITH_FRONTEND=false
SETUP_VENV=false
for arg in "$@"; do
    case "$arg" in
        --with-frontend) WITH_FRONTEND=true ;;
        --setup-venv)    SETUP_VENV=true ;;
        *) echo "ERROR: unknown argument: $arg" >&2; exit 2 ;;
    esac
done

if [[ "$(id -u)" -ne 0 ]]; then
    echo "ERROR: run this as root — restarting $BACKEND_SERVICE requires it." >&2
    echo "  ssh aistack-root \"cd $REPO_DIR && bash scripts/deploy.sh\"" >&2
    exit 1
fi

if ! id "$APP_USER" &>/dev/null; then
    echo "ERROR: user '$APP_USER' does not exist (override with APP_USER=)." >&2
    exit 1
fi

# Всё, что пишет в рабочее дерево, — от имени владельца дерева.
as_app() { sudo -u "$APP_USER" "$@"; }

echo "=== VYUD Publisher deploy ==="
echo "Repo     : $REPO_DIR (as $APP_USER)"
echo "Backend  : $BACKEND_SERVICE"
echo "Frontend : $FRONTEND_SERVICE (rebuild=$WITH_FRONTEND)"
echo "Health   : $HEALTH_URL"
echo ""

cd "$REPO_DIR"

# 0. Дерево должно принадлежать $APP_USER целиком. Один root-owned файл ломает
#    следующий деплой в самом неудобном месте — посреди сборки.
STRAY=$(find . -path ./frontend~/node_modules -prune -o -path ./.git -prune -o \
        ! -user "$APP_USER" -print 2>/dev/null | head -5)
if [[ -n "$STRAY" ]]; then
    echo "ERROR: файлы в рабочем дереве не принадлежат $APP_USER:" >&2
    echo "$STRAY" | sed 's/^/  /' >&2
    echo "  Почини: chown -R $APP_USER:$APP_USER $REPO_DIR" >&2
    exit 1
fi

# 1. Забрать код. fetch + merge --ff-only, а не pull: если на сервере
#    появились локальные коммиты, ff-only упадёт громко, а pull молча сделает
#    merge-коммит прямо в проде.
echo "[1/5] Fetching latest code..."
CURRENT_BRANCH=$(as_app git rev-parse --abbrev-ref HEAD)
echo "      Current branch: $CURRENT_BRANCH"
if ! as_app git diff --quiet || ! as_app git diff --cached --quiet; then
    echo "      ERROR: в рабочем дереве есть незакоммиченные изменения:" >&2
    as_app git --no-pager diff --stat >&2
    echo "      Разберись с ними ('git stash' или коммит) и повтори." >&2
    exit 1
fi
as_app git fetch origin "$CURRENT_BRANCH"
as_app git merge --ff-only "origin/$CURRENT_BRANCH"
echo "      Done. Current commit: $(as_app git rev-parse --short HEAD)"

# 2. Зависимости бэкенда
if [[ "$SETUP_VENV" == "true" ]] || [[ ! -x "$VENV_DIR/bin/uvicorn" ]]; then
    echo "[2/5] Setting up backend venv (uvicorn missing or --setup-venv requested)..."
    as_app bash "$REPO_DIR/scripts/setup_venv.sh"
else
    echo "[2/5] Updating backend dependencies..."
    as_app "$VENV_DIR/bin/pip" install -r "$BACKEND_DIR/requirements.txt" --quiet
fi
echo "      Done."

# 3. Рестарт бэкенда + ожидание готовности
echo "[3/5] Restarting backend service ($BACKEND_SERVICE)..."
systemctl restart "$BACKEND_SERVICE"

echo "      Waiting for $HEALTH_URL (up to ${HEALTH_TIMEOUT}s)..."
started=$(date +%s)
until curl -sf --max-time 5 "$HEALTH_URL" 2>/dev/null \
        | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"'; do
    if (( $(date +%s) - started >= HEALTH_TIMEOUT )); then
        echo "      FAILED: бэкенд не ответил за ${HEALTH_TIMEOUT}с." >&2
        echo "        journalctl -u $BACKEND_SERVICE -n 50 --no-pager" >&2
        exit 1
    fi
    sleep 2
done
echo "      Backend healthy after $(( $(date +%s) - started ))s ✓"

# 4. Фронтенд (опционально)
if [[ "$WITH_FRONTEND" == "true" ]]; then
    echo "[4/5] Building frontend..."
    if [[ ! -f "$FRONTEND_DIR/package.json" ]]; then
        echo "      ERROR: $FRONTEND_DIR/package.json not found!" >&2
        exit 1
    fi
    # npm --prefix вместо cd: в подстановке путь с '~' на конце безопаснее
    # передавать явным аргументом, чем полагаться на текущий каталог.
    as_app npm --prefix "$FRONTEND_DIR" install --silent
    as_app npm --prefix "$FRONTEND_DIR" run build
    systemctl restart "$FRONTEND_SERVICE"
    echo "      Frontend rebuilt and restarted ✓"
else
    echo "[4/5] Skipping frontend rebuild (pass --with-frontend to rebuild)."
fi

# 5. Итог
echo "[5/5] Status:"
systemctl status "$BACKEND_SERVICE" --no-pager -l | head -8
echo ""
echo "=== Deploy complete ==="
echo "Logs   : journalctl -u $BACKEND_SERVICE -n 50 --no-pager"
echo "Health : curl -s $HEALTH_URL"
echo "Public : curl -s https://publisher.vyud.tech/health"
