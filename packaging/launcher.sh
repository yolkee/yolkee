#!/bin/bash
# Yolkee.app launcher. Double-clicking the app runs this.
#  1. First launch only: downloads a private copy of Python (~30 MB) and Yolkee's libraries into
#     ~/Library/Application Support/Yolkee/runtime. Takes about a minute. Nothing else on your Mac changes.
#  2. Makes sure the Yolkee service runs in the background (a per-user LaunchAgent).
#  3. Opens the Yolkee window, already signed in.

APP="$(cd "$(dirname "$0")/../.." && pwd -P)"
RES="$APP/Contents/Resources"
LABEL="com.yolkee.agent"
PORT=8787
DATA="$HOME/Yolkee"
LOG="$DATA/yolkee.log"
SETUPLOG="$DATA/setup.log"
RT="$HOME/Library/Application Support/Yolkee/runtime"
PBS_TAG="20251014"; PBS_PY="3.12.12"
# The Python download is checked against these (python-build-standalone's own SHA256SUMS for this release): it becomes
# the program that holds Yolkee's Mac permissions, so a changed download never runs. A new PBS_TAG needs new sums.
PBS_SHA_aarch64="84cb7acbf75264982c8bdd818bfa1ff0f1eb76007b48a5f3e01d28633b46afdf"
PBS_SHA_x86_64="f76a921e71e9c8954cccd00f176b7083041527b3b4223670d05bbb2f51209d3f"
mkdir -p "$HOME/Library/LaunchAgents"

dialog() {  # message, icon (note|caution|stop)
  /usr/bin/osascript -e "display dialog \"$1\" buttons {\"OK\"} default button 1 with title \"Yolkee\" with icon ${2:-note}" >/dev/null 2>&1
}
PROG="$RT/progress"
say() { echo "$1" > "$PROG"; }                      # update the setup window: "percent|title|detail"
show_window() {
  rm -f "$PROG" "$PROG.shown" "$PROG.err"; say "$1"
  /usr/bin/osascript -l JavaScript "$RES/setup_window.js" "$PROG" "$RES/setup_window.html" >/dev/null 2>&1 &
  PROGRESS=$!
  # Starting the window can take several seconds the first time. Only fall back if it actually failed.
  for _ in $(seq 1 40); do
    [ -f "$PROG.shown" ] && return
    kill -0 "$PROGRESS" 2>/dev/null || break
    sleep 0.5
  done
  [ -f "$PROG.shown" ] && return
  if kill -0 "$PROGRESS" 2>/dev/null; then return; fi        # still starting: leave it be
  echo "Setup window didn't open: $(cat "$PROG.err" 2>/dev/null)" >> "$SETUPLOG"
  /usr/bin/osascript -e "display dialog \"Getting Yolkee ready…\n\nHe'll open by himself in a minute.\" buttons {\"OK\"} default button 1 with title \"Yolkee\" with icon (POSIX file \"$RES/AppIcon.icns\") giving up after 600" >/dev/null 2>&1 &
  PROGRESS=$!
}
close_window() {
  [ -z "$PROGRESS" ] && return
  say "100|Yolkee is ready!|"; sleep 1.6; say "quit"; sleep 0.5
  kill "$PROGRESS" 2>/dev/null; PROGRESS=""
}
fail() {
  [ -n "$PROGRESS" ] && { say "quit"; kill "$PROGRESS" 2>/dev/null; }
  dialog "$1 Details are in the Yolkee folder in your home folder." stop
  open -R "${2:-$LOG}"
  exit 1
}

