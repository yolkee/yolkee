"""How much of your AI plan Yolkee uses: tokens per run, per feature, per window.

Every AI run reports its token counts when it finishes (Claude Code and Codex both do). Yolkee keeps a small log
on the Mac and adds them up: the last 5 hours (the window Claude plans reset on), today and the last 7 days, and
which features used them (your chats, the morning briefing, email screening…). Plans don't publish an exact
token limit, so Yolkee learns it: whenever the plan says "limit reached", it notes how much had been used in that
window. That becomes the bar's "about this much" line. Claude also says when the limit resets, when it knows.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

from . import switches

WINDOW = 5 * 3600
_lock = threading.Lock()
FEATURES = {"briefing": "Morning briefing", "mailwatch": "Email & texts screening", "home": "Home screen", "daily": "Daily briefs",
            "packages": "Deliveries", "prep": "Meeting prep", "meetings": "Meeting notes", "style": "Learning your style",
            "calendar": "Calendar tidy", "learn": "Learning about you", "chat": "Your chats"}


def _file() -> Path:
    return switches.home() / "usage.jsonl"


def _limits_file() -> Path:
    return switches.home() / "usage-limits.json"


def feature_of(workdir) -> str:
    parts = Path(str(workdir)).parts
    if "tasks" in parts:
        i = parts.index("tasks")
        name = parts[i + 1] if len(parts) > i + 1 else ""
        if name in FEATURES:
            return name
    return "chat"


def add(backend: str, feature: str, inp: int, out: int, cache_read: int = 0, cache_write: int = 0, cost: float = 0.0,
        ts: float | None = None) -> None:
    rec = {"ts": ts or time.time(), "ai": backend, "f": feature, "in": int(inp), "out": int(out), "cr": int(cache_read),
           "cw": int(cache_write), "usd": round(float(cost or 0), 5)}
    with _lock:
        p = _file()
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        if p.stat().st_size > 4_000_000:          # keep about the last 30 days
            cut = time.time() - 30 * 86400
            keep = [l for l in p.read_text().splitlines() if json.loads(l).get("ts", 0) > cut]
            p.write_text("\n".join(keep) + "\n")


def capture(backend: str, workdir, ev: dict) -> None:
    """Look at one event from the AI's output stream; keep the token counts and any limit info."""
    try:
        t = ev.get("type")
        if backend == "claude" and t == "result":
            u = ev.get("usage") or {}
            add("claude", feature_of(workdir), u.get("input_tokens", 0), u.get("output_tokens", 0),
                u.get("cache_read_input_tokens", 0), u.get("cache_creation_input_tokens", 0), ev.get("total_cost_usd") or 0)
        elif backend == "codex" and t == "turn.completed":
            u = ev.get("usage") or {}
            cached = u.get("cached_input_tokens", 0) or 0
            add("codex", feature_of(workdir), max(0, (u.get("input_tokens", 0) or 0) - cached), u.get("output_tokens", 0), cached)
        info = ev.get("rate_limit_info") or ev.get("rate_limit") or (ev if t == "rate_limit_event" else None)
        if isinstance(info, dict):
            resets = info.get("resetsAt") or info.get("resets_at") or info.get("reset_at")
            if resets:
                note_reset(backend, resets)
    except Exception:
        pass


def _records(since: float) -> list[dict]:
    try:
        lines = _file().read_text().splitlines()
    except OSError:
        return []
    out = []
    for l in lines:
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("ts", 0) >= since and r.get("ai"):
            r.setdefault("f", "chat")
            out.append(r)
    return out


def weight(r: dict) -> int:
    """Tokens that count against a plan. Re-reading cached context is much cheaper, so it counts a tenth."""
    try:
        return int(r.get("in", 0) + r.get("out", 0) + r.get("cw", 0) + r.get("cr", 0) * 0.1)
    except TypeError:
        return 0


def limits() -> dict:
    try:
        return json.loads(_limits_file().read_text())
    except (OSError, ValueError):
        return {}


def _save_limits(d: dict) -> None:
    p = _limits_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d))


def note_reset(backend: str, resets) -> None:
    try:
        ts = float(resets) if not isinstance(resets, str) or resets.replace(".", "").isdigit() else \
            __import__("datetime").datetime.fromisoformat(str(resets).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return
    d = limits()
    d.setdefault(backend, {})["resets_at"] = ts
    _save_limits(d)


def hit_limit(backend: str, detail: str = "") -> None:
    """The plan said 'limit reached': what had been used in the window is about the limit."""
    used = sum(weight(r) for r in _records(time.time() - WINDOW) if r["ai"] == backend)
    d = limits()
    b = d.setdefault(backend, {})
    seen = b.get("seen", [])
    if used > 0:
        seen = (seen + [used])[-5:]
    b.update(seen=seen, hit_at=time.time())
    m = re.search(r"resets?\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)", detail or "", re.I)
    if m:
        import datetime as _dt
        h = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "pm" else 0)
        now = _dt.datetime.now()
        t = now.replace(hour=h, minute=int(m.group(2) or 0), second=0, microsecond=0)
        if t < now:
            t += _dt.timedelta(days=1)
        b["resets_at"] = t.timestamp()
    _save_limits(d)


def summary(now: float | None = None) -> dict:
    now = now or time.time()
    recs = _records(now - 7 * 86400)
    import datetime as _dt
    midnight = _dt.datetime.combine(_dt.date.fromtimestamp(now), _dt.time()).timestamp()
    out = {"ais": {}}
    for ai in sorted({r["ai"] for r in recs} | set(limits())):
        mine = [r for r in recs if r["ai"] == ai]
        win = [r for r in mine if r["ts"] >= now - WINDOW]
        lim = limits().get(ai, {})
        seen = lim.get("seen") or []
        est = int(sorted(seen)[len(seen) // 2]) if seen else 0           # middle of what we've seen
        by_feat: dict[str, int] = {}
        for r in mine:
            by_feat[r["f"]] = by_feat.get(r["f"], 0) + weight(r)
        days = []
        for k in range(6, -1, -1):
            a = midnight - k * 86400
            days.append({"day": _dt.date.fromtimestamp(a).isoformat(), "tokens": sum(weight(r) for r in mine if a <= r["ts"] < a + 86400)})
        first = min((r["ts"] for r in win), default=None)
        resets = lim.get("resets_at") if lim.get("resets_at", 0) > now else (first + WINDOW if first else None)
        out["ais"][ai] = {
            "window": sum(weight(r) for r in win), "window_runs": len(win), "today": sum(weight(r) for r in mine if r["ts"] >= midnight),
            "week": sum(weight(r) for r in mine), "runs": len(mine), "limit": est, "limit_known": bool(seen),
            "resets_at": resets, "usd_week": round(sum(r.get("usd", 0) for r in mine), 2),
            "features": sorted(({"key": k, "label": FEATURES.get(k, k), "tokens": v} for k, v in by_feat.items()),
                               key=lambda x: -x["tokens"]),
            "days": days, "hit_at": lim.get("hit_at")}
    return out
