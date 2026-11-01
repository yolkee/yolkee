"""End-to-end web tests: sign in → setup → submit with each AI → follow → files → approve → failures."""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import mailer  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}


async def wait_status(c, tid, statuses, timeout=15):
    for _ in range(timeout * 10):
        j = await (await c.get(f"/api/tasks/{tid}")).json()
        if j["status"] in statuses:
            return j
        await asyncio.sleep(0.1)
    raise AssertionError(f"task {tid} stuck at {j['status']}")


def test_web_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "ok")
    monkeypatch.setenv("FAKE_CODEX_MODE", "ok")
    sent = []
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: sent.append(a) or "ok")
    monkeypatch.setattr(mailer, "check_access", lambda: "2")

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(webfe.app)) as c:
            assert (await c.get("/api/tasks")).status == 401
            assert (await c.get("/setup")).status == 200
            assert (await c.post("/api/login", json={"code": "wrong"})).status == 400
            core.db.add_login_code("abc123")
            assert (await c.post("/api/login", json={"code": "abc123"})).status == 200
            assert (await c.post("/api/login", json={"code": "abc123"})).status == 400   # one use only
            assert (await c.post("/api/tasks", json={"prompt": "x"})).status == 403       # header required

            # Setup page data
            s = await (await c.get("/api/setup")).json()
            ids = {i["id"]: i for i in s["items"]}
            assert ids["claude"]["status"] == "ok" and ids["codex"]["status"] == "ok" and s["ready"]
            assert s["ais"] == ["claude"]                    # one cloud AI in use; ChatGPT is still found
            st = await (await c.get("/api/state")).json()
            assert st["ai_choice"]["cloud"] == "claude" and [f["id"] for f in st["ai_choice"]["found"]] == ["claude", "codex"]
            m = await (await c.post("/api/setup/test-mail", headers=H, json={})).json()
            assert m["ok"]
            assert (await c.get("/api/setup/qr")).status == 400           # no private link yet
            core.cfg.web_url = "https://mac.tail1.ts.net"
            q = await (await c.get("/api/setup/qr")).json()
            assert q["svg"].lstrip().startswith("<?xml") or "<svg" in q["svg"]
            assert q["url"].startswith("https://mac.tail1.ts.net/login?code=")

            # Setup "Test" button for each AI
            for ai in ("claude", "codex"):
                tid = (await (await c.post("/api/setup/test-ai", json={"ai": ai}, headers=H)).json())["id"]
                j = await wait_status(c, tid, {"done", "failed"})
                assert j["status"] == "done" and j["backend"] == ai

            # Default AI setting
            assert (await (await c.post("/api/settings", json={"default_ai": "codex"}, headers=H)).json())["default_ai"] == "codex"
            tid = (await (await c.post("/api/tasks", json={"prompt": "find invoices"}, headers=H)).json())["id"]
            j = await wait_status(c, tid, {"done"})
            assert j["backend"] == "codex" and "a.pdf" in j["result"]
            tid = (await (await c.post("/api/tasks", json={"prompt": "find invoices", "ai": "claude"}, headers=H)).json())["id"]
            j = await wait_status(c, tid, {"done"})
            assert j["backend"] == "claude" and any("mdfind" in s["text"] for s in j["steps"])

            # Files + path traversal
            wd = Path(core.db.get_task(tid)["workdir"])
            (wd / "report.csv").write_text("a,b\n1,2\n")
            assert (await c.get(f"/api/files/{tid}/report.csv")).status == 200
            assert (await c.get(f"/api/files/{tid}/..%2F..%2Fd.db")).status == 404
            assert (await c.get(f"/api/files/{tid}/.mcp-gate.json")).status == 404

            # Approval
            aid, h = core.db.create_approval(tid, "send_email", {"to": ["w@x.edu"], "cc": [], "subject": "Re", "body": "OK"})
            core.db.update_task(tid, status="awaiting_approval")
            assert (await c.post(f"/api/approvals/{aid}/approve", json={"hash": "0" * 64}, headers=H)).status == 409
            assert (await c.post(f"/api/approvals/{aid}/approve", json={"hash": h}, headers=H)).status == 200
            assert (await c.post(f"/api/approvals/{aid}/approve", json={"hash": h}, headers=H)).status == 409
            assert len(sent) == 1
            assert (await (await c.get(f"/api/tasks/{tid}")).json())["status"] == "done"

            # Claude out of usage → clear message → retry with ChatGPT
            monkeypatch.setenv("FAKE_MODE", "quota")
            tid2 = (await (await c.post("/api/tasks", json={"prompt": "again", "ai": "claude"}, headers=H)).json())["id"]
            j = await wait_status(c, tid2, {"failed"})
            assert j["error_code"] == "QUOTA_EXHAUSTED" and "never switch to paid API" in j["error_text"]
            tid3 = (await (await c.post(f"/api/tasks/{tid2}/retry", json={"ai": "codex"}, headers=H)).json())["id"]
            j = await wait_status(c, tid3, {"done"})
            assert j["backend"] == "codex" and j["prompt"] == "again"

            # Stop
            monkeypatch.setenv("FAKE_MODE", "slow")
            tid4 = (await (await c.post("/api/tasks", json={"prompt": "slow", "ai": "claude"}, headers=H)).json())["id"]
            await wait_status(c, tid4, {"running"})
            await asyncio.sleep(1)
            assert (await (await c.post(f"/api/tasks/{tid4}/stop", headers=H, json={})).json())["ok"]
            assert (await wait_status(c, tid4, {"cancelled"}))["can_continue"] is True

            await c.post("/api/logout", headers=H, json={})
            assert (await c.get("/api/tasks")).status == 401
        worker.cancel()

    asyncio.run(go())


