"""Your own Chrome: Yolkee works in its own tabs there (already signed in), through the Yolkee extension.
Same rules as its own browser, checked on the Mac: no passwords, no card numbers, no paying without your OK."""
import asyncio
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp import WSMsgType  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import chrome, netguard  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

EL = {1: {"label": "Place order", "type": "", "attrs": ""}, 2: {"label": "", "type": "password", "attrs": "current-password"},
      3: {"label": "", "type": "tel", "attrs": "tel phone"}, 4: {"label": "Next", "type": "", "attrs": ""},
      5: {"label": "Billing Pay my bill Update address", "type": "", "attrs": "", "own": "Billing", "link": "https://mychart.example.org/billing"},
      6: {"label": "Pay now", "type": "", "attrs": "", "own": "Pay now", "link": ""},
      7: {"label": "My Plan Update my info Cancel", "type": "", "attrs": "", "own": "My Plan", "link": ""},
      8: {"label": "SIGN IN", "type": "submit", "attrs": "", "own": "SIGN IN", "link": "", "sends": True, "login": True}}
ORIGIN = {"Origin": "chrome-extension://abcdefghijklmnop"}


FOCUS = ["focused"]
SET: list = []


def fake_page(expr: str):
    if "removeAttribute('data-yolkee-ref')" in expr:
        return {"url": "https://www.ubereats.com/", "title": "Uber Eats", "text": "Confirm your information",
                "elements": [{"ref": k, "tag": "button" if not v["type"] else "input", "kind": v["type"], "label": v["label"],
                              "password": v["type"] == "password", "secret": v["type"] == "password", "filled": False,
                              "checked": False} for k, v in EL.items()]}
    if "scrollIntoView" in expr:
        ref = int(expr.rsplit("(", 1)[1].rstrip(")"))
        return {**EL[ref], "tag": "BUTTON", "x": 100, "y": 200}
    if "getOwnPropertyDescriptor" in expr:          # SET_JS: the text put straight into that field
        SET.append(expr)
        return True
    if '.trim() === text.trim()' in expr:            # HAS_JS: the field holds exactly that text
        return True
    if "e.focus()" in expr:
        return FOCUS[0]
    if "document.body.innerText : ''" in expr and expr.startswith("(() => [document.title"):
        return ["Visit summary", "Blood pressure 118/76"]
    if "readyState" in expr:
        return "complete"
    if "one-time-code" in expr or "apple-pay" in expr.lower() or "cardnumber" in expr:
        return False
    if "new RegExp" in expr:
        return False
    if "const labels" in expr:                      # the form Enter would submit: nothing risky
        return {"labels": [["Search", "", ""]], "dialog": False}
    if "aria-modal" in expr or "compose" in expr:   # a delete pop-up / a chat box: neither here
        return False
    return "$23.50"                        # the page total


async def extension(ws, log):
    async for m in ws:
        if m.type != WSMsgType.TEXT:
            break
        d = m.json()
        if d.get("ping") or d.get("agent"):
            continue
        r = {}
        if d["cmd"] == "newTab":
            r = {"tab": 41}
        elif d["cmd"] == "tab":
            r = {"url": "https://www.ubereats.com/", "title": "Uber Eats"}
        elif d["cmd"] == "cdp":
            log.append(d["method"] + (":" + d["params"].get("type", "") if d["method"].startswith("Input.dispatch") else ""))
            if d["method"] == "Runtime.evaluate":
                r = {"result": {"value": fake_page(d["params"]["expression"])}}
            elif d["method"] == "Page.captureScreenshot":
                r = {"data": base64.b64encode(b"\xff\xd8jpeg").decode()}
        else:
            log.append(d["cmd"])
        await ws.send_json({"id": d["id"], "ok": True, "result": r})


