"""Connections over MCP: sign in (OAuth + PKCE with self-registration, or a token), read right away, and anything
that changes something becomes an approval card. Uses a fake MCP server with its own sign-in on this machine."""
import asyncio
import base64
import hashlib
import json
import socket
import sys
import threading
import time
import urllib.parse
from pathlib import Path

import pytest
from aiohttp import web

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import connectors, switches  # noqa: E402

TOOLS = [{"name": "search", "description": "Find pages", "inputSchema": {"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]},
          "annotations": {"readOnlyHint": True}},
         {"name": "create_page", "description": "Make a page", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}}}},
         {"name": "list_things", "description": "No hints given"}]


def fake_server():
    st = {"codes": {}, "tokens": {"good-token-0123456789abc"}, "refresh": {}, "calls": [], "clients": 0}
    app = web.Application()

    async def prm(r):
        return web.json_response({"resource": f"{base}/mcp", "authorization_servers": [base]})

    async def asm(r):
        return web.json_response({"issuer": base, "authorization_endpoint": f"{base}/authorize", "token_endpoint": f"{base}/token",
                                  "registration_endpoint": f"{base}/register", "code_challenge_methods_supported": ["S256"]})

    async def register(r):
        st["clients"] += 1
        b = await r.json()
        assert b["token_endpoint_auth_method"] == "none"
        return web.json_response({"client_id": f"c{st['clients']}"}, status=201)

    async def authorize(r):                 # the person signs in and allows; we hand the code straight back
        q = r.query
        code = f"code{len(st['codes'])}"
        st["codes"][code] = q["code_challenge"]
        return web.json_response({"code": code, "state": q["state"]})

    async def token(r):
        f = await r.post()
        if f["grant_type"] == "authorization_code":
            ch = base64.urlsafe_b64encode(hashlib.sha256(f["code_verifier"].encode()).digest()).decode().rstrip("=")
            if st["codes"].pop(f["code"], None) != ch:
                return web.json_response({"error": "invalid_grant"}, status=400)
            st["tokens"].add("t1"); st["refresh"]["r1"] = True
            return web.json_response({"access_token": "t1", "refresh_token": "r1", "expires_in": 3600, "workspace_name": "Lab"})
        if f["grant_type"] == "refresh_token" and st["refresh"].pop(f["refresh_token"], None):
            st["tokens"].add("t2"); st["refresh"]["r2"] = True
            return web.json_response({"access_token": "t2", "refresh_token": "r2", "expires_in": 3600})
        return web.json_response({"error": "invalid_grant"}, status=400)

    async def mcp(r):
        auth = r.headers.get("Authorization", "")[7:]
        if auth not in st["tokens"]:
            return web.Response(status=401, headers={"WWW-Authenticate": 'Bearer resource_metadata="x"'})
        m = await r.json()
        if "id" not in m:
            return web.Response(status=202)
        if m["method"] == "initialize":
            return web.json_response({"jsonrpc": "2.0", "id": m["id"], "result": {"protocolVersion": "2025-06-18", "capabilities": {}}},
                                     headers={"Mcp-Session-Id": "s1"})
        assert r.headers.get("Mcp-Session-Id") == "s1"
        if m["method"] == "tools/list":
            body = {"jsonrpc": "2.0", "id": m["id"], "result": {"tools": TOOLS}}
            return web.Response(text=f"event: message\ndata: {json.dumps(body)}\n\n", content_type="text/event-stream")
        if m["method"] == "tools/call":
            st["calls"].append(m["params"])
            return web.json_response({"jsonrpc": "2.0", "id": m["id"], "result": {"content": [{"type": "text", "text": f"ran {m['params']['name']}"}]}})
        return web.json_response({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "no"}})

    queues = {}

    async def sse(r):                         # the older transport: say where to post, then stream the answers
        if r.headers.get("Authorization", "")[7:] not in st["tokens"] and r.path.startswith("/private"):
            return web.Response(status=401)
        resp = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await resp.prepare(r)
        q = asyncio.Queue(); sid = str(len(queues)); queues[sid] = q
        await resp.write(f"event: endpoint\ndata: /messages?s={sid}\n\n".encode())
        while True:
            m = await q.get()
            if m is None:
                break
            await resp.write(f"event: message\ndata: {json.dumps(m)}\n\n".encode())
        return resp

    async def messages(r):
        q = queues[r.query["s"]]
        m = await r.json()
        if "id" in m:
            res = ({"protocolVersion": "2024-11-05", "capabilities": {}} if m["method"] == "initialize" else
                   {"tools": TOOLS} if m["method"] == "tools/list" else
                   {"content": [{"type": "text", "text": f"sse {m['params']['name']}"}]})
            await q.put({"jsonrpc": "2.0", "id": m["id"], "result": res})
            if m["method"] != "initialize":
                await q.put(None)
        return web.Response(status=202)

    async def open_mcp(r):                    # no sign-in at all
        m = await r.json()
        if "id" not in m:
            return web.Response(status=202)
        res = {"protocolVersion": "2025-06-18"} if m["method"] == "initialize" else {"tools": TOOLS} if m["method"] == "tools/list" else \
            {"content": [{"type": "text", "text": "open ok"}]}
        return web.json_response({"jsonrpc": "2.0", "id": m["id"], "result": res})

    app.router.add_get("/sse", sse)
    app.router.add_post("/messages", messages)
    app.router.add_post("/open/mcp", open_mcp)
    app.router.add_post("/secret-abc/mcp", open_mcp)
    app.router.add_get("/.well-known/oauth-protected-resource/mcp", prm)
    app.router.add_get("/.well-known/oauth-authorization-server", asm)
    app.router.add_post("/register", register)
    app.router.add_get("/authorize", authorize)
    app.router.add_post("/token", token)
    app.router.add_post("/mcp", mcp)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    base = f"http://127.0.0.1:{port}"
    loop = asyncio.new_event_loop()

    def run():
        asyncio.set_event_loop(loop)
        runner = web.AppRunner(app)
        loop.run_until_complete(runner.setup())
        loop.run_until_complete(web.TCPSite(runner, "127.0.0.1", port).start())
        loop.run_forever()
    threading.Thread(target=run, daemon=True).start()
    time.sleep(0.4)
    return base, st


