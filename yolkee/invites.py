"""Calendar invites: the standard file (.ics, METHOD:REQUEST) every calendar understands. Gmail, Outlook and Apple
Mail show it as an invitation with Yes / No / Maybe, and a yes puts it on the guest's calendar, with the place
and the meeting link. Yolkee attaches it to the invite email, which still waits for your OK like any email.
"""
from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone

PLACES = {"zoom": "Zoom", "meet": "Google Meet", "teams": "Microsoft Teams", "video": "Video call", "phone": "Phone call",
          "in_person": "In person"}
VIDEO = {"zoom": r"zoom\.us/", "meet": r"meet\.google\.com/", "teams": r"teams\.(microsoft|live)\.com/"}


def check_link(kind: str, url: str) -> str:
    """Your meeting link for that app, or ValueError. Only an https link of that app (no look-alikes)."""
    url = (url or "").strip()
    if not url:
        return ""
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url                             # "zoom.us/j/123" as typed
    m = re.match(r"https://([a-z0-9.-]+\.)?(zoom\.us|meet\.google\.com|teams\.microsoft\.com|teams\.live\.com)/\S+$", url, re.I)
    if not m or (kind in VIDEO and not re.search(VIDEO[kind], url, re.I)):
        raise ValueError(f"That isn't a {PLACES.get(kind, 'meeting')} link.")
    return url[:300]


def where_line(kind: str, place: str = "", url: str = "") -> str:
    """'Zoom: https://…', 'In person: Room 4-231', 'Phone call'."""
    name = PLACES.get(kind, "")
    if kind == "in_person":
        return f"In person: {place}" if place else "In person"
    if url:
        return f"{name or 'Video call'}: {url}"
    return name


def _esc(s: str) -> str:
    return re.sub(r"([,;\\])", r"\\\1", str(s or "")).replace("\r", "").replace("\n", "\\n")


def _fold(line: str) -> str:
    out, b = [], line.encode()
    while len(b) > 74:
        cut = 74
        while cut and (b[cut] & 0xC0) == 0x80:           # never split a letter in two
            cut -= 1
        out.append(b[:cut].decode())
        b = b" " + b[cut:]
    out.append(b.decode())
    return "\r\n".join(out)


def _utc(iso: str) -> str:
    d = datetime.fromisoformat(iso)
    d = d.astimezone(timezone.utc) if d.tzinfo else d.astimezone().astimezone(timezone.utc)
    return d.strftime("%Y%m%dT%H%M%SZ")


def ics(title: str, start: str, end: str, organizer: str, attendees: list[str], name: str = "", place: str = "",
        url: str = "", notes: str = "", uid: str = "") -> str:
    """The invite file. start/end in your time (ISO); attendees are email addresses."""
    uid = uid or f"{secrets.token_hex(8)}@yolkee"
    loc = url or place
    desc = "\n\n".join(x for x in (notes, f"Join: {url}" if url else "") if x)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Yolkee//Invites//EN", "METHOD:REQUEST", "CALSCALE:GREGORIAN",
             "BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
             f"DTSTART:{_utc(start)}", f"DTEND:{_utc(end)}", f"SUMMARY:{_esc(title)}",
             f"ORGANIZER;CN={_esc(name or organizer)}:mailto:{organizer}"]
    lines += [f"ATTENDEE;ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:{a}" for a in attendees if "@" in a]
    if loc:
        lines.append(f"LOCATION:{_esc(loc)}")
    if url:
        lines.append(f"URL:{url}")
    if desc:
        lines.append(f"DESCRIPTION:{_esc(desc)}")
    lines += ["STATUS:CONFIRMED", "SEQUENCE:0", "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(_fold(x) for x in lines) + "\r\n"


def email_text(title: str, start: str, end: str, kind: str, place: str, url: str, you: str) -> tuple[str, str]:
    """(subject, body) of the invite email."""
    s, e = datetime.fromisoformat(start), datetime.fromisoformat(end)
    when = f"{s:%A, %B} {s.day}, {s:%-I:%M %p} – {e:%-I:%M %p}".replace(":00 ", " ")
    where = where_line(kind, place, url)
    body = (f"Hi,\n\n{title} is on for {when}." + (f"\n{where}" if where else "") +
            "\n\nThe invite is attached: open it to add it to your calendar.\n\n" + (f"See you then,\n{you}" if you else "See you then."))
    return f"Invitation: {title} · {s:%a %b} {s.day}, {s:%-I:%M %p}".replace(":00 ", " "), body