def test_yolkee_in_your_chrome(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(netguard, "check", lambda u: u)

    async def go():
        webfe = WebFrontend(Core(make_cfg(tmp_path)))
        IH = {"X-Yolkee-Internal": webfe.internal}
        async with TestClient(TestServer(webfe.app)) as c:
            r = await c.get("/chrome/link")                     # not from the extension: no
            assert r.status == 403
            bad = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await bad.send_json({"hello": 1, "key": "wrong"})
            await bad.receive()
            assert not webfe.chrome.connected and bad.closed
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key(), "email": "me@example.com"})
            log = []
            ext = asyncio.create_task(extension(ws, log))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            assert webfe.chrome.connected and webfe.chrome.email == "me@example.com"

            async def op(o, **a):
                return await (await c.post("/internal/browser", headers=IH, json={"op": o, "args": a, "task": 7})).json()
            webfe._browser_owner = 99                                        # another task is busy in the browser…
            core_running = webfe.core.running
            webfe.core.running = {99: object()} if isinstance(core_running, dict) else {99}
            r = await op("open", url="https://www.ubereats.com")              # …in your Chrome each task has its own tab: no wait
            webfe.core.running = core_running
            assert r["title"] == "Uber Eats" and "navigate" in log and webfe.chrome.tabs == {7: 41}
            r = await op("type", ref=3, text="+1 617 555 0199")             # your phone: typed, no asking
            assert "error" not in r and SET and "Input.insertText" not in log    # straight into that field, not "where the cursor is"
            FOCUS[0] = "missed"                                              # focus didn't land (a page that re-draws)…
            r = await op("type", ref=3, text="Looking forward to it")
            assert "error" not in r and len(SET) == 2 and "Input.insertText" not in log   # …still only that field
            FOCUS[0] = "focused"
            r = await op("type", ref=2, text="hunter2")
            assert "Never type passwords" in r["error"]
            r = await op("type", ref=3, text="4242 4242 4242 4242")
            assert "card" in r["error"]
            n = log.count("Input.dispatchMouseEvent:mousePressed")
            r = await op("click", ref=1)                                    # Place order: not without your OK
            assert "browser_request_purchase" in r["error"] and log.count("Input.dispatchMouseEvent:mousePressed") == n
            await op("click", ref=4)
            assert log.count("Input.dispatchMouseEvent:mousePressed") == n + 1
            st = await op("state")
            assert st["chrome"] and st["url"].startswith("https://www.ubereats.com")
            assert (await op("auto_signin")) == {"skip": True}
            assert await webfe.chrome.shot(7) == b"\xff\xd8jpeg"             # live in the chat
            await webfe.chrome.task_done(set())                             # task finished: its tab closes
            assert "close" in log and not webfe.chrome.tabs
            await ws.close()
            ext.cancel()

    asyncio.run(go())


def test_extension_folder_has_this_macs_key(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    out = chrome.make_folder(8787)
    cfg = (out / "config.js").read_text()
    assert chrome.key() in cfg and '"port": 8787' in cfg and oct((out / "config.js").stat().st_mode)[-3:] == "600"
    assert {"manifest.json", "background.js", "icon.png"} <= {p.name for p in out.iterdir()}
    src = (chrome.SRC / "background.js").read_text()
    import json
    perms = json.loads((chrome.SRC / "manifest.json").read_text())["permissions"]
    assert "Not one of its tabs" in src and "cookies" not in perms and "<all_urls>" not in str(perms)
    assert chrome.key() not in src                                   # the key lives only in this Mac's copy


def test_extension_refuses_debugger_commands_yolkee_never_uses():
    """Your real Chrome: the extension itself allows only the page actions Yolkee uses, so nothing that talks to it
    can read your cookies or storage, even if it asks."""
    import re
    src = (chrome.SRC / "background.js").read_text()
    ok = set(re.findall(r'"([A-Z]\w+\.\w+)"', src[src.index("CDP_OK"):src.index("]);", src.index("CDP_OK"))]))
    used = set(re.findall(r'self\.cdp\(\w+, "([A-Z]\w+\.\w+)"', (chrome.SRC.parent / "chrome.py").read_text()))
    assert used and used <= ok
    assert not {m for m in ok if m.split(".")[0] in ("Network", "Storage", "Target", "Browser", "Fetch")}
    assert "if (!CDP_OK.has(m.method))" in src


def test_health_accounts_in_your_chrome(tmp_path, monkeypatch):
    """Health accounts work in your Chrome too: only after you allow it, read-only, pages kept as records."""
    from yolkee import healthrecords, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(netguard, "check", lambda u: u)
    monkeypatch.setattr(healthrecords, "is_portal", lambda u: "ubereats" in u or "mychart" in u)
    monkeypatch.setattr(healthrecords, "portals", lambda: [{"name": "MyChart"}])
    allowed = {"v": False}
    monkeypatch.setattr(healthrecords, "ai_allowed", lambda: allowed["v"])
    kept = []
    monkeypatch.setattr(healthrecords, "add_text", lambda title, text, date, src: kept.append((title, text, src)) or "r1")

    async def go():
        webfe = WebFrontend(Core(make_cfg(tmp_path)))
        IH = {"X-Yolkee-Internal": webfe.internal}
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key()})
            log = []
            ext = asyncio.create_task(extension(ws, log))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            assert switches.get("chrome_seen") and webfe.chrome.ready()

            async def op(o, **a):
                return await (await c.post("/internal/browser", headers=IH, json={"op": o, "args": a, "task": 9})).json()
            r = await op("open", url="https://mychart.example.org")
            assert r["error"] == healthrecords.NOT_ALLOWED and "navigate" not in log      # not before you allow it
            allowed["v"] = True
            await op("open", url="https://mychart.example.org")
            r = await op("type", ref=3, text="hello")
            assert "read-only" in r["error"]                                             # never types there
            n = log.count("Input.dispatchMouseEvent:mousePressed")
            r = await op("click", ref=5)                                    # a link whose menu says "Pay my bill": just a page
            assert "error" not in r and log.count("Input.dispatchMouseEvent:mousePressed") == n + 1
            r = await op("click", ref=7)                                    # a menu button ("My Plan"): opens, read-only is fine
            assert "error" not in r and log.count("Input.dispatchMouseEvent:mousePressed") == n + 2
            r = await op("click", ref=6)                                    # "Pay now": never on a health account
            assert "read-only" in r["error"] and log.count("Input.dispatchMouseEvent:mousePressed") == n + 2
            r = await op("click", ref=8)                                    # SIGN IN on its login form: of course
            assert "error" not in r and log.count("Input.dispatchMouseEvent:mousePressed") == n + 3
            r = await op("health_save_page", title="Visit")
            assert r["saved"] == "r1" and kept and kept[0][2] == "MyChart"
            await ws.close()
            ext.cancel()

    asyncio.run(go())


