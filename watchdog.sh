#!/bin/bash
API_URL="http://127.0.0.1:8000/health"
LOG="/var/log/publisher-watchdog.log"

if ! curl -sf "$API_URL" | grep -q '"ok"'; then
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) [WATCHDOG] API unhealthy, restarting publisher-api..." >> "$LOG"
    systemctl restart publisher-api
else
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) [WATCHDOG] API ok" >> "$LOG"
fi
