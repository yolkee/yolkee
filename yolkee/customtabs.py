"""Your own tabs. You say what you want; Yolkee fills in a fixed template: a title, an icon, a color and a few
building blocks (ask Yolkee, a checklist, a counter, notes, and read-only views of data you already have).

A tab is never code. It's a small description that's checked against the template before it's saved, so a tab can't
reach the internet, can't run anything, and can only read what it says it reads (you see that list before adding it).
Anything it does goes through Yolkee, with the same approvals as always. Kept in ~/Yolkee/tabs/.
"""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from datetime import date, datetime, timedelta

from . import switches

_lock = threading.Lock()
MAX_TABS, MAX_BLOCKS = 12, 10
ICONS = {
    "star": '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.5 6.7 19.4l1.2-6L3.4 9.3l6-.7z"/>',
    "heart": '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>',
    "book": '<path d="M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z"/>',
    "leaf": '<path d="M5 19c0-8 5-13 14-14-1 9-6 14-14 14z"/><path d="M5 19l7-7"/>',
    "dumbbell": '<path d="M6.5 6.5v11M17.5 6.5v11M3.5 9v6M20.5 9v6M6.5 12h11"/>',
    "moon": '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    "drop": '<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
    "cup": '<path d="M4 9h12v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM16 10h2a2 2 0 0 1 0 4h-2M8 3v3M12 3v3"/>',
    "music": '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
    "plane": '<path d="M10.5 13.5 4 11l1.5-1.5 7 1L17 6a1.8 1.8 0 0 1 2.5 2.5L15 13l1 7-1.5 1.5-2.5-6.5-3 3v2.5L7.5 21 6 18l-3-1.5L4.5 15H7z"/>',
    "home": '<path d="M4 11l8-7 8 7v9a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z"/>',
    "paw": '<circle cx="7" cy="9" r="2"/><circle cx="12" cy="6" r="2"/><circle cx="17" cy="9" r="2"/><path d="M12 12c-3 0-5 3-5 5a2 2 0 0 0 2 2c1 0 2-.5 3-.5s2 .5 3 .5a2 2 0 0 0 2-2c0-2-2-5-5-5z"/>',
    "baby": '<circle cx="12" cy="12" r="8"/><circle cx="9.5" cy="11" r=".8"/><circle cx="14.5" cy="11" r=".8"/><path d="M9.5 15a3.5 3.5 0 0 0 5 0M12 4c0 1.5 1 2.5 2 2.5"/>',
    "brain": '<path d="M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 3 5 3 3 0 0 0 5 1V5a3 3 0 0 0-3-1zM15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-3 5 3 3 0 0 1-5 1"/>',
    "money": '<circle cx="12" cy="12" r="8"/><path d="M14.5 9.5c-.5-1-1.5-1.5-2.5-1.5-1.4 0-2.5.8-2.5 2s1.1 1.6 2.5 2 2.5.8 2.5 2-1.1 2-2.5 2c-1 0-2-.5-2.5-1.5M12 6.5v11"/>',
    "briefcase": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18"/>',
    "camera": '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l3 3 5-6"/>',
    "pencil": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/>',
}
COLORS = {"pink": "#ff2d55", "red": "#ff3b30", "orange": "#ff9500", "yellow": "#ffcc00", "green": "#34c759",
          "teal": "#30b0c7", "blue": "#0a84ff", "indigo": "#5e5ce6", "purple": "#af52de", "gray": "#8e8e93"}
# what a data block can show, and what reading it means (asked once, when you add the tab)
SOURCES = {
    "steps": ("health", "Steps, last 30 days"), "sleep": ("health", "Sleep, last 30 days"),
    "exercise": ("health", "Exercise minutes, last 30 days"), "resting": ("health", "Resting heart rate, last 30 days"),
    "weight": ("health", "Weight, last 30 days"), "energy": ("health", "Active energy, last 30 days"),
    "calendar_today": ("calendar", "Today's events"), "calendar_week": ("calendar", "This week's events"),
    "meals_today": ("food", "What you ate today"), "kcal_week": ("food", "Calories, last 7 days"),
    "goals_today": ("goals", "Today's goals"), "mail_important": ("mail", "Emails that matter"),
    "news_today": ("news", "Today's news briefing"),
}
PERMS = {"health": "Your health numbers", "calendar": "Your calendar", "food": "Your meals", "goals": "Your goals",
         "mail": "Your important emails", "news": "Your news briefing"}
