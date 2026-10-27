"""Your Apple Calendar and Reminders, read and written on the Mac with Apple's own EventKit.

Whatever accounts your Mac's Calendar shows (iCloud, Google, Outlook/Exchange, school calendars) are included:
nothing to link. Recurring meetings are expanded properly. macOS asks once for Calendar and Reminders access.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta


class AppleError(RuntimeError):
    pass


_store = None
_lock = threading.Lock()


def _ek():
    try:
        import EventKit  # noqa: F401
        import Foundation  # noqa: F401
        return EventKit, Foundation
    except Exception:
        raise AppleError("Calendar access isn't available on this Mac yet. Update Yolkee and try again.")


def _wait(call) -> tuple:
    done, out = threading.Event(), {}

    def cb(*a):
        out["a"] = a
        done.set()
    call(cb)
    done.wait(60)
    return out.get("a", (False, None))


def store(kind: str):
    """kind: 'events' or 'reminders'. Asks macOS for access the first time."""
    global _store
    EventKit, _ = _ek()
    with _lock:
        if _store is None:
            _store = EventKit.EKEventStore.alloc().init()
        s = _store
    if kind == "events":
        if hasattr(s, "requestFullAccessToEventsWithCompletion_"):
            granted = _wait(s.requestFullAccessToEventsWithCompletion_)[0]
        else:
            granted = _wait(lambda cb: s.requestAccessToEntityType_completion_(0, cb))[0]
    else:
        if hasattr(s, "requestFullAccessToRemindersWithCompletion_"):
            granted = _wait(s.requestFullAccessToRemindersWithCompletion_)[0]
        else:
            granted = _wait(lambda cb: s.requestAccessToEntityType_completion_(1, cb))[0]
    if not granted:
        what = "Calendars" if kind == "events" else "Reminders"
        raise AppleError(f"Yolkee isn't allowed to use {what} yet. On your Mac: System Settings → Privacy & Security → "
                         f"{what} → turn on Yolkee (Full Access).")
    return s


def _when(v: str) -> datetime:
    try:
        d = datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
    except ValueError:
        raise AppleError(f"Couldn't read the time '{v}'. Use a format like 2026-10-20T14:00.")
    return d


def _ns(d: datetime):
    _, Foundation = _ek()
    return Foundation.NSDate.dateWithTimeIntervalSince1970_(d.timestamp())


def _iso(nsdate) -> str:
    return datetime.fromtimestamp(nsdate.timeIntervalSince1970()).isoformat(timespec="minutes") if nsdate else ""


def _hex(cal) -> str:
    """The calendar's own colour, as in Apple Calendar."""
    try:
        from AppKit import NSColorSpace
        c = cal.color().colorUsingColorSpace_(NSColorSpace.sRGBColorSpace())
        return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in (c.redComponent(), c.greenComponent(), c.blueComponent()))
    except Exception:
        return ""


_refreshed = 0.0
_ek_use = threading.RLock()       # Calendar's store isn't safe to use from several threads at once


def list_events(start: str, end: str, query: str = "", limit: int = 300) -> list[dict]:
    with _ek_use:
        return _list_events(start, end, query, limit)


