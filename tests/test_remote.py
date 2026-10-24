"""Controlling the Mac from the phone: who may, for how long, and where a tap lands."""
import asyncio
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from yolkee import remote, switches  # noqa: E402


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(remote.Control, "_show_banner", lambda self, label: None)
    monkeypatch.setattr(remote.Control, "_keep_awake", lambda self: None)


def test_tap_maps_to_the_main_display(monkeypatch):
    monkeypatch.setattr(remote, "bounds", lambda: (0.0, 0.0, 1470.0, 956.0))
    assert remote.to_point(0, 0) == (0, 0)
    assert remote.to_point(0.5, 0.5) == pytest.approx((734.5, 477.5))
    assert remote.to_point(2, -1) == (1469, 0)              # never outside the screen


def test_one_phone_at_a_time_and_idle_end(monkeypatch):
    c = remote.Control()
    c.start("phone-a")
    assert c.active("phone-a") and not c.active("phone-b")
    with pytest.raises(remote.RemoteError):
        c.start("phone-b")
    c.last = time.time() - remote.IDLE - 1                  # 10 minutes without a touch
    assert not c.active("phone-a")
    c.start("phone-b")
    assert c.active("phone-b")
    c.end()
    assert not c.active()


def test_inputs_are_checked(monkeypatch):
    got = []
    monkeypatch.setattr(remote, "click", lambda x, y, b="left", n=1: got.append((b, n)))
    monkeypatch.setattr(remote, "type_text", lambda t: got.append(("text", t)))
    remote.handle({"type": "double", "x": 0.1, "y": 0.2})
    remote.handle({"type": "right", "x": 0.1, "y": 0.2})
    remote.handle({"type": "text", "text": "你好 hello"})
    assert got == [("left", 2), ("right", 1), ("text", "你好 hello")]
    with pytest.raises(remote.RemoteError):
        remote.handle({"type": "shell", "cmd": "rm -rf /"})
    with pytest.raises(remote.RemoteError):
        remote.key("nope")


def test_web_needs_a_started_session(tmp_path, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    H = {"X-Yolkee": "1"}
    sent = []
    monkeypatch.setattr(remote, "handle", lambda ev: sent.append(ev))
    monkeypatch.setattr(remote, "trusted", lambda: True)
    remote.control.end()

    async def go():
        core = Core(make_cfg(tmp_path))
        web = WebFrontend(core)
        web.on_mac = lambda request: False
        async with TestClient(TestServer(web.app)) as c:
            core.db.add_login_code("zzz999")
            await c.post("/api/login", json={"code": "zzz999"})
            switches.put("screen", True)
            r0 = await c.post("/api/control/start", headers=H, json={})
            assert r0.status == 403                          # no Face ID set up: controlling the Mac isn't allowed
            await c.post("/api/logout", headers=H)

            async def ok(*a, **k):
                return ""
            web._face_check = ok
            assert (await c.post("/api/control/input", headers=H, json={"type": "click", "x": .5, "y": .5})).status == 401
            core.db.add_login_code("abc123")
            await c.post("/api/login", json={"code": "abc123"})
            r = await c.post("/api/control/input", headers=H, json={"type": "click", "x": .5, "y": .5})
            assert r.status == 409 and sent == []           # not started: nothing reaches the Mac
            switches.put("screen", False)
            assert (await c.post("/api/control/start", headers=H, json={})).status == 400
            switches.put("screen", True)
            r = await c.post("/api/control/start", headers=H, json={})
            assert r.status == 200, await r.text()
            r = await c.post("/api/control/input", headers=H, json={"events": [{"type": "click", "x": .5, "y": .5}]})
            assert r.status == 200 and sent == [{"type": "click", "x": .5, "y": .5}]
            assert (await (await c.get("/api/control")).json())["active"]
            await c.post("/api/control/end", headers=H, json={})
            assert (await c.post("/api/control/input", headers=H, json={"type": "click", "x": .5, "y": .5})).status == 409
    asyncio.run(go())
    remote.control.end()


def test_snapshot_for_offline_phone(tmp_path):
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend

    async def go():
        core = Core(make_cfg(tmp_path))
        web = WebFrontend(core)
        async with TestClient(TestServer(web.app)) as c:
            assert (await c.get("/api/snapshot")).status == 401
            core.db.add_login_code("abc123")
            await c.post("/api/login", json={"code": "abc123"})
            j = await (await c.get("/api/snapshot")).json()
            assert {"ts", "home", "important", "events", "briefing", "meetings"} <= set(j)
            assert "balances" not in j and "accounts" not in j
    asyncio.run(go())


def test_screen_wakes_and_explains_black(monkeypatch):
    import io
    from PIL import Image
    from yolkee import screen
    black, bright = io.BytesIO(), io.BytesIO()
    Image.new("RGB", (320, 200), (0, 0, 0)).save(black, "JPEG")
    Image.new("RGB", (320, 200), (40, 90, 200)).save(bright, "JPEG")
    assert screen.is_dark(black.getvalue()) and not screen.is_dark(bright.getvalue())
    calls = []

    class P:
        def __init__(self, args, **k): calls.append(args)
        def poll(self): return None
        def terminate(self): pass
    monkeypatch.setattr(screen.os.path, "exists", lambda p: True)
    monkeypatch.setattr(screen.subprocess, "Popen", P)
    screen._wake["p"] = None
    assert screen.wake(90) is True and calls[-1][:3] == ["/usr/bin/caffeinate", "-d", "-u"]
    assert screen.wake(90) is False and len(calls) == 1                  # still on: not started again
