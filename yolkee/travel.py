"""Time to leave: travel time to your next event, with live traffic, from Apple Maps on the Mac.

Every few minutes Yolkee looks at events in the next few hours that have a real place. It asks Apple Maps how
long it takes to get there (from where the Mac is, or from your home address), and taps you on the phone a little
before you should leave. Flights in your calendar get a check-in reminder the day before.
Apple Maps is asked from a small helper process (it needs its own run loop); nothing leaves Apple's servers.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import switches

log = logging.getLogger("yolkee.travel")
ONLINE = re.compile(r"https?://|zoom|teams|meet\.google|webex|facetime|online|virtual|phone call|tbd", re.I)
FLIGHT = re.compile(r"\b(flight|✈)|\b([A-Z]{2}|[A-Z]\d|\d[A-Z])\s?\d{2,4}\b(?=.*\b(to|→|-)\b)", re.I)
MODES = {"driving": 1, "walking": 2, "transit": 4}
BUFFER_MIN = 5


def _file() -> Path:
    d = switches.home() / "home"
    d.mkdir(parents=True, exist_ok=True)
    return d / "travel.json"


def state() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {"eta": {}, "alerted": [], "next": {}}


def save(st: dict) -> None:
    st["alerted"] = st.get("alerted", [])[-300:]
    _file().write_text(json.dumps(st, ensure_ascii=False))


def is_place(loc: str) -> bool:
    loc = (loc or "").strip()
    return len(loc) >= 4 and not ONLINE.search(loc)


def eta_minutes(dest: str, mode: str = "driving", origin: str = "") -> int | None:
    """Minutes to get to `dest` now, from Apple Maps (helper process, 25 s max). None if Maps can't tell."""
    try:
        p = subprocess.run([sys.executable, "-m", "yolkee.travel", dest, mode, origin], capture_output=True,
                           text=True, timeout=25)
        out = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
        m = out.get("minutes")
        return int(m) if m is not None else None
    except Exception as e:
        log.info("eta: %s", e)
        return None


def home_address(identity) -> str:
    try:
        from . import addresses
        f = identity.address_fields() or {}
        h = f.get("Home") or next(iter(f.values()), None)
        return addresses.one_line(h) if h else ""
    except Exception:
        return ""


def _hm(d: datetime) -> str:
    return d.strftime("%-I:%M %p")


def upcoming(now: datetime, hours: int = 3) -> list[dict]:
    from . import apple
    if not switches.get("perm_calendar"):
        return []
    try:
        evs = apple.list_events(now.isoformat(timespec="minutes"), (now + timedelta(hours=hours)).isoformat(timespec="minutes"))
    except Exception:
        return []
    return [e for e in evs if not e["all_day"] and e["start"] > now.isoformat(timespec="minutes") and is_place(e["location"])]


def check(identity, now: datetime | None = None, eta_fn=None) -> list[dict]:
    """Alerts due now: [{'key','title','body'}]. Also remembers the next 'leave by' for the home screen."""
    now = now or datetime.now()
    eta_fn = eta_fn or eta_minutes
    st = state()
    mode = str(switches.get("travel_mode") or "driving")
    out = []
    nxt = {}
    for e in upcoming(now):
        key = f"{e.get('id') or e['title']}@{e['start']}"
        cached = st["eta"].get(key)
        if not cached or time.time() - cached["t"] > 1200:
            from . import daily
            here = daily.where(1800)                               # your phone, in the last half hour
            m = eta_fn(e["location"], mode, f"{here['lat']},{here['lon']}") if here else None
            if m is None:
                m = eta_fn(e["location"], mode, "")                # from where the Mac is
            if m is None and home_address(identity):
                m = eta_fn(e["location"], mode, home_address(identity))   # or from home
            if m is None:
                continue
            cached = {"m": m, "t": time.time()}
            st["eta"][key] = cached
        start = datetime.fromisoformat(e["start"])
        leave = start - timedelta(minutes=cached["m"] + BUFFER_MIN)
        verb = {"driving": "drive", "walking": "walk", "transit": "by transit"}.get(mode, "trip")
        trip = f"{cached['m']} min {verb}" if mode != "transit" else f"{cached['m']} min by transit"
        if not nxt and leave > now - timedelta(minutes=10):
            nxt = {"title": e["title"], "leave": leave.isoformat(timespec="minutes"), "minutes": cached["m"], "trip": trip}
        if key not in st["alerted"] and leave - timedelta(minutes=10) <= now <= start:
            late = now > leave
            body = (f"Leave now for {e['title']} at {_hm(start)} ({trip})." if late else
                    f"Leave by {_hm(leave)} for {e['title']} ({trip}).")
            out.append({"key": key, "title": "Time to go" if late else "Leaving soon", "body": body})
            st["alerted"].append(key)
    st["next"] = nxt
    st["eta"] = {k: v for k, v in st["eta"].items() if time.time() - v["t"] < 6 * 3600}
    save(st)
    return out


