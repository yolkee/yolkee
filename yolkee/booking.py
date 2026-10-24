"""Share your free times: a link anyone can open, like when-to-meet, without opening your Mac to the internet.

The link points to a small static page (hosted with the open-source project). Everything the page needs is packed
into the part of the link after "#", which browsers never send to any server: your first name, the address to
reply to, and when you're busy, as plain time blocks with no titles, places or people. The guest picks a free
time, types their name and taps Send; their email app sends you a short request. Yolkee recognises it in your mail,
checks the time is still free and puts it on your calendar, then lets you know.

Safety: the request is just an email, so it is checked strictly. It must carry the code of a link you made (each
link has its own code and expires), the time must be inside that link's window, still free, and a link takes at
most a few bookings. Yolkee only ever adds an event from it; it never deletes or changes anything, and never
replies on its own.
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

BOOK_PAGE = ""   # where the static page (docs/book) is hosted, e.g. https://you.github.io/yolkee/book/ ; set book_page
MAX_BOOKINGS = 5
LINE = re.compile(r"YK-BOOK v1 k=([A-Za-z0-9_-]{8,32}) at=(\d{10}) d=(\d{2,3})(?: name=([^\r\n]{1,160}))?")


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
    out = []
    for e in apple.list_events(start.isoformat(timespec="minutes"), end.isoformat(timespec="minutes")):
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


def make_link(name: str, email: str, minutes: int = 30, days: int = 7, hours: tuple[int, int] = (9, 18),
              weekends: bool = False, tz: str = "", now: datetime | None = None) -> dict:
    """A new link. Your busy times go into the link itself, as of now."""
    if minutes not in (15, 30, 45, 60, 90):
        raise ValueError("Pick 15, 30, 45, 60 or 90 minutes.")
    if days not in (7, 14):
        raise ValueError("Pick one or two weeks.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""):
        raise ValueError("Add the email address people should reply to.")
    now = now or datetime.now()
    start = now.replace(minute=0, second=0, microsecond=0)
    end = (start + timedelta(days=days)).replace(hour=23, minute=59)
    busy = _busy(start, end)
    k = secrets.token_urlsafe(9)
    s0 = int(start.timestamp()) // 60
    flat = []
    for a, b in busy:                                      # minutes from the start, as small numbers
        flat += [max(0, a // 60 - s0), max(0, b // 60 - s0)]
    data = {"v": 1, "k": k, "n": (name or "").strip()[:40], "e": email, "m": minutes, "s": s0,
            "x": int(end.timestamp()) // 60 - s0, "h": list(hours), "w": 1 if weekends else 0, "tz": tz,
            "b": ",".join(_b36(x) for x in flat)}
    blob = base64.urlsafe_b64encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)).decode().rstrip("=")
    links = _load()
    cut = time.time() - 60 * 86400
    links = {kk: v for kk, v in links.items() if v.get("made", 0) > cut}
    links[k] = {"made": time.time(), "from": start.timestamp(), "to": end.timestamp(), "minutes": minutes,
                "booked": [], "name": data["n"]}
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
    return "YK-BOOK v1" in (body or "")


def handle(sender: str, body: str, add=None, busy=None) -> dict:
    """A booking request from your mail. Returns {"ok": bool, "why": short text, ...}. Adds the event when ok."""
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
    if len(ln["booked"]) >= MAX_BOOKINGS:
        return {"ok": False, "why": "This link has been used enough times"}
    if any(b["at"] == at for b in ln["booked"]):
        return {"ok": False, "why": "Already booked", "dup": True}
    s, e = datetime.fromtimestamp(at), datetime.fromtimestamp(at + d * 60)
    taken = (busy or _busy)(s - timedelta(minutes=1), e + timedelta(minutes=1))
    if any(a < at + d * 60 and b > at for a, b in taken):
        return {"ok": False, "why": f"{who} asked for {s:%a %b %-d, %-I:%M %p}, but you're busy then", "clash": True,
                "who": who, "start": s.isoformat(timespec="minutes")}
    addr = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", sender or "")
    notes = f"Booked through your free-times link by {who}" + (f" ({addr.group(0)})" if addr else "") + "."
    (add or _add)(f"Meet with {who}", s.isoformat(timespec="minutes"), e.isoformat(timespec="minutes"), notes)
    ln["booked"].append({"at": at, "who": who, "when": time.time()})
    _save(links)
    return {"ok": True, "who": who, "start": s.isoformat(timespec="minutes"),
            "why": f"{who} booked {s:%a %b %-d, %-I:%M %p}. It's on your calendar."}


def _add(title: str, start: str, end: str, notes: str) -> None:
    from . import apple
    apple.add_event(title, start, end, notes=notes, calendar=str(switches.get("cal_main") or ""))
