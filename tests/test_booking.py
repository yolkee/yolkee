"""Share my free times: the link carries only busy blocks; a request by email lands on the calendar, checked strictly."""
import base64
import json
import sys
import time
import zlib
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import booking, switches  # noqa: E402


def make_booking(tmp_path, monkeypatch, busy):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(booking, "_busy", lambda a, b: busy)
    monkeypatch.setattr(booking, "page_url", lambda: "https://example.org/book/")


def unpack(url):
    blob = url.split("#", 1)[1]
    return json.loads(zlib.decompress(base64.urlsafe_b64decode(blob + "=" * (-len(blob) % 4))))


def test_link_has_only_busy_blocks(tmp_path, monkeypatch):
    now = datetime(2026, 10, 19, 8, 0)
    b0 = int(datetime(2026, 10, 19, 10, 0).timestamp())
    make_booking(tmp_path, monkeypatch, [(b0, b0 + 3600)])
    out = booking.make_link("Sam", "sam@example.org", 30, 7, (9, 18), False, "America/New_York", now=now)
    d = unpack(out["url"])
    assert d["n"] == "Sam" and d["e"] == "sam@example.org" and d["m"] == 30 and d["h"] == [9, 18]
    assert d["q"] == "0c"                                                   # 10–11 AM: half hours 4 and 5 from 8 AM
    assert "title" not in json.dumps(d) and out["url"].startswith(booking.page_url())
    try:
        booking.make_link("Sam", "not-an-email", now=now)
        raise AssertionError
    except ValueError:
        pass


def test_requests_are_checked(tmp_path, monkeypatch):
    make_booking(tmp_path, monkeypatch, [])
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    k = booking.make_link("Sam", "sam@example.org", 30, 7, now=now)["code"]
    added = []
    add = lambda *a: added.append(a)
    at = int((now + timedelta(days=1)).replace(hour=14).timestamp())
    line = lambda kk=k, t=at, d=30, n="Alex Kim": f"Hi\n\nYK-BOOK v1 k={kk} at={t} d={d} name={n}\n"
    free = lambda a, b: []
    r = booking.handle("Alex <alex@example.org>", line(), add, free)
    assert r["ok"] and added[0][0] == "Meet with Alex Kim" and "alex@example.org" in added[0][3]
    assert booking.handle("x", line(), add, free).get("dup")                       # once only
    assert not booking.handle("x", line(kk="WRONGCODE123"), add, free)["ok"]          # not your link
    assert not booking.handle("x", line(d=60), add, free)["ok"]                       # length doesn't match
    assert not booking.handle("x", line(t=at + 30 * 86400), add, free)["ok"]          # outside the window
    t2 = at + 3600
    busy = lambda a, b: [(t2 - 600, t2 + 600)]
    r = booking.handle("x", line(t=t2), add, busy)
    assert not r["ok"] and r["clash"] and len(added) == 1                             # you're busy now: not added
    r = booking.handle("Pat <p@example.org>", f"YK-BOOK v1 k={k} at={t2 + 7200} d=30", add, free)
    assert r["ok"] and r["who"] == "Pat"                                              # no name: the sender's
    n = 0
    for i in range(10):
        n += booking.handle("x", line(t=at + 86400 + i * 1800), add, free)["ok"]
    assert len(added) == booking.MAX_BOOKINGS                                         # a link takes only a few
    assert not booking.handle("x", "Please add YK-BOOK to my calendar", add, free)["ok"]


def test_without_a_page_the_times_go_as_text(tmp_path, monkeypatch):
    b0 = int(datetime(2026, 10, 19, 10, 0).timestamp())
    make_booking(tmp_path, monkeypatch, [(b0, b0 + 3 * 3600)])
    monkeypatch.setattr(booking, "page_url", lambda: "")
    out = booking.make_link("Sam", "sam@example.org", 30, 7, (9, 18), False, now=datetime(2026, 10, 16, 8, 20))
    assert out["url"] == "" and "Mon, Oct 19: 9–10 AM, 1–6 PM" in out["text"] and "Sat" not in out["text"]


