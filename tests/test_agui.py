"""AG-UI: an open-protocol client (CopilotKit and others) talks to Yolkee through the same front door as the app,
gets the standard event stream, and approval cards still wait for the user."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee import runners, toolbox  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.identity import Identity  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402

H = {"X-Yolkee": "1"}


class Model:
    def __init__(self, cfg, db):
        self.cfg, self.db = cfg, db

    async def run(self, tid, prompt, workdir, on_event, resume=None, images=None):
        await on_event("tool", "Check your calendar")
        if "text sam" in prompt.lower():
            c = toolbox.Ctx(db=self.db, task_id=tid, identity=Identity(self.cfg.work_root), backend="claude", cfg=self.cfg)
            toolbox.call("request_send_message", {"to": "+16175550100", "text": "Running late"}, c)
            return runners.RunResult(True, text="Your text to Sam is ready for your OK.")
        return runners.RunResult(True, text="You're free after 3 PM.")

    async def cancel(self):
        return True


def events(raw: str) -> list[dict]:
    return [json.loads(l[6:]) for l in raw.splitlines() if l.startswith("data: ")]


def test_an_ag_ui_client_gets_the_standard_stream(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        core = Core(make_cfg(tmp_path))
        monkeypatch.setattr(runners, "make", lambda cfg, backend, db=None: Model(cfg, core.db))
        monkeypatch.setattr(runners, "is_known", lambda b: True)
        monkeypatch.setattr(runners, "pick", lambda cfg, b, p="": "claude")
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            body = {"threadId": "t-1", "runId": "r-1", "messages": [{"id": "m1", "role": "user", "content": "Am I free today?"}],
                    "tools": [], "context": [], "state": {}, "forwardedProps": {}}
            assert (await c.post("/api/agui", json=body, headers=H)).status == 401       # the same sign-in as the app
            core.db.add_login_code("ag1")
            await c.post("/api/login", json={"code": "ag1"})
            assert (await c.post("/api/agui", json=body)).status == 403                  # and the same CSRF header
            r = await c.post("/api/agui", json=body, headers=H)
            assert r.headers["Content-Type"].startswith("text/event-stream")
            ev = events(await r.text())
            kinds = [e["type"] for e in ev]
            assert kinds[0] == "RUN_STARTED" and ev[0]["threadId"] == "t-1" and ev[0]["runId"] == "r-1"
            assert "STEP_STARTED" in kinds and any(e.get("stepName") == "Check your calendar" for e in ev)
            assert kinds[-4:] == ["TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END", "RUN_FINISHED"]
            assert next(e for e in ev if e["type"] == "TEXT_MESSAGE_CONTENT")["delta"] == "You're free after 3 PM."
            chats = (await (await c.get("/api/chats")).json())["chats"]
            assert len(chats) == 1                                                       # the thread is a chat in the app
            body2 = {**body, "runId": "r-2", "messages": body["messages"] + [{"id": "m2", "role": "user", "content": [{"type": "text", "text": "Text Sam I'm running late"}]}]}
            ev = events(await (await c.post("/api/agui", json=body2, headers=H)).text())
            card = next(e for e in ev if e["type"] == "CUSTOM")
            assert card["name"] == "yolkee.approvals" and card["value"]["cards"][0]["kind"] == "send_message"
            assert len((await (await c.get("/api/chats")).json())["chats"]) == 1          # same thread, same chat
            a = card["value"]["cards"][0]
            assert core.db.get_approval(a["id"])["status"] == "pending"                  # nothing sent without a tap
            bad = await c.post("/api/agui", json={"threadId": "x", "messages": []}, headers=H)
            assert bad.status == 400
        worker.cancel()
    asyncio.run(go())
