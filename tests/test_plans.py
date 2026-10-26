"""Tickets and tables in your mail become plans: Yolkee says so the morning of, buzzes two hours before, and asks
how it was the day after. Each once."""
import asyncio
import json
from datetime import datetime, timedelta

from yolkee import lifestyle, plans
from yolkee.db import DB


def test_ticket_emails_are_plans():
    assert lifestyle.classify("Your tickets for Dune: Part Three", "Fandango <tickets@fandango.com>") == "event"
    assert lifestyle.classify("Your reservation is confirmed", "OpenTable <no-reply@opentable.com>") == "event"
    assert lifestyle.classify("50% off movie night deals", "Fandango <news@fandango.com>") == ""
    assert lifestyle.classify("Order confirmation #123", "Uniqlo <x@uniqlo.com>") == "purchase"


class Core:
    def __init__(self, db):
        self.db, self.emitted = db, []

    async def emit(self, *a, **k):
        self.emitted.append(a)


def test_said_once_each(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = lifestyle.state()
    st["events"] = [{"id": "m1", "ts": __import__("time").time(), "day": "2026-10-20", "kind": "other", "title": "Your tickets", "ai": False}]
    lifestyle.save(st)
    lifestyle.apply(json.dumps([{"id": "m1", "type": "event", "kind": "movie", "title": "Dune: Part Three",
                                 "venue": "AMC Boston Common 19", "when": "2026-10-26T19:30", "seats": "H12, H13", "conf": "ABC123"}]))
    e = lifestyle.state()["events"][0]
    assert e["title"] == "Dune: Part Three" and e["ai"] and e["seats"] == "H12, H13"
    assert [x["title"] for x in plans.upcoming(14, datetime(2026, 10, 25, 9))] == ["Dune: Part Three"]
    db = DB(tmp_path / "y.db")
    core, told = Core(db), []

    async def notify(t, b, u, tag):
        told.append((t, b, tag))
    asyncio.run(plans.tick(core, notify, datetime(2026, 10, 26, 9, 0)))       # the morning of
    asyncio.run(plans.tick(core, notify, datetime(2026, 10, 26, 10, 0)))      # not twice
    msgs = [dict(t)["result"] for t in db._x("SELECT result FROM tasks").fetchall()]
    assert len(msgs) == 1 and "Tonight at 7:30 PM: **Dune: Part Three** at AMC Boston Common 19" in msgs[0] and "H12, H13" in msgs[0]
    asyncio.run(plans.tick(core, notify, datetime(2026, 10, 26, 17, 45)))     # under two hours to go
    asyncio.run(plans.tick(core, notify, datetime(2026, 10, 26, 18, 0)))
    assert len(told) == 1 and told[0][2].startswith("leave-") and "Starts at 7:30 PM" in told[0][1]
    asyncio.run(plans.tick(core, notify, datetime(2026, 10, 27, 11, 0)))      # the day after
    asyncio.run(plans.tick(core, notify, datetime(2026, 10, 27, 15, 0)))
    msgs = [dict(t)["result"] for t in db._x("SELECT result FROM tasks ORDER BY id").fetchall()]
    assert len(msgs) == 2 and msgs[1].startswith("How was **Dune: Part Three**?")