def test_signed_in_in_chrome_goes_on_by_itself(tmp_path, monkeypatch):
    """Yolkee asked you to sign in (in its Chrome tab). Once the page shows you're signed in, it carries on: no Done."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key()})
            log = []
            ext = asyncio.create_task(extension(ws, log))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            tid = core.db.create_task(0, "Sync my insurance", None, "claude", None, 0)
            webfe.chrome.tabs[tid] = 41
            sign, _ = core.db.create_approval(tid, "takeover", {"reason": "Sign in to healthplanco.com in the Yolkee window"})
            cap, _ = core.db.create_approval(tid, "takeover", {"reason": "Solve the captcha"})
            core.db._x("UPDATE approvals SET created_at=created_at-10")
            await webfe._chrome_signed_in()
            assert core.db.get_approval(sign)["status"] == "done"          # signed in: goes on by itself
            assert core.db.get_approval(cap)["status"] == "pending"        # a captcha still needs you
            await ws.close()
            ext.cancel()

    asyncio.run(go())


def test_you_sign_in_inside_the_app(tmp_path, monkeypatch):
    """Adding a site / Your Turn: the Chrome page shows in the app; your taps and typing go to it. Chrome stays in the
    back. What you type (a password) is never written to the journal."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(netguard, "check", lambda u: u)
    from yolkee import journal

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key()})
            log = []
            ext = asyncio.create_task(extension(ws, log))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            core.db.add_login_code("cv1")
            await c.post("/api/login", json={"code": "cv1"})
            H = {"X-Yolkee": "1"}

            async def act(**b):
                return await (await c.post("/api/chrome/act", headers=H, json=b)).json()
            assert (await act(op="open", url="https://member.healthplanco.com"))["ok"] and "navigate" in log
            assert webfe.chrome.tabs.get(webfe.chrome.YOU) == 41
            await act(op="tap", x=0.5, y=0.25)
            assert "Input.dispatchMouseEvent:mousePressed" in log
            await act(op="type", text="hunter2-secret", key="Enter")
            assert "Input.insertText" in log and "Input.dispatchKeyEvent:keyDown" in log
            await act(op="scroll", dy=300)
            assert "Input.dispatchMouseEvent:mouseWheel" in log
            r = await c.get("/api/chrome/shot?task=-1")
            assert r.status == 200 and await r.read() == b"\xff\xd8jpeg"
            await webfe.chrome.task_done(set())                               # your own tab isn't a task's: it stays
            assert webfe.chrome.YOU in webfe.chrome.tabs
            await act(op="close")
            assert "close" in log and webfe.chrome.YOU not in webfe.chrome.tabs
            assert "hunter2" not in json.dumps(journal.entries(200))          # never journaled
            await ws.close()
            ext.cancel()

    import json
    asyncio.run(go())


