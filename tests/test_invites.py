"""Where you meet, and the invite back: the link says Zoom or in person (never your meeting link); a booking goes
on your calendar with the place, and the invite (a calendar file every calendar understands) waits for your OK."""
import asyncio
import base64
import json
import zlib
from datetime import datetime, timedelta

import pytest

from yolkee import booking, mailer, switches


def _home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(booking, "_busy", lambda a, b: [])
    monkeypatch.setattr(booking, "page_url", lambda: "https://example.org/book/")


def unpack(url):
    blob = url.split("#", 1)[1]
    return json.loads(zlib.decompress(base64.urlsafe_b64decode(blob + "=" * (-len(blob) % 4))))


def test_the_link_says_where_but_never_carries_your_meeting_link(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    out = booking.make_link("Sam", "sam@example.org", 30, 7, place="zoom", meet_url="https://zoom.us/j/5550001234")
    d = unpack(out["url"])
    assert d["p"] == "zoom" and "zoom.us" not in json.dumps(d)
    assert booking._load()[out["code"]]["url"] == "https://zoom.us/j/5550001234"
    d = unpack(booking.make_link("Sam", "sam@example.org", 30, 7, place="in_person", location="Room 4-231")["url"])
    assert d["p"] == "in_person" and d["l"] == "Room 4-231"
    for bad in ("https://zoom.us.evil.example/j/1", "http://zoom.us/j/1", "https://meet.google.com/abc-defg-hij"):
        with pytest.raises(ValueError):
            booking.make_link("Sam", "sam@example.org", 30, 7, place="zoom", meet_url=bad)
    with pytest.raises(ValueError):
        booking.make_link("Sam", "sam@example.org", 30, 7, place="moon")


def test_a_booking_gets_the_place_and_an_invite_waiting(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    k = booking.make_link("Sam", "sam@example.org", 30, 7, now=now, place="zoom", meet_url="https://zoom.us/j/5550001234")["code"]
    at = int((now + timedelta(days=1)).replace(hour=14).timestamp())
    added = []
    add = lambda *a, **kw: added.append((a, kw))
    r = booking.handle("Alex Kim <alex@example.org>", f"YK-BOOK v1 k={k} at={at} d=30 name=Alex Kim\n", add, lambda a, b: [])
    assert r["ok"] and added[0][1]["location"] == "https://zoom.us/j/5550001234" and "Zoom: https://zoom.us/j/5550001234" in added[0][0][3]
    w = booking.waiting_invites()
    assert len(w) == 1 and w[0]["to"] == ["alex@example.org"] and w[0]["who"] == "Alex Kim"
    card = booking.invite_card(w[0], "Sam Lee", "sam@example.org")
    assert card["to"] == ["alex@example.org"] and card["subject"].startswith("Invitation: Sam and Alex Kim")
    assert "Zoom: https://zoom.us/j/5550001234" in card["body"]
    cal = card["ics"].replace("\r\n ", "")                                     # long lines are folded, as the standard says
    assert "METHOD:REQUEST" in cal and "ATTENDEE;ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:alex@example.org" in cal
    assert "ORGANIZER;CN=Sam Lee:mailto:sam@example.org" in cal and "LOCATION:https://zoom.us/j/5550001234" in cal
    assert all(len(x.encode()) <= 75 for x in card["ics"].split("\r\n"))
    booking.invite_offered(k, at)
    assert booking.waiting_invites() == []                                        # one card, never two


def test_a_group_time_is_booked_and_everyone_is_invited(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    out = booking.make_link("Sam", "sam@example.org", 60, 7, now=now, group=True, title="Lab meeting", place="in_person", location="Room 4-231")
    k, s0 = out["code"], int(now.timestamp()) // 60
    at = int((now + timedelta(days=1)).replace(hour=10).timestamp())
    b36 = lambda n: "0" if not n else (b36(n // 36).lstrip("0") + "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36])
    for who, mail in (("Mia", "mia@example.org"), ("Dan", "dan@example.org")):
        booking.handle_poll(f"{who} <{mail}>", f"YK-POLL v1 k={k} d=60 at={b36(at // 60 - s0)} name={who}\n", busy=lambda a, b: [])
    added = []
    r = booking.book_group(k, at, add=lambda *a, **kw: added.append((a, kw)))
    assert r["ok"] and r["invite"] and added[0][0][0] == "Lab meeting" and added[0][1]["location"] == "Room 4-231"
    w = booking.waiting_invites()
    assert len(w) == 1 and w[0]["to"] == ["dan@example.org", "mia@example.org"] and w[0]["group"]
    card = booking.invite_card(w[0], "Sam Lee", "sam@example.org")
    assert card["subject"].startswith("Invitation: Lab meeting") and "In person: Room 4-231" in card["body"]
    with pytest.raises(ValueError):
        booking.book_group(k, at + 7200)                                          # not a time anyone chose


def test_the_invite_is_attached_when_you_say_send(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "_osa", lambda script, *a, **k: sent.append(a) or "ok")
    f = tmp_path / "invite.ics"
    f.write_text("BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n")
    mailer.send_email(["alex@example.org"], "Invitation", "Hi", attach=[str(f), str(tmp_path / "missing.ics")])
    assert sent[0][-1] == str(f)                                                  # only files that are there
    assert "make new attachment" in mailer._SEND


def test_your_meeting_link_is_found_in_your_calendar(monkeypatch):
    from yolkee import apple
    ev = lambda loc: {"location": loc, "notes": ""}
    monkeypatch.setattr(apple, "list_events", lambda a, b, limit=300: [ev("https://zoom.us/j/5550001234")] * 4 +
                        [ev("https://zoom.us/j/9990001111")] + [ev("https://meet.google.com/abc-defg-hij")])
    assert booking.my_links() == {"zoom": "https://zoom.us/j/5550001234"}       # Meet came up once: not yours


def test_invite_loop_offers_one_card(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    k = booking.make_link("Sam", "sam@example.org", 30, 7, now=now, place="phone")["code"]
    at = int((now + timedelta(days=1)).replace(hour=15).timestamp())
    booking.handle("Alex <alex@example.org>", f"YK-BOOK v1 k={k} at={at} d=30 name=Alex\n", lambda *a, **kw: None, lambda a, b: [])
    made, told = [], []

    class Core:
        identity = None
        db = type("DB", (), {"create_approval": lambda s, tid, kind, p: made.append((kind, p)) or (1, "h")})()

        def system_task(self, *a):
            return 7

    async def notify(*a):
        told.append(a)
        raise asyncio.CancelledError

    async def fast(_):
        return None
    monkeypatch.setattr(asyncio, "sleep", fast)
    from yolkee import brief
    monkeypatch.setattr(brief, "you_name", lambda ident: "Sam Lee")
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(booking.invite_loop(Core(), notify))
    assert made[0][0] == "send_email" and made[0][1]["to"] == ["alex@example.org"] and "Phone call" in made[0][1]["body"]
    assert told[0][0].startswith("Alex booked") and told[0][3].startswith("ask-inv-")
    assert booking.waiting_invites() == []


def test_they_can_ask_for_a_text_instead(tmp_path, monkeypatch):
    """The booking page asks how to reach them: an email they typed wins over the one they sent from, and a phone
    number gets a text card (still waiting for your OK) instead of the email invite."""
    _home(tmp_path, monkeypatch)
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    k = booking.make_link("Sam", "sam@example.org", 30, 7, now=now, place="in_person", location="Room 4-231")["code"]
    at = int((now + timedelta(days=1)).replace(hour=11).timestamp())
    booking.handle("Alex <alex@example.org>", f"YK-BOOK v1 k={k} at={at} d=30 name=Alex\nYK-REACH v1 email=Alex.Work@Example.org\n", lambda *a, **kw: None, lambda a, b: [])
    assert booking.waiting_invites()[0]["to"] == ["alex.work@example.org"]
    at2 = at + 3600
    booking.handle("Mia <mia@example.org>", f"YK-BOOK v1 k={k} at={at2} d=30 name=Mia Chen\nYK-REACH v1 tel=+1 (555) 010-0123\n", lambda *a, **kw: None, lambda a, b: [])
    w = next(x for x in booking.waiting_invites() if x["at"] == at2)
    assert w["to"] == [] and w["tel"] == ["+15550100123"]
    card = booking.text_card(w, w["tel"][0], "Sam Lee")
    assert card["to"] == "+15550100123" and card["text"].startswith("Hi Mia, we're on for") and "In person: Room 4-231" in card["text"]
    assert booking._reach("x <x@example.org>", "YK-REACH v1 tel=call me") == ("x@example.org", "")   # not a number
