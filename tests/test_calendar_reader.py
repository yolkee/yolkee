"""The calendar reader itself, with a stand-in for macOS's Calendar store (the rest of the tests stand in above it)."""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from yolkee import apple


class _Ev:
    def __init__(self, title, h):
        self._t, self._h = title, h

    def title(self): return self._t
    def location(self): return ""
    def calendar(self): return None
    def hasNotes(self): return False
    def URL(self): return None
    def eventIdentifier(self): return self._t
    def startDate(self): return datetime(2026, 10, 27, self._h)
    def endDate(self): return datetime(2026, 10, 27, self._h + 1)
    def isAllDay(self): return False
    def hasRecurrenceRules(self): return False


class _Store:
    def refreshSourcesIfNecessary(self): pass
    def predicateForEventsWithStartDate_endDate_calendars_(self, a, b, c): return None
    def eventsMatchingPredicate_(self, p): return [_Ev(f"Meeting {h}", h) for h in (15, 9, 12)]


@pytest.fixture
def fake_store(monkeypatch):
    monkeypatch.setattr(apple, "store", lambda kind: _Store())
    monkeypatch.setattr(apple, "_ns", lambda d: d)
    monkeypatch.setattr(apple, "_iso", lambda d: d.isoformat(timespec="minutes"))
    monkeypatch.setattr(apple, "_invited", lambda ev: False)
    monkeypatch.setattr(apple, "_people", lambda ev: [])


def test_events_are_read_in_order(fake_store):
    evs = apple.list_events("2026-10-27T00:00", "2026-10-28T00:00")
    assert [e["title"] for e in evs] == ["Meeting 9", "Meeting 12", "Meeting 15"]


def test_a_limit_is_kept(fake_store):
    assert len(apple.list_events("2026-10-27T00:00", "2026-10-28T00:00", limit=2)) == 2


def test_no_name_is_used_before_it_is_defined():
    """A name used but never defined (a renamed argument, a lost import) only fails when that line runs."""
    pytest.importorskip("pyflakes")
    root = Path(__file__).resolve().parents[1] / "yolkee"
    out = subprocess.run([sys.executable, "-m", "pyflakes", str(root)], capture_output=True, text=True).stdout
    assert not [l for l in out.splitlines() if "undefined name" in l]
