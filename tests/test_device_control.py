"""See and control your computers from any of your own devices: the main Mac from a Mac window or a browser elsewhere,
and another Mac that joined as a node and allowed it there. Every start is a confirmed tap (Face ID, or allowed from
the iPhone that has it), one device at a time, ended after 10 minutes without a touch, and nothing for anyone else.
No test here moves the real mouse, types, or captures the real screen: every macOS call is replaced."""
import asyncio
import base64
import json
import sys
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee import node, nodes, remote, screen, switches  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import COOKIE, WebFrontend  # noqa: E402

H = {"X-Yolkee": "1"}
WINDOW_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15"
JPEG = b"\xff\xd8\xff\xe0fake-frame\xff\xd9"


@pytest.fixture(autouse=True)
def no_real_mac(monkeypatch, tmp_path):
    """Nothing reaches this Mac's screen, mouse, keyboard, banner or caffeinate."""
    sent = []
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(node, "HOME", tmp_path / "node")
    monkeypatch.setattr(remote.Control, "_show_banner", lambda self, label: setattr(self, "banner", label))
    monkeypatch.setattr(remote.Control, "_keep_awake", lambda self: None)
    monkeypatch.setattr(remote, "trusted", lambda: True)
    monkeypatch.setattr(remote, "ask", lambda: None)
    monkeypatch.setattr(remote, "frame", lambda quality=0.5: JPEG)
    monkeypatch.setattr(remote, "handle", lambda ev: sent.append(ev))
    monkeypatch.setattr(screen, "allowed", lambda: True)
    monkeypatch.setattr(screen, "ask", lambda: True)
    monkeypatch.setattr(node.sys, "platform", "darwin")
    remote.control.end()
    remote.ASKS.clear()
    nodes.SEATS.clear()
    yield sent
    remote.control.end()
    remote.ASKS.clear()
    nodes.SEATS.clear()


def _as(c, token):
    c.session.cookie_jar.clear()
    c.session.cookie_jar.update_cookies({COOKIE: token})


def _web(tmp_path, *, phone_face=True):
    """A gateway with two of your devices: an iPhone with Face ID Lock and a Mac window (no Face ID)."""
    core = Core(make_cfg(tmp_path))
    fe = WebFrontend(core)
    fe.on_mac = lambda request: False                     # both come over the private link, not from the Mac itself
    core.db.add_session("phone-tok", "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)", "iPhone · Home Screen")
    core.db.add_session("window-tok", WINDOW_UA, "MacBook Air · window")
    if phone_face:
        core.db.update_session("phone-tok", passkey=json.dumps({"id": "k"}), unlocked_until=time.time() + 3600)

    async def face(request, body, required=False, recent=0):   # Face ID itself is tested in test_lock_login
        row = core.db.session(request.cookies.get(COOKIE, ""))
        if not any(r["passkey"] for r in core.db.list_sessions()):
            return "This needs Face ID Lock on your iPhone."
        if not (row and row["passkey"]):
            return "Do this on the iPhone that has Face ID Lock."
        return "" if body.get("face") == "ok" else "Confirm with Face ID."
    fe._face_check = face
    switches.put("screen", True)
    return core, fe


# ---------------------------------------------------------------------------------------------------- the node side
def test_the_node_refuses_screen_unless_that_mac_allowed_it(tmp_path, monkeypatch, no_real_mac):
    c = {"key": "k", "shares": []}
    assert "screen" not in node.caps(c)
    for op in ("screen.start", "screen.frame", "screen.input"):
        with pytest.raises(PermissionError):
            node.do(c, op, {"device": "Your iPhone", "events": [{"type": "click", "x": .5, "y": .5}]})
    assert no_real_mac == [] and not remote.control.active()
    monkeypatch.setattr(node.sys, "platform", "linux")    # not a Mac: never, even if the file says so
    assert "screen" not in node.caps({"screen": True})