def test_take_over_then_done(tmp_path, monkeypatch):
    """The agent's page is locked while it works; Take Over: it waits and the page is yours; Done: it goes on."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(netguard, "check", lambda u: u)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        IH = {"X-Yolkee-Internal": webfe.internal}
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key()})
            log = []
            ext = asyncio.create_task(extension(ws, log))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            core.db.add_login_code("to1")
            await c.post("/api/login", json={"code": "to1"})
            H = {"X-Yolkee": "1"}
            tid = core.db.create_task(0, "Bring in BCBS", None, "claude", None, 0)
            await c.post("/internal/browser", headers=IH, json={"op": "open", "args": {"url": "https://member.healthplanco.com"}, "task": tid})
            r = await c.post("/api/chrome/act", headers=H, json={"task": tid, "op": "tap", "x": .5, "y": .5})
            assert r.status == 409                                            # locked while the agent works
            aid, _ = core.db.create_approval(tid, "takeover", {"reason": "Sign in to healthplanco.com"})
            assert (await c.post("/api/chrome/hold", headers=H, json={"task": tid, "on": True})).status == 200
            assert (await c.post("/api/chrome/act", headers=H, json={"task": tid, "op": "tap", "x": .5, "y": .5})).status == 200
            agent = asyncio.create_task(c.post("/internal/browser", headers=IH, json={"op": "read", "args": {}, "task": tid}))
            await asyncio.sleep(1.5)
            assert not agent.done()                                           # the agent waits while it's yours
            await c.post("/api/chrome/hold", headers=H, json={"task": tid, "on": False})
            r = await asyncio.wait_for(agent, 10)
            assert r.status == 200 and core.db.get_approval(aid)["status"] == "done"   # Done: it goes on
            await ws.close()
            ext.cancel()

    asyncio.run(go())


def test_other_extension_walls_debugger(tmp_path, monkeypatch):
    """A password manager's frame keeps chrome.debugger out: taps, typing, scrolling and the live view still work."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(chrome, "_front_app", lambda: "")

    async def walled(ws, log):
        async for m in ws:
            if m.type != WSMsgType.TEXT:
                break
            d = m.json()
            if d.get("ping") or d.get("agent"):
                continue
            log.append(d["cmd"])
            if d["cmd"] == "cdp":
                await ws.send_json({"id": d["id"], "ok": False, "error": "Cannot access a chrome-extension:// URL of different extension"})
                continue
            r = {"newTab": {"tab": 41}, "tab": {"url": "https://bcbs.example/", "title": "Sign in"},
                 "fbSize": {"value": {"w": 1000, "h": 800}}, "fbShot": {"data": base64.b64encode(b"\xff\xd8x").decode()}}.get(d["cmd"], {"value": True})
            await ws.send_json({"id": d["id"], "ok": True, "result": r})

    async def go():
        webfe = WebFrontend(Core(make_cfg(tmp_path)))
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key(), "email": "me@example.com"})
            log = []
            ext = asyncio.create_task(walled(ws, log))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            ch = webfe.chrome
            await ch.tab(5)
            assert await ch.shot(5) == b"\xff\xd8x" and "fbShot" in log
            await ch.you_tap(5, .5, .5)
            await ch.you_type(5, "secret", "Enter")
            await ch.you_scroll(5, 400)
            assert {"fbSize", "fbTap", "fbType", "fbScroll"} <= set(log)
            await ws.close()
            ext.cancel()

    asyncio.run(go())