def _list_events(start: str, end: str, query: str = "", limit: int = 300) -> list[dict]:
    s = store("events")
    a, b = _when(start), _when(end)
    if b <= a:
        b = a + timedelta(days=1)
    if (b - a).days > 62:
        raise AppleError("Ask for two months or less at a time.")
    global _refreshed
    if time.time() - _refreshed > 600:         # see accounts added since Yolkee started (slow with many calendars)
        _refreshed = time.time()
        try:
            s.refreshSourcesIfNecessary()
        except Exception:
            pass
    pred = s.predicateForEventsWithStartDate_endDate_calendars_(_ns(a), _ns(b), None)
    out = []
    for ev in s.eventsMatchingPredicate_(pred) or []:
        title = str(ev.title() or "")
        if query and query.lower() not in (title + " " + str(ev.location() or "")).lower():
            continue
        cal = ev.calendar()
        notes = str(ev.notes() or "") if ev.hasNotes() else ""
        url = str(ev.URL().absoluteString()) if ev.URL() else ""
        from . import links
        jn = links.join(title, str(ev.location() or ""), url, notes)   # the Zoom / Meet / Teams link, wherever it was put,
        shown = links.clean_title(title)                                   # even in the title (shown without it)
        out.append({"id": str(ev.eventIdentifier() or ""), "title": shown, "start": _iso(ev.startDate()), "end": _iso(ev.endDate()),
                    **({"title_full": title} if shown != title else {}),
                    "join": jn, "notes": notes[:600],
                    "all_day": bool(ev.isAllDay()), "location": str(ev.location() or ""),
                    "calendar": str(cal.title() if cal else ""), "color": _hex(cal),
                    "repeats": bool(ev.hasRecurrenceRules()), "invited": _invited(ev), "attendees": _people(ev),
                    "editable": bool(cal.allowsContentModifications()) if cal else False,
                    "account": str(cal.source().title() if cal and cal.source() else "")})
    out.sort(key=lambda e: e["start"])
    return out[:limit]


def add_event(title: str, start: str, end: str = "", location: str = "", notes: str = "",
              calendar: str = "") -> dict:
    EventKit, _ = _ek()
    s = store("events")
    a = _when(start)
    b = _when(end) if end else a + timedelta(hours=1)
    ev = EventKit.EKEvent.eventWithEventStore_(s)
    ev.setTitle_(title[:200])
    ev.setStartDate_(_ns(a))
    ev.setEndDate_(_ns(b))
    if location:
        ev.setLocation_(location[:300])
    if notes:
        ev.setNotes_(notes[:2000])
    cal = None
    if calendar:
        cal = next((c for c in s.calendarsForEntityType_(0) if str(c.title()).lower() == calendar.lower()
                    and c.allowsContentModifications()), None)
    ev.setCalendar_(cal or s.defaultCalendarForNewEvents())
    ok = s.saveEvent_span_error_(ev, 0, None)
    if isinstance(ok, tuple):
        ok = ok[0]
    if not ok:
        raise AppleError("Calendar didn't save the event.")
    return {"title": title, "start": a.isoformat(timespec="minutes"), "end": b.isoformat(timespec="minutes"),
            "location": location, "calendar": str(ev.calendar().title()), "id": str(ev.eventIdentifier() or "")}


def remove_event(eid: str) -> bool:
    """Take out one event Yolkee itself added (Undo)."""
    s = store("events")
    ev = s.eventWithIdentifier_(eid)
    if ev is None:
        return False
    ok = s.removeEvent_span_error_(ev, 0, None)
    return bool(ok[0] if isinstance(ok, tuple) else ok)


# ------------------------------------------------------------------------------------------------ changing events
def _find(s, eid: str, start: str = ""):
    """The event with this id; for a repeating event, the occurrence at `start`."""
    if start:
        try:
            a = _when(start)
            pred = s.predicateForEventsWithStartDate_endDate_calendars_(_ns(a - timedelta(minutes=1)),
                                                                          _ns(a + timedelta(minutes=1)), None)
            for ev in s.eventsMatchingPredicate_(pred) or []:
                if str(ev.eventIdentifier()) == eid:
                    return ev
        except AppleError:
            pass
    return s.eventWithIdentifier_(eid)


def _people(ev) -> list[str]:
    """Who else is in the meeting: 'Name <email>' (yourself left out)."""
    out = []
    try:
        for p in (ev.attendees() or [])[:25]:
            if p.isCurrentUser():
                continue
            url = str(p.URL().absoluteString() if p.URL() else "")
            mail = url[7:] if url.lower().startswith("mailto:") else ""
            name = str(p.name() or "")
            out.append(f"{name} <{mail}>" if name and mail and name != mail else name or mail)
    except Exception:
        pass
    return [x for x in out if x]


def _invited(ev) -> bool:
    """Someone else's meeting you were invited to: deleting it would decline for you, so leave those alone."""
    try:
        org = ev.organizer()
        return bool(ev.hasAttendees()) and org is not None and not bool(org.isCurrentUser())
    except Exception:
        return False