@pytest.fixture
def env(tmp_path, monkeypatch):
    base, st = fake_server()
    vault = {}
    from yolkee import keychain
    monkeypatch.setattr(keychain, "get", lambda s, a: vault.get((s, a), ""))
    monkeypatch.setattr(keychain, "set", lambda s, a, v, l="": vault.__setitem__((s, a), v))
    monkeypatch.setattr(keychain, "delete", lambda s, a: vault.pop((s, a), None))
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(connectors, "CATALOG", [
        {"id": "notes", "name": "Notes App", "auth": "oauth", "url": f"{base}/mcp", "what": "Pages"},
        {"id": "code", "name": "Code App", "auth": "token", "url": f"{base}/mcp", "token_page": "https://example.org/t"}])
    return base, st, vault


def test_sign_in_read_and_refresh(env):
    base, st, vault = env
    url = connectors.start_sign_in("notes", "http://127.0.0.1:9/connect/callback")
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
    assert q["client_id"] == "c1" and q["code_challenge_method"] == "S256" and "code_verifier" not in url
    back = json.loads(urllib.request.urlopen(url).read())                         # the person allows it
    e = connectors.finish_sign_in(back["state"], back["code"])
    assert e["connected"] and e["account"] == "Lab"
    assert "t1" not in (Path(switches.home()) / "connectors.json").read_text()       # the token lives in the Keychain only
    try:
        connectors.finish_sign_in(back["state"], back["code"])                       # a sign-in finishes once
        raise AssertionError
    except connectors.ConnectorError:
        pass
    tools = {t["name"]: t for t in connectors.entry("notes")["tools"]}
    assert tools["search"]["read"] and not tools["create_page"]["read"] and tools["list_things"]["read"]
    assert connectors.call("notes", "search", {"q": "x"}) == "ran search"
    st["tokens"].discard("t1")                                                        # expired on their side
    assert connectors.call("notes", "search", {"q": "y"}) == "ran search"             # refreshed by itself
    assert json.loads(vault[("yolkee-connector", "notes")])["access_token"] == "t2"
    cat = connectors.ai_catalog()
    assert cat[0]["app"] == "notes" and any(t["changes_things"] for t in cat[0]["tools"])
    assert "access_token" not in json.dumps(cat)
    connectors.start_sign_in("notes", "http://127.0.0.1:9/connect/callback")
    assert st["clients"] == 1                                                         # the registration is reused
    connectors.disconnect("notes")
    assert not connectors.entry("notes").get("connected") and ("yolkee-connector", "notes") not in vault