def test_old_extension_gets_clear_message_and_new_one_reloads_itself(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def ext(ws, log):
        async for m in ws:
            if m.type != WSMsgType.TEXT:
                break
            d = m.json()
            if d.get("ping") or d.get("agent"):
                continue
            log.append(d["cmd"])
            if d["cmd"] in ("newTab", "reload"):
                await ws.send_json({"id": d["id"], "ok": True, "result": {"tab": 41}})
            else:
                await ws.send_json({"id": d["id"], "ok": False, "error": "Unknown command"})

    async def go():
        webfe = WebFrontend(Core(make_cfg(tmp_path)))
        async with TestClient(TestServer(webfe.app)) as c:
            for ver, want_reload in (("", False), ("1.0", True)):
                ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
                await ws.send_json({"hello": 1, "key": chrome.key(), **({"ver": ver} if ver else {})})
                log = []
                t = asyncio.create_task(ext(ws, log))
                for _ in range(50):
                    if webfe.chrome.connected and webfe.chrome.ws is not None:
                        break
                    await asyncio.sleep(0.05)
                await asyncio.sleep(0.8)
                assert webfe.chrome.outdated and (("reload" in log) == want_reload)
                await webfe.chrome.tab(5)
                try:
                    await webfe.chrome.call("fbTap", tab=41, x=1, y=1)
                    raise AssertionError("should fail")
                except chrome.Blocked as e:
                    assert "chrome://extensions" in str(e) and "↻" in str(e)
                await ws.close()
                t.cancel()
                await asyncio.sleep(0.1)
    asyncio.run(go())


def test_page_opens_a_new_tab_and_yolkee_follows(tmp_path, monkeypatch):
    """A "Sign in" link with target=_blank: the chat's live page moves to the new tab, no jumping to Chrome."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(chrome, "_front_app", lambda: "")
    opened = {"next": None}

    async def ext(ws, shots):
        async for m in ws:
            if m.type != WSMsgType.TEXT:
                break
            d = m.json()
            if d.get("ping") or d.get("agent"):
                continue
            r = {}
            if d["cmd"] == "newTab":
                r = {"tab": 41}
            elif d["cmd"] == "tab":
                r = {"url": "https://member.example.com/", "title": "Sign in", **({"next": opened["next"]} if opened["next"] and d["tab"] == 41 else {})}
            elif d["cmd"] == "cdp" and d["method"] == "Page.captureScreenshot":
                shots.append(d["tab"])
                r = {"data": base64.b64encode(b"\xff\xd8").decode()}
            await ws.send_json({"id": d["id"], "ok": True, "result": r})

    async def go():
        webfe = WebFrontend(Core(make_cfg(tmp_path)))
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key(), "ver": chrome.ext_version()})
            shots = []
            t = asyncio.create_task(ext(ws, shots))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            ch = webfe.chrome
            await ch.tab(5)
            await ch.shot(5)
            opened["next"] = 57                     # you tapped "Sign in to MyBlue": it opened in a new tab
            await ch.shot(5)
            assert shots == [41, 57] and ch.tabs[5] == 57
            await ws.close()
            t.cancel()
    asyncio.run(go())


def test_whole_sign_in_when_the_debugger_is_walled_off(tmp_path, monkeypatch):
    """A password manager's frame keeps Chrome's debugger out of the login page for good. Open, read, fill the email,
    press Sign in, check the page, the live view: all still work, through the extension's own page actions."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(netguard, "check", lambda u: u)
    monkeypatch.setattr(chrome, "_front_app", lambda: "")
    page = {"elements": [{"ref": 1, "tag": "input", "kind": "email", "label": "Email", "password": False, "secret": False,
                          "filled": False, "checked": False},
                         {"ref": 2, "tag": "button", "kind": "submit", "label": "SIGN IN", "password": False, "secret": False,
                          "filled": False, "checked": False}]}
    info = {1: {"label": "Email", "type": "email", "tag": "INPUT", "attrs": "email", "own": "Email", "link": "", "x": 10, "y": 10},
            2: {"label": "SIGN IN", "type": "submit", "tag": "BUTTON", "attrs": "", "own": "SIGN IN", "link": "", "login": True,
                "sends": True, "x": 10, "y": 40}}
    seen = []

    async def walled(ws):
        async for m in ws:
            if m.type != WSMsgType.TEXT:
                break
            d = m.json()
            if d.get("ping") or d.get("agent"):
                continue
            seen.append(d["cmd"] + (":" + d.get("name", "") if d["cmd"] == "fn" else ""))
            if d["cmd"] == "cdp":
                await ws.send_json({"id": d["id"], "ok": False, "error": "Cannot access a chrome-extension:// URL of different extension"})
                continue
            if d["cmd"] == "fn":
                n, a = d["name"], d.get("arg")
                v = {"READ": {"url": "https://member.healthplanco.com/login", "title": "Sign in", "text": "Email Password", **page},
                     "INFO": info.get(a) if isinstance(a, int) else None, "FOCUS": "focused", "SET": True, "HAS": True, "READY": "complete",
                     "CARD_FORM": False, "PAY_BUTTON": False, "CONFIRM_DIALOG": False, "CHATBOX": False, "FORM_RISK": {"labels": [], "dialog": False}, "TOTAL": "", "APPLE_PAY": False, "SIGNED_IN": False}.get(n)
                r = {"value": v}
            else:
                r = {"newTab": {"tab": 41}, "tab": {"url": "https://member.healthplanco.com/login", "title": "Sign in"},
                     "fbShot": {"data": base64.b64encode(b"\xff\xd8").decode()}}.get(d["cmd"], {"value": True})
            await ws.send_json({"id": d["id"], "ok": True, "result": r})

    async def go():
        webfe = WebFrontend(Core(make_cfg(tmp_path)))
        IH = {"X-Yolkee-Internal": webfe.internal}
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key(), "ver": chrome.ext_version()})
            t = asyncio.create_task(walled(ws))
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)

            async def op(o, **a):
                return await (await c.post("/internal/browser", headers=IH, json={"op": o, "args": a, "task": 3})).json()
            r = await op("open", url="https://member.healthplanco.com/login")
            assert "error" not in r and r["title"] == "Sign in"
            r = await op("type", ref=1, text="me@example.com")
            assert "error" not in r and "fn:SET" in seen
            n = seen.count("fbTap")
            r = await op("click", ref=2)
            assert "error" not in r and seen.count("fbTap") == n + 1          # pressed, without the debugger
            assert await webfe.chrome.shot(3) == b"\xff\xd8"                  # the live view keeps coming
            assert seen.count("cdp") <= 3                                     # walled once: no slow retries after that
            await ws.close()
            t.cancel()
    asyncio.run(go())


