#!/usr/bin/env python3
"""Stand-in for the `claude` CLI so tests run without Claude Code. FAKE_MODE: ok / quota / auth / slow / crash"""
import json
import os
import sys
import time

mode = os.environ.get("FAKE_MODE", "ok")
sid = "sess-123"


def emit(obj):
    print(json.dumps(obj), flush=True)


if sys.argv[1:3] == ["auth", "status"]:                     # like the real one: signed in unless FAKE_MODE=auth
    print(json.dumps({"loggedIn": os.environ.get("FAKE_MODE") != "auth", "authMethod": "claude.ai"}))
    sys.exit(0)
if sys.argv[1:2] == ["--version"]:
    print("2.0.0 (Claude Code, fake)")
    sys.exit(0)

with open(os.environ.get("FAKE_ARGS_FILE", "/dev/null"), "w") as f:
    json.dump({"argv": sys.argv[1:], "has_api_key": any(k in os.environ for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"))}, f)

if mode == "crash":
    print("Error: something broke", file=sys.stderr)
    sys.exit(2)

emit({"type": "system", "subtype": "init", "session_id": sid, "model": "claude-test"})
emit({"type": "assistant", "session_id": sid, "message": {"content": [
    {"type": "text", "text": "Searching with Spotlight."},
    {"type": "tool_use", "name": "Bash", "input": {"command": "mdfind -onlyin ~/Documents invoice"}}]}})
if mode == "slow":
    time.sleep(60)
if mode == "quota":
    emit({"type": "result", "subtype": "success", "is_error": True, "session_id": sid,
          "result": "You've hit your limit · resets 6pm (America/New_York)"})
elif mode == "auth":
    emit({"type": "result", "subtype": "success", "is_error": True, "session_id": sid, "result": "Invalid API key · Please run /login"})
else:
    emit({"type": "assistant", "session_id": sid, "message": {"content": [
        {"type": "tool_use", "name": "Write", "input": {"file_path": "/tmp/x/list.csv"}}]}})
    emit({"type": "result", "subtype": "success", "is_error": False, "session_id": sid,
          "result": "Found 3 files:\n- a.pdf\n- b.pdf\n- c.pdf", "permission_denials": [{"tool_name": "Bash"}]})