def describe_changes(changes: list) -> list[dict]:
    """Check each requested change against the real calendar and describe it for the approval card."""
    s = store("events")
    out = []
    for c in (changes or [])[:60]:
        if not isinstance(c, dict):
            continue
        action = "edit" if str(c.get("action", "delete")).lower() in ("edit", "change", "move", "update") else "delete"
        eid = str(c.get("id", "")).strip()
        ev = _find(s, eid, str(c.get("start", ""))) if eid else None
        if ev is None:
            raise AppleError(f"Couldn't find the event {c.get('title') or eid}. Look it up again with calendar_events.")
        cal = ev.calendar()
        if not cal.allowsContentModifications():
            raise AppleError(f"“{ev.title()}” is in {cal.title()}, which can't be changed (it's read-only or subscribed).")
        invited = _invited(ev)
        if invited and action == "edit":
            raise AppleError(f"“{ev.title()}” is someone else's meeting, so only they can change it. "
                             "You can remove it (that declines it) instead.")
        new = {k: str(v)[:300] for k, v in (c.get("new") or {}).items() if k in ("title", "start", "end", "location") and v}
        for k in ("start", "end"):
            if k in new:
                new[k] = _when(new[k]).isoformat(timespec="minutes")
        if action == "edit" and not new:
            raise AppleError(f"Say what to change for “{ev.title()}” (new title, start, end or location).")
        if invited:
            action = "decline"                  # removing someone else's invitation declines it for you
        out.append({"id": eid, "action": action, "title": str(ev.title() or ""), "start": _iso(ev.startDate()),
                    "calendar": str(cal.title()), "repeats": bool(ev.hasRecurrenceRules()),
                    "series": bool(c.get("series")) and bool(ev.hasRecurrenceRules()), "new": new})
    if not out:
        raise AppleError("No events to change.")
    return out


def apply_changes(changes: list) -> str:
    s = store("events")
    deleted = edited = declined = 0
    missing, failed = [], []
    for c in changes:
        ev = _find(s, c["id"], c.get("start", ""))
        if ev is None or not ev.calendar().allowsContentModifications() or (_invited(ev) and c["action"] == "edit"):
            missing.append(c["title"])
            continue
        span = 1 if c.get("series") else 0              # 1: this and future repeats, 0: just this one
        if c["action"] in ("delete", "decline"):
            ok = s.removeEvent_span_error_(ev, span, None)
            if bool(ok[0] if isinstance(ok, tuple) else ok):
                if c["action"] == "decline":
                    declined += 1
                else:
                    deleted += 1
            else:
                failed.append(c["title"])
            continue
        n = c.get("new") or {}
        if n.get("title"):
            ev.setTitle_(n["title"][:200])
        if n.get("location"):
            ev.setLocation_(n["location"])
        if n.get("start"):
            length = ev.endDate().timeIntervalSinceDate_(ev.startDate())
            a = _when(n["start"])
            ev.setStartDate_(_ns(a))
            ev.setEndDate_(_ns(_when(n["end"]) if n.get("end") else a + timedelta(seconds=length)))
        elif n.get("end"):
            ev.setEndDate_(_ns(_when(n["end"])))
        ok = s.saveEvent_span_error_(ev, span, None)
        if bool(ok[0] if isinstance(ok, tuple) else ok):
            edited += 1
    parts = ([f"deleted {deleted} event{'s' if deleted != 1 else ''}"] if deleted else []) + \
            ([f"declined {declined} invitation{'s' if declined != 1 else ''}"] if declined else []) + \
            ([f"changed {edited}"] if edited else [])
    msg = ("Done: " + " and ".join(parts) + ".") if parts else "Nothing was changed."
    if failed:
        msg += (f" Calendar wouldn't remove {', '.join(failed[:3])}: open it in Calendar and tap Decline "
                "(choose all future events for a repeating one).")
    if missing:
        msg += f" Couldn't find {len(missing)} (maybe already gone): {', '.join(missing[:3])}."
    return msg


