"""A red count on a page that has something new since you last opened it (News, Shopping, Tasks…), and only then.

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


def times(db) -> dict:
    """When each new thing on each page came (empty: nothing), after what you saw elsewhere."""
    out: dict = {t: [] for t in TABS}
    try:
        from . import briefing, podcast
        st = briefing.state()
        if st.get("items") and st.get("ts"):
            out["news"].append(float(st["ts"]))
        ep = podcast.latest()
        if ep and ep.get("made"):
            out["news"].append(float(ep["made"]))
    except Exception:
        pass
    try:
        from . import packages
        out["shopping"] = [float(i.get("ts") or 0) for i in packages.visible()
                           if i.get("status") in ("out_for_delivery", "ready_for_pickup", "delivered", "delayed") and not i.get("by_you")]
    except Exception:
        pass
    try:
        from . import jobs
        chats = {c["id"]: c for c in db.list_chats()}
        for j in jobs.items():
            at = float(j.get("new_at") or 0)
            c = chats.get(j.get("chat_id"))
            if at and not (c and float(dict(c).get("seen_at") or 0) >= at):   # read in its chat: seen
                out["tasks"].append(at)
    except Exception:
        pass
    return out


def dots(db) -> dict:
    """How many new things each page has (0: none), for the red count on it."""
    s, l = _seen(db), times(db)
    if not s:                                   # the first time: everything there now counts as seen
        db.set_setting("tab_seen", json.dumps({t: time.time() for t in TABS}))
        return {t: 0 for t in TABS}
    return {t: sum(1 for x in l[t] if x and x > float(s.get(t) or 0)) for t in TABS}