def test_no_ai_installed(tmp_path):
    async def go():
        cfg = make_cfg(tmp_path, codex=False)
        cfg.claude_bin = str(tmp_path / "missing")
        core = Core(cfg)
        webfe = WebFrontend(core)
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            s = await (await c.get("/api/setup")).json()
            assert not s["ready"] and {i["id"]: i["status"] for i in s["items"]}["claude"] == "missing"
            tid = (await (await c.post("/api/tasks", json={"prompt": "x"}, headers=H)).json())["id"]
            j = await wait_status(c, tid, {"failed"})
            assert j["error_code"] == "NO_BACKEND" and "Settings" in j["error_text"]
        worker.cancel()
    asyncio.run(go())


def test_tailscale_identity_check(tmp_path):
    async def go():
        cfg = make_cfg(tmp_path)
        cfg.tailscale_login = "me@example.com"
        async with TestClient(TestServer(WebFrontend(Core(cfg)).app)) as c:
            assert (await c.get("/api/ping", headers={"Tailscale-User-Login": "other@x.com"})).status == 403
            assert (await c.get("/api/ping", headers={"Tailscale-User-Login": "Me@example.com"})).status == 200
    asyncio.run(go())


def test_photo_upload(tmp_path, monkeypatch):
    import json as _json
    monkeypatch.setenv("FAKE_MODE", "ok")
    monkeypatch.setenv("FAKE_CODEX_MODE", "ok")
    args_file = tmp_path / "codex-args.json"
    monkeypatch.setenv("FAKE_CODEX_ARGS_FILE", str(args_file))

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("pic1")
            await c.post("/api/login", json={"code": "pic1"})
            png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
            assert (await c.post("/api/upload", data=png, headers={**H, "X-Filename": "a.exe"})).status == 400
            assert (await c.post("/api/upload", data=png)).status == 403
            r = await (await c.post("/api/upload", data=png, headers={**H, "X-Filename": "My%20cat.png"})).json()
            assert r["name"] == "My cat.png" and "/" not in r["id"]
            assert (await c.get(r["url"])).status == 200
            assert (await c.get("/api/uploads/..%2F..%2Fd.db")).status == 404
            # photo only, no text
            tid = (await (await c.post("/api/tasks", json={"prompt": "", "attachments": [r["id"], "../evil"], "ai": "codex"},
                                       headers=H)).json())["id"]
            j = await wait_status(c, tid, {"done"})
            assert j["attachments"][0]["name"] == "My cat.png" and len(j["attachments"]) == 1
            wd = Path(core.db.get_task(tid)["workdir"])
            assert (wd / "attachments" / "My cat.png").read_bytes() == png
            argv = _json.loads(args_file.read_text())["argv"]
            assert argv[argv.index("--image") + 1].endswith("attachments/My cat.png")
            assert "attachments/My cat.png" in argv[-1]
            assert not any(f["name"].startswith("attachments/") for f in j["files"])   # originals aren't "new files"
            # retry keeps the photo; Claude gets the path in the prompt
            tid2 = (await (await c.post(f"/api/tasks/{tid}/retry", json={"ai": "claude"}, headers=H)).json())["id"]
            j2 = await wait_status(c, tid2, {"done"})
            assert j2["attachments"][0]["name"] == "My cat.png"
        worker.cancel()

    asyncio.run(go())


