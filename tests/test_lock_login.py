"""Face ID Lock can't be stepped around by signing in again, and no web page can fill up the wrong-code limit."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402

PHONE = {"Tailscale-User-Login": "me@example.org", "X-Forwarded-For": "100.64.0.2", "Host": "mac.tail1.ts.net"}


def test_a_new_sign_in_starts_locked_when_face_id_lock_is_on(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        cfg = make_cfg(tmp_path)
        cfg.web_url = "https://mac.tail1.ts.net"
        core = Core(cfg)
        fe = WebFrontend(core)
        core.db.add_session("phone-token", "iPhone", "iPhone · Home Screen")
        core.db.update_session("phone-token", passkey='{"id": "k"}', unlocked_until=0)
        async with TestClient(TestServer(fe.app)) as c:
            core.db.add_login_code("c1")
            r = await c.post("/api/login", json={"code": "c1", "device": "iPhone · Safari"}, headers=PHONE)
            assert r.status == 200
            new = next(r for r in core.db.list_sessions() if r["name"] == "iPhone · Safari")
            assert new["passkey"] and not new["unlocked_until"]         # someone holding the phone still needs Face ID
            core.db.add_login_code("c2")
            await c.post("/api/login", json={"code": "c2", "device": "This Mac · Yolkee"})   # at the Mac itself: as before
            mac = next(r for r in core.db.list_sessions() if r["name"] == "This Mac · Yolkee")
            assert not mac["passkey"]
    asyncio.run(go())


def test_no_web_page_can_lock_you_out(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        fe = WebFrontend(Core(make_cfg(tmp_path)))
        async with TestClient(TestServer(fe.app)) as c:
            for _ in range(250):                                         # what a page's no-cors requests look like
                assert (await c.post("/api/login", data="x", headers={"Content-Type": "text/plain"})).status == 415
            for _ in range(250):
                assert (await c.post("/api/login", json={})).status == 400          # empty: not counted
            assert not fe.failed_logins
            fe.core.db.add_login_code("good")
            assert (await c.post("/api/login", json={"code": "good"})).status == 200
    asyncio.run(go())


def test_a_send_right_after_face_id_does_not_ask_again(tmp_path, monkeypatch):
    import json
    import time
    from types import SimpleNamespace
    from yolkee.web import COOKIE
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)
        fe.on_mac = lambda r: False
        core.db.add_session("phone-token", "iPhone", "iPhone · Home Screen")
        req = SimpleNamespace(cookies={COOKIE: "phone-token"})
        core.db.update_session("phone-token", passkey=json.dumps({"id": "k", "face_at": time.time() - 60}))
        assert await fe._face_check(req, {}, recent=300) == ""                  # unlocked a minute ago: just send
        assert await fe._face_check(req, {}) == "Confirm with Face ID."         # paying, passwords: every time
        core.db.update_session("phone-token", passkey=json.dumps({"id": "k", "face_at": time.time() - 600}))
        assert await fe._face_check(req, {}, recent=300) == "Confirm with Face ID."   # ten minutes on: ask again
    asyncio.run(go())
