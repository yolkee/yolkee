"""Chat is one conversation you keep going, the same on every device (like Today AI's single session): messages
go there by themselves, older conversations stay in History, and a new one becomes the main one."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402


def test_one_conversation_kept_going(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)
        async def submit(prompt, source, user, backend=None, thread_id=None, **k):   # no AI here: just the task
            return core.db.create_task(0, prompt, None, source, backend, thread_id), 0
        fe.core.submit = submit
        async with TestClient(TestServer(fe.app)) as c:
            core.db.add_login_code("mc")
            await c.post("/api/login", json={"code": "mc"})
            H = {"X-Yolkee": "1"}
            assert (await (await c.get("/api/chats")).json())["main"] is None        # nothing said yet
            old = core.db.create_chat("Lease renewal")                                # where you last wrote yourself
            core.db.create_task(0, "What did Dana say?", None, "web", "claude", old)
            briefs = core.db.create_chat("Briefs")                                    # Yolkee's own, newer
            core.db.create_task(0, "Morning brief", None, "yolkee", "claude", briefs)
            assert (await (await c.get("/api/chats")).json())["main"] == old          # carries on where you left off
            j = await (await c.post("/api/tasks", json={"prompt": "And the rent?", "main": True}, headers=H)).json()
            assert j["chat_id"] == old                                                # into the same conversation
            j = await (await c.post("/api/chats/main", json={"id": "new"}, headers=H)).json()
            fresh = j["main"]
            assert fresh not in (old, briefs)
            j = await (await c.post("/api/tasks", json={"prompt": "Hi again", "main": True}, headers=H)).json()
            assert j["chat_id"] == fresh and (await (await c.get("/api/chats")).json())["main"] == fresh
            assert (await c.post("/api/chats/main", json={"id": 99999}, headers=H)).status == 404
            assert (await (await c.post("/api/chats/main", json={"id": old}, headers=H)).json())["main"] == old
    asyncio.run(go())
