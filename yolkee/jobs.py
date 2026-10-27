"""Tasks that keep going: something you ask once that Yolkee does again on a schedule ("tell me when flights to
Tokyo drop", "plan my week every Monday", "a spending recap every Sunday").

Each one runs in the chat it was asked in, as a new message from you that Yolkee answers, so what it found sits in
the conversation with everything before it. When there's nothing new it says so in one line and you aren't told;
when there is, you get one notification. Posting, sending, buying still wait for your OK like anything else.

Kept in ~/Yolkee/jobs.json. The Tasks tab lists them (with what's working right now) and stops or pauses them.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from . import switches

log = logging.getLogger("yolkee.jobs")
EVERY = {"hours": "Every 6 hours", "daily": "Every day", "weekly": "Every week"}
HOURS = 6
MOST = 20
QUIET = "Nothing new."
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_lock = threading.Lock()


def _file():
    return switches.home() / "jobs.json"


def items() -> list[dict]:
    try:
        d = json.loads(_file().read_text())
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _save(rows: list[dict]) -> None:
    p = _file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, ensure_ascii=False, indent=1))


def _at(s: str) -> tuple[int, int]:
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", (s or "").strip())
    return (int(m.group(1)), int(m.group(2))) if m else (9, 0)


def next_run(j: dict, after: float) -> float:
    """When it runs next, after `after` (a timestamp)."""
    if j["every"] == "hours":
        return after + HOURS * 3600
    h, m = _at(j.get("at", ""))
    d = datetime.fromtimestamp(after).replace(hour=h, minute=m, second=0, microsecond=0)
    if d.timestamp() <= after:
        d += timedelta(days=1)
    if j["every"] == "weekly":
        want = DAYS.index(j["day"]) if j.get("day") in DAYS else d.weekday()
        d += timedelta(days=(want - d.weekday()) % 7)
    return d.timestamp()


def when(j: dict) -> str:
    if j["every"] == "hours":
        return EVERY["hours"]
    h, m = _at(j.get("at", ""))
    t = datetime(2000, 1, 1, h, m).strftime("%-I:%M %p").replace(":00 ", " ")
    if j["every"] == "weekly":
        return f"{(j.get('day') or 'mon').title()}s at {t}"
    return f"Every day at {t}"


def add(title: str, prompt: str, every: str, chat_id: int, at: str = "", day: str = "", now: float | None = None) -> dict:
    title = " ".join(str(title or "").split())[:60]
    prompt = str(prompt or "").strip()[:2000]
    if not title or not prompt:
        raise ValueError("Say what to do, and give it a short name.")
    if every not in EVERY:
        raise ValueError("every is hours, daily or weekly.")
    day = (day or "").strip().lower()[:3]
    if every == "weekly" and day not in DAYS:
        day = DAYS[datetime.fromtimestamp(now or time.time()).weekday()]
    h, m = _at(at)
    j = {"id": secrets.token_hex(4), "title": title, "prompt": prompt, "every": every, "at": f"{h:02d}:{m:02d}",
         "day": day if every == "weekly" else "", "chat_id": int(chat_id or 0), "on": True,
         "created": now or time.time(), "last_at": 0, "last_task": 0, "last": "", "runs": 0}
    j["next_at"] = time.time() + 60 if every == "hours" else next_run(j, now or time.time())
    with _lock:
        rows = items()
        if len([r for r in rows if r.get("on")]) >= MOST:
            raise ValueError(f"Up to {MOST} at a time: stop one first.")
        rows.append(j)
        _save(rows)
    return j


def update(jid: str, **f) -> dict | None:
    with _lock:
        rows = items()
        j = next((r for r in rows if r["id"] == jid), None)
        if not j:
            return None
        j.update(f)
        if f.get("on") is True:
            j["next_at"] = next_run(j, time.time())
        _save(rows)
        return j


def edit(jid: str, title: str, prompt: str, every: str, at: str = "", day: str = "") -> dict | None:
    """New words or a new time for a task that keeps going: same chat, same history, next run from the new time."""
    title, prompt = " ".join(str(title or "").split())[:60], str(prompt or "").strip()[:2000]
    if not title or not prompt:
        raise ValueError("Say what to do, and give it a short name.")
    if every not in EVERY:
        raise ValueError("every is hours, daily or weekly.")
    day = (day or "").strip().lower()[:3]
    h, m = _at(at)
    with _lock:
        rows = items()
        j = next((r for r in rows if r["id"] == jid), None)
        if not j:
            return None
        j.update(title=title, prompt=prompt, every=every, at=f"{h:02d}:{m:02d}",
                 day=(day if day in DAYS else DAYS[datetime.now().weekday()]) if every == "weekly" else "")
        j["next_at"] = time.time() + 60 if every == "hours" else next_run(j, time.time())
        _save(rows)
        return j


def stop(jid: str) -> bool:
    with _lock:
        rows = items()
        keep = [r for r in rows if r["id"] != jid]
        if len(keep) == len(rows):
            return False
        _save(keep)
        return True


def view() -> list[dict]:
    return [dict(j, when=when(j)) for j in items()]


def wrap(j: dict) -> str:
    """What the AI is asked each time: your words, plus how a repeat should behave."""
    return (f"{j['prompt']}\n\n(This is “{j['title']}”, a task you do for me {when(j).lower()}. What you found before "
            f"is earlier in this chat: tell me only what's new or changed. If there's nothing new worth telling me, "
            f"reply with exactly: {QUIET})")


def quiet(text: str) -> bool:
    return not (text or "").strip() or (text or "").strip().rstrip(".").lower() == QUIET.rstrip(".").lower()


_one: asyncio.Lock | None = None


async def tick(core, notify, now: float | None = None) -> None:
    """Start what's due; tell you about what finished with something new (one pass at a time: never twice)."""
    global _one
    _one = _one or asyncio.Lock()
    async with _one:
        await _tick(core, notify, now)


