"""Share your free times: a link anyone can open, like when-to-meet, without opening your Mac to the internet.

The link points to a small static page (hosted with the open-source project). Everything the page needs is packed
into the part of the link after "#", which browsers never send to any server: your first name, the address to
reply to, and when you're busy, as plain time blocks with no titles, places or people. The guest picks a free
time, types their name and taps Send; their email app sends you a short request. Yolkee recognises it in your mail,
checks the time is still free and puts it on your calendar, then lets you know.

Safety: the request is just an email, so it is checked strictly. It must carry the code of a link you made (each
link has its own code and expires), the time must be inside that link's window, still free, and a link takes at
most a few bookings. Yolkee only ever adds an event from it; it never deletes or changes anything, and never
replies on its own: the invite back (with the place or your meeting link, and a calendar file the guest's calendar
understands) waits for your OK as a card, one tap. A group link works the same once you pick the time.

Where you meet (Zoom, Google Meet, Teams, a phone call, in person) shows on the page; your meeting link itself is
only in the invite, never in the link.
"""
from __future__ import annotations

import base64
import json
import re
import secrets
import time
import zlib
from datetime import datetime, timedelta

from . import switches

BOOK_PAGE = "https://yolkee.dev/book/"   # where the static page (docs/book) is hosted; your own: set book_page
MAX_BOOKINGS = 5
MAX_PEOPLE = 30                           # a group link: replies kept (one per person, the latest)
POLL = re.compile(r"YK-POLL v1 k=([A-Za-z0-9_-]{8,32}) d=(\d{2,3}) at=([0-9a-z.]{1,4000})(?: name=([^\r\n]{1,160}))?")
LINE = re.compile(r"YK-BOOK v1 k=([A-Za-z0-9_-]{8,32}) at=(\d{10}) d=(\d{2,3})(?: name=([^\r\n]{1,160}))?")
REACH = re.compile(r"YK-REACH v1 (email|tel)=([^\r\n]{3,80})")      # how they'd like to hear the time: the booking page asks


def _reach(sender: str, body: str) -> tuple[str, str]:
    """(email, phone) to tell them the time: the address or number they typed on the page, else the email they sent
    it from."""
    m = REACH.search(body or "")
    v = m.group(2).strip() if m else ""
    if m and m.group(1) == "email" and re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", v):
        return v.lower(), ""
    sent = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", sender or "")
    email = sent.group(0).lower() if sent else ""
    if m and m.group(1) == "tel" and re.fullmatch(r"\+?[\d()\-. ]{7,24}", v) and len(re.sub(r"\D", "", v)) >= 7:
        return email, re.sub(r"[^\d+]", "", v)
    return email, ""


def _file():
    d = switches.home() / "calendar"
    d.mkdir(parents=True, exist_ok=True)
    return d / "links.json"


def _load() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {}


def _save(d: dict) -> None:
    _file().write_text(json.dumps(d, ensure_ascii=False))


def page_url() -> str:
    return str(switches.get("book_page") or BOOK_PAGE)


def _busy(start: datetime, end: datetime) -> list[tuple[int, int]]:
    """When you're busy (unix seconds), from every calendar. All-day events don't block time; free/tentative-looking
    holidays and birthdays are ignored."""
    from . import apple
    out, evs, a = [], [], start
    while a < end:                                         # Calendar is read two months at a time; a link can be a year
        b = min(a + timedelta(days=56), end)
        evs += apple.list_events(a.isoformat(timespec="minutes"), b.isoformat(timespec="minutes"), limit=5000)
        a = b
    for e in evs:
        if e.get("all_day") or re.search(r"holiday|birthday", e.get("calendar", ""), re.I):
            continue
        a = datetime.fromisoformat(e["start"]).timestamp()
        b = datetime.fromisoformat(e["end"] or e["start"]).timestamp()
        out.append((int(a), int(max(b, a + 60))))
    out.sort()
    merged: list[list[int]] = []
    for a, b in out:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(a, b) for a, b in merged]


