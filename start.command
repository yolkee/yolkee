#!/bin/bash
# Yolkee: one-step start.
# Double-click this file, or run:  bash start.command
# It checks your Mac, installs what's needed the first time, starts Yolkee, and opens the Setup page in your browser.
cd "$(dirname "$0")" || exit 1
PORT=8787
LOG="$HOME/Yolkee/yolkee.log"
mkdir -p "$HOME/Yolkee"

say()  { printf "\n\033[1m%s\033[0m\n" "$1"; }
ok()   { printf "  \033[32m✓\033[0m %s\n" "$1"; }
note() { printf "  \033[33m•\033[0m %s\n" "$1"; }
fail() { printf "\n  \033[31m✗ %s\033[0m\n\n" "$1"; read -r -p "Press Return to close…" _; exit 1; }

say "Yolkee · checking your Mac"

# 1) Python 3.10+
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  p="$(command -v $c 2>/dev/null)" || continue
  if "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then PY="$p"; break; fi
done
[ -n "$PY" ] || fail "Python 3.10 or newer is needed. Download it from https://www.python.org/downloads/macos/ and run this again."
ok "Python $("$PY" -c 'import platform; print(platform.python_version())')"

# 2) AI tools (at least one). The Setup page explains how to install and sign in.
AIS=0
CL="$(command -v claude || ls "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" 2>/dev/null | head -1)"
CX="$(command -v codex || ls /opt/homebrew/bin/codex /usr/local/bin/codex 2>/dev/null | head -1)"
if [ -n "$CL" ]; then ok "Claude Code found"; export CLAUDE_BIN="$CL"; AIS=1; else note "Claude Code not found (optional if you use ChatGPT)"; fi
if [ -n "$CX" ]; then ok "Codex (ChatGPT) found"; export CODEX_BIN="$CX"; AIS=1; else note "Codex not found (optional if you use Claude)"; fi
[ "$AIS" = 1 ] || note "No AI tool yet. The Setup page will show you how to add one."

# 3) Dependencies (first run only, about a minute)
if [ ! -x .venv/bin/python ]; then
  say "First run: installing Yolkee (about a minute)…"
  "$PY" -m venv .venv || fail "Couldn't create the Python environment."
  .venv/bin/pip install -q --upgrade pip >/dev/null 2>&1
  .venv/bin/pip install -q -r requirements.txt || fail "Install failed. Check your internet connection and run this again."
fi
ok "Yolkee installed"
[ -f .env ] || cp .env.example .env

# 4) Start the service (or reuse one that's already running)
STARTED=""
if curl -fs "http://127.0.0.1:$PORT/api/ping" >/dev/null 2>&1; then
  ok "Yolkee is already running"
else
  .venv/bin/python -m yolkee >>"$LOG" 2>&1 &
  STARTED=$!
  trap 'kill $STARTED 2>/dev/null; printf "\nYolkee stopped.\n"' EXIT
  for _ in $(seq 1 30); do
    curl -fs "http://127.0.0.1:$PORT/api/ping" >/dev/null 2>&1 && break
    kill -0 $STARTED 2>/dev/null || fail "Yolkee didn't start. See the log: $LOG"
    sleep 0.5
  done
  ok "Yolkee started"
fi

# 5) Open the Setup page in the browser, already signed in
CODE="$(.venv/bin/python -m yolkee.pair --raw)"
URL="http://127.0.0.1:$PORT/setup?code=$CODE"
command -v open >/dev/null && open "$URL"

say "✅ Ready. Your browser is showing the Setup page."
echo "   If it didn't open, go to: $URL"
echo
echo "   The Setup page checks everything with green ticks and shows a QR code for your iPhone."
if [ -n "$STARTED" ]; then
  echo
  echo "   Keep this window open while you use Yolkee. Close it (or press Ctrl+C) to stop."
  wait $STARTED
fi