BLOCKS = ("ask", "checklist", "counter", "notes", "data")
# when a tab shows on Home by itself (like a weekday planner that gives way to weekend plans on Saturday)
WHEN = {"always": "Always", "weekdays": "Weekdays", "weekend": "Weekends", "mornings": "Mornings", "evenings": "Evenings"}


def due(t: dict, now: datetime | None = None) -> bool:
    """Is it this tab's time to be on Home? Mornings 5 to noon, evenings from 5 pm, weekends Saturday and Sunday."""
    now, w = now or datetime.now(), t.get("when")
    weekend = now.weekday() >= 5
    return (w == "always" or (w == "weekdays" and not weekend) or (w == "weekend" and weekend)
            or (w == "mornings" and 5 <= now.hour < 12) or (w == "evenings" and now.hour >= 17))


class TabError(ValueError):
    pass


def _dir():
    d = switches.home() / "tabs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _txt(v, n: int) -> str:
    return re.sub(r"[<>\x00-\x1f]", "", " ".join(str(v or "").split()))[:n]


def clean(spec: dict) -> dict:
    """Check a tab against the template: only known blocks, sources, icons and colors, short plain text. Anything
    else is dropped or refused. This is what keeps a tab from being anything but a tab."""
    if not isinstance(spec, dict):
        raise TabError("That isn't a tab.")
    title = _txt(spec.get("title"), 24)
    if not title:
        raise TabError("The tab needs a name.")
    out = {"title": title, "icon": spec.get("icon") if spec.get("icon") in ICONS else "star",
           "color": spec.get("color") if spec.get("color") in COLORS else "blue",
           "about": _txt(spec.get("about"), 160), "when": spec.get("when") if spec.get("when") in WHEN else "",
           "blocks": []}
    blocks = spec.get("blocks")
    for b in (blocks if isinstance(blocks, list) else [])[:MAX_BLOCKS]:
        if not isinstance(b, dict) or b.get("type") not in BLOCKS:
            continue
        t, x = b["type"], {"type": b["type"], "title": _txt(b.get("title"), 40)}
        if t == "ask":
            ideas = b.get("ideas") if isinstance(b.get("ideas"), list) else []
            x.update(placeholder=_txt(b.get("placeholder"), 40) or f"Ask about {title}",
                     ideas=[_txt(i, 40) for i in ideas[:3] if _txt(i, 40)])
        elif t == "checklist":
            items_ = b.get("items") if isinstance(b.get("items"), list) else []
            x.update(items=[_txt(i, 60) for i in items_[:12] if _txt(i, 60)], daily=b.get("daily") is not False)
            if not x["items"]:
                continue
        elif t == "counter":
            g = b.get("goal")
            ok_g = isinstance(g, (int, float)) and not isinstance(g, bool) and 0 < g < 100000
            x.update(unit=_txt(b.get("unit"), 12), goal=int(g) if ok_g else None)
        elif t == "data":
            if not isinstance(b.get("source"), str) or b.get("source") not in SOURCES:
                continue
            x.update(source=b["source"])
        out["blocks"].append(x)
    if not out["blocks"]:
        raise TabError("The tab needs at least one part.")
    out["reads"] = sorted({SOURCES[b["source"]][0] for b in out["blocks"] if b["type"] == "data"})
    return out


def permissions(spec: dict) -> list[str]:
    return [PERMS[p] for p in spec.get("reads", [])]


def items() -> list[dict]:
    out = []
    for p in sorted(_dir().glob("t*.json")):
        try:
            out.append(json.loads(p.read_text()))
        except (OSError, ValueError):
            pass
    return sorted(out, key=lambda t: t.get("added", 0))


def get(tid: str) -> dict | None:
    if not re.fullmatch(r"t[0-9a-f]{8}", tid or ""):
        return None
    p = _dir() / f"{tid}.json"
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def save(spec: dict, tid: str = "") -> dict:
    """Add a tab (or change one): checked first. What it may read is decided here, from its blocks."""
    t = clean(spec)
    with _lock:
        if tid and get(tid):
            t.update(id=tid, added=get(tid).get("added", time.time()))
        else:
            if len(items()) >= MAX_TABS:
                raise TabError(f"You can have up to {MAX_TABS} of your own tabs.")
            t.update(id="t" + secrets.token_hex(4), added=time.time())
        t["changed"] = time.time()
        (_dir() / f"{t['id']}.json").write_text(json.dumps(t, ensure_ascii=False, indent=1))
    return t


