"""Linking your computers: the first-run page can tell whether Tailscale is ready, and the "Only my Tailscale account"
switch (or TAILSCALE_LOGIN) lets only that account's devices in. The Mac itself always can, and only it can change it."""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import macs, setup_check, switches  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

ST = {"BackendState": "Running", "Self": {"UserID": 7, "DNSName": "air.tail1.ts.net."},
      "User": {"7": {"LoginName": "me@example.com"}, "9": {"LoginName": "labmate@example.com"}}, "Peer": {}}


def test_the_account_and_tailscale_state(monkeypatch):
    assert macs.self_login(ST) == "me@example.com"
    assert macs.self_login({}) == ""                                           # Tailscale off or signed out
    monkeypatch.setattr(setup_check, "tailscale_bin", lambda: None)
    assert macs.tailscale({}) == {"installed": False, "running": False}        # the page then says "Install Tailscale"
    monkeypatch.setattr(setup_check, "tailscale_bin", lambda: "/x/tailscale")
    assert macs.tailscale({"BackendState": "NeedsLogin"}) == {"installed": True, "running": False}
    assert macs.tailscale(ST) == {"installed": True, "running": True}


def test_only_my_tailscale_account(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(macs, "self_login", lambda st=None: "me@example.com")
    HOST = {"Host": "air.tail1.ts.net"}

    async def go():
        core = Core(make_cfg(tmp_path))
        web = WebFrontend(core)
        async with TestClient(TestServer(web.app)) as c:
            core.db.add_login_code("c1")
            assert (await c.post("/api/login", json={"code": "c1"})).status == 200
            tsh = lambda who: {**HOST, "Tailscale-User-Login": who, "X-Forwarded-For": "100.64.0.2"}
            # off: any device on the tailnet (even a friend's, shared in) gets through
            assert (await c.get("/api/ping", headers=tsh("labmate@example.com"))).status == 200
            # only the Mac itself can switch it on
            assert (await c.post("/api/tailscale/lock", json={"on": True}, headers={**H, **tsh("me@example.com")})).status == 403
            j = await (await c.post("/api/tailscale/lock", json={"on": True}, headers=H)).json()
            assert j["on"] and j["login"] == "me@example.com"
            assert (await c.get("/api/ping", headers=tsh("labmate@example.com"))).status == 403      # someone else's device
            assert (await c.get("/api/ping", headers=tsh("ME@example.com"))).status == 200          # yours, any letter case
            assert (await c.get("/api/ping", headers={**HOST, "X-Forwarded-For": "100.64.0.2"})).status in (403, 421)   # no identity at all
            assert (await c.get("/api/ping")).status == 200                                          # the Mac itself is never locked out
            # signed out of Tailscale while it's on: nobody gets in from outside, the Mac still can
            monkeypatch.setattr(macs, "self_login", lambda st=None: "")
            web._ts_login_at = 0.0
            assert (await c.get("/api/ping", headers=tsh("me@example.com"))).status == 403
            assert (await c.get("/api/ping")).status == 200
            # it can't be switched on while Tailscale has no account
            switches.put("tailscale_lock", False)
            assert (await c.post("/api/tailscale/lock", json={"on": True}, headers=H)).status == 400

    H = {"X-Yolkee": "1"}
    asyncio.run(go())