def test_the_node_checks_its_own_switch_on_every_request(tmp_path, no_real_mac):
    node.save({"key": "k", "shares": [], "screen": True})
    c = node.load()
    assert "screen" in node.caps(c)
    with pytest.raises(PermissionError, match="ended"):
        node.do(c, "screen.frame", {})                    # not started: no picture
    assert node.do(c, "screen.start", {"device": "Your iPhone"}) == "ok"
    assert remote.control.active() and "Your iPhone is controlling this Mac" in remote.control.banner
    assert base64.b64decode(node.do(c, "screen.frame", {})) == JPEG
    node.do(c, "screen.input", {"events": [{"type": "click", "x": .2, "y": .3}]})
    assert no_real_mac == [{"type": "click", "x": .2, "y": .3}]
    node.save({**c, "screen": False})                     # `python -m yolkee.node screen off`, while connected
    with pytest.raises(PermissionError):
        node.do(c, "screen.input", {"events": [{"type": "click", "x": .9, "y": .9}]})
    assert len(no_real_mac) == 1 and not remote.control.active()      # refused, and control ended at once


def test_the_node_ends_after_ten_idle_minutes_and_on_stop(tmp_path, no_real_mac):
    node.save({"key": "k", "shares": [], "screen": True})
    c = node.load()
    node.do(c, "screen.start", {"device": "Your iPhone"})
    remote.control.last = time.time() - remote.IDLE - 1
    with pytest.raises(PermissionError, match="ended"):
        node.do(c, "screen.input", {"events": [{"type": "click", "x": .5, "y": .5}]})
    assert no_real_mac == []
    stop = tmp_path / "stop"                               # Stop on that Mac's banner removes its file
    stop.write_text("on")
    node.do(c, "screen.start", {"device": "Your iPhone"})
    remote.control._stopfile = str(stop)
    stop.unlink()
    assert not remote.control.active()


def test_keys_that_would_lock_the_mac_are_not_sent(monkeypatch):
    fake = types.SimpleNamespace(CGEventCreateKeyboardEvent=lambda *a: None, CGEventSetFlags=lambda *a: None,
                                 kCGHIDEventTap=0, CGEventPost=lambda *a: None)
    monkeypatch.setitem(sys.modules, "Quartz", fake)
    with pytest.raises(remote.RemoteError, match="lock"):
        remote.key("q", ["ctrl", "cmd"])
    remote.key("q", ["cmd"])                               # ⌘Q is yours to send
    remote.key("/", ["cmd"])
    remote.key("f5")


# ---------------------------------------------------------------------------------------------------- the main Mac
def test_a_mac_window_asks_and_the_iphone_allows_it(tmp_path, no_real_mac):
    async def go():
        core, fe = _web(tmp_path)
        async with TestClient(TestServer(fe.app)) as c:
            _as(c, "window-tok")
            r = await c.post("/api/control/start", headers={**H, "User-Agent": WINDOW_UA}, json={})
            assert r.status == 202
            aid = (await r.json())["ask"]
            assert not remote.control.active()             # asking starts nothing
            r = await c.post("/api/control/start", headers=H, json={"ask": aid})
            assert r.status == 202 and (await r.json())["waiting"]
            assert (await c.post("/api/control/allow", headers=H, json={"ask": aid, "face": "ok"})).status == 403
            assert (await (await c.get("/api/control/asks")).json())["asks"] == []      # not shown to itself
            _as(c, "phone-tok")
            asks = (await (await c.get("/api/control/asks")).json())["asks"]
            assert asks == [{"id": aid, "device": "Your MacBook Air", "name": fe.mac_name()}]
            assert (await c.post("/api/control/allow", headers=H, json={"ask": aid})).status == 403   # Face ID first
            assert (await c.post("/api/control/allow", headers=H, json={"ask": aid, "face": "ok"})).status == 200
            r = await c.post("/api/control/start", headers=H, json={"ask": aid})
            assert r.status == 403                         # someone else can't use the window's ask
            _as(c, "window-tok")
            r = await c.post("/api/control/start", headers={**H, "User-Agent": WINDOW_UA}, json={"ask": aid})
            assert r.status == 200, await r.text()
            assert remote.control.active("window-tok") and remote.control.banner.startswith("Your MacBook Air")
            r = await c.post("/api/control/input", headers=H, json={"events": [
                {"type": "drag", "x0": .1, "y0": .1, "x": .4, "y": .4}, {"type": "scroll", "dx": 0, "dy": -120, "x": .5, "y": .5},
                {"type": "key", "key": "c", "mods": ["cmd"]}]})
            assert r.status == 200 and [e["type"] for e in no_real_mac] == ["drag", "scroll", "key"]
            assert (await c.post("/api/control/start", headers=H, json={"ask": aid})).status == 403   # used once
            _as(c, "phone-tok")                            # one device at a time
            r = await c.post("/api/control/start", headers=H, json={"face": "ok"})
            assert r.status == 409 and "Another device" in (await r.json())["error"]
            _as(c, "window-tok")
            await c.post("/api/control/end", headers=H, json={})
            assert not remote.control.active()
    asyncio.run(go())