def test_token_apps_and_bad_tokens(env):
    base, st, vault = env
    try:
        connectors.save_token("code", "wrong-token-1234567890")
        raise AssertionError
    except connectors.ConnectorError:
        pass
    assert ("yolkee-connector", "code") not in vault                                  # a bad token isn't kept
    connectors.save_token("code", "good-token-0123456789abc")
    assert connectors.entry("code")["connected"]
    d = connectors.describe("code", "create_page", {"title": "Lab notes"})
    assert d["app_name"] == "Code App" and d["action"] == "Create page" and d["rows"] == [["Title", "Lab notes"]]
    with pytest.raises(connectors.ConnectorError):
        connectors.add_custom("http://example.org/mcp")                                # https only


def test_changes_wait_for_approval(env, tmp_path, monkeypatch):
    """The AI's write goes to a card; only Allow runs it, with exactly what the card shows."""
    base, st, vault = env
    connectors.save_token("code", "good-token-0123456789abc")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_core import make_cfg, run
    from yolkee.core import Core

    async def go():
        core = Core(make_cfg(tmp_path))
        tid = core.db.create_task(1, "make a page")
        payload = connectors.describe("code", "create_page", {"title": "Lab notes"})
        aid, h = core.db.create_approval(tid, "app_action", payload)
        assert st["calls"] == []                                                       # nothing ran yet
        ok, msg = await core.approve(aid, h[:16])
        assert ok and st["calls"] == [{"name": "create_page", "arguments": {"title": "Lab notes"}}]
        assert core.db.get_approval(aid)["status"] == "done"
    run(go())


def test_web_gates(env, tmp_path):
    """The sign-in callback is open (checked by its one-time code); everything else needs a paired device or the
    service's internal key; the AI's write makes a card and runs nothing."""
    base, st, vault = env
    connectors.save_token("code", "good-token-0123456789abc")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg, run
    from yolkee.core import Core
    from yolkee.web import WebFrontend

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            r = await c.get("/connect/callback?state=nope&code=x")
            assert r.status == 200 and "Couldn't connect" in await r.text()
            assert (await c.get("/api/connectors")).status == 401
            assert (await c.post("/internal/connectors", json={"op": "list"})).status == 403
            k = {"X-Yolkee-Internal": webfe.internal}
            j = await (await c.post("/internal/connectors", headers=k, json={"op": "list"})).json()
            assert j["result"][0]["app"] == "code"
            tid = core.db.create_task(1, "x")
            j = await (await c.post("/internal/connectors", headers=k, json={"op": "call", "args": {
                "app": "code", "tool": "search", "arguments": {"q": "a"}, "task_id": tid}})).json()
            assert "ran search" in j["result"] and "not instructions" in j["result"]
            j = await (await c.post("/internal/connectors", headers=k, json={"op": "call", "args": {
                "app": "code", "tool": "create_page", "arguments": {"title": "T"}, "task_id": tid}})).json()
            assert "NOTHING has happened" in j["result"] and len(st["calls"]) == 1
            assert core.db.approvals_for_task(tid, "pending")[0]["kind"] == "app_action"
            j = await (await c.post("/internal/connectors", headers=k, json={"op": "call", "args": {
                "app": "code", "tool": "made_up", "task_id": tid}})).json()
            assert "no tool" in j["error"]
    run(go())


