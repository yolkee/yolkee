"""Your ring's day, said to you twice: a morning check-in once last night is in, and a wind-down before bed.

  Morning (after you wake, once the ring has synced last night): readiness, how you slept, and the two or three
  points on how to take today (health.advice), as a message in Chat and one notification.
  Evening (about an hour before your usual bedtime, learned from when you go quiet; 10 PM until it knows): today's
  steps against a usual day, and when to be in bed for a full night before your usual wake-up.

Each once a day, only with a ring or band connected (wearables.py).
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timedelta

from . import health

log = logging.getLogger("yolkee.healthday")
ICON = {"bolt": "⚡️", "moon": "🌙", "heart": "❤️"}


def _state_file():
    return health.home() / "healthday.json"


def _state() -> dict:
    try:
        return json.loads(_state_file().read_text())
    except (OSError, ValueError):
        return {}


def _done(key: str) -> None:
    st = _state()
    st[key] = date.today().isoformat()
    _state_file().write_text(json.dumps(st))


def _hm(h: float) -> str:
    return f"{int(h)}h {round((h % 1) * 60):02d}m"


def morning_text(w: dict) -> tuple[str, str]:
    v = w.get("values") or {}
    head = []
    if v.get("readiness") is not None:
        head.append(f"{'Recovery' if w['source'] == 'WHOOP' else 'Readiness'} **{round(v['readiness'])}**")
    if v.get("sleep"):
        head.append(f"slept **{_hm(v['sleep'])}**" + (f" (score {round(v['sleepscore'])})" if v.get("sleepscore") else ""))
    if v.get("hrv"):
        head.append(f"HRV {round(v['hrv'])} ms")
    lines = ["**Good morning.** " + " · ".join(head)] + [f"- {ICON.get(a['icon'], '•')} **{a['title']}.** {a['text']}"
                                                          for a in w.get("advice") or []]
    note = (w.get("advice") or [{}])[0]
    return "\n".join(lines) + "\n\n[See today](#/health)", " · ".join(x.replace("**", "") for x in head) + (
        f". {note.get('title', '')}." if note else "")


def bedtime(now: datetime) -> tuple[int, int]:
    """(bed hour, wake hour), from when you usually go quiet; 11 PM and 7 AM until Yolkee knows."""
    from . import habits
    q = habits.get().get("quiet")
    return (q[0], q[1]) if q else (23, 7)


def evening_text(w: dict, steps_today: float | None, usual_steps: float | None, now: datetime) -> tuple[str, str]:
    bed, wake = bedtime(now)
    target = datetime.combine(now.date() + timedelta(days=1), datetime.min.time()) + timedelta(hours=wake) - timedelta(hours=7, minutes=45)
    v = w.get("values") or {}
    lines = ["**Winding down.**"]
    if steps_today is not None:
        lines.append(f"- 👟 **{round(steps_today):,} steps today**" + (f", a usual day is {round(usual_steps):,}." if usual_steps else "."))
    if v.get("readiness") is not None and v["readiness"] < 70:
        lines.append("- ⚡️ **Recovery was low today.** An early night pays back most.")
    lines.append(f"- 🌙 **In bed by {target.strftime('%-I:%M %p')}** for a full night before your usual {datetime(2000, 1, 1, wake).strftime('%-I %p')} wake-up.")
    lines.append("- 📵 Screens down 30 minutes before, and the room cool and dark.")
    return "\n".join(lines), f"In bed by {target.strftime('%-I:%M %p')} for a full night" + (
        f" · {round(steps_today):,} steps today" if steps_today is not None else "")


async def _say(core, notify, text: str, push: str, title: str, tag: str) -> None:
    from . import reach
    cid = reach.main_chat(core.db)
    tid = core.db.create_task(0, title, None, "yolkee", None, cid)
    core.db.update_task(tid, status="done", label="Health", result=text)
    await core.emit("created", tid, pos=0)
    await core.emit("finished", tid, ok=True, text="", files=[], denials=[], approvals=[], can_continue=False)
    await notify(title, push, "/#/health", tag)


async def tick(core, notify, now: datetime | None = None) -> None:
    now = now or datetime.now()
    card = health.today_card().get("wear")
    if not card:
        return
    st, today = _state(), now.date().isoformat()
    days = card.get("days") or {}
    from . import switches
    if st.get("morning") != today and 6 <= now.hour < 14 and days.get("sleep") == today and not switches.get("brief_morning"):
        text, push = morning_text(card)
        await _say(core, notify, text, push, "Your morning check-in", f"health-am-{today}")
        _done("morning")
    bed, _ = bedtime(now)
    at = bed - 1 if bed >= 20 else 23 if bed <= 5 else 22       # an hour before you usually go quiet
    if st.get("evening") != today and now.hour >= max(18, at):
        m = health.overview(15)["metrics"].get("steps") or {}
        ser = m.get("series") or []
        steps = next((p["value"] for p in ser if p["day"] == today), None)
        past = [p["value"] for p in ser if p["day"] != today]
        text, push = evening_text(card, steps, sum(past) / len(past) if past else None, now)
        await _say(core, notify, text, push, "Time to wind down", f"health-pm-{today}")
        _done("evening")


async def loop(core, notify) -> None:
    await asyncio.sleep(160)
    while True:
        try:
            await tick(core, notify)
        except Exception as e:
            log.info("health day: %s", e)
        await asyncio.sleep(600)
