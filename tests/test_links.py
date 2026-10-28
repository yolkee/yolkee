"""The one-tap things in text: a meeting's join link (from the event or its invite email), tracking, a number to
call, an address, a code. Plain rules, no AI."""
from yolkee import links

INVITE = """Join Zoom Meeting
https://example.zoom.us/j/93812345678?pwd=abc123
Meeting ID: 938 1234 5678
Passcode: 445566
One tap mobile +16465588656,,93812345678#
Dial by your location +1 646 558 8656 US (New York)"""


def test_join_links():
    j = links.join("Room 2-110", "", INVITE)
    assert j["url"] == "https://example.zoom.us/j/93812345678?pwd=abc123" and j["app"] == "Zoom" and j["label"] == "Join Zoom"
    assert j["meeting_id"] == "938 1234 5678" and "passcode" not in j               # the link already carries it
    assert links.join("https://meet.google.com/abc-defg-hij")["app"] == "Google Meet"
    assert links.join("", "", "Click here to join https://teams.microsoft.com/l/meetup-join/19%3ameeting_x/0?context=1")["app"] == "Teams"
    assert links.join("Conference Room B") is None


def test_one_tap_things_in_an_email():
    t = (INVITE + "\nCome to 12 Elm Street, Springfield, IL 62701. Your verification code is 482913.\n"
         "Shipped with UPS: 1Z999AA10123456784. Questions? Call (617) 555-0142.")
    got = {a["kind"]: a for a in links.find(t)}
    assert got["join"]["app"] == "Zoom" and got["track"]["url"].endswith("1Z999AA10123456784")
    assert got["code"]["value"] == "482913"                                           # not the meeting's passcode
    assert got["map"]["value"] == "12 Elm Street, Springfield, IL 62701" and got["call"]["url"] == "tel:6175550142"
    assert [a["kind"] for a in links.find(INVITE)] == ["join"]                          # dial-in numbers aren't "call"


def test_the_link_from_the_invite_email(monkeypatch):
    from yolkee import mailindex
    links._from_mail.clear()
    monkeypatch.setattr(mailindex, "search", lambda q, n=10: [{"id": "5"}] if "Lab sync" in q else [])
    monkeypatch.setattr(mailindex, "read", lambda rid, n=8000: {"body": INVITE})
    evs = links.enrich([{"title": "Lab sync", "start": "2026-10-27T10:00", "attendees": ["a@x.org"]},
                        {"title": "Dentist", "start": "2026-10-27T15:00"}])
    assert evs[0]["join"]["app"] == "Zoom" and not evs[1].get("join")


ZOOM_FULL = """Abigail Reed is inviting you to a scheduled Zoom meeting.

Join Zoom Meeting
https://example.zoom.us/j/93812345678?pwd=abc123

Meeting ID: 938 1234 5678
Passcode: 445566

---

One tap mobile
+13017158592,,93812345678#,,,,*445566# US (Washington DC)
+13126266799,,93812345678#,,,,*445566# US (Chicago)

---

Dial by your location
\t• +1 301 715 8592 US (Washington DC)
\t• +1 312 626 6799 US (Chicago)
\t• +1 646 931 3860 US
\t• +1 929 205 6099 US (New York)

Find your local number: https://example.zoom.us/u/abcdef
"""


def test_a_zoom_invite_has_no_calls_but_the_person_does():
    """A Zoom invite lists many dial-in numbers: none is a call. The sender's own number in the signature is."""
    assert [a["kind"] for a in links.find(ZOOM_FULL)] == ["join"]
    sig = "Hi! Here's the invite.\n\nAbigail Reed\nCell: (617) 555-0142\n\n" + ZOOM_FULL
    calls = [a for a in links.find(sig) if a["kind"] == "call"]
    assert [c["url"] for c in calls] == ["tel:6175550142"] and calls[0]["label"] == "Call"
    meet = "Join with Google Meet\nhttps://meet.google.com/abc-defg-hij\nJoin by phone\n(US) +1 401-555-0199 PIN: 123 456 789#"
    assert [a["kind"] for a in links.find(meet)] == ["join"]
    two = "Office (617) 555-0142, or my cell 617-555-0177."
    assert [a["label"] for a in links.find(two)] == ["Call (617) 555-0142", "Call (617) 555-0177"]   # two numbers: which is which


def test_an_event_without_a_place_gets_it_from_its_email(monkeypatch):
    """Lunch is on the calendar with no place; the email about it says where. Every page and AI then shows it."""
    from yolkee import mailindex
    links._place_mail.clear()
    bodies = {"7": "Hi! Looking forward to lunch.\nWhere: Catalyst Restaurant, 300 Technology Square\nSee you, Rick",
              "8": "Lab sync agenda attached.", "9": "Dinner at our place: 12 Elm Street, Springfield, IL 62701."}
    monkeypatch.setattr(mailindex, "search", lambda q, n=10: [{"id": "7", "subject": "Lunch with Rick Huganir", "ts": 5}] if "Lunch" in q
                        else [{"id": "9", "subject": "Dinner Friday", "ts": 4}] if "Dinner" in q else [])
    monkeypatch.setattr(mailindex, "read", lambda rid, n=8000: {"body": bodies[rid]})
    evs = links.enrich([{"title": "Lunch with Rick Huganir (visiting speaker)", "start": "2026-10-28T12:00", "location": ""},
                        {"title": "Dinner Friday", "start": "2026-10-30T19:00"},
                        {"title": "Dentist", "start": "2026-10-29T15:00", "location": "Riverside Dental"},
                        {"title": "Lab sync", "start": "2026-10-29T10:00", "notes": "https://example.zoom.us/j/93812345678"}])
    assert evs[0]["location"] == "Catalyst Restaurant, 300 Technology Square" and evs[0]["location_from"] == "mail"
    assert evs[1]["location"] == "12 Elm Street, Springfield, IL 62701"
    assert evs[2]["location"] == "Riverside Dental" and "location_from" not in evs[2]     # its own place stays
    assert not evs[3].get("location")                                                     # a video call needs none
    quick = links.enrich([{"title": "Lunch with Rick Huganir (visiting speaker)", "start": "2026-10-28T12:00"}], mail=False)
    assert quick[0]["location"].startswith("Catalyst")                                     # the quick look has it too
    assert links.place_in("Location: Zoom (link below)") == ""