def test_switches(tmp_path, monkeypatch):
    from yolkee import switches
    monkeypatch.setitem(switches.DEFAULTS, "mail", False)
    monkeypatch.setattr(mailer, "check_access", lambda: "2")
    monkeypatch.setattr(switches, "apply_keep_awake", lambda: True)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("sw1")
            await c.post("/api/login", json={"code": "sw1"})
            s = await (await c.get("/api/setup")).json()
            assert "test" not in str([i.get("actions") for i in s["items"]]).lower()
            items = {i["id"]: i for i in s["items"]}
            assert items["mail"]["status"] == "off" and items["power"]["status"] == "ok"
            assert items["claude"]["on"] and items["claude"]["listed"]
            # Mail off → Yolkee can't touch email
            try:
                mailer.search_mail("x")
                raise AssertionError("should be blocked")
            except mailer.MailError as e:
                assert "turned off" in str(e)
            j = await (await c.post("/api/switch", json={"name": "mail", "on": True}, headers=H)).json()
            assert j["ok"]
            assert {i["id"]: i for i in (await (await c.get("/api/setup")).json())["items"]}["mail"]["status"] == "ok"
            # a failing Mail check leaves the switch off with a clear reason
            def boom():
                raise mailer.MailError("Not authorized to send Apple events to Mail.")
            monkeypatch.setattr(mailer, "check_access", boom)
            r = await c.post("/api/switch", json={"name": "mail", "on": True}, headers=H)
            assert r.status == 400 and "Automation" in (await r.json())["error"]
            assert switches.get("mail") is False
            # one cloud AI: picking ChatGPT puts it in Claude's place (Claude stays found); no per-AI switches
            j = await (await c.post("/api/settings", json={"cloud_ai": "codex"}, headers=H)).json()
            assert j["cloud"] == "codex" and core.cfg.default_backend == "codex"
            assert (await (await c.get("/api/state")).json())["ais"] == ["codex"]
            assert (await c.post("/api/switch", json={"name": "ai:codex", "on": False}, headers=H)).status == 400
            await c.post("/api/settings", json={"cloud_ai": "claude"}, headers=H)
            # remove a subscription from the list, then add it back
            await c.post("/api/switch", json={"name": "remove:claude", "on": False}, headers=H)
            it = {i["id"]: i for i in (await (await c.get("/api/setup")).json())["items"]}
            assert not it["claude"]["listed"]
            await c.post("/api/switch", json={"name": "add:claude", "on": True}, headers=H)
            it = {i["id"]: i for i in (await (await c.get("/api/setup")).json())["items"]}
            assert it["claude"]["listed"] and it["claude"]["on"]
            await c.post("/api/switch", json={"name": "keep_awake", "on": False}, headers=H)
            assert switches.get("keep_awake") is False
            assert (await c.post("/api/switch", json={"name": "nope", "on": True}, headers=H)).status == 400
            # Screen View: off by default, needs macOS permission, view only
            from yolkee import screen
            assert (await c.get("/api/screen")).status == 403
            monkeypatch.setattr(screen, "allowed", lambda: False)
            monkeypatch.setattr(screen, "ask", lambda: False)
            r = await c.post("/api/switch", json={"name": "screen", "on": True}, headers=H)
            assert r.status == 400 and "Screen Recording" in (await r.json())["error"]
            monkeypatch.setattr(screen, "allowed", lambda: True)
            monkeypatch.setattr(screen, "capture", lambda: b"\xff\xd8jpeg")
            assert (await c.post("/api/switch", json={"name": "screen", "on": True}, headers=H)).status == 200
            r = await c.get("/api/screen")
            assert r.status == 200 and r.content_type == "image/jpeg" and await r.read() == b"\xff\xd8jpeg"
    asyncio.run(go())


