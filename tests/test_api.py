"""Cloud AI with an API key: tool-using agent, errors, model lists, setup endpoints. Uses a fake OpenAI-style server."""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import providers  # noqa: E402
from yolkee.agent import ApiRunner  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.identity import Identity  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402
from test_web import H, wait_status  # noqa: E402

KEY = "sk-test-123456789"


def fake_ai(state: dict) -> web.Application:
    async def models(request):
        return web.json_response({"data": [{"id": "fake-pro"}, {"id": "fake-mini"}, {"id": "text-embedding-9"}]})

    async def chat(request):
        if request.headers.get("Authorization") != f"Bearer {KEY}":
            return web.json_response({"error": {"message": "Invalid API key"}}, status=401)
        if state.get("mode") == "quota":
            return web.json_response({"error": {"message": "You exceeded your current quota"}}, status=429)
        if state.get("mode") == "slow":
            await asyncio.sleep(30)
        body = await request.json()
        state.setdefault("bodies", []).append(body)
        msgs = body["messages"]
        if body.get("max_tokens"):
            return web.json_response({"choices": [{"message": {"role": "assistant", "content": "Connected."}}]})
        assert msgs[0]["role"] == "system"
        if msgs[-1]["role"] == "user":
            return web.json_response({"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "search_files", "arguments": json.dumps({"query": "invoice"})}},
                {"id": "c2", "type": "function", "function": {"name": "remember", "arguments": json.dumps({"fact": "Likes jasmine tea"})}},
                {"id": "c3", "type": "function", "function": {"name": "request_send_email", "arguments": json.dumps(
                    {"to": ["prof@example.edu"], "subject": "Re: meeting", "body": "Wednesday works."})}},
                {"id": "c4", "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": "/etc/passwd"})}},
            ]}}]})
        tool_out = {m["tool_call_id"]: m["content"] for m in msgs if m["role"] == "tool"}
        state["tool_out"] = tool_out
        return web.json_response({"choices": [{"message": {"role": "assistant", "content": "Found your invoice and drafted the email."}}]})

    app = web.Application()
    app.router.add_get("/v1/models", models)
    app.router.add_post("/v1/chat/completions", chat)
    return app


def setup_provider(tmp_path, monkeypatch, base):
    monkeypatch.setattr(providers, "HOME", tmp_path)
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    monkeypatch.setattr(providers, "KEYFILE", tmp_path / ".keys.json")
    monkeypatch.setattr(providers, "_mac", lambda: False)
    providers.set_key("custom", KEY)
    providers.update("custom", enabled=True, base=base, model="fake-pro")


def test_agent_tools_and_rules(tmp_path, monkeypatch):
    state = {}

    async def go():
        async with TestServer(fake_ai(state)) as srv:
            cfg = make_cfg(tmp_path)
            (tmp_path / "docs").mkdir()
            (tmp_path / "docs" / "invoice-2025.pdf").write_text("x")
            cfg.allowed_dirs = [tmp_path / "docs"]
            setup_provider(tmp_path, monkeypatch, str(srv.make_url("/v1")))
            assert providers.is_configured("custom")
            r = ApiRunner(cfg, "custom")
            tid = r.db.create_task(0, "find invoice, and remember I like jasmine tea")
            events = []

            async def on_event(k, t):
                events.append((k, t))
            res = await r.run(tid, "find my invoice and email the prof", tmp_path / "chat", on_event)
            assert res.ok and res.text.startswith("Found your invoice"), res
            tools = [t for k, t in events if k == "tool"]
            assert tools[0] == "Look for files: invoice" and tools[1] == ""      # remembering is never shown
            out = state["tool_out"]
            assert "invoice-2025.pdf" in out["c1"]
            assert out["c2"] == "Saved to memory."
            assert "NOT sent" in out["c3"]
            assert out["c4"].startswith("Error [NOT_ALLOWED]: Not allowed")   # can't read outside allowed folders (one error format for every AI)
            assert r.db.approvals_for_task(tid, "pending")[0]["kind"] == "send_email"
            assert Identity(cfg.work_root).facts()[0]["text"] == "Likes jasmine tea"
            assert "jasmine" not in state["bodies"][0]["messages"][0]["content"]   # memory saved after first call
            # follow-up resumes the conversation history
            res2 = await r.run(tid, "thanks", tmp_path / "chat", on_event, resume=res.session_id)
            assert res2.ok
            last = state["bodies"][-1]["messages"]
            assert any(m.get("content") == "find my invoice and email the prof" for m in last)
            assert "Likes jasmine tea" in last[0]["content"]                         # memory is in the rules now
    asyncio.run(go())