# Opened straight from Downloads or the zip? Ask to move it to Applications first.
case "$APP" in
  */AppTranslocation/*|/Volumes/*|"$HOME/Downloads/"*)
    /usr/bin/osascript -e 'display dialog "Please drag Yolkee into your Applications folder, then open it from there." buttons {"Open Applications folder"} default button 1 with title "Yolkee" with icon caution' >/dev/null 2>&1
    open /Applications
    exit 0 ;;
esac
U="$(id -u)"
# Yolkee used to be called Ollie: stop the old background service and keep your chats, memory and history
if [ -f "$HOME/Library/LaunchAgents/com.ollie.agent.plist" ]; then
  /bin/launchctl bootout "gui/$U/com.ollie.agent" 2>/dev/null
  rm -f "$HOME/Library/LaunchAgents/com.ollie.agent.plist"
  /usr/bin/pkill -f "MacOS/Ollie -m ollie" 2>/dev/null; /usr/bin/pkill -f "python3 -m ollie" 2>/dev/null
  /usr/bin/pkill -f "$HOME/Ollie/browser" 2>/dev/null     # its private Chrome, so the sign-ins move over intact
  sleep 1
fi
if [ -d "$HOME/Ollie" ] && [ ! -e "$DATA" ]; then
  mv "$HOME/Ollie" "$DATA"
  for f in "$DATA"/ollie.db*; do [ -e "$f" ] && mv "$f" "$DATA/yolkee.db${f##*ollie.db}"; done
  [ -f "$DATA/ollie.log" ] && mv "$DATA/ollie.log" "$LOG"
  [ -f "$DATA/Ollie.dmg" ] && rm -f "$DATA/Ollie.dmg"
fi
OLDRT="$HOME/Library/Application Support/Ollie"
if [ -d "$OLDRT/runtime" ] && [ ! -e "$RT" ]; then
  mkdir -p "$(dirname "$RT")"; mv "$OLDRT/runtime" "$RT"; rm -rf "$RT"/agent-*/Ollie.app; rmdir "$OLDRT" 2>/dev/null
fi
if [ -d "/Applications/Ollie.app" ] && [ "$APP" != "/Applications/Ollie.app" ] && \
   /usr/bin/defaults read "/Applications/Ollie.app/Contents/Info" CFBundleIdentifier 2>/dev/null | grep -q "^app.ollie.mac$"; then
  rm -rf "/Applications/Ollie.app"
fi
mkdir -p "$DATA" "$RT"
/usr/bin/xattr -dr com.apple.quarantine "$APP" 2>/dev/null

# Ask the hardware, not the current process: under Rosetta `uname -m` says x86_64 even on Apple silicon.
if [ "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null)" = "1" ]; then ARCH=arm64; TRIPLE=aarch64; else ARCH=x86_64; TRIPLE=x86_64; fi
PYHOME="$RT/python-$ARCH"
PY="$PYHOME/bin/python3"
SP="$RT/site-packages-$ARCH"
REQ="$RES/app/requirements.lock"                 # exact versions + checksums: a swapped download is refused
[ -f "$REQ" ] || REQ="$RES/app/requirements.txt"
REQ_HASH="$(/usr/bin/shasum -a 256 "$REQ" | cut -c1-16)-$PBS_PY"

# ---- 1. one-time setup ---------------------------------------------------------------------
if [ ! -x "$PY" ] || [ "$(cat "$SP/.req" 2>/dev/null)" != "$REQ_HASH" ]; then
  if [ -x "$PY" ]; then show_window "5|Updating Yolkee|A few seconds. He'll be right back."
  else show_window "2|Getting Yolkee ready|About a minute. Only the first time."; fi
  : > "$SETUPLOG"
  TMP="$(/usr/bin/mktemp -d)"
  if [ ! -x "$PY" ]; then
    URL="https://github.com/astral-sh/python-build-standalone/releases/download/$PBS_TAG/cpython-$PBS_PY+$PBS_TAG-$TRIPLE-apple-darwin-install_only_stripped.tar.gz"
    echo "Downloading $URL" >> "$SETUPLOG"
    /usr/bin/curl -fsSL --retry 3 -o "$TMP/py.tgz" "$URL" >> "$SETUPLOG" 2>&1 &
    CURL=$!
    while kill -0 "$CURL" 2>/dev/null; do          # about 20 MB: show real download progress
      SZ=$(/usr/bin/stat -f %z "$TMP/py.tgz" 2>/dev/null || echo 0)
      say "$(( 3 + SZ * 37 / 20000000 > 40 ? 40 : 3 + SZ * 37 / 20000000 ))||"
      sleep 0.4
    done
    wait "$CURL" || fail "Couldn't download Yolkee's components. Check your internet connection and open Yolkee again." "$SETUPLOG"
    WANT="PBS_SHA_$TRIPLE"; GOT="$(/usr/bin/shasum -a 256 "$TMP/py.tgz" | /usr/bin/cut -d' ' -f1)"
    if [ "$GOT" != "${!WANT}" ]; then
      rm -f "$TMP/py.tgz"
      fail "Yolkee's components didn't match what was expected, so they weren't installed. Open Yolkee again later." "$SETUPLOG"
    fi
    say "44||"
    /usr/bin/tar -xzf "$TMP/py.tgz" -C "$TMP" >> "$SETUPLOG" 2>&1 || fail "Couldn't unpack Yolkee's components." "$SETUPLOG"
    rm -rf "$PYHOME"; mv "$TMP/python" "$PYHOME"
  fi
  echo "Installing libraries" >> "$SETUPLOG"
  say "50||"
  rm -rf "$SP.new"
  HASHES=""; case "$REQ" in *.lock) HASHES="--require-hashes";; esac
  "$PY" -m pip install --disable-pip-version-check --no-warn-script-location -q --only-binary=:all: $HASHES --target "$SP.new" -r "$REQ" >> "$SETUPLOG" 2>&1 \
    || fail "Couldn't install Yolkee's libraries. Check your internet connection and open Yolkee again." "$SETUPLOG"
  rm -rf "$SP"; mv "$SP.new" "$SP"; echo "$REQ_HASH" > "$SP/.req"
  rm -rf "$TMP"
  say "88||"