def test_voice_message_heard(tmp_path, monkeypatch):
    """Spoken messages: the AI's 'Heard:' line replaces the sound-alike transcript in the chat."""
    from yolkee import runners

    async def fake_run(self, tid, prompt, workdir, on_event, resume=None, images=None):
        assert "sound-alike" in prompt
        return runners.RunResult(True, "Heard: 帮我在星巴克点一杯拿铁\n好的，我来看看附近的星巴克。", "s1")
    monkeypatch.setattr(runners.ClaudeRunner, "run", fake_run)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("vh1")
            await c.post("/api/login", json={"code": "vh1"})
            tid = (await (await c.post("/api/tasks", headers=H, json={"prompt": "帮我在新八课点一杯拿铁", "ai": "claude",
                                                                       "voice": True})).json())["id"]
            j = await wait_status(c, tid, {"done"})
            assert j["prompt"] == "帮我在星巴克点一杯拿铁" and j["result"].startswith("好的") and "Heard" not in j["result"]
        worker.cancel()
    asyncio.run(go())


def test_mac_open_in_mail_and_send_without_lock(tmp_path, monkeypatch):
    """On the Mac: Open in Mail opens a real Mail draft; Send works with no Face ID Lock (no Touch ID wait)."""
    opened, sent = [], []
    monkeypatch.setattr(mailer, "open_draft", lambda to, subject, body, cc=None, sender="": opened.append((to, subject)) or "ok")
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: sent.append(a) or "ok")
    from yolkee import macauth
    monkeypatch.setattr(macauth, "confirm", lambda reason: (_ for _ in ()).throw(AssertionError("no Touch ID without a lock")))
    monkeypatch.setattr(WebFrontend, "on_mac", staticmethod(lambda request: True))

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("abc123")
            await c.post("/api/login", json={"code": "abc123"})
            for kind in ("handoff", "approve"):
                tid = core.db.create_task(0, "reply", None, "web", "claude", 0)
                aid, h = core.db.create_approval(tid, "send_email", {"to": ["a@example.org"], "cc": [], "subject": "Re: hi", "body": "Thanks!"})
                r = await c.post(f"/api/approvals/{aid}/{kind}", headers=H, json={"hash": h})
                assert r.status == 200, await r.text()
            assert opened == [(["a@example.org"], "Re: hi")]
            r = await c.post("/api/client-log", headers=H, json={"m": "boom", "w": "index:1:2", "h": "#/chat"})
            assert r.status == 200
    asyncio.run(go())
    assert sent, "Send went through"


def test_page_and_answers_travel_compressed(tmp_path):
    """The app page is ~1 MB: phones get it gzipped (~0.3 MB), and not at all when unchanged; big JSON is gzipped."""
    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            r = await c.get("/", headers={"Accept-Encoding": "gzip"}, auto_decompress=False)
            raw = await r.read()
            assert r.status == 200 and r.headers.get("Content-Encoding") == "gzip" and len(raw) < 490_000   # ~1.5 MB page; a phone downloads it again only when it changed
            r2 = await c.get("/", headers={"If-None-Match": r.headers["ETag"]})
            assert r2.status == 304
            assert "<html" in (await (await c.get("/", headers={"Accept-Encoding": "identity"})).text())
            core.db.add_login_code("abc123")
            assert (await c.post("/api/login", json={"code": "abc123"})).status == 200
            r3 = await c.get("/api/state", headers={"Accept-Encoding": "gzip"})
            assert r3.status == 200
    asyncio.run(go())


