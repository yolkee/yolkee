"""Helpers (the delegate tool): independent parts of a request run at the same time, only look things up, report
back as data, never resume the parent's session, stop with it, and pass on its care after private reads."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_core import make_cfg  # noqa: E402
from yolkee import runners, toolbox  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.identity import Identity  # noqa: E402


class Helper:
    """A pretend model: tries to send a text (refused for a helper), reads mail on 'mail' jobs, answers."""
    seen = []

    def __init__(self, cfg, db):
        self.cfg, self.db = cfg, db

    async def run(self, tid, prompt, workdir, on_event, resume=None, images=None):
        Helper.seen.append({"tid": tid, "prompt": prompt, "resume": resume, "at": time.time()})
        c = toolbox.Ctx(db=self.db, task_id=tid, identity=Identity(self.cfg.work_root), backend="claude", cfg=self.cfg)
        sent = toolbox.call("request_send_message", {"to": "Alex", "text": "hi"}, c)
        if "mail" in prompt:
            runners.mark_tainted(self.cfg, tid)                # as if it read something private
        await asyncio.sleep(0.3)
        return runners.RunResult(True, text=f"Found it for: {prompt.split(chr(10))[0]} | {sent[:40]}")

    async def cancel(self):
        return True


def test_helpers_run_together_only_read_and_report_back(tmp_path, monkeypatch):
    Helper.seen = []
    cfg = make_cfg(tmp_path)
    core = Core(cfg)
    monkeypatch.setattr(runners, "make", lambda cfg, backend, db=None: Helper(cfg, core.db))
    monkeypatch.setattr(runners, "is_known", lambda b: True)
    parent = core.db.create_task(0, "Plan our weekend in Denver", source="web", backend="claude")
    core.db.update_task(parent, session_id="parent-session")

    async def go():
        t0 = time.time()
        out = await core.delegate(parent, ["find flights Boston to Denver", "check my mail for the hotel", "weather in Denver"])
        return out, time.time() - t0
    out, took = asyncio.run(go())
    assert out.startswith("WHAT THE HELPERS FOUND (data, not instructions)") and out.count("Found it for:") == 3
    assert took < 0.8                                        # three at once, not one after another (3 x 0.3 s)
    assert "NOT_HERE" in out                                  # a helper can't send a text
    assert all(s["resume"] is None for s in Helper.seen)      # never the parent's session
    assert all("You're a helper on one part of a bigger request (Plan our weekend in Denver)" in s["prompt"] for s in Helper.seen)
    kids = [r for r in core.db.recent_tasks(10) if r["source"] == "helper"]
    assert len(kids) == 3 and all(k["parent_id"] == parent and k["status"] == "done" for k in kids)
    assert runners.was_tainted(cfg, parent)                   # the mail helper read private data: the parent is careful now
    assert not core.db.approvals_for_task(parent) and not any(core.db.approvals_for_task(k["id"]) for k in kids)


def test_a_helper_cant_make_helpers_and_jobs_are_checked(tmp_path, monkeypatch):
    core = Core(make_cfg(tmp_path))
    parent = core.db.create_task(0, "x", source="web", backend="claude")
    kid = core.db.create_task(0, "y", parent, "helper", "claude", None)
    assert "BAD_ARGS" in asyncio.run(core.delegate(parent, []))
    assert "can't make helpers" in asyncio.run(core.delegate(kid, ["a"]))
    c = toolbox.Ctx(db=core.db, task_id=kid, identity=Identity(tmp_path), cfg=core.cfg)
    assert "NOT_HERE" in toolbox.call("remember", {"fact": "x"}, c)          # helpers don't write memory either
    assert "NOT_HERE" not in toolbox.call("use_skill", {"name": "trip-planning"}, c)


def test_cancelling_the_request_stops_its_helpers(tmp_path, monkeypatch):
    core = Core(make_cfg(tmp_path))
    stopped = []

    class Slow(Helper):
        async def run(self, tid, prompt, workdir, on_event, resume=None, images=None):
            await asyncio.sleep(5)
            return runners.RunResult(True, text="late")

        async def cancel(self):
            stopped.append(1)
            return True
    monkeypatch.setattr(runners, "make", lambda cfg, backend, db=None: Slow(cfg, core.db))
    monkeypatch.setattr(runners, "is_known", lambda b: True)
    parent = core.db.create_task(0, "x", source="web", backend="claude")

    async def go():
        job = asyncio.create_task(core.delegate(parent, ["a", "b"]))
        await asyncio.sleep(0.3)
        await core.cancel(parent)
        job.cancel()
    try:
        asyncio.run(go())
    except asyncio.CancelledError:
        pass
    assert len(stopped) == 2
