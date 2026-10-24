"""What's waiting on you, so nothing slips: a call to return, a text from someone close, two things at once, a
reminder due. Each is told once, in the day, a few a day at most; off means off. Made-up people and data only."""
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from yolkee import onyou, suggest, switches  # noqa: E402

NOW = datetime(2026, 10, 23, 15, 0)
T = NOW.timestamp()


def test_a_missed_call_from_someone_you_know_after_a_while():
    rows = [{"id": 1, "number": "+16175550100", "name": "Sam Lee", "ts": T - 3 * 3600},
            {"id": 2, "number": "+16175550111", "name": "", "ts": T - 5 * 3600},            # not in your Contacts
            {"id": 3, "number": "+16175550122", "name": "Ana Ruiz", "ts": T - 600}]           # ten minutes ago: give it time
    got = onyou.calls(rows, lambda n: n != "+16175550111", T)
    assert [g["label"] for g in got] == ["Call Back Sam"] and got[0]["why"].startswith("Missed call · Fri")
    assert "draft a short text for me to OK" in got[0]["prompt"]                            # it never calls or texts by itself


def test_a_text_from_someone_close_that_is_still_unanswered():
    rows = [{"id": 7, "handle": "+16175550100", "with": "Sam Lee", "ts": T - 5 * 3600},
            {"id": 8, "handle": "+16175550133", "with": "Dentist Office", "ts": T - 9 * 3600},   # not someone close
            {"id": 9, "handle": "+16175550144", "with": "Mom", "ts": T - 50 * 3600}]
    got = onyou.texts(rows, lambda h: h != "+16175550133", T)
    assert [(g["label"], g["why"]) for g in got] == [("Reply to Sam", "Texted 5 hours ago"), ("Reply to Mom", "Texted 2 days ago")]


def test_two_things_at_once_on_the_calendar():
    ev = lambda i, t, a, b, **k: {"id": i, "title": t, "start": f"2026-10-24T{a}", "end": f"2026-10-24T{b}", **k}
    events = [ev("a", "Dentist", "15:00", "16:00"), ev("b", "Team sync", "15:30", "16:30"),
              ev("c", "Coffee with Ana", "16:30", "17:00"),                                # right after: fine
              ev("d", "Lunch", "12:00", "13:00"), ev("e", "Call", "12:50", "13:20"),         # ten minutes: fine
              ev("f", "Holiday", "00:00", "23:59", all_day=True)]
    got = onyou.clashes(events)
    assert [(g["label"], g["why"]) for g in got] == [("Two Things at 3:30 PM Sat", "Dentist and Team sync overlap")]


def test_a_reminder_due_today_or_late():
    rows = [{"title": "Renew passport", "due": "2026-10-23T09:00"}, {"title": "Pay rent", "due": "2026-10-20"},
            {"title": "Book flights", "due": "2026-10-30"}, {"title": "Someday", "due": ""}]
    got = onyou.due_reminders(rows, date(2026, 10, 23))
    assert [g["label"] for g in got] == ["Due Today: Renew passport", "Late: Pay rent"]
    assert got[1]["why"] == "Reminder · since Tue Oct 20"


def test_told_once_in_the_day_a_few_a_day_and_off_means_off(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    six = [{"id": f"call:{i}", "kind": "call", "label": f"Call Back P{i}", "why": "", "prompt": "", "rank": 1} for i in range(6)]
    monkeypatch.setattr(onyou, "items", lambda now=None: six)
    assert onyou.to_push(datetime(2026, 10, 23, 22, 0)) == []                    # night: nothing
    first = onyou.to_push(NOW)
    assert len(first) == onyou.PER_DAY == 4
    assert onyou.to_push(NOW) == []                                               # the day's four are used
    nxt = onyou.to_push(datetime(2026, 10, 24, 10, 0))
    assert [g["id"] for g in nxt] == ["call:4", "call:5"]                         # a new day: only what's new
    monkeypatch.undo()
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("on_you", False)
    assert onyou.items(NOW) == []


def test_it_shows_in_right_now_on_home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    for f in ("_replies", "_bills", "_charges"):
        monkeypatch.setattr(suggest, f, lambda: [])
    monkeypatch.setattr(suggest, "_meetings", lambda now: [])
    monkeypatch.setattr(suggest, "_world", lambda today: [])
    monkeypatch.setattr(onyou, "items", lambda now=None: [{"id": "call:1", "kind": "call", "label": "Call Back Sam",
                                                            "why": "Missed call", "prompt": "p", "rank": 1}])
    assert [g["label"] for g in suggest.now_items(NOW)] == ["Call Back Sam"]