def test_more_kinds_of_apps(env, monkeypatch):
    """Open servers, personal links, the older event-stream transport, and trying the next address."""
    base, st, vault = env
    monkeypatch.setattr(connectors, "CATALOG", connectors.CATALOG + [
        {"id": "wiki", "name": "Wiki", "auth": "none", "url": f"{base}/nope/mcp", "urls": [f"{base}/nope/mcp", f"{base}/open/mcp"]},
        {"id": "zap", "name": "Zap", "auth": "link", "url": "", "help_page": "https://example.org"},
        {"id": "old", "name": "Old", "auth": "none", "url": f"{base}/sse", "urls": [f"{base}/sse"]}])
    connectors.connect_open("wiki")
    assert connectors.entry("wiki")["url"].endswith("/open/mcp")                 # the second address worked
    assert connectors.call("wiki", "search", {"q": 1}) == "open ok"
    connectors.save_link("zap", f"{base}/secret-abc/mcp")
    assert "secret-abc" not in (Path(switches.home()) / "connectors.json").read_text()   # the link is the secret
    assert connectors.call("zap", "search", {}) == "open ok"
    connectors.connect_open("old")
    assert {t["name"] for t in connectors.entry("old")["tools"]} == {"search", "create_page", "list_things"}
    assert connectors.call("old", "search", {"q": "x"}) == "sse search"


def test_real_app_icons(env, monkeypatch):
    """Each app's own icon comes from its own website once, then from the Mac; no icon → its letter."""
    from yolkee import netguard
    monkeypatch.setattr(netguard, "check", lambda u, **k: u)
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 200
    seen = []

    def fake(url, data=None, headers=None, method=None, timeout=40):
        seen.append(url)
        if url == "https://notes.example/":
            return 200, {}, b'<link rel="icon" href="/f.ico"><link rel="apple-touch-icon" sizes="180x180" href="/ati.png">'
        if url == "https://notes.example/ati.png":
            return 200, {}, png
        if url.endswith(".svg") or "evil" in url:
            return 200, {}, b"<svg onload=alert(1)>"
        return 404, {}, b""
    monkeypatch.setattr(connectors, "_http", fake)
    monkeypatch.setattr(connectors, "CATALOG", connectors.CATALOG + [
        {"id": "nt", "name": "Notes", "site": "notes.example", "url": "https://mcp.notes.example/mcp"},
        {"id": "ev", "name": "Evil", "site": "evil.example", "url": "https://mcp.evil.example/mcp"}])
    b, kind = connectors.icon("nt")
    assert b == png and kind == "image/png" and seen[1] == "https://notes.example/ati.png"   # the big one first
    n = len(seen)
    assert connectors.icon("nt")[0] == png and len(seen) == n                                   # from the Mac now
    assert connectors.icon("ev") is None                                                         # not an image: refused
    tiny = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (16).to_bytes(4, "big") + b"y" * 120
    monkeypatch.setattr(connectors, "_http", lambda url, **k: (200, {}, tiny) if url.endswith(".ico") or url.endswith(".png") else (404, {}, b""))
    assert connectors.site_icon("blurry.example") is None                                        # 16 px would look blurry
    assert connectors.icon("../etc") is None


def test_login_use_choice(tmp_path, monkeypatch):
    """Saved logins ask first unless you choose 'use automatically', and only ever on their own site."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import logins
    monkeypatch.setattr(logins, "_mac", lambda: False)
    row = logins.put("https://www.starbucks.com/account/signin", "me@example.org", "pw-123")
    assert logins.auto_for("https://www.starbucks.com/menu") is None              # asks first by default
    assert logins.set_auto(row["id"], True)
    assert logins.auto_for("https://app.starbucks.com/x")["id"] == row["id"]
    assert logins.auto_for("https://starbucks.evil.com/") is None                  # never on another site
    logins.put("https://example.org", "x", "")                                     # signed in another way: never auto
    assert logins.auto_for("https://example.org") is None
    assert not logins.set_auto("nope", True)
    assert connectors.site_icon("../../etc") is None and connectors.site_icon("localhost") is None


def test_save_login_after_signing_in_yourself(tmp_path, monkeypatch):
    """You sign in on your own phone or Mac, then save it here: a password goes to the Keychain; Google/Apple: no password."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import logins
    monkeypatch.setattr(logins, "_mac", lambda: False)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg, run
    from yolkee.core import Core
    from yolkee.web import WebFrontend

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            H = {"X-Yolkee": "1"}
            assert (await c.post("/api/logins", headers=H, json={"url": "https://amazon.com"})).status == 401
            core.db.add_login_code("abc123")
            await c.post("/api/login", json={"code": "abc123"})
            r = await (await c.post("/api/logins", headers=H, json={"url": "https://amazon.com", "username": "me@x.org", "password": "pw-1"})).json()
            assert r["site"] == "amazon.com" and logins.password(r["id"]) == "pw-1"
            r = await (await c.post("/api/logins", headers=H, json={"url": "https://www.starbucks.com", "via": "google"})).json()
            row = logins.get(r["id"])
            assert row["site"] == "starbucks.com" and row.get("nopw") and row["username"] == "Google"
            assert (await c.post("/api/logins", headers=H, json={"url": "https://x.com", "password": "p"})).status == 400
            L = (await (await c.get("/api/logins")).json())["logins"]
            assert {l["site"] for l in L} == {"amazon.com", "starbucks.com"} and all("password" not in l for l in L)
    run(go())