def remove(tid: str) -> bool:
    if not get(tid):
        return False
    for p in (_dir() / f"{tid}.json", _dir() / f"{tid}.state.json"):
        try:
            p.unlink()
        except OSError:
            pass
    return True


# ---- what you put in it: checks, counts, notes (yours, on this Mac) ---------------------------------------------
def _state(tid: str) -> dict:
    try:
        return json.loads((_dir() / f"{tid}.state.json").read_text())
    except (OSError, ValueError):
        return {}


def set_state(tid: str, block: int, kind: str, value=None) -> dict:
    t = get(tid)
    if not t or not (0 <= block < len(t["blocks"])):
        raise TabError("That part of the tab is gone.")
    b, day = t["blocks"][block], date.today().isoformat()
    with _lock:
        s = _state(tid)
        k = str(block)
        if kind == "check" and b["type"] == "checklist":
            key = day if b.get("daily") else "all"
            row = s.setdefault("checks", {}).setdefault(k, {}).setdefault(key, [])
            try:
                i = int(value)
            except (TypeError, ValueError, OverflowError):
                raise TabError("That doesn't go there.") from None
            if 0 <= i < len(b["items"]):
                row[:] = sorted(set(row) ^ {i})
            s["checks"][k] = dict(sorted(s["checks"][k].items())[-60:])
        elif kind == "count" and b["type"] == "counter":
            c = s.setdefault("counts", {}).setdefault(k, {})
            try:
                n = 1 if value is None else int(value)
            except (TypeError, ValueError, OverflowError):
                raise TabError("That doesn't go there.") from None
            c[day] = max(0, min(1_000_000, (c.get(day) or 0) + max(-1000, min(1000, n))))
            s["counts"][k] = dict(sorted(c.items())[-120:])
        elif kind == "notes" and b["type"] == "notes":
            s.setdefault("notes", {})[k] = str(value or "")[:4000]
        else:
            raise TabError("That doesn't go there.")
        (_dir() / f"{tid}.state.json").write_text(json.dumps(s, ensure_ascii=False))
    return view(tid, data=False)


# ---- reading: only what the tab says it reads -------------------------------------------------------------------
def _read(source: str):
    kind = SOURCES[source][0]
    if kind == "health":
        from . import health
        m = health.overview(30)["metrics"].get(source)
        if not m:
            return {"kind": "chart", "points": [], "unit": "", "empty": "No numbers yet. Add Apple Health on Health."}
        return {"kind": "chart", "unit": m["unit"], "latest": m["latest"], "avg7": m["avg7"],
                "points": [{"day": p["day"], "value": p["value"]} for p in m["series"]]}
    if kind == "calendar":
        from . import apple
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1 if source == "calendar_today" else 7)
        evs = apple.list_events(start.isoformat(), end.isoformat())
        return {"kind": "list", "rows": [{"title": e.get("title", ""), "sub": e.get("start", "")[:16].replace("T", " ")}
                                         for e in evs[:12]]}
    if kind == "food":
        from . import meals
        if source == "meals_today":
            v = meals.view(7)
            return {"kind": "list", "rows": [{"title": m.get("text") or m.get("kind", ""), "sub": f"{m.get('kcal') or '…'} kcal"}
                                             for m in v["today"]]}
        return {"kind": "chart", "unit": "kcal", "points": [{"day": d["day"], "value": d["kcal"] or 0} for d in meals.view(7)["daily"]]}
    if kind == "goals":
        from . import goals
        return {"kind": "list", "rows": [{"title": g["title"], "sub": "Done ✓" if g.get("today") == "done" else ""}
                                         for g in goals.view()["goals"] if g.get("planned_today")]}
    if kind == "mail":
        from . import mailwatch
        return {"kind": "list", "rows": [{"title": i.get("subject") or i.get("from", ""), "sub": i.get("from", "")}
                                         for i in mailwatch.important(48)[:8]]}
    if kind == "news":
        from . import briefing
        return {"kind": "list", "rows": [{"title": i.get("title", ""), "sub": i.get("source", ""), "url": i.get("url", "")}
                                         for i in (briefing.view().get("items") or [])[:6]]}
    return {"kind": "list", "rows": []}


