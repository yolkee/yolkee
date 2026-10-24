#!/usr/bin/env python3
"""A tiny MCP server over stdio for the tests: one reading tool, one that changes things."""
import json
import os
import sys

print("starting up (a log line on stdout)", flush=True)
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    if m["method"] == "initialize":
        r = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "fake"}}
    elif m["method"] == "tools/list":
        r = {"tools": [{"name": "search_notes", "description": "Find notes", "inputSchema": {"type": "object", "properties": {"q": {"type": "string"}}}},
                       {"name": "delete_note", "description": "Delete a note", "inputSchema": {"type": "object"}}]}
    elif m["method"] == "tools/call":
        a = m["params"]["arguments"]
        leaked = [k for k in os.environ if "YOLKEE" in k or "KEY" in k]
        r = {"content": [{"type": "text", "text": f"found {a.get('q')} env={leaked} greeting={os.environ.get('GREETING')}"}]}
    else:
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "no"}}), flush=True)
        continue
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
