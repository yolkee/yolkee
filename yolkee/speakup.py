"""Yolkee speaks up. Hard rules, in code, so no AI can skip them:

  1. Anything new Yolkee finds that's about you is said to you, once. Never only filed away on a page.
  2. It's said in Chat, as a message from Yolkee you can answer, and as a notification (through reach.Gate:
     quiet at night, a few a day).
  3. It says what happens next ("I'll tell you when it's out for delivery"), so you know someone's on it.
  4. One message for what one look found, not one per thing.
  5. The same thing at the same stage is never said twice.

What's been said is kept in ~/Yolkee/home/told.json. Deliveries are the first; each part adds its own `say_*`.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime

from . import switches

log = logging.getLogger("yolkee.speakup")


def _file():
    d = switches.home() / "home"
    d.mkdir(parents=True, exist_ok=True)
    return d / "told.json"


def told() -> dict:
    try:
        d = json.loads(_file().read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep(d: dict) -> None:
    _file().write_text(json.dumps(dict(list(d.items())[-600:]), ensure_ascii=False))


def _day(iso: str) -> str:
    try:
        d = date.fromisoformat(iso[:10])
    except ValueError:
        return ""
    n = (d - date.today()).days
    return "today" if n == 0 else "tomorrow" if n == 1 else d.strftime("%A") if 1 < n < 7 else d.strftime("%b %-d")


# ------------------------------------------------------------------------------------------------ deliveries
STAGE = {"ordered": "coming", "shipped": "coming", "out_for_delivery": "today", "delivered": "here",
         "ready_for_pickup": "pickup", "delayed": "late"}
NEXT = {"coming": "I'll tell you when it's out for delivery.", "today": "I'll tell you when it's there.",
        "here": "If it isn't there, tell me and I'll write to them.", "pickup": "Want a reminder to pick it up?",
        "late": "I'll keep watching it and tell you the new day."}
NEXT_MANY = {"coming": "I'll tell you when they're out for delivery.", "today": "I'll tell you when they're there.",
             "here": "If they aren't there, tell me and I'll write to them.", "pickup": "Want a reminder to pick them up?",
             "late": "I'll keep watching them and tell you the new day."}


def _thing(i: dict) -> str:
    what = (i.get("what") or "").strip() or "A package"
    return what + (f" from {i['from']}" if i.get("from") and i["from"].lower() not in what.lower() else "")


def package_line(i: dict, stage: str) -> str:
    t = _thing(i)
    if stage == "coming":
        d = _day(i.get("eta") or "")
        return f"{t} is on its way" + (f", arriving {d}" if d else "")
    if stage == "today":
        return f"{t} arrives today"
    if stage == "here":
        at = ""
        try:
            at = " at " + datetime.fromisoformat(i["delivered_at"]).strftime("%-I:%M %p") if i.get("delivered_at") else ""
        except ValueError:
            pass
        return f"{t} was delivered{at}" + (f" ({i['where']})" if i.get("where") else "")
    if stage == "pickup":
        return (f"{t} is ready to pick up" + (f" at {i['where']}" if i.get("where") else "") +
                (f", code {i['code']}" if i.get("code") else "") + (f", by {_day(i['pickup_by'])}" if i.get("pickup_by") else ""))
    d = _day(i.get("eta") or "")
    return f"{t} is delayed" + (f", now {d}" if d else "")


def packages_news(items: list[dict], said: dict, now: float | None = None) -> list[tuple[str, str]]:
    """(package id, stage) for each package whose news you haven't heard yet."""
    now = now or time.time()
    out = []
    for i in items:
        stage = STAGE.get(i.get("status", ""))
        if stage == "coming" and (i.get("eta") or "")[:10] == date.today().isoformat():
            stage = "today"                                # shipped, due today: it arrives today
        if not stage or said.get("pkg:" + i["id"]) == stage:
            continue
        if stage == "here" and now - i.get("ts", 0) > 12 * 3600:      # delivered long ago: nothing to say now
            said["pkg:" + i["id"]] = stage
            continue
        out.append((i["id"], stage))
    return out


def packages_message(items: list[dict], news: list[tuple[str, str]]) -> tuple[str, str, str]:
    """(notification title, notification body, the Chat message)."""
    by = {i["id"]: i for i in items}
    count: dict[str, int] = {}
    for pid, st in news:                                   # two of the same parcel: one line, "2 packages"
        ln = package_line(by[pid], st)
        count[ln] = count.get(ln, 0) + 1
    lines = [ln if n == 1 else ln.replace(" is ", f" ({n} packages) are ", 1).replace(" arrives ", f" ({n} packages) arrive ", 1)
             .replace(" was ", f" ({n} packages) were ", 1) for ln, n in count.items()]
    stages = {st for _, st in news}
    if len(lines) == 1:
        st = news[0][1]
        title = {"coming": "On its way", "today": "Arriving today", "here": "Delivered", "pickup": "Ready to pick up",
                 "late": "Delayed"}[st]
        nxt = NEXT[st] if len(news) == 1 else NEXT_MANY[st]
        return title, lines[0] + ".", f"{lines[0]}. {nxt}"
    title = f"{len(lines)} deliveries"
    nxt = "Want a reminder to pick it up?" if "pickup" in stages else "I'll keep an eye on them and tell you as they move."
    return title, "; ".join(lines)[:170], "Your deliveries:\n" + "\n".join(f"- {x}" for x in lines) + "\n\n" + nxt


def to_chat(core, label: str, text: str) -> int:
    """A message from Yolkee in your one conversation, with nothing above it from you."""
    from . import reach
    try:
        cid = reach.main_chat(core.db)
        tid = core.db.create_task(0, label, None, "yolkee", None, cid)
        core.db.update_task(tid, status="done", label=label, result=text)
        return tid
    except Exception as e:
        log.warning("speak up in chat: %s", e)
        return 0


async def say_packages(core, notify) -> int:
    """Rule 1 for deliveries: each new stage (on its way, arriving today, delivered, ready to pick up, delayed) is
    said once. Returns how many packages it spoke about."""
    from . import packages
    if not switches.get("packages"):
        return 0
    items = packages.visible()
    said = told()
    news = packages_news(items, said)
    if not news:
        _keep(said)
        return 0
    title, body, chat = packages_message(items, news)
    to_chat(core, title, chat)
    try:
        await notify(title, body, "/#/chat", "pkg-" + "-".join(f"{p}.{s}" for p, s in news)[:80])
    except Exception as e:
        log.info("speak up: %s", e)
    for pid, st in news:
        said["pkg:" + pid] = st
    _keep(said)
    return len(news)