def test_not_now_on_the_iphone_and_no_face_id_at_all(tmp_path, no_real_mac):
    async def go():
        core, fe = _web(tmp_path)
        async with TestClient(TestServer(fe.app)) as c:
            _as(c, "window-tok")
            aid = (await (await c.post("/api/control/start", headers=H, json={})).json())["ask"]
            _as(c, "phone-tok")
            assert (await c.post("/api/control/allow", headers=H, json={"ask": aid, "yes": False})).status == 200
            _as(c, "window-tok")
            assert (await c.post("/api/control/start", headers=H, json={"ask": aid})).status == 403
            remote.ASKS[aid] = {"by": "window-tok", "target": "mac", "device": "x", "name": "y", "until": time.time() - 1, "ok": True}
            assert (await c.post("/api/control/start", headers=H, json={"ask": aid})).status == 403   # expired
        core.db.update_session("phone-tok", passkey=None)
        async with TestClient(TestServer(fe.app)) as c:
            _as(c, "window-tok")
            r = await c.post("/api/control/start", headers=H, json={})
            assert r.status == 403 and (await r.json())["face"]     # no Face ID anywhere: as before, not allowed
        assert not remote.control.active() and no_real_mac == []
    asyncio.run(go())


def test_strangers_get_nothing(tmp_path, no_real_mac):
    async def go():
        cfg = make_cfg(tmp_path)
        cfg.tailscale_login = "me@example.org"
        core = Core(cfg)
        fe = WebFrontend(core)
        fe.on_mac = lambda request: False
        async with TestClient(TestServer(fe.app)) as c:
            for path in ("/api/control/start", "/api/control/allow", "/api/nodes/office-mac/control/start",
                         "/api/nodes/office-mac/control/input"):
                assert (await c.post(path, headers=H, json={"face": "ok"})).status in (401, 403), path
            for path in ("/api/control/asks", "/api/nodes/office-mac/screen", "/api/screen"):
                assert (await c.get(path)).status in (401, 403), path
            _as(c, "made-up-token")                        # an unpaired session
            assert (await c.post("/api/control/start", headers=H, json={})).status in (401, 403)
            assert (await c.get("/api/nodes/office-mac/screen", headers={"Tailscale-User-Login": "other@example.org"})).status == 403
            fe.on_mac = lambda request: True               # the AI's tools call from the Mac itself
            k = {"X-Yolkee-Internal": fe.internal}
            for op in ("screen.start", "screen.frame", "screen.input"):    # the AI's route never reaches a screen
                r = await c.post("/internal/nodes", headers=k, json={"op": op, "args": {"node": "office-mac"}})
                assert r.status == 400, op
        assert no_real_mac == [] and not remote.control.active()
    asyncio.run(go())


