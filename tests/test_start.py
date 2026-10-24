"""First run: the guided steps and the first look you can watch."""
import asyncio
from datetime import datetime

from yolkee import start, switches


class DB:
    def __init__(self): self.s = {}
    def get_setting(self, k): return self.s.get(k)
    def set_setting(self, k, v): self.s[k] = v


class Core:
    def __init__(self): self.db, self.cfg = DB(), object()


def test_finish_flag():
    c = Core()
    assert not start.done(c.db)
    start.finish(c.db)
    assert start.done(c.db)


def test_scan_runs_every_step_and_reports(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import apple, brief, learn, mailwatch, packages, runners
    switches.put("perm_calendar", True)
    today = datetime.now().isoformat(timespec="minutes")
    monkeypatch.setattr(apple, "list_events", lambda a, b: [{"start": today, "all_day": False}, {"start": "2099-01-01T10:00", "all_day": False}])
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    q = {"n": 3}
    monkeypatch.setattr(mailwatch, "collect", lambda: 3)
    monkeypatch.setattr(mailwatch, "state", lambda: {"since": 1, "queue": [0] * q["n"], "items": []})

    async def triage(core):
        q["n"] = 0
        return [{"id": "a"}]
    monkeypatch.setattr(mailwatch, "triage", triage)

    async def prun(core): return 1
    monkeypatch.setattr(packages, "run", prun)
    monkeypatch.setattr(packages, "visible", lambda: [{"id": "p"}])
    monkeypatch.setattr(learn, "on", lambda: True)

    async def lrun(core, why): return {"sections": [{"title": "Work", "items": ["a", "b"]}]}
    monkeypatch.setattr(learn, "run", lrun)

    async def think(core): return True
    monkeypatch.setattr(brief, "think", think)
    seen = []

    async def changed(): seen.append(1)
    v = asyncio.run(start.scan(Core(), changed))
    by = {s["id"]: s for s in v["steps"]}
    assert v["finished"] and all(s["state"] == "done" for s in v["steps"]), by
    assert by["calendar"]["detail"] == "2 events this week, 1 today"
    assert by["sort"]["detail"] == "1 important, 2 filtered out"
    assert by["learn"]["detail"] == "2 things learned" and by["packages"]["detail"] == "1 on the way"
    assert seen


def test_scan_without_ai_skips_ai_steps(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import mailwatch, runners
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: None)
    monkeypatch.setattr(mailwatch, "collect", lambda: 0)
    v = asyncio.run(start.scan(Core()))
    by = {s["id"]: s["state"] for s in v["steps"]}
    assert by["calendar"] == "skip" and by["sort"] == "skip" and by["learn"] == "skip" and by["home"] == "done"


def test_start_api(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from aiohttp.test_utils import TestClient, TestServer
    from yolkee import perms
    from yolkee.core import Core as RealCore
    from yolkee.web import WebFrontend
    from test_core import make_cfg
    monkeypatch.setattr(perms, "status", lambda: {"files": True, "mail": False})

    async def fake_scan(core, changed=None):
        return start.view()
    monkeypatch.setattr(start, "scan", fake_scan)

    async def go():
        core = RealCore(make_cfg(tmp_path))
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            assert (await c.get("/api/start")).status == 401
            core.db.add_login_code("abc123")
            await c.post("/api/login", json={"code": "abc123"})
            H = {"X-Yolkee": "1"}
            s = await (await c.get("/api/start")).json()
            assert s["done"] is False and s["perms"]["files"] and "scan" in s
            st = await (await c.get("/api/state")).json()
            assert st["start_done"] is False
            assert (await c.post("/api/start/scan", headers=H, json={})).status == 200
            assert (await c.post("/api/start/done", headers=H, json={})).status == 200
            assert (await (await c.get("/api/state")).json())["start_done"] is True
    asyncio.run(go())


def test_waiting_by_chat_and_stale_offers_expire(tmp_path):
    import json, time as _t
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from yolkee.core import Core as RealCore
    from yolkee import cal_tidy
    from test_core import make_cfg
    core = RealCore(make_cfg(tmp_path))
    cid = core.db.create_chat()
    tid = core.db.create_task(0, "Keep my calendar tidy", None, "yolkee", "", cid)
    core.db.update_task(tid, status="awaiting_approval")
    core.db.create_approval(tid, "add_event", {"title": "Old talk", "start": "2020-01-01T10:00"})
    core.db.create_approval(tid, "add_event", {"title": "Next talk", "start": "2099-01-01T10:00"})
    w = core.db.waiting()
    assert w == [{"chat_id": cid, "title": w[0]["title"], "n": 2, "kinds": ["add_event"]}]
    assert cal_tidy.expire_stale(core) == 1
    assert core.db.waiting()[0]["n"] == 1
    core.db.expire_approval(core.db.pending_approvals()[0]["id"])
    assert core.db.waiting() == []
