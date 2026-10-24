"""Yolkee learns the shape of your day from when you text, email and call (times only), then waits until you're up
to tell you things, tidies while you're asleep, and lets every AI know. Made-up times only."""
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from yolkee import habits, night, onyou  # noqa: E402

AWAY = {"power": {"source": "ac"}, "display_asleep": True}


def _day(first: int, last: int, days: int = 30) -> list[float]:
    """Ten things an hour from `first` o'clock up to `last` (which may be past midnight), every day."""
    out = []
    for d in range(days):
        for h in range(first, last if last > first else last + 24):
            for m in range(0, 60, 6):
                out.append(time.mktime((2026, 9, 1 + d, h % 24 + 0, m, 0, 0, 0, -1)) + (86400 if h >= 24 else 0))
    return out


def test_the_longest_quiet_stretch_is_your_night():
    assert habits.quiet_hours(_day(8, 24)) == (0, 8)                     # up 8 to midnight: asleep midnight to 8
    assert habits.quiet_hours(_day(10, 26)) == (2, 10)                   # a late one: 2 to 10
    assert habits.quiet_hours(_day(8, 24)[:150]) is None                 # too little to go on
    assert habits.quiet_hours(_day(0, 24)) is None                       # active round the clock: no night to find


def test_heads_ups_wait_until_youre_up_and_the_night_runs_while_youre_asleep(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    assert habits.awake(10) and not habits.awake(22)                     # not known yet: 9 to 9
    assert habits.asleep(2) and not habits.asleep(7) and habits.prompt_block() == ""
    monkeypatch.setattr(habits, "_stamps", lambda: _day(10, 26))         # a late sleeper: 2 a.m. to 10 a.m.
    assert habits.refresh()["quiet"] == [2, 10]
    assert habits.awake(22) and habits.awake(1) and not habits.awake(10)   # an hour to settle in after waking
    assert not habits.asleep(2) and habits.asleep(5) and habits.asleep(9)
    assert "asleep from about 2 AM to 10 AM" in habits.prompt_block()
    assert not night.due(datetime(2026, 10, 24, 2, 0), AWAY, busy=False)     # 2 a.m.: they may still be up
    assert night.due(datetime(2026, 10, 24, 7, 0), AWAY, busy=False)
    monkeypatch.setattr(onyou, "items", lambda now=None: [{"id": "call:1", "label": "Call Back Sam", "why": "", "rank": 1}])
    assert onyou.to_push(datetime(2026, 10, 24, 9, 0)) == []              # still asleep at 9
    assert [g["id"] for g in onyou.to_push(datetime(2026, 10, 24, 23, 0))] == ["call:1"]   # up at 11 p.m.


def test_every_ai_hears_about_your_day(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(habits, "_stamps", lambda: _day(8, 24))
    habits.refresh()
    from yolkee.identity import Identity
    assert "usually asleep from about midnight to 8 AM" in Identity(tmp_path).prompt_block("cloud")