fi

# ---- the background helper carries Yolkee's name and icon -----------------------------------------
# macOS lists apps by their bundle in Privacy settings (Screen Recording, Automation…). A bare Python binary
# shows up as "python3". So the service runs from a tiny "Yolkee" app bundle wrapping our private Python.
# Built once per Python version and never re-signed after, so permissions you grant stay granted across updates.
AGENT_APP="$RT/agent-$ARCH/Yolkee.app"
AGENT="$AGENT_APP/Contents/MacOS/Yolkee"
AGENT_STAMP="$PBS_PY-$ARCH-2"
if [ "$(cat "$AGENT_APP/.stamp" 2>/dev/null)" != "$AGENT_STAMP" ] && [ -x "$PY" ]; then
  rm -rf "$AGENT_APP"; mkdir -p "$AGENT_APP/Contents/MacOS" "$AGENT_APP/Contents/Resources"
  /bin/cp -L "$PY" "$AGENT"
  ln -s "$PYHOME/lib" "$AGENT_APP/Contents/lib"            # where Python looks for its library (@executable_path/../lib)
  /bin/cp "$RES/AppIcon.icns" "$AGENT_APP/Contents/Resources/AppIcon.icns" 2>/dev/null
  cat > "$AGENT_APP/Contents/Info.plist" <<AGENTPLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Yolkee</string>
  <key>CFBundleDisplayName</key><string>Yolkee</string>
  <key>CFBundleIdentifier</key><string>app.yolkee.agent</string>
  <key>CFBundleExecutable</key><string>Yolkee</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSUIElement</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>Yolkee reads and sends the emails you approve.</string>
  <key>NSCalendarsFullAccessUsageDescription</key><string>Yolkee checks and adds events when you ask.</string>
  <key>NSCalendarsUsageDescription</key><string>Yolkee checks and adds events when you ask.</string>
  <key>NSRemindersFullAccessUsageDescription</key><string>Yolkee checks and adds reminders when you ask.</string>
  <key>NSRemindersUsageDescription</key><string>Yolkee checks and adds reminders when you ask.</string>
  <key>NSLocationUsageDescription</key><string>Yolkee works out when you should leave for your next event.</string>
  <key>NSLocationWhenInUseUsageDescription</key><string>Yolkee works out when you should leave for your next event.</string>
  <key>NSPhotoLibraryUsageDescription</key><string>Yolkee finds photos when you ask for them.</string>
  <key>NSContactsUsageDescription</key><string>Yolkee fills in your own address and phone from your card.</string>
</dict></plist>
AGENTPLIST
  if /usr/bin/codesign --force --sign - --identifier app.yolkee.agent "$AGENT_APP" >> "$SETUPLOG" 2>&1 \
     && "$AGENT" -c "import ssl, sqlite3, ctypes" >> "$SETUPLOG" 2>&1; then     # finds its library through Contents/lib
    echo "$AGENT_STAMP" > "$AGENT_APP/.stamp"
  else
    echo "Helper app didn't work; using plain Python" >> "$SETUPLOG"; rm -rf "$AGENT_APP"
  fi
fi
if [ -x "$AGENT" ] && [ -f "$AGENT_APP/.stamp" ]; then RUNPY="$AGENT"; else RUNPY="$PY"; fi

PYPATH="$RES/app:$SP"
BUILD="$(cat "$RES/app/BUILD" 2>/dev/null)"   # changes with every new version, so the service restarts
PATHS="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