def _grid(busy, s0: int, end_min: int, hours: tuple[int, int], weekends: bool) -> str:
    """Your busy times for the link, kept short: one bit per half hour from the link's start, set when you're busy,
    and only inside the hours and days the link offers (nothing else is ever shown), as hex. Rounded out to the half
    hour, so a link never offers a time you're busy. A year comes to well under a thousand characters."""
    n = max(0, (end_min - s0) // 30 + 1)
    bits = bytearray((n + 7) // 8)
    for a, b in busy:
        for i in range(max(0, (a // 60 - s0) // 30), min(n, -(-(b // 60 - s0) // 30))):
            t = datetime.fromtimestamp((s0 + i * 30) * 60)
            if (weekends or t.weekday() < 5) and hours[0] * 60 <= t.hour * 60 + t.minute < hours[1] * 60:
                bits[i // 8] |= 128 >> (i % 8)
    return bits.hex().rstrip("0")


def make_link(name: str, email: str, minutes: int = 30, days: int = 7, hours: tuple[int, int] = (9, 18),
              weekends: bool = False, tz: str = "", now: datetime | None = None, group: bool = False, title: str = "",
              place: str = "", location: str = "", meet_url: str = "") -> dict:
    """A new link. Your busy times go into the link itself, as of now. group: everyone marks the times that work for
    them (like when-to-meet) and Yolkee finds the one that suits the most people; otherwise one guest books one time."""
    if minutes not in (15, 30, 45, 60, 90):
        raise ValueError("Pick 15, 30, 45, 60 or 90 minutes.")
    if days not in (7, 14, 30, 90, 365):
        raise ValueError("Pick a week, two weeks, a month, three months or a year.")
    if group and days > 30:
        raise ValueError("A group link covers up to a month.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""):
        raise ValueError("Add the email address people should reply to.")
    from . import invites
    if place and place not in invites.PLACES:
        raise ValueError("Pick where you'll meet.")
    location = " ".join(str(location or "").split())[:60] if place == "in_person" else ""
    meet_url = invites.check_link(place, meet_url) if place in invites.VIDEO else ""
    now = now or datetime.now()
    start = now.replace(minute=0, second=0, microsecond=0)
    end = (start + timedelta(days=days)).replace(hour=23, minute=59)
    busy = _busy(start, end)
    k = secrets.token_urlsafe(9)
    s0 = int(start.timestamp()) // 60
    data = {"v": 1, "k": k, "n": (name or "").strip()[:40], "e": email, "m": minutes, "s": s0,
            "x": int(end.timestamp()) // 60 - s0, "h": list(hours), "w": 1 if weekends else 0, "tz": tz,
            "q": _grid(busy, s0, int(end.timestamp()) // 60, hours, weekends)}
    if group:
        data.update(g=1, t=" ".join(str(title or "").split())[:60])
    if place:
        data["p"] = place
        if location:
            data["l"] = location
    blob = base64.urlsafe_b64encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)).decode().rstrip("=")
    links = _load()
    cut = time.time() - 60 * 86400
    links = {kk: v for kk, v in links.items() if v.get("made", 0) > cut}
    links[k] = {"made": time.time(), "from": start.timestamp(), "to": end.timestamp(), "minutes": minutes,
                "booked": [], "name": data["n"], "email": email,
                "place": place, "location": location, "url": meet_url, **({"group": True, "title": data.get("t", ""), "replies": {}} if group else {})}
    _save(links)
    return {"url": (page_url() + "#" + blob) if page_url() else "", "code": k, "until": end.isoformat(timespec="minutes"),
            "text": free_text(busy, start, end, minutes, hours, weekends, now)}


def free_text(busy, start: datetime, end: datetime, minutes: int, hours: tuple[int, int], weekends: bool,
              now: datetime) -> str:
    """Your free times as a few plain lines (used until the booking page is online), e.g. "Mon, Oct 19: 9–10 AM, 1–6 PM"."""
    def hm(d: datetime) -> str:
        return d.strftime("%-I:%M %p").replace(":00 ", " ")
    lines = []
    day = start.replace(hour=0, minute=0)
    earliest = now + timedelta(hours=1)
    while day < end and len(lines) < 10:
        if weekends or day.weekday() < 5:
            a, b = day.replace(hour=hours[0]), day.replace(hour=0) + timedelta(hours=hours[1])
            a = max(a, earliest.replace(minute=0 if earliest.minute == 0 else 30, second=0, microsecond=0)
                    + (timedelta(minutes=30) if earliest.minute > 30 else timedelta(0)))
            free, t = [], a
            for x, y in busy:
                bx, by = datetime.fromtimestamp(x), datetime.fromtimestamp(y)
                if by <= t or bx >= b:
                    continue
                if bx > t:
                    free.append((t, min(bx, b)))
                t = max(t, by)
            if t < b:
                free.append((t, b))
            free = [(x, y) for x, y in free if (y - x).total_seconds() >= minutes * 60]
            if free:
                rng = ", ".join(f"{hm(x)}–{hm(y)}".replace(" AM–", "–").replace(" PM–", "–")
                                if x.strftime("%p") == y.strftime("%p") else f"{hm(x)}–{hm(y)}" for x, y in free)
                lines.append(f"{day:%a, %b %-d}: {rng}")
        day += timedelta(days=1)
    return "\n".join(lines)


def _b36(n: int) -> str:
    chars = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    n = int(n)
    while True:
        n, r = divmod(n, 36)
        out = chars[r] + out
        if not n:
            return out


def is_request(subject: str, body: str) -> bool:
    return "YK-BOOK v1" in (body or "") or "YK-POLL v1" in (body or "")


def tally(ln: dict) -> list[dict]:
    """Each time someone could make, best first: how many, and who."""
    count: dict[int, list[str]] = {}
    for r in (ln.get("replies") or {}).values():
        for at in r["at"]:
            count.setdefault(at, []).append(r["who"])
    return [{"at": at, "n": len(who), "who": who} for at, who in sorted(count.items(), key=lambda x: (-len(x[1]), x[0]))]


def handle_poll(sender: str, body: str, busy=None) -> dict:
    """Someone's times from a group link. Kept (one reply per person, the latest), then the best times so far."""
    m = POLL.search(body or "")
    if not m:
        return {"ok": False, "why": "Not a reply to a group link"}
    k, d = m.group(1), int(m.group(2))
    links = _load()
    ln = links.get(k)
    if not ln or not ln.get("group"):
        return {"ok": False, "why": "That link isn't one of yours"}
    if d != ln["minutes"]:
        return {"ok": False, "why": "The length doesn't match the link"}
    s0 = int(ln["from"]) // 60
    try:
        offs = {int(x, 36) for x in m.group(3).split(".") if x}
    except ValueError:
        return {"ok": False, "why": "The times couldn't be read"}
    ats = sorted(t for t in ((s0 + o) * 60 for o in offs) if ln["from"] <= t and t + d * 60 <= ln["to"] + 60)[:400]
    if not ats:
        return {"ok": False, "why": "No times inside the link"}
    who = m.group(4) or re.sub(r"\s*<.*", "", sender or "").strip('" ')
    who = re.sub(r"[^\w .,'()&@+-]", "", who, flags=re.U).strip()[:60] or "Someone"
    addr, tel = _reach(sender, body)
    replies = ln.setdefault("replies", {})
    key = addr or who.lower()
    if key not in replies and len(replies) >= MAX_PEOPLE:
        return {"ok": False, "why": "This link has enough replies"}
    taken = (busy or _busy)(datetime.fromtimestamp(ats[0]), datetime.fromtimestamp(ats[-1] + d * 60))
    ats = [t for t in ats if not any(a < t + d * 60 and b > t for a, b in taken)]   # you got busy since: not offered
    replies[key] = {"who": who, "email": addr or "", "at": ats, "when": time.time(), **({"tel": tel} if tel else {})}
    _save(links)
    best = tally(ln)[:3]
    title = ln.get("title") or "your group"
    if best:
        b = best[0]
        line = f"{datetime.fromtimestamp(b['at']):%a %b %-d, %-I:%M %p}".replace(":00 ", " ")
        why = f"{who} replied to {title}. Best so far: {line}, {b['n']} of {len(replies)}."
    else:
        why = f"{who} replied to {title}, but none of their times are free for you now."
    return {"ok": True, "poll": True, "who": who, "title": title, "people": len(replies), "best": best, "why": why,
            "emails": [r["email"] for r in replies.values() if r.get("email")], "minutes": d, "k": k}


def handle(sender: str, body: str, add=None, busy=None) -> dict:
    """A booking request from your mail. Returns {"ok": bool, "why": short text, ...}. Adds the event when ok."""
    if POLL.search(body or ""):                        # a group link: someone's times, tallied (nothing is booked)
        return handle_poll(sender, body, busy)
    m = LINE.search(body or "")
    if not m:
        return {"ok": False, "why": "Not a booking"}
    k, at, d = m.group(1), int(m.group(2)), int(m.group(3))
    who = m.group(4) or re.sub(r"\s*<.*", "", sender or "").strip('" ')
    who = re.sub(r"[^\w .,'()&@+-]", "", who, flags=re.U).strip()[:60] or "Someone"
    links = _load()
    ln = links.get(k)
    if not ln:
        return {"ok": False, "why": "That link isn't one of yours"}
    if d != ln["minutes"]:
        return {"ok": False, "why": "The length doesn't match the link"}
    if not (ln["from"] <= at and at + d * 60 <= ln["to"] + 60) or at < time.time() - 3600:
        return {"ok": False, "why": "That time is outside the link"}
    if len(ln["booked"]) >= max(MAX_BOOKINGS, round((ln["to"] - ln["from"]) / 86400 / 7)):   # a year's link: more
        return {"ok": False, "why": "This link has been used enough times"}
    if any(b["at"] == at for b in ln["booked"]):
        return {"ok": False, "why": "Already booked", "dup": True}
    s, e = datetime.fromtimestamp(at), datetime.fromtimestamp(at + d * 60)
    taken = (busy or _busy)(s - timedelta(minutes=1), e + timedelta(minutes=1))
    if any(a < at + d * 60 and b > at for a, b in taken):
        return {"ok": False, "why": f"{who} asked for {s:%a %b %-d, %-I:%M %p}, but you're busy then", "clash": True,
                "who": who, "start": s.isoformat(timespec="minutes")}
    addr, tel = _reach(sender, body)
    notes = f"Booked through your free-times link by {who}" + (f" ({tel or addr})" if tel or addr else "") + "."
    where = _where(ln)
    if where:
        notes += f"\n{where}"
    loc = ln.get("url") or ln.get("location") or ""
    (add or _add)(f"Meet with {who}", s.isoformat(timespec="minutes"), e.isoformat(timespec="minutes"), notes,
                  **({"location": loc} if loc else {}))
    ln["booked"].append({"at": at, "who": who, "when": time.time(),
                         **({"invite": {"to": [] if tel else [addr], **({"tel": [tel]} if tel else {}), "state": "waiting"}}
                            if addr or tel else {})})
    _save(links)
    return {"ok": True, "who": who, "start": s.isoformat(timespec="minutes"),
            "why": f"{who} booked {s:%a %b %-d, %-I:%M %p}. It's on your calendar."}


def groups() -> list[dict]:
    """Your group links still open: who replied, and the best times so far (for the Calendar page)."""
    out = []
    for k, ln in _load().items():
        if not ln.get("group") or ln.get("to", 0) < time.time():
            continue
        out.append({"k": k, "title": ln.get("title") or "Group", "minutes": ln["minutes"], "made": ln.get("made", 0),
                    "people": [{"who": r["who"], "email": r.get("email", "")} for r in (ln.get("replies") or {}).values()],
                    "best": [{"start": datetime.fromtimestamp(b["at"]).isoformat(timespec="minutes"), "n": b["n"], "who": b["who"]}
                             for b in tally(ln)[:3]]})
    return sorted(out, key=lambda g: -g["made"])


def _add(title: str, start: str, end: str, notes: str, location: str = "") -> None:
    from . import apple
    apple.add_event(title, start, end, location=location, notes=notes, calendar=str(switches.get("cal_main") or ""))


def _where(ln: dict) -> str:
    from . import invites
    return invites.where_line(ln.get("place", ""), ln.get("location", ""), ln.get("url", "")) if ln.get("place") else ""


def book_group(k: str, at: int, add=None) -> dict:
    """You picked the time for a group link: on your calendar, and the invite to everyone waits for your OK."""
    links = _load()
    ln = links.get(k)
    if not ln or not ln.get("group"):
        raise ValueError("That group link isn't there any more.")
    if not any(b["at"] == at for b in tally(ln)):
        raise ValueError("Pick one of the times people chose.")
    d = ln["minutes"]
    s, e = datetime.fromtimestamp(at), datetime.fromtimestamp(at + d * 60)
    rs = (ln.get("replies") or {}).values()
    to = sorted({r["email"] for r in rs if r.get("email") and not r.get("tel")})
    tels = sorted({r["tel"] for r in rs if r.get("tel")})             # they asked for a text
    who = [r["who"] for r in (ln.get("replies") or {}).values()]
    title = ln.get("title") or "Group meeting"
    notes = "\n".join(x for x in (f"With {', '.join(who)}." if who else "", _where(ln)) if x)
    loc = ln.get("url") or ln.get("location") or ""
    (add or _add)(title, s.isoformat(timespec="minutes"), e.isoformat(timespec="minutes"), notes, **({"location": loc} if loc else {}))
    ln["final"] = {"at": at, "when": time.time(), **({"invite": {"to": to, **({"tel": tels} if tels else {}), "state": "waiting"}} if to or tels else {})}
    _save(links)
    return {"ok": True, "start": s.isoformat(timespec="minutes"), "people": len(who), "invite": bool(to or tels)}


def waiting_invites() -> list[dict]:
    """Bookings whose invite hasn't been offered yet: [{k, at, minutes, title, who, to, place, location, url, email}]."""
    out = []
    for k, ln in _load().items():
        rows = [(b, b.get("who", "")) for b in ln.get("booked", [])] + ([(ln["final"], "")] if ln.get("final") else [])
        for b, who in rows:
            inv = b.get("invite") or {}
            if inv.get("state") == "waiting" and (inv.get("to") or inv.get("tel")):
                out.append({"k": k, "at": b["at"], "minutes": ln["minutes"], "who": who, "to": inv.get("to") or [], "tel": inv.get("tel") or [],
                            "title": ln.get("title") or (f"Meet with {who}" if who else "Meeting"), "group": bool(ln.get("group")),
                            "place": ln.get("place", ""), "location": ln.get("location", ""), "url": ln.get("url", ""),
                            "email": ln.get("email", "")})
    return out


def invite_offered(k: str, at: int) -> None:
    links = _load()
    ln = links.get(k) or {}
    for b in ln.get("booked", []) + ([ln["final"]] if ln.get("final") else []):
        if b.get("at") == at and b.get("invite"):
            b["invite"]["state"] = "offered"
    _save(links)


def invite_card(w: dict, you: str, organizer: str) -> dict:
    """The invite email, ready for your OK: who, when, where, and the calendar file attached."""
    from . import invites
    s = datetime.fromtimestamp(w["at"])
    e = s + timedelta(minutes=w["minutes"])
    title = w["title"] if w["group"] else (f"{you.split(' ')[0]} and {w['who']}" if you and w["who"] else w["title"])
    subject, body = invites.email_text(title, s.isoformat(timespec="minutes"), e.isoformat(timespec="minutes"),
                                       w["place"], w["location"], w["url"], you)
    cal = invites.ics(title, s.isoformat(timespec="minutes"), e.isoformat(timespec="minutes"), organizer or w["email"],
                      w["to"], you, w["location"], w["url"], uid=f"{w['k']}-{w['at']}@yolkee")
    return {"to": w["to"], "subject": subject, "body": body, "ics": cal, "attach": ["invite.ics"]}


def text_card(w: dict, tel: str, you: str) -> dict:
    """For someone who asked for a text: when and where, in a few words, ready for your OK."""
    from . import invites
    s = datetime.fromtimestamp(w["at"])
    when = f"{s:%a %b %-d, %-I:%M %p}".replace(":00 ", " ")
    where = invites.where_line(w["place"], w["location"], w["url"]) if w["place"] else ""
    hi = f"Hi {w['who'].split(' ')[0]}, " if w["who"] else "Hi, "
    what = f"{w['title']} is" if w["group"] else "we're"
    text = f"{hi}{what} on for {when} ({w['minutes']} min).{' ' + where + '.' if where else ''} See you then!{' ' + you.split(' ')[0] if you else ''}"
    return {"to": tel, "name": w["who"] or tel, "text": text}


async def invite_loop(core, notify) -> None:
    """A booking came in (or you picked a group's time): one card to send the invite, and a nudge to tap it."""
    import asyncio
    from . import brief
    await asyncio.sleep(40)
    while True:
        try:
            for w in await asyncio.to_thread(waiting_invites):
                you = brief.you_name(core.identity) or ""
                when = f"{datetime.fromtimestamp(w['at']):%a %b %-d, %-I:%M %p}".replace(":00 ", " ")
                what = f"{w['who']} booked {when}" if w["who"] else f"{w['title']}: {when}"
                tid = core.system_task(f"Send the invite: {w['title']}", "Calendar", f"{what}. The invite is ready for your OK.")
                if w["to"]:
                    core.db.create_approval(tid, "send_email", invite_card(w, you, w["email"]))
                for tel in w["tel"]:                      # they'd rather get a text
                    core.db.create_approval(tid, "send_message", text_card(w, tel, you))
                invite_offered(w["k"], w["at"])
                await notify(what, "It's on your calendar. Send the invite? One tap.", "/#/chat", f"ask-inv-{w['k']}-{w['at']}")
        except Exception as ex:
            import logging
            logging.getLogger("yolkee.booking").warning("invites: %s", ex)
        await asyncio.sleep(30)


def my_links() -> dict:
    """Your own meeting links, guessed from your calendar: the Zoom / Meet / Teams link that comes up most in the last
    two months (a personal meeting room repeats; one-off meetings don't). {"zoom": url, ...}; you confirm it once."""
    from . import apple, links
    now = datetime.now()
    count: dict[str, dict[str, int]] = {}
    try:
        evs = apple.list_events((now - timedelta(days=56)).isoformat(timespec="minutes"), now.isoformat(timespec="minutes"), limit=2000)
    except Exception:
        return {}
    kinds = {"Zoom": "zoom", "Google Meet": "meet", "Teams": "teams"}
    for e in evs:
        j = links.join(e.get("location", ""), e.get("notes", ""))
        k = kinds.get((j or {}).get("app", ""))
        if k and not j.get("register"):
            url = j["url"].split("#")[0]
            count.setdefault(k, {})[url] = count.setdefault(k, {}).get(url, 0) + 1
    return {k: max(v.items(), key=lambda x: x[1])[0] for k, v in count.items() if max(v.values()) >= 3}