def view(tid: str, data: bool = True) -> dict:
    t = get(tid)
    if not t:
        raise TabError("That tab is gone.")
    s, day = _state(tid), date.today().isoformat()
    out = []
    for i, b in enumerate(t["blocks"]):
        k, v = str(i), {}
        if b["type"] == "checklist":
            v["done"] = (s.get("checks", {}).get(k, {}) or {}).get(day if b.get("daily") else "all", [])
        elif b["type"] == "counter":
            c = s.get("counts", {}).get(k, {})
            v.update(today=c.get(day, 0), week=[{"day": (date.today() - timedelta(days=j)).isoformat(),
                                                 "value": c.get((date.today() - timedelta(days=j)).isoformat(), 0)} for j in range(6, -1, -1)])
        elif b["type"] == "notes":
            v["text"] = s.get("notes", {}).get(k, "")
        elif b["type"] == "data" and data:
            if SOURCES[b["source"]][0] not in t.get("reads", []):       # never more than it said it reads
                v = {"kind": "list", "rows": []}
            else:
                try:
                    v = _read(b["source"])
                except Exception:
                    v = {"kind": "list", "rows": [], "empty": "Couldn't read this right now."}
        out.append(v)
    return {**t, "permissions": permissions(t), "values": out}


# ---- Yolkee fills in the template from what you said --------------------------------------------------------------
def draft_prompt(text: str, base: dict | None = None) -> str:
    src = "; ".join(f'"{k}" ({v[1]})' for k, v in SOURCES.items())
    now = f" Here is the tab as it is now; change it as asked and keep the rest: {json.dumps(base, ensure_ascii=False)}." if base else ""
    return ("Design a tab for my Yolkee app from what I describe. Reply with ONE JSON object only, in a ```json block, "
            "no other text. Fields: title (max 24 chars), icon (one of: " + ", ".join(ICONS) + "), color (one of: "
            + ", ".join(COLORS) + "), about (one short sentence: what the tab is for), blocks (2 to 6 of these, in a "
            'sensible order): {"type":"ask","placeholder":"…","ideas":["…","…"]} (ask me about this, with up to 3 '
            'one-tap questions); {"type":"checklist","title":"…","items":["…"],"daily":true} (things to tick, '
            'reset each day if daily); {"type":"counter","title":"…","unit":"…","goal":8} (tap + to count, per day); '
            '{"type":"notes","title":"…"}; {"type":"data","title":"…","source":"…"} (read-only, source one of: '
            + src + "). Only use a data block when it clearly helps. Also when (the times it shows on my Home by "
            'itself: one of "always", "weekdays", "weekend", "mornings", "evenings"; or "" when no time clearly fits). '
            "Short, friendly English labels." + now +
            f" What I want: {text}")


def parse_draft(text: str) -> dict:
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.S) or re.search(r"(\{.*\})", text or "", re.S)
    if not m:
        raise TabError("Couldn't make that tab. Try saying it another way.")
    try:
        return clean(json.loads(m.group(1)))
    except ValueError as e:
        raise TabError(str(e) if isinstance(e, TabError) else "Couldn't make that tab. Try saying it another way.") from None


async def draft(core, text: str, base: dict | None = None) -> dict:
    """Only your words (and the tab as it is) go to the AI: none of your data."""
    from . import runners
    text = _txt(text, 600)
    if not text:
        raise TabError("Say what the tab should do.")
    backend = runners.pick(core.cfg, None)
    if not backend:
        raise TabError("No AI is free right now. Try again in a moment.")
    r = runners.make(core.cfg, backend, core.db)
    r.no_tools = True

    async def quiet(k, t):
        return None
    try:
        res = await r.run(0, draft_prompt(text, clean(base) if base else None), core.cfg.work_root / "tasks" / "tabs", quiet)
    finally:
        runners.cleanup_gate(core.cfg, 0)
    if not res.ok:
        raise TabError("Couldn't make that tab right now. Try again in a moment.")
    return parse_draft(res.text)
