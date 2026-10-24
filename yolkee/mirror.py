"""Your mirror on this Mac: ~/Documents/<Yolkee>/<Yolkee>.xlsx (and a readable "About me.md").

Everything your assistant knows about you, in one plain workbook you own: who you are, your preferences (food, shopping,
travel, news), goals and check-ins, health numbers, meals, personal purchases, trips, notes and memory. Text only: no
photos, no passwords, no private-info vault, no raw emails. If you ever move to another app, this file goes with you.
Rewritten in the background whenever something changes (and on demand).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import logging
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path

log = logging.getLogger("yolkee.mirror")
_last = {"hash": "", "ts": 0.0, "path": ""}


def _name(identity) -> str:
    try:
        n = (identity.fields().get("name") or "Yolkee").strip()
    except Exception:
        n = "Yolkee"
    return re.sub(r"[^\w .'-]", "", n)[:40] or "Yolkee"


def folder(identity) -> Path:
    return Path.home() / "Documents" / _name(identity)


def path(identity) -> Path:
    return folder(identity) / f"{_name(identity)}.xlsx"


def _safe(fn, default):
    try:
        return fn()
    except Exception as e:
        log.info("mirror part skipped: %s", type(e).__name__)
        return default


def _day(ts) -> str:
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        return ""


def collect(identity) -> list[dict]:
    """The workbook's sheets, as rows of text and numbers."""
    from . import goals, lifestyle
    sheets = []
    # About you
    p = _safe(identity.profile, {})
    nm = _safe(identity.name_parts, {})
    about = [["Field", "Value"], ["First name", nm.get("first", "")], ["Last name", nm.get("last", "")],
             ["Phone", p.get("phone", "")], ["Email", p.get("email", "")]]
    about += [[f"{k} address", v] for k, v in (p.get("addresses") or {}).items() if v]
    about += [["Assistant", _name(identity)], ["Updated", datetime.now().strftime("%Y-%m-%d %H:%M")]]
    doc = (p.get("doc") or "").strip()
    if doc:
        about += [["Notes about me", doc[:5000]]]
    sheets.append({"name": "About me", "rows": about, "widths": [22, 70], "bold_col": 0})
    # Preferences
    st = _safe(lifestyle.state, {"prefs": {}})
    pref = [["Area", "Preference", "Value"]]
    for area, d in (st.get("prefs") or {}).items():
        for k, v in d.items():
            if k == "quiz_at" or not v:
                continue
            pref.append([area.capitalize(), k.replace("_", " ").capitalize(), ", ".join(v) if isinstance(v, list) else str(v)])
    sheets.append({"name": "Preferences", "rows": pref, "widths": [12, 20, 70]})
    # Goals and check-ins
    v = _safe(goals.view, {"goals": [], "done": []})
    gl = [["Goal", "Reminders", "Days", "Score %", "Streak", "Today", "Why", "Status"]]
    D = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for g in v.get("goals", []) + v.get("done", []):
        gl.append([g["title"], ", ".join(g.get("times") or []), "every day" if len(g.get("days") or []) == 7 else ", ".join(D[d] for d in g.get("days") or []),
                   g.get("score", ""), g.get("streak", ""), g.get("today", ""), g.get("why", ""), "achieved" if g.get("done") else "active"])
    sheets.append({"name": "Goals", "rows": gl, "widths": [28, 18, 22, 9, 8, 8, 40, 10]})
    ch = [["Date", "Goal", "Result"]]
    for g in _safe(lambda: goals.items(True), []):
        for d, r in sorted((g.get("checks") or {}).items(), reverse=True)[:120]:
            ch.append([d, g["title"], r])
    sheets.append({"name": "Goal check-ins", "rows": ch, "widths": [12, 28, 10]})
    # Health: daily numbers, lab results (only if you allowed health records), meals
    hl = [["Day", "Measure", "Value", "Unit"]]

    def _health():
        from . import health
        con = health.db()
        try:
            since = (date.today() - timedelta(days=365)).isoformat()
            rows = con.execute("SELECT day, metric, value, unit FROM daily WHERE day >= ? ORDER BY day DESC, metric", (since,)).fetchall()
        finally:
            con.close()
        return [[d, health.METRICS.get(m, (m,))[0], round(v, 2) if isinstance(v, float) else v, u or ""] for d, m, v, u in rows]
    hl += _safe(_health, [])
    sheets.append({"name": "Health", "rows": hl, "widths": [12, 26, 12, 10]})

    def _labs():
        from . import healthrecords
        if not healthrecords.ai_allowed():
            return []
        return [[x["date"], x["test"], x["value"], x["unit"], x["range"] or "", x["flag"] or ""] for x in healthrecords.results()]
    labs = _safe(_labs, [])
    if labs:
        sheets.append({"name": "Lab results", "rows": [["Date", "Test", "Value", "Unit", "Normal range", "Flag"]] + labs,
                       "widths": [12, 28, 10, 10, 16, 10]})

    def _meals():
        from . import meals
        return [[m["day"], datetime.fromtimestamp(m["at"]).strftime("%H:%M"), m.get("kind", ""), m.get("text", ""),
                 ", ".join(m.get("items") or []), m.get("kcal") or "", m.get("protein") or "", m.get("carbs") or "", m.get("fat") or ""]
                for m in sorted(meals._all(), key=lambda m: -m["at"])[:1000]]
    sheets.append({"name": "Meals", "rows": [["Day", "Time", "Meal", "What", "Foods", "kcal", "Protein g", "Carbs g", "Fat g"]] + _safe(_meals, []),
                   "widths": [12, 7, 10, 28, 40, 7, 9, 8, 7]})
    # Personal purchases and trips (what the AI confirmed as yours, never work)
    pu = [["Day", "Store", "What", "Total", "Category"]]
    pu += [[x.get("day", ""), x.get("store", ""), x.get("what", ""), x.get("total") if x.get("total") is not None else "", x.get("cat", "")]
           for x in _safe(lambda: lifestyle.shopping_view()["purchases"], [])]
    sheets.append({"name": "Purchases", "rows": pu, "widths": [12, 22, 34, 10, 14]})

    def _trips():
        from . import trips
        v = trips.view()
        return [[t.get("title") or t.get("place", ""), t.get("start", ""), t.get("end", ""),
                 "; ".join(f"{i.get('title', '')}{(' (' + i['conf'] + ')') if i.get('conf') else ''}" for i in t.get("items", []))]
                for t in v.get("upcoming", []) + v.get("past", [])]
    sheets.append({"name": "Trips", "rows": [["Trip", "From", "To", "Booked"]] + _safe(_trips, []), "widths": [24, 12, 12, 80]})
    # The people who matter to you (from your texts; personal only)
    def _people():
        from . import people
        return [[p["name"], p.get("relation", ""), "; ".join(p.get("about", [])), ", ".join(p.get("likes", [])), p.get("birthday", ""),
                 "; ".join(n["text"] for n in p.get("notes", []))] for p in people.state()["people"] if not p.get("hidden")]
    sheets.append({"name": "People", "rows": [["Name", "Relation", "Going on", "Likes", "Birthday", "My notes"]] + _safe(_people, []),
                   "widths": [20, 10, 50, 30, 10, 40]})
    # What it remembers, and your notes (text)
    mem = [["Date", "Remembered"]] + [[f.get("date", ""), f["text"]] for f in _safe(identity.facts, [])]
    sheets.append({"name": "Memory", "rows": mem, "widths": [12, 90]})

    soul = _safe(lambda: identity.read("soul"), "")
    sheets.append({"name": "Soul", "rows": [["How to be with me"]] + [[x] for x in soul.splitlines() if x.strip()], "widths": [110]})

    def _journal():
        from . import journal
        return [[datetime.fromtimestamp(e["ts"]).strftime("%Y-%m-%d %H:%M"), e["line"]] for e in reversed(journal.entries(0, 2000))]
    sheets.append({"name": "What I did", "rows": [["When", "What"]] + _safe(_journal, []), "widths": [16, 100]})

    def _notes():
        from . import notebook
        out = []
        for p_ in sorted(notebook._dir().glob("*.json"), reverse=True)[:500]:
            try:
                n = json.loads(p_.read_text())
                out.append([_day(n.get("ts")), n.get("title", ""), n.get("text", "")[:4000]])
            except (OSError, ValueError):
                continue
        return out
    sheets.append({"name": "Notes", "rows": [["Date", "Title", "Text"]] + _safe(_notes, []), "widths": [12, 26, 90]})
    return sheets