async def _tick(core, notify, now: float | None = None) -> None:
    now = now or time.time()
    for j in items():
        if j.get("last_task") and not j.get("told"):
            t = core.db.get_task(j["last_task"])
            t = dict(t) if t else None
            if t and t["status"] in ("done", "awaiting_approval", "failed"):
                update(j["id"], told=True, last=(t.get("result") or "")[:200])
                if t["status"] == "awaiting_approval" or (t["status"] == "done" and not quiet(t.get("result"))):
                    update(j["id"], new_at=time.time())          # a dot on Tasks until you've seen it (tabnews.py)
                    await notify(j["title"], " ".join((t.get("result") or "Ready for your OK.").split())[:170],
                                 f"/#/chat/{t['thread_id']}", f"job-{j['id']}")
        forced = j.get("next_at", 1) == 0                       # Run Now: even while paused
        if (not j.get("on") and not forced) or now < j.get("next_at", 0):
            continue
        if j.get("last_task"):
            t = core.db.get_task(j["last_task"])
            if t and t["status"] in ("running", "queued"):
                continue                                        # still on the last one
            if t and t["status"] == "awaiting_approval" and not forced:
                update(j["id"], next_at=next_run(j, now))       # the last one still waits for your OK: no second card
                continue
        chats = {c["id"] for c in core.db.list_chats()}
        cid = j["chat_id"] if j["chat_id"] in chats else core.db.create_chat(j["title"])
        try:
            tid, _ = await core.submit(wrap(j), "job", core.cfg.allowed_user_id or 0, thread_id=cid, label=j["title"])
        except Exception as e:
            log.warning("task %s didn't start: %s", j["id"], e)
            update(j["id"], next_at=now + 3600)
            continue
        update(j["id"], chat_id=cid, last_task=tid, last_at=now, told=False, runs=j.get("runs", 0) + 1,
               next_at=next_run(j, now))


async def loop(core, notify) -> None:
    while True:
        try:
            await tick(core, notify)
        except Exception as e:                                  # never take the service down
            log.warning("tasks: %s", e)
        await asyncio.sleep(60)