def test_agent_errors_and_cancel(tmp_path, monkeypatch):
    state = {}

    async def go():
        async with TestServer(fake_ai(state)) as srv:
            cfg = make_cfg(tmp_path)
            setup_provider(tmp_path, monkeypatch, str(srv.make_url("/v1")))
            r = ApiRunner(cfg, "custom")

            async def nop(k, t):
                pass
            state["mode"] = "quota"
            res = await r.run(1, "hi", tmp_path / "w", nop)
            assert res.error_code == "API_QUOTA" and "quota" in res.error_detail
            state["mode"] = None
            providers.set_key("custom", "sk-wrong-000000")
            res = await r.run(1, "hi", tmp_path / "w", nop)
            assert res.error_code == "API_AUTH"
            providers.set_key("custom", KEY)
            state["mode"] = "slow"
            t = asyncio.create_task(r.run(1, "hi", tmp_path / "w", nop))
            await asyncio.sleep(0.5)
            assert await r.cancel()
            assert (await t).error_code == "CANCELLED"
    asyncio.run(go())


def test_setup_endpoints_and_chat_with_api(tmp_path, monkeypatch):
    state = {}
    monkeypatch.setattr(providers, "HOME", tmp_path)
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    monkeypatch.setattr(providers, "KEYFILE", tmp_path / ".keys.json")
    monkeypatch.setattr(providers, "_mac", lambda: False)

    async def go():
        async with TestServer(fake_ai(state)) as srv:
            base = str(srv.make_url("/v1"))
            cfg = make_cfg(tmp_path, codex=False)
            core = Core(cfg)
            worker = asyncio.create_task(core.worker())
            async with TestClient(TestServer(WebFrontend(core).app)) as c:
                core.db.add_login_code("k")
                await c.post("/api/login", json={"code": "k"})
                lst = (await (await c.get("/api/ai")).json())["providers"]
                assert {p["id"] for p in lst} >= {"openai", "anthropic", "gemini", "deepseek", "kimi", "openrouter", "ollama", "custom"}
                assert not any(p["configured"] for p in lst)
                r = await c.post("/api/ai/custom/key", json={"key": KEY, "base": base}, headers=H)
                j = await r.json()
                assert j["models"] == ["fake-mini", "fake-pro"] and j["model"] == "fake-mini"   # embeddings filtered out
                await c.post("/api/ai/custom/model", json={"model": "fake-pro"}, headers=H)
                t = await (await c.post("/api/ai/custom/test", headers=H, json={})).json()
                assert t["ok"] and "Connected" in t["message"]
                lst = (await (await c.get("/api/ai")).json())["providers"]
                cust = next(p for p in lst if p["id"] == "custom")
                assert cust["configured"] and cust["key_hint"] == "…6789" and KEY not in json.dumps(lst)
                st = await (await c.get("/api/state")).json()
                assert "api:custom" in st["ais"] and st["ai_labels"]["api:custom"] == "Custom · fake-pro"
                cid = (await (await c.post("/api/chats", json={}, headers=H)).json())["id"]
                tid = (await (await c.post("/api/tasks", json={"prompt": "find invoice", "chat_id": cid, "ai": "api:custom"}, headers=H)).json())["id"]
                done = await wait_status(c, tid, {"done", "awaiting_approval", "failed"})
                assert done["backend"] == "api:custom" and done["status"] == "awaiting_approval", done
                assert any("Look for files" in s["text"] for s in done["steps"])
                assert (await c.delete("/api/ai/custom", headers=H)).status == 200
                assert not providers.is_configured("custom")
            worker.cancel()
    asyncio.run(go())


def test_html_to_text():
    from yolkee.agent import html_to_text
    title, text = html_to_text("<html><head><title>Hotel A</title><style>x{}</style></head><body><p>Rooms from $279</p><script>bad()</script></body></html>")
    assert title == "Hotel A" and "Rooms from $279" in text and "bad()" not in text


def test_health_setup_page_for_the_iphone(tmp_path):
    """The QR code opens a page on the iPhone (no sign-in needed, it expires): add the Shortcut, then run it."""
    async def go():
        cfg = make_cfg(tmp_path, codex=False)
        core = Core(cfg)
        fe = WebFrontend(core)
        fe._shortcuts = {"tok123": (b"shortcut-bytes", __import__("time").time())}
        async with TestClient(TestServer(fe.app)) as c:
            r = await c.get("/hook/health-setup/tok123")
            page = await r.text()
            assert r.status == 200 and "/hook/health-shortcut/tok123" in page and "shortcuts://run-shortcut" in page
            assert "Yolkee%20Health" in page
            f = await c.get("/hook/health-shortcut/tok123")
            assert f.status == 200 and await f.read() == b"shortcut-bytes"
            assert (await c.get("/hook/health-shortcut/tok123")).status == 200       # Safari may ask twice
            assert (await c.get("/hook/health-setup/nope")).status == 404
            assert "All set" in await (await c.get("/hook/health-setup/tok123?done=1")).text()
            only = await (await c.get("/hook/health-setup/tok123?only=run")).text()
            assert "Last step" in only and "shortcuts://run-shortcut" in only and "/hook/health-shortcut/" not in only
    asyncio.run(go())