def test_what_you_do_is_written_down_for_learning(tmp_path, monkeypatch):
    from yolkee import journal, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("abc123")
            assert (await c.post("/api/login", json={"code": "abc123"})).status == 200
            r = await c.post("/api/goals", json={"title": "Read 20 minutes"}, headers=H)
            assert r.status == 200
            await c.post("/api/logins", json={"site": "x.com", "password": "hunter2"}, headers=H)
            lines = [e["line"] for e in journal.entries()]
            assert any("Read 20 minutes" in x for x in lines)
            assert not any("hunter2" in x or "abc123" in x for x in lines)
    asyncio.run(go())


def test_send_from_you_choose_and_cards_show_it(tmp_path, monkeypatch):
    """Inbox → Send From: pick the address new emails go from and how texts go; replies use the address they
    wrote to; draft cards say From."""
    from yolkee import messages, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(mailer, "accounts", lambda: [{"name": "iCloud", "email": "me@icloud.com"}, {"name": "Work", "email": "me@stateu.edu"}])
    monkeypatch.setattr(mailer, "received_by", lambda mid: "me@stateu.edu")
    monkeypatch.setattr(messages, "accounts", lambda: [{"id": "IM-1", "kind": "iMessage", "label": "me@icloud.com"}, {"id": "SMS-1", "kind": "SMS", "label": ""}])

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("abc123")
            assert (await c.post("/api/login", json={"code": "abc123"})).status == 200
            d = await (await c.get("/api/send-from")).json()
            assert d["mail_from"] == "me@icloud.com" and d["text_from"] == "IM-1" and len(d["mail"]) == 2
            assert (await c.post("/api/send-from", json={"mail_from": "me@stateu.edu", "text_from": "SMS-1"}, headers=H)).status == 200
            d = await (await c.get("/api/send-from")).json()
            assert d["mail_from"] == "me@stateu.edu" and d["text_from"] == "SMS-1"
            assert (await c.post("/api/send-from", json={"mail_from": "nope"}, headers=H)).status == 400
            assert core.sends_from({"to": ["a@b.com"]}) == "me@stateu.edu"
            assert core.sends_from({"to": ["a@b.com"], "reply_to": "42"}) == "me@stateu.edu"
    asyncio.run(go())


def test_text_goes_through_the_chosen_account(tmp_path, monkeypatch):
    from yolkee import messages, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    switches.put("text_from", "SMS-1")
    seen = {}

    class P:
        returncode = 0
        stderr = ""
    monkeypatch.setattr(messages.subprocess, "run", lambda args, **k: seen.update(args=args) or P())
    messages.send({"to": "+15550001111", "text": "hi"})
    assert seen["args"][-1] == "SMS-1" and "1st account whose id is viaId" in seen["args"][2]


def test_clear_really_clears_and_never_sends(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: sent.append(a) or "ok")

    async def go():
        core = Core(make_cfg(tmp_path))
        cid = core.db.create_chat("Email to Sam")
        tid = core.db.create_task(0, "write to Sam", None, "web", None, cid)
        core.db.update_task(tid, status="awaiting_approval", result="Draft")
        core.db.create_approval(tid, "send_email", {"to": ["sam@example.com"], "subject": "Hi", "body": "Hello"})
        cid2 = core.db.create_chat("Done chat")
        t2 = core.db.create_task(0, "x", None, "web", None, cid2)
        core.db.update_task(t2, status="done", result="ok")
        n = await core.clear_finished()
        assert n >= 2 and core.db.list_chats() == [] and core.db.pending_approvals() == [] and sent == []
    asyncio.run(go())


