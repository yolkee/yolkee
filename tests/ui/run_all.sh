#!/usr/bin/env bash
# Runs the page checks in a simulated browser (jsdom). Fails if any page throws, any button does nothing, or any
# page jumps while loading.  Usage: bash tests/ui/run_all.sh   (needs: npm install --no-save jsdom@24.1.3 acorn@8.12.1 eslint-scope@8.2.0 fake-indexeddb@6.0.0)
set -u
cd "$(dirname "$0")/../.."
PAGE=yolkee/static/index.html
fail=0
# every inline script must at least parse
python3 - "$PAGE" <<'PY' || fail=1
import re, subprocess, sys, tempfile
for i, b in enumerate(re.findall(r"<script>(.*?)</script>", open(sys.argv[1]).read(), re.S)):
    f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False); f.write(b); f.close()
    r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
    if r.returncode:
        print("FAIL script", i, r.stderr[:400]); sys.exit(1)
print("ok   scripts parse")
PY
# a time limit for each page: GNU timeout, or perl's alarm on a Mac (macOS has no timeout; without this every
# check "passed" because none of them ran)
limit(){ if command -v timeout >/dev/null 2>&1; then timeout 240 "$@"; elif command -v gtimeout >/dev/null 2>&1; then gtimeout 240 "$@"
  else perl -e 'alarm shift; exec @ARGV or exit 127' 240 "$@"; fi; }
for t in tests/ui/*.js; do
  case "$t" in *book.js) continue;; esac          # the booking page has its own check (needs a made link)
  out="$(limit node "$t" "$PAGE" 2>&1)"; rc=$?
  case $rc in 124|126|127|137|142) out="$out
Error: did not run or ran out of time (exit $rc)";; esac
  if echo "$out" | grep -qE "DEAD|JUMPS|CANCEL BROKE|Error:|ERRORS: [1-9]|errors: \[[^]]"; then
    echo "FAIL $t"; echo "$out" | tail -20; fail=1
  else
    echo "ok   $t"
  fi
done
exit $fail