def _english(sheets: list[dict]) -> list[dict]:
    """The workbook is in English: text in other scripts is left out of every cell."""
    from .journal import english, FOREIGN
    for sh in sheets:
        sh["rows"] = [[english(c) if isinstance(c, str) and FOREIGN.search(c) else c for c in r] for r in sh["rows"]]
    return sheets


def markdown(sheets: list[dict], name: str) -> str:
    out = [f"# About me — kept by {name}", "",
           "Everything my assistant knows about me, as plain text. The full tables are in the .xlsx next to this file.", ""]
    for s in sheets:
        if s["name"] in ("Health", "Meals", "Goal check-ins", "Notes", "Lab results", "What I did", "Soul"):
            continue
        rows = s["rows"][1:]
        if not rows:
            continue
        out += [f"## {s['name']}", ""]
        for r in rows[:200]:
            out.append("- " + " · ".join(str(c) for c in r if c not in ("", None)))
        out.append("")
    return "\n".join(out)


def write(identity, force: bool = False) -> str:
    """Rewrite the mirror if anything changed. Returns the workbook's path ("" if nothing to write)."""
    from . import xlsx
    started = time.time()
    sheets = _english(collect(identity))
    body = json.dumps([s["rows"] for s in sheets], ensure_ascii=False, default=str)
    h = hashlib.sha256(re.sub(r"Updated\", \"[^\"]+", "", body).encode()).hexdigest()
    out = path(identity)
    if not force and h == _last["hash"] and out.exists():
        _last["ts"] = started
        return str(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(out.parent, 0o700)                      # only you can open the folder (not other accounts on this Mac)
    tmp = out.with_suffix(".tmp.xlsx")
    xlsx.write(tmp, sheets)
    os.chmod(tmp, 0o600)
    tmp.replace(out)
    (out.parent / "About me.md").write_text(markdown(sheets, _name(identity)), encoding="utf-8")
    for f, kind in (("Soul.md", "soul"), ("Memory.md", "memory")):   # the same files every AI reads, readable by you
        try:
            (out.parent / f).write_text(identity.read(kind), encoding="utf-8")
        except Exception:
            pass
    _last.update(hash=h, ts=started, path=str(out))
    return str(out)


def status(identity) -> dict:
    p = path(identity)
    return {"path": str(p), "exists": p.exists(), "updated": p.stat().st_mtime if p.exists() else 0,
            "folder": str(folder(identity))}


def memory_changed(identity) -> bool:
    """True when memory or Soul was saved after the last rewrite (by any AI, in any process, or by you)."""
    try:
        return max(identity.path(k).stat().st_mtime for k in ("memory", "soul")) > _last["ts"]
    except OSError:
        return False


async def loop(core) -> None:
    """A full rewrite every 30 minutes; within seconds whenever something new is remembered."""
    await asyncio.sleep(120)
    while True:
        if time.time() - _last["ts"] >= 1800 or memory_changed(core.identity):
            try:
                await asyncio.to_thread(write, core.identity)
            except Exception as e:
                log.warning("mirror: %s", e)
                _last["ts"] = time.time()   # don't retry a failing write every 15 seconds
        await asyncio.sleep(15)