# ---- 2. background service -----------------------------------------------------------------
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
RUNATLOAD="true"
if [ -f "$PLIST" ] && /usr/bin/tr -d " \n\t" < "$PLIST" | /usr/bin/grep -q "<key>RunAtLoad</key><false/>"; then RUNATLOAD="false"; fi
NEW="$(/usr/bin/mktemp)"
cat > "$NEW" <<PLISTEOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <!-- -P: never run a folder that happens to sit in the data folder as Yolkee's code -->
  <array><string>$RUNPY</string><string>-P</string><string>-m</string><string>yolkee</string></array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PYTHONPATH</key><string>$PYPATH</string>
    <key>PATH</key><string>$PATHS</string>
    <key>PYTHONUNBUFFERED</key><string>1</string>
    <key>YOLKEE_APP</key><string>$APP</string>
    <key>YOLKEE_BUILD</key><string>$BUILD</string>
  </dict>
  <key>WorkingDirectory</key><string>$DATA</string>
  <key>RunAtLoad</key><$RUNATLOAD/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PLISTEOF

loaded() { /bin/launchctl print "gui/$U/$LABEL" >/dev/null 2>&1; }
register() {
  # macOS removes a background service asynchronously; registering again too soon fails silently.
  for _ in 1 2 3 4 5 6 7 8 9 10; do loaded || break; sleep 0.5; done
  for _ in 1 2 3 4 5; do
    /bin/launchctl bootstrap "gui/$U" "$PLIST" >> "$SETUPLOG" 2>&1 && return 0
    loaded && return 0
    sleep 1
  done
  return 1
}
if ! /usr/bin/cmp -s "$NEW" "$PLIST"; then
  /bin/launchctl bootout "gui/$U/$LABEL" 2>/dev/null
  /usr/bin/pkill -f "python3 (-P )?-m yolkee" 2>/dev/null      # copies started directly or from Terminal
  /usr/bin/pkill -f "MacOS/Yolkee (-P )?-m yolkee" 2>/dev/null
  # Test builds start fresh on every new version: chats, history and memory are put away (not deleted).
  if [ -f "$RES/app/FRESH_START" ] && [ "$(cat "$DATA/.last_build" 2>/dev/null)" != "$BUILD" ]; then
    sleep 1; PYTHONPATH="$PYPATH" "$PY" -P -m yolkee.fresh "$DATA" >> "$SETUPLOG" 2>&1
  fi
  echo "$BUILD" > "$DATA/.last_build"
  mv "$NEW" "$PLIST"
  register
else
  rm -f "$NEW"
  loaded || register
fi
/usr/bin/curl -fs "http://127.0.0.1:$PORT/api/ping" >/dev/null 2>&1 || /bin/launchctl kickstart "gui/$U/$LABEL" >> "$SETUPLOG" 2>&1

say "92||"
ok=""
for _ in $(seq 1 60); do
  if /usr/bin/curl -fs "http://127.0.0.1:$PORT/api/ping" >/dev/null 2>&1; then ok=1; break; fi
  sleep 0.5
done
if [ -z "$ok" ]; then
  # Last resort: start Yolkee directly (no auto-restart, but the app works; the next launch registers it again).
  echo "Background service didn't start; starting directly" >> "$SETUPLOG"
  ( cd "$DATA" && PYTHONPATH="$PYPATH" PATH="$PATHS" PYTHONUNBUFFERED=1 YOLKEE_APP="$APP" nohup "$RUNPY" -P -m yolkee >> "$LOG" 2>&1 & )
  for _ in $(seq 1 40); do
    if /usr/bin/curl -fs "http://127.0.0.1:$PORT/api/ping" >/dev/null 2>&1; then ok=1; break; fi
    sleep 0.5
  done
fi
[ -n "$ok" ] || fail "Yolkee couldn't start."
close_window

# ---- 3. open the window, already signed in -------------------------------------------------
CODE="$(PYTHONPATH="$PYPATH" "$PY" -P -m yolkee.pair --raw 2>/dev/null)"
URL="http://127.0.0.1:$PORT/?code=$CODE"
if [ -n "$YOLKEE_NATIVE" ]; then           # Yolkee's own Mac window ran this: it shows the page itself
  echo "YOLKEE_URL=$URL"
  exit 0
fi
# its own browser profile: the Chrome you use (and that Yolkee can drive) is never signed in to Yolkee itself
WINPROF="$HOME/Library/Application Support/Yolkee/window"
mkdir -p "$WINPROF"
if [ -d "/Applications/Google Chrome.app" ]; then
  open -na "Google Chrome" --args --user-data-dir="$WINPROF" --no-first-run --app="$URL" --window-size=460,900
elif [ -d "/Applications/Microsoft Edge.app" ]; then
  open -na "Microsoft Edge" --args --user-data-dir="$WINPROF" --no-first-run --app="$URL" --window-size=460,900
else
  open "$URL"
fi
exit 0