def test_the_extension_obeys_only_a_server_that_proves_it_knows_the_key(tmp_path, monkeypatch):
    """While Yolkee restarts another program could take its port: the extension (v2) asks for proof first, and the
    real server gives it, so the key itself never goes over the link."""
    import hashlib
    import hmac
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    sign = lambda t: hmac.new(chrome.key().encode(), t.encode(), hashlib.sha256).hexdigest()

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "v": 2, "nonce": "abc123"})
            m = await ws.receive_json()
            assert m["proof"] == sign("server|abc123") and "key" not in m      # the server proves it knows the key
            await ws.send_json({"auth": "0" * 64})                             # an impostor extension: no
            await ws.receive()
            assert ws.closed and not webfe.chrome.connected
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "v": 2, "nonce": "n2"})
            m = await ws.receive_json()
            await ws.send_json({"auth": sign("client|" + m["snonce"])})
            for _ in range(50):
                if webfe.chrome.connected:
                    break
                await asyncio.sleep(0.05)
            assert webfe.chrome.connected
            await ws.close()
    asyncio.run(go())
    js = (chrome.SRC / "background.js").read_text()
    assert 'm.proof === await hmac("server|" + nonce)' in js and "key: YOLKEE.key" not in js   # never sends the key


def test_opening_your_chrome_starts_it_even_while_yolkees_own_browser_runs(monkeypatch):
    """Yolkee's own browser runs the same Chrome app (its own profile, no window). While it does, a plain
    `open -a "Google Chrome"` only pokes that one, so your Chrome never started and the Browser opened nothing."""
    import subprocess
    ran = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: ran.append(cmd))
    chrome.open_chrome("https://www.google.com")
    chrome.open_chrome("--args", "--silent-debugger-extension-api", back=True)
    assert ran == [["open", "-n", "-a", "Google Chrome", "https://www.google.com"],
                   ["open", "-n", "-g", "-j", "-a", "Google Chrome", "--args", "--silent-debugger-extension-api"]]
    for f in ("chrome.py", "api/browser.py"):                   # every place that opens your Chrome goes through it
        assert '"open", "-a", "Google Chrome"' not in (ROOT / "yolkee" / f).read_text()
        assert '"open", "-g", "-a", "Google Chrome"' not in (ROOT / "yolkee" / f).read_text()


def test_starting_your_chrome_hands_the_front_back(monkeypatch):
    """Chrome comes to the front as it starts: the app you were in (Yolkee's window) gets it back; the keys you need
    to edit a page (arrows, Delete) reach it too."""
    import subprocess
    from yolkee import switches
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: None)
    monkeypatch.setattr(switches, "get", lambda k, d=None: True)
    monkeypatch.setattr(chrome, "_front_app", lambda: "Yolkee")
    handed = []
    monkeypatch.setattr(chrome, "_keep_front", lambda prev, tries=4: handed.append((prev, tries)))
    link = chrome.ChromeLink.__new__(chrome.ChromeLink)
    link.ws = None

    async def no_wait(s):
        return None
    monkeypatch.setattr(asyncio, "sleep", no_wait)      # it waits 20 s for the extension; not here
    assert asyncio.run(link.wake()) is False                   # never connected here, but the front went back to Yolkee
    assert handed and handed[0][0] == "Yolkee" and handed[0][1] > 4
    assert {"ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Delete"} <= set(chrome.ChromeLink.KEYS)


