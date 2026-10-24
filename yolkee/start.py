"""The first run: a few guided steps on the Mac, then a first look through your mail and calendar you can watch.

Steps: your name, an AI, Mac permissions, mail and calendar accounts, your iPhone. Then Yolkee reads the last two
days of email, texts and calls (your AI keeps what matters and filters the rest), looks at your week, finds
deliveries, learns a little about you and writes the home screen, showing each step as it goes.
Nothing here is new access: it's the same background passes Yolkee always runs, started now and shown.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta

from . import switches

log = logging.getLogger("yolkee.start")

SCAN = [("calendar", "Looking at your week"), ("mail", "Reading recent email, texts and calls"),
        ("sort", "Keeping what matters, filtering the rest"), ("packages", "Finding deliveries"),
        ("learn", "Getting to know you"), ("home", "Writing your home screen")]
_scan: dict = {"running": False, "started": 0, "steps": []}


def done(db) -> bool:
    return db.get_setting("start_done") == "1"


def finish(db) -> None:
    db.set_setting("start_done", "1")


def status(core, here: bool, devices: list[dict]) -> dict:
    """Where each step stands. Quick: nothing here waits on Mail or the network."""
    from . import brief, perms, runners
    p = perms.status()
    try:
        ais = runners.available(core.cfg)
    except Exception:
        ais = []
    phones = [d for d in devices if not str(d.get("name", "")).startswith(("This Mac", "Mac"))]
    return {"done": done(core.db), "here": here, "name": brief.you_name(core.identity),
            "agent": core.identity.fields().get("name") or "Yolkee", "ai": bool(ais), "ais": ais, "perms": p,
            "phone": bool(phones), "scan": view()}


def accounts() -> dict:
    """Mail accounts and calendars on this Mac (slow-ish: asks Mail)."""
    from . import accounts as acc
    mail = acc.mail_accounts()
    cals = acc.calendar_sources()
    return {"mail": [{"name": m["name"], "emails": m["emails"][:3]} for m in mail],
            "calendars": [c for c in cals if c][:12], "mail_on": bool(switches.get("mail")), "keep_mail": bool(switches.get("keep_mail")),
            "mail_allowed": bool(switches.get("perm_mail")), "calendar_allowed": bool(switches.get("perm_calendar"))}


def view() -> dict:
    return {"running": _scan["running"], "started": _scan["started"], "steps": [dict(s) for s in _scan["steps"]],
            "finished": bool(_scan["steps"]) and not _scan["running"]}


def _set(sid: str, state: str, detail: str = "") -> None:
    for s in _scan["steps"]:
        if s["id"] == sid:
            s["state"], s["detail"] = state, detail


async def scan(core, changed=None) -> dict:
    """Run the first look. Each part can be skipped (not allowed, no AI, out of quota) without stopping the rest."""
    if _scan["running"]:
        return view()
    from . import apple, brief, learn, mailwatch, packages, runners
    _scan.update(running=True, started=time.time(), steps=[{"id": i, "label": l, "state": "wait", "detail": ""} for i, l in SCAN])
    has_ai = bool(runners.pick_background(core.cfg))
    try:
        # your week
        _set("calendar", "run")
        if switches.get("perm_calendar"):
            try:
                now = datetime.now()
                evs = await asyncio.to_thread(apple.list_events, now.isoformat(timespec="minutes"),
                                              (now + timedelta(days=7)).isoformat(timespec="minutes"))
                evs = [e for e in evs if not e["all_day"]]
                today = [e for e in evs if e["start"][:10] == now.date().isoformat()]
                _set("calendar", "done", f"{len(evs)} event{'s' if len(evs) != 1 else ''} this week, {len(today)} today")
            except Exception as e:
                _set("calendar", "skip", "Couldn't read Calendar")
                log.info("start calendar: %s", e)
        else:
            _set("calendar", "skip", "Calendar isn't allowed yet")

        # mail, texts, calls: the last two days the first time
        _set("mail", "run")
        try:
            st = mailwatch.state()
            if not st.get("since"):
                st["since"] = time.time() - 48 * 3600
                mailwatch.save(st)
            n = await asyncio.to_thread(mailwatch.collect)
            q = len(mailwatch.state()["queue"])
            _set("mail", "done", f"{q} new message{'s' if q != 1 else ''} to look at" if q else "Nothing new")
            if not switches.get("mail") and n == 0:
                _set("mail", "skip", "Mail isn't on yet")
        except Exception as e:
            _set("mail", "skip", "Couldn't read Mail")
            log.info("start mail: %s", e)

        # the AI sorts them, a batch at a time
        _set("sort", "run")
        if not has_ai:
            _set("sort", "skip", "Add an AI first")
        else:
            kept = seen = 0
            for _ in range(5):
                q = len(mailwatch.state()["queue"])
                if not q:
                    break
                found = await mailwatch.triage(core)
                left = len(mailwatch.state()["queue"])
                if left >= q:                                  # quota or offline: stop, never another AI
                    break
                seen += q - left
                kept += len(found)
                _set("sort", "run", f"{kept} important so far, {seen - kept} filtered out")
            _set("sort", "done", f"{kept} important, {seen - kept} filtered out" if seen else "Nothing to sort")
            if changed and kept:
                await changed()

        _set("packages", "run")
        if has_ai and switches.get("packages"):
            try:
                await packages.run(core)
                k = len(packages.visible())
                _set("packages", "done", f"{k} on the way" if k else "None right now")
            except Exception as e:
                _set("packages", "skip", "Couldn't check")
                log.info("start packages: %s", e)
        else:
            _set("packages", "skip", "Add an AI first" if not has_ai else "Off")

        _set("learn", "run")
        if has_ai and learn.on():
            try:
                v = await learn.run(core, "first")
                n = sum(len(s.get("items", [])) for s in v.get("sections", []))
                _set("learn", "done", f"{n} thing{'s' if n != 1 else ''} learned" if n else (v.get("note") or "Nothing yet"))
            except Exception as e:
                _set("learn", "skip", "Couldn't finish")
                log.info("start learn: %s", e)
        else:
            _set("learn", "skip", "Add an AI first" if not has_ai else "Off")

        _set("home", "run")
        try:
            if has_ai:
                st = brief.state()
                st["hash"] = ""
                brief.save(st)
                await brief.think(core)
            _set("home", "done", "Ready")
            if changed:
                await changed()
        except Exception as e:
            _set("home", "done", "Ready")
            log.info("start home: %s", e)
    finally:
        _scan["running"] = False
    return view()
