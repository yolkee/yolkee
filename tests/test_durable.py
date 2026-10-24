"""A restart doesn't lose work: waiting requests run afterwards, and a request that was running can be continued."""
import asyncio
import time

from yolkee.core import CONTINUABLE, Core
from yolkee.db import DB

from test_core import make_cfg


def test_restart_keeps_waiting_requests_and_lets_running_ones_continue(tmp_path):
    db = DB(tmp_path / "y.db")
    running = db.create_task(0, "Book a table", source="web")
    db.update_task(running, status="running")
    waiting = db.create_task(0, "Find my passport photo", source="web")
    stale = db.create_task(0, "An old request", source="web")
    db._x("UPDATE tasks SET created_at=? WHERE id=?", (time.time() - DB.QUEUE_KEEP - 60, stale))
    assert db.mark_interrupted() == 2
    assert db.get_task(running)["error_code"] == "SERVICE_RESTARTED" and "SERVICE_RESTARTED" in CONTINUABLE
    assert db.get_task(stale)["status"] == "failed"
    assert db.requeue_ids() == [waiting]

    async def go():
        core = Core(make_cfg(tmp_path))
        core.db = db
        assert await core.requeue() == 1 and core.queue.get_nowait() == waiting
    asyncio.run(go())


def test_every_ai_hears_how_the_users_card_ended(tmp_path):
    """After a tap (or a no), the next turn knows: sent, turned down, or approved but failed, with why."""
    from yolkee import taskstate
    db = DB(tmp_path / "y.db")
    tid = db.create_task(0, "Text Sam and Dana", source="web")
    for n, (status, result) in enumerate((("done", "Sent."), ("rejected", ""), ("failed", "Messages isn't signed in"), ("pending", ""))):
        aid, _ = db.create_approval(tid, "send_message", {"to": f"P{n}", "text": "hi"})
        if status != "pending":
            db.finish_approval(aid, status, result)
        taskstate.record_done(db, tid, f"k{n}", f"Asked to text P{n}", "claude", ref=aid)
    text = taskstate.prompt_block(db, tid)
    assert "Asked to text P0 (the user approved it and it's done)" in text
    assert "Asked to text P1 (the user turned it down)" in text
    assert "Asked to text P2 (the user approved it but it didn't work: Messages isn't signed in)" in text
    assert "Asked to text P3 (waiting for the user)" in text
