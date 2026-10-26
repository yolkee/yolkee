"""A dot on a page that has something new since you last opened it (News, Shopping, Tasks…), and only then.

Never the same news twice: what you already saw somewhere else counts as seen. Opening the page clears its dot on
every device; a task's result you read in its chat, or a notification you opened, doesn't leave a dot behind.
Inbox and Chat keep their own counts (home.js); this is for the pages that otherwise never tell you.
"""
from __future__ import annotations

import json
import time

TABS = ("news", "shopping", "tasks")


def _seen(db) -> dict:
    try:
        d = json.loads(db.get_setting("tab_seen") or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def seen(db, tab: str, at: float | None = None) -> None:
    if tab not in TABS:
        return
    d = _seen(db)
    d[tab] = at or time.time()
    db.set_setting("tab_seen", json.dumps(d))


def latest(db) -> dict:
    """When each page last got something worth a look (0: nothing), after what you saw elsewhere."""
    out = {t: 0.0 for t in TABS}
    try:
        from . import briefing, podcast
        st = briefing.state()
        out["news"] = float(st.get("ts") or 0) if st.get("items") else 0.0
        ep = podcast.latest()
        if ep:
            out["news"] = max(out["news"], float(ep.get("made") or 0))
    except Exception:
        pass
    try:
        from . import packages
        moved = [i for i in packages.visible() if i.get("status") in ("out_for_delivery", "ready_for_pickup", "delivered", "delayed")
                 and not i.get("by_you")]
        out["shopping"] = max((float(i.get("ts") or 0) for i in moved), default=0.0)
    except Exception:
        pass
    try:
        from . import jobs
        chats = {c["id"]: c for c in db.list_chats()}
        for j in jobs.items():
            at = float(j.get("new_at") or 0)
            c = chats.get(j.get("chat_id"))
            if at and not (c and float(dict(c).get("seen_at") or 0) >= at):   # read in its chat: seen
                out["tasks"] = max(out["tasks"], at)
    except Exception:
        pass
    return out


def dots(db) -> dict:
    s, l = _seen(db), latest(db)
    first = not s
    if first:                                   # the first time: everything there now counts as seen
        db.set_setting("tab_seen", json.dumps({t: time.time() for t in TABS}))
        return {t: False for t in TABS}
    return {t: bool(l[t] and l[t] > float(s.get(t) or 0)) for t in TABS}
