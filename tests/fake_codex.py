#!/usr/bin/env python3
"""Stand-in for the `codex` CLI. FAKE_CODEX_MODE: ok / quota / apikey / slow. Mimics `codex exec --json` events."""
import json
import os
import sys
import time

mode = os.environ.get("FAKE_CODEX_MODE", "ok")
args = sys.argv[1:]


def emit(obj):
    print(json.dumps(obj), flush=True)


if args[:1] == ["--version"]:
    print("codex-cli 0.99.0 (fake)")
    sys.exit(0)
if args[:2] == ["login", "status"]:
    print("Logged in using an API key - sk-***" if mode == "apikey" else "Logged in using ChatGPT")
    sys.exit(0)

with open(os.environ.get("FAKE_CODEX_ARGS_FILE", "/dev/null"), "w") as f:
    json.dump({"argv": args, "has_api_key": any(k in os.environ for k in ("OPENAI_API_KEY", "CODEX_API_KEY"))}, f)

emit({"type": "thread.started", "thread_id": "thread-abc"})
emit({"type": "turn.started"})
emit({"type": "item.started", "item": {"id": "i1", "type": "command_execution", "command": "mdfind -onlyin ~/Documents invoice", "status": "in_progress"}})
emit({"type": "item.completed", "item": {"id": "i1", "type": "command_execution", "command": "mdfind ...", "exit_code": 0}})
emit({"type": "item.completed", "item": {"id": "i2", "type": "web_search", "query": "Back Bay hotels"}})
emit({"type": "item.completed", "item": {"id": "i3", "type": "mcp_tool_call", "server": "gate", "tool": "request_send_email",
                                         "arguments": {"subject": "Re: meeting"}}})
if mode == "slow":
    time.sleep(60)
if mode == "quota":
    emit({"type": "turn.failed", "error": {"message": "You've hit your usage limit. Try again at 6:00 PM."}})
else:
    emit({"type": "item.completed", "item": {"id": "i4", "type": "agent_message", "text": "Found 2 files: a.pdf, b.pdf"}})
    emit({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 5}})