def test_a_group_link_tallies_everyones_times(tmp_path, monkeypatch):
    now = datetime.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
    now = now.replace(hour=8)
    make_booking(tmp_path, monkeypatch, [])
    out = booking.make_link("Alex", "alex@example.org", 60, 7, (9, 18), True, "", now=now, group=True, title="Book club")
    d = unpack(out["url"])
    assert d["g"] == 1 and d["t"] == "Book club" and "busy" not in json.dumps(d)
    s0 = d["s"]
    tue2, wed10 = int((now + timedelta(hours=6)).timestamp()), int((now + timedelta(days=1, hours=2)).timestamp())
    off = lambda t: _b36(t // 60 - s0)

    def reply(who, addr, *ts):
        line = f"YK-POLL v1 k={d['k']} d=60 at={'.'.join(off(t) for t in ts)} name={who}"
        return booking.handle(f"{who} <{addr}>", "These times work.\n" + line)
    r = reply("Sam", "sam@example.org", tue2, wed10)
    assert r["ok"] and r["poll"] and r["people"] == 1 and "Book club" in r["why"]
    r = reply("Mia", "mia@example.org", tue2)
    assert r["best"][0]["at"] == tue2 and r["best"][0]["n"] == 2 and set(r["best"][0]["who"]) == {"Sam", "Mia"}
    r = reply("Sam", "sam@example.org", wed10)                       # Sam changed their mind: the latest counts
    assert r["people"] == 2 and r["best"][0]["n"] == 1
    g = booking.groups()[0]
    assert g["title"] == "Book club" and {p["email"] for p in g["people"]} == {"sam@example.org", "mia@example.org"}
    assert not booking.handle("X <x@example.org>", "YK-POLL v1 k=notmine12 d=60 at=a name=X")["ok"]
    monkeypatch.setattr(booking, "_busy", lambda a, b: [(tue2, tue2 + 3600)])           # you got busy at that time
    r = reply("Leo", "leo@example.org", tue2, wed10)                                    # so Leo's Tuesday isn't kept
    assert r["best"][0]["at"] == wed10 and set(r["best"][0]["who"]) == {"Sam", "Leo"}


def _b36(n):
    return booking._b36(n)


def test_a_link_can_cover_a_whole_year(tmp_path, monkeypatch):
    now = datetime(2026, 10, 19, 8, 0)
    make_booking(tmp_path, monkeypatch, [])
    out = booking.make_link("Sam", "sam@example.org", 30, 365, (9, 18), False, "", now=now)
    d = unpack(out["url"])
    assert d["x"] >= 364 * 24 * 60 and out["until"].startswith("2027-10")
    try:
        booking.make_link("Sam", "sam@example.org", 30, 90, now=now, group=True)     # a group: a month at most
        raise AssertionError
    except ValueError as e:
        assert "month" in str(e)


def test_a_year_link_reads_the_calendar_in_parts(monkeypatch):
    """Calendar answers two months at a time; a link for a year asks it several times and gets every busy time."""
    from yolkee import apple
    asked = []

    def list_events(a, b, query="", limit=300):
        s, e = datetime.fromisoformat(a), datetime.fromisoformat(b)
        if (e - s).days > 62:
            raise apple.AppleError("Ask for two months or less at a time.")
        asked.append(a)
        mid = (s + (e - s) / 2).replace(second=0, microsecond=0)
        return [{"start": mid.isoformat(timespec="minutes"), "end": (mid + timedelta(hours=1)).isoformat(timespec="minutes"),
                 "all_day": False, "calendar": "Work"}]
    monkeypatch.setattr(apple, "list_events", list_events)
    start = datetime(2026, 1, 5, 9, 0)
    busy = booking._busy(start, start + timedelta(days=365))
    assert len(asked) == 7 and len(busy) == 7


def test_a_year_link_stays_short(tmp_path, monkeypatch):
    """Busy every weekday, evenings too, for a year: the link holds only the hours it offers, as half hours."""
    now = datetime(2026, 10, 19, 8, 0)
    busy = []
    for d in range(365):
        day = now + timedelta(days=d)
        for h in (10, 14, 20):                                             # 8 PM is outside 9–6: not in the link
            a = int(day.replace(hour=h, minute=15).timestamp())
            busy.append((a, a + 2700))
    make_booking(tmp_path, monkeypatch, busy)
    out = booking.make_link("Sam", "sam@example.org", 30, 365, (9, 18), False, "America/New_York", now=now)
    d = unpack(out["url"])
    q = d["q"]
    bit = lambda i: int(q[i // 4], 16) >> (3 - i % 4) & 1 if i // 4 < len(q) else 0
    assert [bit(i) for i in range(4, 8)] == [1, 1, 0, 0]                   # 10:15–11:00 → 10:00 and 10:30
    assert bit(24) == 0 and bit(48 * 5 + 4) == 0                           # 8 PM, and Saturday: never in the link
    assert len(out["url"]) < 1500