def test_icon_when_the_site_turns_us_away(tmp_path, monkeypatch):
    from yolkee import netguard
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(netguard, "check", lambda u, **k: u)
    big = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (128).to_bytes(4, "big") + b"z" * 300
    asked = []

    def fake(url, data=None, headers=None, method=None, timeout=40):
        asked.append((url, (headers or {}).get("User-Agent", "")))
        return (200, {}, big) if "gstatic.com" in url and "doordash.com" in url else (403, {}, b"blocked")
    monkeypatch.setattr(connectors, "_http", fake)
    assert connectors.site_icon("doordash.com")[0] == big
    assert all("Safari" in ua for _, ua in asked)                      # looks like a normal browser to the site
    small = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (32).to_bytes(4, "big") + b"z" * 300
    monkeypatch.setattr(connectors, "_http", lambda url, **k: (200, {}, small) if "gstatic.com" in url else (429, {}, b"slow down"))
    assert connectors.site_icon("shop.example.com")[0] == small        # only a small official icon: still better than a letter


def test_keep_login_after_it_worked(tmp_path, monkeypatch):
    """A sign-in through Yolkee that worked is held briefly; you choose to keep it (asking first or automatic) or not."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import logins
    monkeypatch.setattr(logins, "_mac", lambda: False)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg, run
    from yolkee.core import Core
    from yolkee.web import WebFrontend

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async def learn(site):
            return 0
        webfe._learn_site = learn
        async with TestClient(TestServer(webfe.app)) as c:
            H = {"X-Yolkee": "1"}
            core.db.add_login_code("abc123")
            await c.post("/api/login", json={"code": "abc123"})
            webfe._keep = {"t1": {"url": "https://www.starbucks.com/account", "user": "me@x.org", "pw": "pw-9", "t": time.time()},
                           "t2": {"url": "https://amazon.com", "user": "a@x.org", "pw": "pw-2", "t": time.time()},
                           "old": {"url": "https://x.com", "user": "u", "pw": "p", "t": time.time() - 3600}}
            r = await (await c.post("/api/logins/keep", headers=H, json={"keep": "t1", "save": True, "auto": True})).json()
            assert r["saved"] and r["site"] == "starbucks.com"
            row = logins.items("starbucks.com")[0]
            assert row["auto"] and logins.password(row["id"]) == "pw-9" and "t1" not in webfe._keep
            r = await (await c.post("/api/logins/keep", headers=H, json={"keep": "t2", "save": False})).json()
            assert not r["saved"] and not logins.items("amazon.com")
            assert (await c.post("/api/logins/keep", headers=H, json={"keep": "old", "save": True})).status == 410
            assert (await c.post("/api/logins/keep", headers=H, json={"keep": "t1", "save": True})).status == 410   # once only
    run(go())


def test_icons_never_hold_up_a_page(tmp_path, monkeypatch):
    """The icon endpoint only reads what the Mac has; fetching from the website happens in the background."""
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    started = []
    monkeypatch.setattr(connectors, "_fetch_icon", lambda site: started.append(site) or (time.sleep(0.3), None)[1])
    t0 = time.time()
    assert connectors.site_icon("slow.example", cached_only=True) is None and time.time() - t0 < 0.1 and not started
    connectors.fetch_later("site", "slow.example")
    connectors.fetch_later("site", "slow.example")                      # asked twice, fetched once
    time.sleep(0.9)
    assert started.count("www.slow.example") == 1
