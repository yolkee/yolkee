"""The well-known companies whose own MCP servers you can connect (MCP: the Model Context Protocol, the open standard
Claude and ChatGPT connect apps with). Kept current by itself: once a week Yolkee asks the official MCP Registry
(registry.modelcontextprotocol.io) for each company on the list in extensions/mcp_directory.json, and keeps only the
servers published under that company's own domain (the Registry checks who owns a domain before it lets anyone
publish under its name), with an https link. Nothing about you is sent: only the companies' names.

The list ships with what the Registry said when Yolkee was built; a newer look replaces it in ~/Yolkee.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
from pathlib import Path

from . import switches

log = logging.getLogger("yolkee.mcpdir")
REGISTRY = "https://registry.modelcontextprotocol.io/v0/servers"
EVERY = 7 * 86400


def _shipped() -> dict:
    try:
        return json.loads((Path(__file__).parent / "extensions" / "mcp_directory.json").read_text())
    except (OSError, ValueError):
        return {"brands": [], "servers": []}


def _mine() -> Path:
    return switches.home() / "mcp_directory.json"


def brands() -> list[dict]:
    return [b for b in _shipped().get("brands", []) if re.fullmatch(r"[a-z0-9]+(\.[a-z0-9-]+)+", b.get("ns", ""))]


def official(server_name: str, ns: str) -> bool:
    """Published under the company's own domain: "com.stripe/mcp" or "com.figma.mcp/mcp", never "app.vercel.someone"."""
    n0 = (server_name or "").split("/")[0]
    return n0 == ns or n0 == ns + ".mcp" or n0.startswith(ns + ".mcp.")


def pick_remote(remotes: list[dict]) -> str:
    ok = [r for r in remotes or [] if r.get("type") in ("streamable-http", "sse") and str(r.get("url", "")).startswith("https://")
          and "{" not in str(r.get("url", ""))]
    ok.sort(key=lambda r: r["type"] != "streamable-http")
    return ok[0]["url"] if ok else ""


def refresh(fetch=None) -> list[dict]:
    """Ask the Registry about every company on the list. Returns the servers found (and keeps them), or [] on failure
    (the last good list stays)."""
    from . import connectors
    def get(ns):
        code, _h, body = connectors._http(REGISTRY + "?" + urllib.parse.urlencode({"search": ns, "version": "latest", "limit": 30}),
                                          headers={"Accept": "application/json"}, timeout=20)
        return json.loads(body) if code == 200 else {}
    fetch = fetch or get
    out, failed = [], 0
    for b in brands():
        try:
            d = fetch(b["ns"])
        except Exception:
            failed += 1
            continue
        n = 0
        for s in (d or {}).get("servers") or []:
            sv = s.get("server") or {}
            url = pick_remote(sv.get("remotes"))
            if url and official(sv.get("name", ""), b["ns"]) and n < 3:
                out.append({"name": b["name"], "what": b["what"], "server": sv["name"][:120], "title": str(sv.get("title") or "")[:80], "url": url[:300]})
                n += 1
    if failed > len(brands()) // 2:                        # the Registry is down: keep what we had
        return []
    p = _mine()
    p.write_text(json.dumps({"at": time.time(), "servers": out}, ensure_ascii=False))
    return out


def servers() -> tuple[float, list[dict]]:
    """(when it was last looked up, the servers), the newest look first, else what shipped."""
    try:
        d = json.loads(_mine().read_text())
        if d.get("servers"):
            return d.get("at", 0), d["servers"]
    except (OSError, ValueError):
        pass
    return 0, _shipped().get("servers", [])


def listing() -> dict:
    """For "Other": each company once (its main server), the ones you haven't connected, by name. Text only."""
    from . import connectors
    at, rows = servers()
    have = {urllib.parse.urlparse(v.get("url", "")).netloc for v in connectors._load().values() if v.get("connected") and v.get("url")}
    tiles = {c["name"].lower() for c in connectors.CATALOG}
    by = {b["name"]: b for b in brands()}
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: (r["name"].lower(), len(r["server"]))):
        if r["name"] in seen:
            continue
        seen.add(r["name"])
        host = urllib.parse.urlparse(r["url"]).netloc
        b = by.get(r["name"], {})
        site = ".".join(reversed(b["ns"].split("."))) if b.get("ns") else host   # com.stripe → stripe.com, for its icon
        out.append({**r, "host": host, "site": site, "about": b.get("about", ""), "connected": host in have, "tile": r["name"].lower() in tiles})
    return {"at": at, "items": out, "count": len(out)}


async def loop() -> None:
    """Once a week (and soon after the first start): the list, freshly from the Registry."""
    import asyncio
    await asyncio.sleep(300)
    while True:
        at, _ = servers()
        if time.time() - at > EVERY:
            try:
                got = await asyncio.to_thread(refresh)
                log.info("mcp directory: %d servers", len(got))
            except Exception as e:
                log.info("mcp directory: %s", e)
        await asyncio.sleep(6 * 3600)
