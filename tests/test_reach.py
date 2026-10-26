"""One rule for reaching you (reach.py); what Yolkee writes on its own is English (lang.py)."""
import asyncio
from datetime import datetime

from yolkee import lang, reach


def test_yolkee_writes_in_english():
    assert "English" in lang.rule()


class Clock:
    def __init__(self, h):
        self.t = datetime(2026, 10, 25, h, 0).timestamp()

    def __call__(self):
        return self.t


def _gate(monkeypatch, hour):
    sent = []

    async def send(t, b, u, tag):
        sent.append((t, b, tag))
    from yolkee import habits
    monkeypatch.setattr(habits, "asleep", lambda h, default=(1, 6): 1 <= h < 6)
    clock = Clock(hour)
    return reach.Gate(send, clock), sent, clock


def test_time_bound_always_goes_even_at_night(monkeypatch):
    g, sent, _ = _gate(monkeypatch, 3)
    asyncio.run(g("Team sync in 15 min", "Notes from last time", "/", "prep-x"))
    asyncio.run(g("Still waiting", "Ana hasn't replied.", "/", "onyou-1"))
    assert [s[0] for s in sent] == ["Team sync in 15 min"] and len(g.held) == 1


def test_night_ones_come_as_one_line_in_the_morning(monkeypatch):
    g, sent, clock = _gate(monkeypatch, 3)
    asyncio.run(g("A", "Ana hasn't replied.", "/", "x1"))
    asyncio.run(g("B", "Your news is ready", "/", "x2"))
    clock.t += 5 * 3600                     # 8 AM
    asyncio.run(g.morning())
    assert sent == [("While you slept", "Ana hasn't replied.; Your news is ready", "")] and not g.held


def test_a_few_a_day_and_no_repeats(monkeypatch):
    g, sent, _ = _gate(monkeypatch, 10)
    asyncio.run(g("A", "same words", "/", "a"))
    asyncio.run(g("A", "same words", "/", "a"))
    for i in range(20):
        asyncio.run(g("N", f"thing {i}", "/", "n"))
    assert len(sent) == reach.DAILY and sent[0][1] == "same words"


def test_no_notification_for_the_chat_on_screen():
    import time
    from yolkee.api.live import LiveRoutes

    class W(LiveRoutes):
        pass
    w = W()
    w._here = {"phone": (12, time.time())}
    assert w._seeing("/#/chat/12") and not w._seeing("/#/chat/13") and not w._seeing("/#/health")
    w._here = {"phone": (12, time.time() - 120)}                      # left a while ago: it buzzes again
    assert not w._seeing("/#/chat/12")