def change_from_app(b: dict) -> str:
    """You changed or removed an event yourself in Yolkee's Calendar tab (your tap is the OK)."""
    action = "edit" if b.get("action") == "edit" else "delete"
    main = {"id": str(b.get("id", "")), "start": str(b.get("start", "")), "action": action,
            "series": bool(b.get("series")), "new": b.get("new") or {}}
    items = describe_changes([main])
    if action == "delete":                       # the same event showing in other calendars goes too
        for c in (b.get("copies") or [])[:10]:
            try:
                items += describe_changes([{"id": str(c.get("id", "")), "start": str(c.get("start", "")),
                                            "action": "delete", "series": bool(b.get("series"))}])
            except AppleError:
                pass
    return apply_changes(items)


def list_reminders(due_before: str = "", include_undated: bool = True) -> list[dict]:
    s = store("reminders")
    end = _ns(_when(due_before)) if due_before else None
    pred = s.predicateForIncompleteRemindersWithDueDateStarting_ending_calendars_(None, end, None)
    res = _wait(lambda cb: s.fetchRemindersMatchingPredicate_completion_(pred, cb))
    items = res[0] if res and res[0] is not None else []
    out = []
    for r in items or []:
        comps = r.dueDateComponents()
        due = ""
        if comps is not None and comps.date() is not None:
            due = _iso(comps.date())
        elif comps is not None:
            try:
                due = f"{comps.year():04d}-{comps.month():02d}-{comps.day():02d}"
            except Exception:
                due = ""
        if not due and not include_undated and due_before:
            continue
        out.append({"title": str(r.title() or ""), "due": due, "list": str(r.calendar().title() if r.calendar() else ""),
                    "notes": str(r.notes() or "")[:200]})
    out.sort(key=lambda x: (x["due"] == "", x["due"]))
    return out[:300]


def add_place_reminder(title: str, notes: str, lat: float, lon: float, place: str = "Home", radius: float = 150) -> dict:
    """A reminder that goes off on your iPhone when you arrive somewhere (Reminders syncs it through iCloud)."""
    EventKit, Foundation = _ek()
    import CoreLocation
    s = store("reminders")
    r = EventKit.EKReminder.reminderWithEventStore_(s)
    r.setTitle_(title[:200])
    if notes:
        r.setNotes_(notes[:2000])
    r.setCalendar_(s.defaultCalendarForNewReminders())
    loc = EventKit.EKStructuredLocation.locationWithTitle_(place)
    loc.setGeoLocation_(CoreLocation.CLLocation.alloc().initWithLatitude_longitude_(lat, lon))
    loc.setRadius_(radius)
    alarm = EventKit.EKAlarm.alloc().init()
    alarm.setStructuredLocation_(loc)
    alarm.setProximity_(1)                       # when you arrive
    r.addAlarm_(alarm)
    ok = s.saveReminder_commit_error_(r, True, None)
    if isinstance(ok, tuple):
        ok = ok[0]
    if not ok:
        raise AppleError("Reminders didn't save it.")
    return {"title": title, "place": place, "list": str(r.calendar().title())}


def add_reminder(title: str, due: str = "", list_name: str = "", notes: str = "") -> dict:
    EventKit, Foundation = _ek()
    s = store("reminders")
    r = EventKit.EKReminder.reminderWithEventStore_(s)
    r.setTitle_(title[:200])
    if notes:
        r.setNotes_(notes[:2000])
    cal = None
    if list_name:
        cal = next((c for c in s.calendarsForEntityType_(1) if str(c.title()).lower() == list_name.lower()), None)
    r.setCalendar_(cal or s.defaultCalendarForNewReminders())
    if due:
        d = _when(due)
        comps = Foundation.NSDateComponents.alloc().init()
        comps.setYear_(d.year)
        comps.setMonth_(d.month)
        comps.setDay_(d.day)
        if "T" in str(due):
            comps.setHour_(d.hour)
            comps.setMinute_(d.minute)
            alarm = EventKit.EKAlarm.alarmWithAbsoluteDate_(_ns(d))
            r.addAlarm_(alarm)
        r.setDueDateComponents_(comps)
    ok = s.saveReminder_commit_error_(r, True, None)
    if isinstance(ok, tuple):
        ok = ok[0]
    if not ok:
        raise AppleError("Reminders didn't save it.")
    return {"title": title, "due": due, "list": str(r.calendar().title())}