def test_dont_send_makes_the_draft_disappear(tmp_path, monkeypatch):
    """Don't Send: no "Not sent" leftovers — the draft (and earlier versions of it) go; an empty chat goes too."""
    sent = []
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: sent.append(a) or "ok")

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("abc123")
            assert (await c.post("/api/login", json={"code": "abc123"})).status == 200
            # a chat with something else in it, plus a draft that was revised once
            cid = core.db.create_chat("Sam")
            t0 = core.db.create_task(0, "what's on today?", None, "web", None, cid)
            core.db.update_task(t0, status="done", result="Lunch at 1")
            t1 = core.db.create_task(0, "write to Sam", None, "web", None, cid)
            core.db.update_task(t1, status="done", result="Draft v1")
            a1 = core.db.create_approval(t1, "send_email", {"to": ["sam@example.com"], "subject": "Hi", "body": "v1"})
            core.db.finish_approval(a1 if isinstance(a1, int) else a1[0], "superseded", "")
            t2 = core.db.create_task(0, "shorter", None, "web", None, cid)
            core.db.update_task(t2, status="awaiting_approval", result="Draft v2")
            core.db.create_approval(t2, "send_email", {"to": ["sam@example.com"], "subject": "Hi", "body": "v2"})
            ap = core.db.pending_approvals()[0]
            j = await (await c.post(f"/api/approvals/{ap['id']}/reject", json={"hash": ap["hash"]}, headers=H)).json()
            assert j["removed"] and not j["chat_gone"] and sent == []
            assert [r["id"] for r in core.db.chat_tasks(cid)] == [t0]          # only the unrelated message stays
            # a chat that only had the draft disappears entirely
            cid2 = core.db.create_chat("Mom")
            t3 = core.db.create_task(0, "text mom", None, "web", None, cid2)
            core.db.update_task(t3, status="awaiting_approval", result="Draft")
            core.db.create_approval(t3, "send_message", {"to": "+15550001111", "text": "hi"})
            ap = core.db.pending_approvals()[0]
            j = await (await c.post(f"/api/approvals/{ap['id']}/reject", json={"hash": ap["hash"]}, headers=H)).json()
            assert j["chat_gone"] and not core.db.get_chat(cid2)
    asyncio.run(go())


def test_change_who_an_email_goes_to_in_the_card(tmp_path):
    async def go():
        core = Core(make_cfg(tmp_path))
        cid = core.db.create_chat("x")
        tid = core.db.create_task(0, "write", None, "web", None, cid)
        core.db.create_approval(tid, "send_email", {"to": ["sam@example.com", "amy@example.com"], "subject": "Hi", "body": "Hello"})
        a = core.db.pending_approvals()[0]
        _, h = await core.edit_email(a["id"], a["hash"], "Hello there", "Hi!", ["amy@example.com"], ["boss@example.com"])
        p = json.loads(core.db.get_approval(a["id"])["payload"])
        assert p["to"] == ["amy@example.com"] and p["cc"] == ["boss@example.com"] and p["subject"] == "Hi!" and p["body"] == "Hello there"
        for bad in (["not an email"], []):
            try:
                await core.edit_email(a["id"], h, "x", None, bad, None)
                raise AssertionError("should refuse")
            except ValueError:
                pass
    asyncio.run(go())


def test_long_instructions_are_folded_under_a_short_line(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "ok")

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("abc123")
            assert (await c.post("/api/login", json={"code": "abc123"})).status == 200
            long = ("Work on the page that's open in your browser (https://www.ubereats.com/search?pl=JTdCJTIyYWRk" + "x" * 300 +
                    "): start with browser_read, then do this: find good food nearby. Ask me first before anything that pays.")
            j = await (await c.post("/api/tasks", json={"prompt": long, "new_chat": True}, headers=H)).json()
            t = core.db.get_task(j["id"])
            assert t["label"] and len(t["label"]) <= 66 and "http" not in t["label"] and t["prompt"] == long
            j2 = await (await c.post("/api/tasks", json={"prompt": long, "new_chat": True, "label": "帮我找附近好吃的"}, headers=H)).json()
            assert core.db.get_task(j2["id"])["label"] == "帮我找附近好吃的"
    asyncio.run(go())


def test_home_screen_icon_is_inside_the_page(tmp_path):
    """iOS keeps the icon from the page itself: it never has to reach the Mac at that moment (no letter 'Y')."""
    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            html = await (await c.get("/")).text()
            assert '<link rel="apple-touch-icon" sizes="180x180" href="data:image/png;base64,' in html
            assert (await c.get("/apple-touch-icon.png")).status == 200          # and still at its address
    asyncio.run(go())
