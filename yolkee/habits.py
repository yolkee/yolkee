"""Your habits, learned on this Mac with no AI: for now, the shape of your day.

From the times you send texts and email and make calls (the last 60 days; times only, never who or what), Yolkee
finds the longest stretch of the day you're almost never active: that's when you sleep. Heads-ups (onyou.py) then
wait until you're up, the night's tidying (night.py) runs while you're asleep, and every AI knows your day, so it
won't suggest a 7 a.m. meeting to someone who's up at 10. Worked out again each night; with too little to go on it
says nothing and the usual hours (9 to 9, night 1 to 6) stay.
"""
from __future__ import annotations

import json
import logging
import time

from . import switches

log = logging.getLogger("yolkee.habits")
ENOUGH = 200                        # times needed before saying anything
RARE = 0.015                        # an hour with less than this share of your activity is a quiet hour


def _file():
    return switches.home() / "habits.json"


def get() -> dict:
    try:
        v = json.loads(_file().read_text())
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def quiet_hours(stamps: list[float]) -> tuple[int, int] | None:
    """(from, to): the longest run of quiet hours, going round midnight, e.g. (1, 8) for 1 a.m. up to 8 a.m."""
    if len(stamps) < ENOUGH:
        return None
    count = [0] * 24
    for t in stamps:
        count[time.localtime(t).tm_hour] += 1
    quiet = [c < RARE * len(stamps) for c in count]
    if all(quiet) or not any(quiet):
        return None
    best, best_len = None, 0
    for start in range(24):
        if not quiet[start] or quiet[(start - 1) % 24]:
            continue                                     # only where a quiet run begins
        n = 0
        while quiet[(start + n) % 24] and n < 24:
            n += 1
        if n > best_len:
            best, best_len = start, n
    if best is None or not 4 <= best_len <= 14:          # a "night" of 2 hours or 18 hours isn't a night
        return None
    return best, (best + best_len) % 24


def _stamps() -> list[float]:
    out: list[float] = []
    if switches.get("perm_messages"):
        try:
            from . import messages
            out += messages.sent_times(60)
        except Exception as e:
            log.debug("habits: texts (%s)", e)
        try:
            from . import calls
            out += [c["ts"] for c in calls.recent(days=60, limit=3000) if c["kind"] == "outgoing"]
        except Exception as e:
            log.debug("habits: calls (%s)", e)
    if switches.get("mail"):
        try:
            from . import followups
            out += [m["ts"] for m in followups._sent_emails(60)]
        except Exception as e:
            log.debug("habits: mail (%s)", e)
    return out


def refresh() -> dict:
    st = _stamps()
    q = quiet_hours(st)
    v = {"at": time.time(), "n": len(st), "quiet": list(q) if q else None}
    _file().parent.mkdir(parents=True, exist_ok=True)
    _file().write_text(json.dumps(v))
    return v


def _in(hour: int, a: int, b: int) -> bool:
    return a <= hour < b if a < b else hour >= a or hour < b


def awake(hour: int, default: tuple[int, int] = (9, 21)) -> bool:
    """Is this an hour you're usually up? From your quiet hours, plus an hour after you wake up to settle in."""
    q = get().get("quiet")
    if not q:
        return default[0] <= hour < default[1]
    return not _in(hour, q[0], (q[1] + 1) % 24)


def asleep(hour: int, default: tuple[int, int] = (1, 6)) -> bool:
    """Is this deep in your night? Your quiet hours, less the first hour (you may still be up)."""
    q = get().get("quiet")
    if not q:
        return default[0] <= hour < default[1]
    return _in(hour, (q[0] + 1) % 24, q[1])


def _h(h: int) -> str:
    return "midnight" if h == 0 else "noon" if h == 12 else f"{h % 12} {'AM' if h < 12 else 'PM'}"


def prompt_block() -> str:
    q = get().get("quiet")
    if not q:
        return ""
    return (f"THE USER'S DAY (from when they text, email and call; a pattern, not a rule): usually asleep from about "
            f"{_h(q[0])} to {_h(q[1])}. Don't suggest times in those hours unless they ask.\n\n")
