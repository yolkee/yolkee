"""Tasks that keep going (jobs.py): asked once, done again on a schedule in their chat; you hear only about
something new; never two runs of the same one at once; never set up after a private read."""
import asyncio
import time
from datetime import datetime
from types import SimpleNamespace

import pytest

from yolkee import jobs, toolbox
from yolkee.db import DB
from yolkee.identity import Identity


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    return tmp_path


def test_when_it_runs(home):
    mon9 = datetime(2026, 10, 26, 9, 0).timestamp()             # a Monday
    d = jobs.add("WeChat article", "Draft one", "daily", 1, "08:30", now=mon9)
    assert datetime.fromtimestamp(d["next_at"]) == datetime(2026, 10, 27, 8, 30) and jobs.when(d) == "Every day at 8:30 AM"
    w = jobs.add("Xiaohongshu post", "Write one", "weekly", 1, "10:00", "fri", now=mon9)
    assert datetime.fromtimestamp(w["next_at"]) == datetime(2026, 10, 30, 10, 0) and jobs.when(w) == "Fris at 10 AM"
    h = jobs.add("Cheap flights", "Watch fares", "hours", 1)
    assert jobs.next_run(h, mon9) == mon9 + 6 * 3600 and jobs.when(h) == "Every 6 hours"
    with pytest.raises(ValueError):
        jobs.add("x", "y", "monthly", 1)
    with pytest.raises(ValueError):
        jobs.add("", "y", "daily", 1)


class Core:
    def __init__(self, db):
        self.db, self.cfg, self.sent = db, SimpleNamespace(allowed_user_id=0), []

    async def submit(self, prompt, source, chat_id=0, thread_id=None, label=""):
        tid = self.db.create_task(chat_id, prompt, None, source, None, thread_id)
        self.sent.append((tid, thread_id, label))
        return tid, 0


def test_runs_in_its_chat_and_only_tells_you_whats_new(home, tmp_path):
    db = DB(tmp_path / "y.db")
    cid = db.create_chat("Flights")
    core, told = Core(db), []

    async def notify(t, b, u, tag):
        told.append((t, b, u))
    j = jobs.add("Cheap flights", "Watch fares to Shanghai under $700", "hours", cid)
    now = time.time() + 120
    asyncio.run(jobs.tick(core, notify, now))
    assert len(core.sent) == 1 and core.sent[0][1] == cid and core.sent[0][2] == "Cheap flights"
    tid = core.sent[0][0]
    assert "Watch fares to Shanghai" in db.get_task(tid)["prompt"] and jobs.QUIET in db.get_task(tid)["prompt"]
    asyncio.run(jobs.tick(core, notify, now + 7 * 3600))                    # still on the last one: not again
    assert len(core.sent) == 1
    db.update_task(tid, status="done", result="Nothing new.")
    asyncio.run(jobs.tick(core, notify, now + 7 * 3600))
    assert told == [] and len(core.sent) == 2                              # nothing new: quiet; the next run starts
    db.update_task(core.sent[1][0], status="done", result="Found $642 on Dec 3, United.")
    asyncio.run(jobs.tick(core, notify, now + 8 * 3600))
    assert told == [("Cheap flights", "Found $642 on Dec 3, United.", f"/#/chat/{cid}")]


def test_paused_and_stopped(home, tmp_path):
    db = DB(tmp_path / "y.db")
    core = Core(db)
    j = jobs.add("Post", "Write", "hours", db.create_chat())

    async def notify(*a):
        pass
    jobs.update(j["id"], on=False)
    asyncio.run(jobs.tick(core, notify, time.time() + 9999))
    assert core.sent == []
    assert jobs.stop(j["id"]) and jobs.items() == []


def test_the_ai_sets_one_up_in_this_chat_but_not_after_a_private_read(home, tmp_path):
    db = DB(tmp_path / "y.db")
    cid = db.create_chat()
    tid = db.create_task(0, "watch fares for me", None, "web", None, cid)
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path))
    out = toolbox.call("keep_doing", {"title": "Cheap flights", "prompt": "Watch fares to Shanghai", "every": "hours"}, c)
    assert "Set up “Cheap flights”" in out and jobs.items()[0]["chat_id"] == cid
    assert "Cheap flights" in toolbox.call("kept_tasks", {}, c)
    assert "BAD_ARGS" in toolbox.call("keep_doing", {"title": "x", "prompt": "y", "every": "monthly"}, c)
    c.flag["on"] = True
    assert "doesn't set up" in toolbox.call("keep_doing", {"title": "x", "prompt": "y", "every": "daily"}, c)
