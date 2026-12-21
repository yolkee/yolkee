"""Release hardening: where the AI can reach, what files render inline, which hosts are accepted, single-use orders."""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import netguard, runners  # noqa: E402
from yolkee.browser import Browser  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}


def test_netguard():
    for bad in ("http://127.0.0.1:8787/api/state", "http://localhost/x", "http://192.168.1.1/admin",
                "http://100.101.102.103/", "http://mac.tail1234.ts.net/", "file:///etc/passwd", "javascript:alert(1)",
                "https://evil.example.com/?d=" + "A" * 600):
        try:
            netguard.check(bad, resolve=False)
            raise AssertionError(bad)
        except netguard.Blocked:
            pass
    assert netguard.check("https://www.starbucks.com/menu", resolve=False).startswith("https://www.starbucks.com")


def test_claude_tool_scope(tmp_path):
    cfg = make_cfg(tmp_path)
    cfg.allow_python = False
    r = runners.ClaudeRunner(cfg)
    allowed, denied = r.allowed_tools(), r.disallowed_tools()
    assert "Read" not in allowed and "Read(./**)" in allowed
    for t in ("Bash(open:*)", "Bash(cp:*)", "Bash(python3:*)", "Bash(osascript:*)", "Bash(security:*)", "Bash(sqlite3:*)"):
        assert t in denied and t not in allowed
    assert f"Read(/{cfg.work_root}/identity/**)" in denied and "Read(~/Library/Keychains/**)" in denied
    assert "Glob" in denied and "Grep" in denied
    env = runners.clean_env()
    assert "YOLKEE_INTERNAL" not in env and "YOLKEE_DB" not in env
    cmd = r.build_cmd("hi", tmp_path / "w", 7, None)
    mcp = Path(cmd[cmd.index("--mcp-config") + 1])
    assert ".gate" in str(mcp) and (mcp.stat().st_mode & 0o077) == 0      # not in the task folder, private
    gate = json.loads(mcp.read_text())["mcpServers"]["gate"]["env"]
    assert "YOLKEE_INTERNAL" not in gate and Path(gate["YOLKEE_INTERNAL_FILE"]).stat().st_mode & 0o077 == 0
    runners.cleanup_gate(cfg, 7)
    assert not mcp.exists() and not Path(gate["YOLKEE_INTERNAL_FILE"]).exists()


def test_files_hosts_and_single_use_orders(tmp_path):
    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("sec1")
            await c.post("/api/login", json={"code": "sec1"})
            # a page made by the AI can't run scripts in Yolkee
            tid = core.db.create_task(0, "x", None, "web", "claude", None)
            wd = tmp_path / "wd"
            wd.mkdir()
            (wd / "evil.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>")
            (wd / "ok.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            core.db.update_task(tid, workdir=str(wd))
            r = await c.get(f"/api/files/{tid}/evil.svg")
            assert r.headers["Content-Disposition"].startswith("attachment") and "sandbox" in r.headers["Content-Security-Policy"]
            assert (await c.get(f"/api/files/{tid}/ok.png")).headers["Content-Disposition"].startswith("inline")
            # unknown Host header (DNS rebinding) refused
            assert (await c.get("/api/state", headers={"Host": "attacker.example"})).status == 421
            # Tailscale Funnel would make Yolkee public: anything that comes through it is refused
            assert (await c.get("/api/state", headers={"Tailscale-Funnel-Request": "?1"})).status == 403
            # Face ID can't be switched off without Face ID... and passwords can't be shown without it
            assert (await c.post("/api/logins/abc/reveal", headers=H, json={})).status == 403
        # one approval = one order, on that site
        b = Browser(core.db)
        aid, h = core.db.create_approval(tid, "purchase", {"site": "Starbucks", "summary": "Latte", "total": "$5",
                                                          "url": "https://www.starbucks.com/cart"})
        core.db.claim_approval(aid, h, "approved")
        assert not b.purchase_allowed(tid, "https://shop.evil.example/checkout")
        assert b.purchase_allowed(tid, "https://www.starbucks.com/checkout")
        b.spend_purchase(tid, "https://www.starbucks.com/checkout")
        assert not b.purchase_allowed(tid, "https://www.starbucks.com/checkout")
        assert json.loads(core.db.get_approval(aid)["payload"])["spent"] is True
    asyncio.run(go())


def test_touch_id_on_the_mac(monkeypatch):
    """On the Mac itself, Touch ID (or the Mac password) confirms instead of the iPhone."""
    import asyncio
    from yolkee import macauth
    from yolkee.web import WebFrontend

    class Req:
        remote, headers, cookies = "127.0.0.1", {}, {}

    class DB:
        def __init__(self, lock): self.lock = lock
        def list_sessions(self): return [{"passkey": '{"id":"x"}' if self.lock else ""}]

    class Fake:
        on_mac = staticmethod(lambda r: True)
        def __init__(self, lock): self.core = type("C", (), {"db": DB(lock)})()
    for answer, want in ((True, ""), (False, "Not confirmed.")):            # Face ID Lock on: the Mac asks Touch ID
        monkeypatch.setattr(macauth, "confirm", lambda reason, a=answer: a)
        assert asyncio.run(WebFrontend._face_check(Fake(True), Req(), {})) == want
    asked = []                                                               # lock off: your OK is enough, no prompt
    monkeypatch.setattr(macauth, "confirm", lambda reason: asked.append(1) or False)
    assert asyncio.run(WebFrontend._face_check(Fake(False), Req(), {})) == "" and not asked