# ---------------------------------------------------------------------------------------------------- another Mac
def test_show_screen_on_another_mac_end_to_end(tmp_path, no_real_mac):
    """A Mac joins as a node with --allow-screen; from the iPhone: Show Screen (Face ID), a picture, a click, End.
    The same gateway refuses a second device, refuses after that Mac turns it off, and ends when its banner says Stop."""
    async def go():
        core, fe = _web(tmp_path)
        async with TestClient(TestServer(fe.app)) as c:
            url = str(c.make_url("")).rstrip("/")
            cfg = await node.join(url, nodes.invite("Studio Mac"), [], False, allow_screen=True)
            assert cfg["screen"]
            task = asyncio.create_task(node.serve_once(cfg))
            for _ in range(50):
                if "studio-mac" in nodes.HUB.live:
                    break
                await asyncio.sleep(0.05)
            _as(c, "phone-tok")
            row = (await (await c.get("/api/nodes")).json())["nodes"][0]
            assert "screen" in row["can"] and row["online"]
            base = "/api/nodes/studio-mac"
            assert (await c.get(base + "/screen")).status == 409           # nothing before the start
            r = await c.post(base + "/control/start", headers=H, json={})
            assert r.status == 403 and (await r.json())["face"]            # the tap needs Face ID
            r = await c.post(base + "/control/start", headers=H, json={"face": "ok"})
            assert r.status == 200, await r.text()
            assert remote.control.active() and "Your iPhone" in remote.control.banner   # that Mac's own banner
            r = await c.get(base + "/screen")
            assert r.status == 200 and await r.read() == JPEG
            r = await c.post(base + "/control/input", headers=H, json={"events": [{"type": "double", "x": .3, "y": .6}]})
            assert r.status == 200 and no_real_mac == [{"type": "double", "x": .3, "y": .6}]
            assert (await (await c.get(base + "/control")).json())["active"]
            _as(c, "window-tok")                           # a second device: busy, and its ask can't take over
            assert (await (await c.get(base + "/control")).json())["busy"]
            assert (await c.post(base + "/control/input", headers=H, json={"type": "click", "x": .1, "y": .1})).status == 409
            assert len(no_real_mac) == 1
            _as(c, "phone-tok")
            await c.post(base + "/control/end", headers=H, json={})
            for _ in range(40):
                if not remote.control.active():
                    break
                await asyncio.sleep(0.05)
            assert not remote.control.active()             # ended on that Mac too
            assert (await c.post(base + "/control/input", headers=H, json={"type": "click", "x": .1, "y": .1})).status == 409
            # started again, then that Mac stops it (its banner's Stop): the next picture says it ended
            assert (await c.post(base + "/control/start", headers=H, json={"face": "ok"})).status == 200
            remote.control.end("stopped on the Mac")
            r = await c.get(base + "/screen")
            assert r.status == 409 and (await r.json())["ended"]
            assert not nodes.SEATS["studio-mac"].active()
            # that Mac turns screen sharing off: refused there, whatever the gateway still thinks
            assert (await c.post(base + "/control/start", headers=H, json={"face": "ok"})).status == 200
            node.save({**node.load(), "screen": False})
            r = await c.post(base + "/control/input", headers=H, json={"type": "click", "x": .1, "y": .1})
            assert r.status == 409 and len(no_real_mac) == 1
            assert "screen.input" not in (tmp_path / "node" / "activity.log").read_text()   # typing isn't logged
            assert nodes.revoke("studio-mac")
            await asyncio.wait_for(task, 5)
    asyncio.run(go())


def test_gateway_seat_times_out(tmp_path, no_real_mac):
    seat = remote.Control(local=False)
    seat.start("phone-tok", "Your iPhone")
    assert not hasattr(seat, "banner")                     # the gateway's record shows nothing on the main Mac
    with pytest.raises(remote.RemoteError):
        seat.start("window-tok", "Your MacBook Air")
    seat.last = time.time() - remote.IDLE - 1
    seat.start("window-tok", "Your MacBook Air")
    assert seat.active("window-tok") and not seat.active("phone-tok")


def test_control_code_is_a_safety_file_and_typing_is_never_journaled():
    from yolkee import devmode, journal
    for f in ("yolkee/node.py", "yolkee/nodes.py", "yolkee/remote.py", "yolkee/api/devices.py"):
        assert devmode.AUTO_NO.search(f), f                 # a change waits for the owner's tap
    assert devmode.UI_RISKY.search("post(`/api/nodes/${id}/control/start`)")
    assert journal.NEVER.match("/api/nodes/studio-mac/control/input") and journal.NEVER.match("/api/control/input")
