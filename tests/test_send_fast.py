"""Sending an email can take Mail half a minute: tapping Send answers at once (the card says Sending…), and the
card turns Sent by itself when it's done."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee import mailer  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402


def test_send_answers_at_once_and_the_card_turns_sent(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: time.sleep(3))       # a slow Mail
    monkeypatch.setattr(Core, "mail_from", lambda self: "")

    async def go():
        core = Core(make_cfg(tmp_path))
        events = []

        async def hear(kind, tid, data):
            events.append((kind, data.get("status")))
        core.listeners.append(hear)
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            core.db.add_login_code("s1")
            await c.post("/api/login", json={"code": "s1"})
            tid = core.db.create_task(0, "x", source="web")
            aid, h = core.db.create_approval(tid, "send_email", {"to": ["sam@example.org"], "subject": "Hi", "body": "Hello"})
            t0 = time.time()
            j = await (await c.post(f"/api/approvals/{aid}/approve", json={"hash": h}, headers={"X-Yolkee": "1"})).json()
            assert time.time() - t0 < 2.6 and j["sending"] and j["message"] == "Sending…"
            assert core.db.get_approval(aid)["status"] == "approved"                     # the card: Sending…
            for _ in range(40):
                if core.db.get_approval(aid)["status"] == "sent":
                    break
                await asyncio.sleep(0.2)
            assert core.db.get_approval(aid)["status"] == "sent" and ("approval", "sent") in events
            again = await c.post(f"/api/approvals/{aid}/approve", json={"hash": h}, headers={"X-Yolkee": "1"})
            assert again.status == 409                                                  # a second tap sends nothing
    asyncio.run(go())