def test_chrome_never_pops_up_and_a_minimized_page_stays_live(monkeypatch):
    """Measured on a real Chrome: started with -g alone it jumps in front of you, started hidden (-j) it doesn't;
    with the drawing flags its pages keep coming even minimized or hidden. Yolkee starts it that way, and only a
    Chrome you opened yourself (without them) ever pauses: then one calm line offers Restart Chrome (nothing pops)."""
    import subprocess
    from yolkee.browser import Blocked
    assert {"--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding"} <= set(chrome.CHROME_FLAGS)
    ran = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: ran.append(cmd))
    chrome.open_chrome("--args", *chrome.CHROME_FLAGS, back=True)
    assert ran[-1][:5] == ["open", "-n", "-g", "-j", "-a"]                   # hidden: never in front of you
    link = chrome.ChromeLink.__new__(chrome.ChromeLink)
    calls = []

    async def cdp(t, method, params, timeout=0):
        raise Blocked("Chrome didn't answer in time.")

    async def call(cmd, timeout=0, **kw):
        calls.append(cmd)
        return {"state": "minimized"} if cmd == "winState" else {"data": base64.b64encode(b"jpg").decode()}
    link.cdp, link.call = cdp, call
    monkeypatch.setattr(chrome, "chrome_drawing_flags", lambda: True)    # Yolkee's Chrome: no pause at all
    assert asyncio.run(link._capture(7)) == b"jpg"
    monkeypatch.setattr(chrome, "chrome_drawing_flags", lambda: False)   # a Chrome you opened yourself
    try:
        asyncio.run(link._capture(7))
    except Blocked as e:
        assert str(e) == chrome.PAUSED and "minimized" in chrome.PAUSED
    else:
        raise AssertionError("paused")
    assert not hasattr(chrome, "_unminimize")                             # nothing ever pops a window back up


def test_front_app_reads_lsappinfo_list(monkeypatch):
    """`lsappinfo info` answers nothing for the front app on current macOS (so Yolkee never knew which app you were
    in, and couldn't hand the front back); `list` marks it."""
    import subprocess
    import sys as _sys
    out = '53) "Google Chrome" ASN:0x0-1:\n    bundleID="com.google.Chrome"\n54) "Yolkee" ASN:0x0-5139134: (in front) \n'
    monkeypatch.setattr(_sys, "platform", "darwin")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: type("R", (), {"stdout": out})())
    assert chrome._front_app() == "Yolkee"