def flights(now: datetime | None = None) -> list[dict]:
    """Flights in the next ~25 hours: check-in usually opens 24 hours before."""
    from . import apple
    now = now or datetime.now()
    if not switches.get("perm_calendar"):
        return []
    try:
        evs = apple.list_events(now.isoformat(timespec="minutes"), (now + timedelta(hours=25)).isoformat(timespec="minutes"))
    except Exception:
        return []
    st = state()
    out = []
    for e in evs:
        if not FLIGHT.search(e["title"]):
            continue
        start = datetime.fromisoformat(e["start"])
        key = f"checkin:{e['title']}@{e['start']}"
        if key in st["alerted"] or start - now > timedelta(hours=24, minutes=30):
            continue
        out.append({"key": key, "title": "Check in for your flight",
                    "body": f"{e['title']} leaves {start.strftime('%a %-I:%M %p')}. Online check-in should be open now."})
        st["alerted"].append(key)
    save(st)
    return out


def next_leave() -> dict:
    n = state().get("next") or {}
    try:
        if n and datetime.fromisoformat(n["leave"]) > datetime.now() - timedelta(minutes=10):
            return n
    except (KeyError, ValueError):
        pass
    return {}


async def loop(core, notify) -> None:
    await asyncio.sleep(75)
    while True:
        try:
            if switches.get("leave_alerts"):
                for a in await asyncio.to_thread(check, core.identity) + await asyncio.to_thread(flights):
                    await notify(a["title"], a["body"], "/#/calendar", "leave-" + a["key"][:54])
        except Exception as e:
            log.warning("travel: %s", e)
        await asyncio.sleep(300)


# ------------------------------------------------------------------------------------------------ the helper process
def _helper(dest: str, mode: str, origin: str) -> dict:
    import MapKit
    from Foundation import NSDate, NSRunLoop
    done = {}

    def pump(key, secs=12):
        end = time.time() + secs
        while key not in done and time.time() < end:
            NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.1))

    def find(q, key):
        r = MapKit.MKLocalSearchRequest.alloc().init()
        r.setNaturalLanguageQuery_(q)

        def cb(resp, err):
            items = resp.mapItems() if resp is not None else []
            done[key] = items[0] if items else None
        MapKit.MKLocalSearch.alloc().initWithRequest_(r).startWithCompletionHandler_(cb)
        pump(key)
        return done.get(key)

    to = find(dest, "to")
    if to is None:
        return {"error": "place not found"}
    req = MapKit.MKDirectionsRequest.alloc().init()
    src = None
    ll = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\s*", origin or "")
    if ll:                                                 # coordinates from your phone
        import CoreLocation
        pm = MapKit.MKPlacemark.alloc().initWithCoordinate_(CoreLocation.CLLocationCoordinate2D(float(ll[1]), float(ll[2])))
        src = MapKit.MKMapItem.alloc().initWithPlacemark_(pm)
    elif origin:
        src = find(origin, "from")
    req.setSource_(src or MapKit.MKMapItem.mapItemForCurrentLocation())
    req.setDestination_(to)
    req.setTransportType_(MODES.get(mode, 1))
    req.setDepartureDate_(NSDate.date())

    def cb(resp, err):
        done["eta"] = resp.expectedTravelTime() if resp is not None else None
    MapKit.MKDirections.alloc().initWithRequest_(req).calculateETAWithCompletionHandler_(cb)
    pump("eta", 15)
    t = done.get("eta")
    if t is None and src is None and origin:
        return {"error": "no route"}
    return {"minutes": max(1, round(t / 60))} if t else {"error": "no route"}


if __name__ == "__main__":
    a = sys.argv[1:] + ["", "", ""]
    try:
        print(json.dumps(_helper(a[0], a[1] or "driving", a[2])))
    except Exception as ex:
        print(json.dumps({"error": str(ex)[:200]}))
