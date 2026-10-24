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
    assert [int(x, 36) for x in d["b"].split(",")] == [120, 180]          # 10–11 AM, as minutes from 8 AM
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