def test_live_view_pushes_pictures_and_takes_your_taps(tmp_path, monkeypatch):
    """The live view is one open link: Chrome's pictures come down as the page changes (no asking every half
    second) and taps or scrolling go up the same way. Only this page may open it, and it stops when you leave."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)
        ch = fe.chrome
        calls, scrolls = [], []

        class Sock:
            closed = False

            async def close(self):
                pass
        ch.ws = Sock()
        ch.tabs[ch.YOU] = 7

        async def call(cmd, timeout=0, **kw):
            calls.append((cmd, kw.get("on")))
            return {}
        ch.call = call

        async def you_scroll(task, dy, fx=0.5, fy=0.5, dx=0):
            scrolls.append((task, dy, fx, fy))
        ch.you_scroll = you_scroll
        async with TestClient(TestServer(fe.app)) as c:
            core.db.add_login_code("lv")
            await c.post("/api/login", json={"code": "lv"})
            host = f"{c.server.host}:{c.server.port}"
            bad = await c.get("/api/chrome/live?task=-1", headers={"Origin": "https://evil.example"})
            assert bad.status == 403                                   # another site can't open it with your cookie
            ws = await c.ws_connect("/api/chrome/live?task=-1", headers={"Origin": f"http://{host}"})
            for _ in range(50):
                if ("live", True) in calls:
                    break
                await asyncio.sleep(0.02)
            assert ("live", True) in calls                             # Chrome starts sending pictures
            ch._on_frame({"tab": 7, "data": base64.b64encode(b"jpg1").decode()})
            msg = await asyncio.wait_for(ws.receive(), 3)
            assert msg.type == WSMsgType.BINARY and msg.data == b"jpg1"
            await ws.send_json({"op": "scroll", "dy": 120, "x": 0.25, "y": 0.75})
            for _ in range(50):
                if scrolls:
                    break
                await asyncio.sleep(0.02)
            assert scrolls == [(ch.YOU, 120.0, 0.25, 0.75)]           # your scroll, where your pointer was
            await ws.close()
            for _ in range(50):
                if ("live", False) in calls:
                    break
                await asyncio.sleep(0.02)
            assert ("live", False) in calls                            # nobody watching: it stops
    asyncio.run(go())


def test_tab_group_says_what_its_doing_and_close_tabs_closes_only_that_tasks(tmp_path, monkeypatch):
    """Its Chrome tab group reads "Yolkee · Working", "· Needs you", "· You're driving" or "· Done", the same words as
    the app. A finished task's Close Tabs closes the tabs it opened, and never while it's still working."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(chrome, "_front_app", lambda: "")
    states, closed, open_tabs = [], [], {41}

    async def ext(ws):
        async for m in ws:
            if m.type != WSMsgType.TEXT:
                break
            d = m.json()
            if d.get("agent"):
                states.append(d.get("state"))
                continue
            if d.get("ping"):
                continue
            r = {}
            if d["cmd"] == "newTab":
                r = {"tab": 41}
            elif d["cmd"] == "tab":
                r = {"url": "https://flights.example.org/", "title": "Example Air"}
            elif d["cmd"] == "tabs":
                r = {"tabs": sorted(open_tabs)}
            elif d["cmd"] == "close":
                closed.append((d["tab"], d.get("tree")))
                open_tabs.discard(d["tab"])
            await ws.send_json({"id": d["id"], "ok": True, "result": r})

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/chrome/link", headers=ORIGIN)
            await ws.send_json({"hello": 1, "key": chrome.key(), "ver": chrome.ext_version()})
            t = asyncio.create_task(ext(ws))
            for _ in range(50):
                if webfe.chrome.connected and states:
                    break
                await asyncio.sleep(0.05)
            core.db.add_login_code("gs1")
            await c.post("/api/login", json={"code": "gs1"})
            H = {"X-Yolkee": "1"}
            ch = webfe.chrome

            async def said(want):
                for _ in range(60):
                    if states and states[-1] == want:
                        return True
                    await asyncio.sleep(0.03)
                return False
            ch.thread_of = lambda task: 5
            tid = core.db.create_task(0, "Book SFO to JFK", None, "web", "claude", 5)
            await ch.tab(tid)
            core.running[tid] = None
            await ch.sync_state(set(core.running))
            assert await said("Working")
            assert (await c.post("/api/chrome/act", headers=H, json={"task": tid, "op": "close_tabs"})).status == 409
            await c.post("/api/chrome/hold", headers=H, json={"task": tid, "on": True})
            assert await said("You're driving")                       # right away, not at the next tick
            await c.post("/api/chrome/hold", headers=H, json={"task": tid, "on": False})
            core.db.create_approval(tid, "purchase", {"site": "Example Air", "summary": "1 adult", "total": "$248.40"})
            await ch.sync_state(set(core.running))
            assert await said("Needs you")
            n = len(states)
            await ch.sync_state(set(core.running))
            await asyncio.sleep(0.2)
            assert len(states) == n                                      # told only when it changes
            core.running.pop(tid)
            await ch.task_done(set(core.running))                        # its page waits for the chat's next message
            await ch.sync_state(set(core.running))
            assert await said("Done") and not closed
            r = await (await c.get(f"/api/chrome/url?task={tid}&tabs=1", headers=H)).json()
            assert r["tabs"] == 1
            r = await (await c.post("/api/chrome/act", headers=H, json={"task": tid, "op": "close_tabs"})).json()
            assert r["closed"] == 1 and closed == [(41, True)] and not ch.parked
            assert await said("")                                      # nothing left: just its name again
            r = await (await c.get(f"/api/chrome/url?task={tid}&tabs=1", headers=H)).json()
            assert r["tabs"] == 0
            await ws.close()
            t.cancel()
    asyncio.run(go())


def test_extension_titles_its_group_with_the_same_four_words():
    src = (chrome.SRC / "background.js").read_text()
    L = chrome.ChromeLink
    assert f'const STATES = ["{L.WORKING}", "{L.NEEDS}", "{L.DRIVING}", "{L.DONE}"];' in src
    assert '" · " + STATE' in src and 'startsWith(n + " · ")' in src   # still finds its own group by the name in front


def test_purchase_card_names_the_card_the_page_shows():
    assert chrome.card_label("Visa|4242") == "Visa •••• 4242"
    assert chrome.card_label("american express|1005") == "Amex •••• 1005"
    assert chrome.card_label("|1234") == "Card •••• 1234"
    assert chrome.card_label("Visa|42424242") == "" and chrome.card_label(None) == "" and chrome.card_label("$23.50") == ""
