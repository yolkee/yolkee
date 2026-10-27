"""Your plans, from the tickets and tables in your mail (lifestyle.py reads them): a movie, a concert, a show, a game,
a dinner. Yolkee keeps them and talks about them like a friend would:

  - the morning of, a line in Chat: what, where, when, your seats;
  - about two hours before, one notification (time-bound, so it always comes);
  - the day after, a question in Chat: how was it? Your answer becomes part of what Yolkee knows about you.

Each is said once. Home and the AI see what's coming up (brief.py, upcoming()).
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from . import lifestyle

log = logging.getLogger("yolkee.plans")
ICON = {"movie": "🎬", "concert": "🎵", "show": "🎭", "sports": "🏟️", "dinner": "🍽️", "class": "📚", "other": "📅"}
VERB = {"movie": "watching", "concert": "seeing", "show": "seeing", "sports": "watching", "dinner": "dinner at", "class": "", "other": ""}


def _at(e: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(e.get("when", "")[:16])
    except ValueError:
        return None


def upcoming(days: int = 14, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now()
    out = []
    for e in lifestyle.state()["events"]:
        t = _at(e)
        if e.get("ai") and t and now - timedelta(hours=3) <= t <= now + timedelta(days=days):
            out.append({k: e.get(k, "") for k in ("id", "kind", "title", "venue", "when", "seats")})
    return sorted(out, key=lambda e: e["when"])


def _time(t: datetime) -> str:
    return t.strftime("%-I:%M %p").replace(":00 ", " ")


def morning_line(e: dict) -> str:
    t = _at(e)
    at = f"{'Tonight' if t.hour >= 17 else 'Today'} at {_time(t)}" if "T" in (e.get("when") or "") else "Today"
    line = (f"{ICON.get(e['kind'], '📅')} {at}: **{e['title']}**"
            + (f" at {e['venue']}" if e.get("venue") else "") + ".")
    if e.get("seats"):
        line += f" Seats: {e['seats']}."
    if e.get("conf"):
        line += f" Confirmation {e['conf']}."
    return line + " Want me to plan getting there?"


def after_question(e: dict) -> str:
    q = {"movie": f"How was **{e['title']}**? Worth recommending?", "concert": f"How was **{e['title']}** last night?",
         "show": f"How was **{e['title']}**?", "sports": f"How was the game ({e['title']})?",
         "dinner": f"How was dinner at **{e['title']}**? Would you go back?"}
    return q.get(e["kind"], f"How was **{e['title']}**?")


def _mark(eid: str, key: str) -> None:
    with lifestyle._lock:
        st = lifestyle.state()
        for e in st["events"]:
            if e["id"] == eid:
                e[key] = datetime.now().isoformat(timespec="minutes")
        lifestyle.save(st)


async def _say(core, text: str, label: str) -> None:
    """A message from Yolkee in your one conversation."""
    from . import reach
    cid = reach.main_chat(core.db)
    tid = core.db.create_task(0, label, None, "yolkee", None, cid)
    core.db.update_task(tid, status="done", label="Plans", result=text)
    await core.emit("created", tid, pos=0)
    await core.emit("finished", tid, ok=True, text="", files=[], denials=[], approvals=[], can_continue=False)


async def tick(core, notify, now: datetime | None = None) -> None:
    now = now or datetime.now()
    for e in lifestyle.state()["events"]:
        t = _at(e)
        if not e.get("ai") or not t:
            continue
        timed = "T" in (e.get("when") or "")               # a date with no time: no "starts at 12 AM" alerts
        if not e.get("told") and t.date() == now.date() and now.hour >= 8 and (now < t or not timed):
            await _say(core, morning_line(e), e["title"])
            _mark(e["id"], "told")
        if timed and not e.get("near") and timedelta(0) < t - now <= timedelta(hours=2, minutes=10):
            await notify(f"{ICON.get(e['kind'], '📅')} {e['title']}", f"Starts at {_time(t)}" + (f" · {e['venue']}" if e.get("venue") else "")
                         + (f" · seats {e['seats']}" if e.get("seats") else ""), "/#/chat", f"leave-ev-{e['id']}")
            _mark(e["id"], "near")
        if not e.get("asked") and now.date() > t.date() and now - t < timedelta(days=3) and now.hour >= 10:
            await _say(core, after_question(e), e["title"])
            _mark(e["id"], "asked")


async def loop(core, notify) -> None:
    await asyncio.sleep(150)
    while True:
        try:
            await tick(core, notify)
        except Exception as e:
            log.info("plans: %s", e)
        await asyncio.sleep(300)
