"""Signing in from the phone: Yolkee relays the sign-in link and the pasted code to the CLI on the Mac."""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import runners, setup_check  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}
FAKE_LOGIN = r'''#!/usr/bin/env python3
import sys
print("Select login method:\n > 1. Claude account with subscription\n   2. Anthropic Console account", flush=True)
sys.stdin.readline()
print("Browser didn't open? Use the url below to sign in:\n\nhttps://claude.ai/oauth/authorize?code=true&client_id=abc&state=xyz\n", flush=True)
print("Paste code here if prompted > ", end="", flush=True)
code = sys.stdin.readline().strip()
open(sys.argv[0] + ".code", "w").write(code)
print("Login successful." if code == "good#123" else "Invalid code", flush=True)
sys.exit(0 if code == "good#123" else 1)
'''
FAKE_CODEX = r'''#!/usr/bin/env python3
import sys, time
if sys.argv[1:3] == ["login", "status"]:
    print("Logged in using ChatGPT"); sys.exit(0)
print("Follow these steps to sign in with ChatGPT using device code authorization:", flush=True)
print("1. Open this link in your browser and sign in to your account\n   https://auth.openai.com/codex/device", flush=True)
print("2. Enter this one-time code (expires in 15 minutes)\n   WXYZ-12345", flush=True)
time.sleep(1.5)
print("Successfully logged in", flush=True)
'''


def test_sign_in_from_phone(tmp_path, monkeypatch):
    claude = tmp_path / "claude"
    claude.write_text(FAKE_LOGIN)
    claude.chmod(0o755)
    codex = tmp_path / "codex"
    codex.write_text(FAKE_CODEX)
    codex.chmod(0o755)
    monkeypatch.setattr(setup_check, "claude_signed_in", lambda b: "yes")

    async def go():
        cfg = make_cfg(tmp_path)
        cfg.claude_bin, cfg.codex_bin = str(claude), str(codex)
        core = Core(cfg)
        webfe = WebFrontend(core)
        webfe.on_mac = staticmethod(lambda request: False)        # pretend we're the phone
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("si1")
            await c.post("/api/login", json={"code": "si1"})
            job = await (await c.post("/api/setup/action", json={"action": "login_claude"}, headers=H)).json()
            for _ in range(50):
                j = await (await c.get(f"/api/setup/jobs/{job['id']}")).json()
                if j["ask"]:
                    break
                await asyncio.sleep(0.1)
            assert j["link"].startswith("https://claude.ai/oauth/authorize") and j["item"] == "claude"
            # the other device sees the same job
            all_jobs = (await (await c.get("/api/setup/jobs")).json())["jobs"]
            assert any(x["id"] == job["id"] for x in all_jobs)
            # tapping Sign In again joins the running one
            again = await (await c.post("/api/setup/action", json={"action": "login_claude"}, headers=H)).json()
            assert again["id"] == job["id"]
            assert (await c.post(f"/api/setup/jobs/{job['id']}/input", json={"text": "good#123"}, headers=H)).status == 200
            for _ in range(50):
                j = await (await c.get(f"/api/setup/jobs/{job['id']}")).json()
                if j["status"] in ("done", "failed"):
                    break
                await asyncio.sleep(0.1)
            assert j["status"] == "done", j
            assert Path(str(claude) + ".code").read_text() == "good#123"

            # ChatGPT from the phone: device code
            job = await (await c.post("/api/setup/action", json={"action": "login_codex"}, headers=H)).json()
            for _ in range(60):
                j = await (await c.get(f"/api/setup/jobs/{job['id']}")).json()
                if j["status"] in ("done", "failed"):
                    break
                if j["code"]:
                    seen = j
                await asyncio.sleep(0.1)
            assert seen["code"] == "WXYZ-12345" and seen["link"] == "https://auth.openai.com/codex/device"
            assert j["status"] == "done", j
    asyncio.run(go())


COLOR_CODEX = r'''#!/usr/bin/env python3
import sys, time
if sys.argv[1:3] == ["login", "status"]:
    print("Logged in using ChatGPT"); sys.exit(0)
print("\x1b[1mOpen\x1b[0m \x1b[36mhttps://auth.openai.com/codex/device\x1b[0m", flush=True)
print("Code: \x1b[94mABCD-98765\x1b[0m", flush=True)
time.sleep(1); print("Successfully logged in", flush=True)
'''
FALLBACK_CODEX = r'''#!/usr/bin/env python3
import sys, time
if sys.argv[1:3] == ["login", "status"]:
    print("Not logged in"); sys.exit(1)
print("Starting local login server on http://localhost:1455.", flush=True)
print("If your browser did not open, navigate to this URL: https://auth.openai.com/oauth/authorize?x=1", flush=True)
time.sleep(60)
'''
OLD_CODEX = r'''#!/usr/bin/env python3
import sys
if sys.argv[1:3] == ["login", "status"]:
    print("Not logged in"); sys.exit(1)
print("error: unexpected argument '--device-auth' found", flush=True); sys.exit(2)
'''


def _run_codex_login(tmp_path, monkeypatch, script):
    from yolkee import actions as act
    codex = tmp_path / "codex"
    codex.write_text(script)
    codex.chmod(0o755)
    monkeypatch.setattr(act.Actions, "do_install_codex", lambda self, job, arg: asyncio.sleep(0))

    async def go():
        cfg = make_cfg(tmp_path)
        cfg.codex_bin = str(codex)
        a = act.Actions(cfg)
        job = a.start("login_codex", "", here=False)
        seen = {}
        for _ in range(80):
            d = job.to_dict()
            if d["code"]:
                seen = d
            if d["status"] in ("done", "failed"):
                return d, seen
            await asyncio.sleep(0.1)
        return job.to_dict(), seen
    return asyncio.run(go())


def test_codex_colored_code(tmp_path, monkeypatch):
    d, seen = _run_codex_login(tmp_path, monkeypatch, COLOR_CODEX)
    assert seen["code"] == "ABCD-98765" and seen["link"] == "https://auth.openai.com/codex/device"
    assert d["status"] == "done"


def test_codex_device_login_off(tmp_path, monkeypatch):
    d, _ = _run_codex_login(tmp_path, monkeypatch, FALLBACK_CODEX)
    assert d["status"] == "failed" and d["fix"].startswith("https://chatgpt.com") and "Device code" in d["message"]


def test_codex_too_old(tmp_path, monkeypatch):
    d, _ = _run_codex_login(tmp_path, monkeypatch, OLD_CODEX)
    assert d["status"] == "failed" and "from your Mac" in d["message"]
