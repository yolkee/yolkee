#!/bin/bash
# Run Yolkee in the background and start it automatically when you log in (a per-user launchd agent).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
LABEL="com.yolkee.agent"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

[ -x .venv/bin/python ] || { echo "Run 'bash start.command' once first."; exit 1; }
[ -f .env ] || cp .env.example .env

# Stop any copy started from start.command (it may have been launched with a relative path)
pkill -f "python -m yolkee" 2>/dev/null || true
for _ in 1 2 3 4 5 6 7 8 9 10; do
  lsof -iTCP:8787 -sTCP:LISTEN >/dev/null 2>&1 || break
  sleep 0.5
done

BIN_DIRS="$(dirname "$(command -v claude 2>/dev/null || echo /usr/local/bin/x)"):$(dirname "$(command -v codex 2>/dev/null || echo /usr/local/bin/x)")"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Yolkee"
sed -e "s#__ROOT__#$ROOT#g" -e "s#__HOME__#$HOME#g" -e "s#__LABEL__#$LABEL#g" -e "s#__BIN_DIRS__#$BIN_DIRS#g" \
    scripts/yolkee.plist.template > "$PLIST"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Yolkee now runs in the background and starts when you log in."
echo "  Open:  http://127.0.0.1:8787/#/setup"
echo "  Log:   $HOME/Yolkee/yolkee.log"
echo "  Stop:  launchctl bootout gui/$(id -u)/$LABEL && rm $PLIST"
