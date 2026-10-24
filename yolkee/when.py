"""Dates and times for tools, checked by code instead of trusted to the model.

Every tool that takes a time gets it here first. A model may write "2026-10-21 14:00", "2026-10-21T14:00:00Z" or
"2026-10-21"; the tool always receives local ISO ("2026-10-21T14:00" or "2026-10-21"). Anything else is refused
with a fix the model can act on, so a small model can't put an event on the wrong day by guessing a format.
"""
from __future__ import annotations

import re
from datetime import date, datetime

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class BadTime(ValueError):
    pass


def now_line() -> str:
    n = datetime.now().astimezone()
    return f"{n.strftime('%A %Y-%m-%d %H:%M')} ({n.tzname()})"


def local(value, kind: str = "datetime") -> str:
    """kind 'date' → YYYY-MM-DD; 'datetime' → YYYY-MM-DDTHH:MM local (a plain date is kept as a date)."""
    s = str(value or "").strip()
    if not s:
        return ""
    if _DATE.match(s):
        try:
            date.fromisoformat(s)
        except ValueError:
            raise BadTime(f"{s} is not a real date.") from None
        return s
    if kind == "date":
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            raise BadTime(f"'{s}' is not a date. Use YYYY-MM-DD (today is {now_line()}).") from None
    try:
        dt = datetime.fromisoformat(s.replace(" ", "T", 1).replace("Z", "+00:00"))
    except ValueError:
        raise BadTime(f"'{s}' is not a time Yolkee can read. Use local ISO like 2026-10-21T14:00 "
                      f"(now is {now_line()}).") from None
    if dt.tzinfo is not None:                       # a time with a zone: the same moment on this Mac's clock
        dt = dt.astimezone().replace(tzinfo=None)
    return dt.strftime("%Y-%m-%dT%H:%M")
