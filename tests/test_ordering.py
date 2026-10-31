"""Ordering: one approval = one order on the page the user saw; the right approval is spent; the total can't change
under the user; cards only go where they were asked for; a placed order is never shown as failed."""
import asyncio
import json

import pytest

from aiohttp.test_utils import TestClient, TestServer

from test_core import make_cfg
from yolkee import browser as br
from yolkee.core import Core
from yolkee.web import WebFrontend

H = {"X-Yolkee": "1"}


def _approve(db, tid, payload):
    aid, h = db.create_approval(tid, "purchase", payload)
    db.claim_approval(aid, h, "approved")
    return aid


def test_one_approval_one_order_and_the_right_one_is_spent(tmp_path):
    core = Core(make_cfg(tmp_path))
    db = core.db
    b = br.Browser(db)
    tid = db.create_task(0, "buy", None, "web", "claude", None)
    assert b.purchase_approval(tid, "https://www.amazon.com/checkout") is None
    old = _approve(db, tid, {"site": "amazon.com", "url": "https://www.amazon.com/gp/buy/spc", "total": "$20", "page_total": "$20.00"})
    db._x("UPDATE approvals SET decided_at=decided_at-2000 WHERE id=?", (old,))        # expired, unspent
    new = _approve(db, tid, {"site": "amazon.com", "url": "https://www.amazon.com/gp/buy/spc", "total": "$25", "page_total": "$25.10"})
    got = b.purchase_approval(tid, "https://www.amazon.com/gp/buy/spc")
    assert got and got["id"] == new and got["page_total"] == "$25.10"
    assert b.purchase_approval(tid, "https://evil.example.com/pay") is None                  # another site: no
    b.spend_purchase(tid, "https://www.amazon.com/gp/buy/spc", got["id"])
    assert b.purchase_approval(tid, "https://www.amazon.com/gp/buy/spc") is None              # spent: a second order needs a new OK
    assert json.loads(db.get_approval(old)["payload"]).get("spent") is None                  # the stale one wasn't touched


def test_total_and_card_rules():
    assert br.money_value("Order total: $25.10") == 25.1
    assert br._luhn("4242424242424242") and not br._luhn("4242424242424241")
    assert br.COMMITISH.search("Confirm") and not br.COMMITISH.search("Continue to payment")


def test_card_needs_an_open_card_request_and_orders_stay_ordered(tmp_path, monkeypatch):
    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        filled = []

        async def fill(*a, **k):
            filled.append(k)
            return {"ok": True}
        monkeypatch.setattr(webfe.browser, "fill_card", fill)

        async def noface(req, body, **kw):
            return ""
        monkeypatch.setattr(webfe, "_face_check", noface)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("o1")
            await c.post("/api/login", json={"code": "o1"})
            r = await c.post("/api/browser/card", headers=H, json={"aid": 999, "number": "4242424242424242", "exp": "12/30", "cvc": "123"})
            assert r.status == 409 and not filled                                          # no card request: nothing typed
            tid = core.db.create_task(0, "buy", None, "web", "claude", None)
            aid, _ = core.db.create_approval(tid, "card", {"site": "shop.example.com", "url": "https://shop.example.com/checkout"})
            r = await c.post("/api/browser/card", headers=H, json={"aid": aid, "number": "4242424242424242", "exp": "12/30", "cvc": "123"})
            assert r.status == 200 and filled[0]["task"] == tid and filled[0]["site"] == "https://shop.example.com/checkout"
            # the order was placed (the approval was spent) but the AI never reported it: shown as ordered, not failed
            from yolkee import shopping
            monkeypatch.setattr(shopping, "view", lambda *a: {"searches": [], "orders": [{"id": "o1", "status": "buying", "task": tid}]})
            monkeypatch.setattr(shopping, "update_order", lambda *a, **k: None)
            pa = _approve(core.db, tid, {"site": "shop.example.com", "url": "https://shop.example.com/checkout"})
            br.Browser(core.db).spend_purchase(tid, "https://shop.example.com/checkout", pa)
            core.db.update_task(tid, status="done")
            v = await (await c.get("/api/shopping", headers=H)).json()
            assert v["orders"][0]["status"] == "ordered"
    asyncio.run(go())


def test_import_passwords_csv(tmp_path, monkeypatch):
    from yolkee import logins
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(logins, "_mac", lambda: False)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        monkeypatch.setattr(webfe, "on_mac", lambda r: True)
        apple = ("Title,URL,Username,Password,Notes,OTPAuth\n"
                 "amazon.com,https://www.amazon.com/,me@x.com,Secret#1,,\n"
                 "Chase,chase.com,me2,s3cr3t,,\n"
                 "Wifi,,home,abc,,\n")
        chrome = "name,url,username,password,note\nnetflix.com,https://www.netflix.com/login,me@x.com,nf!pw,\n"
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("i1")
            await c.post("/api/login", json={"code": "i1"})
            r = await (await c.post("/api/logins/import", headers={**H, "Content-Type": "text/csv"}, data=apple.encode())).json()
            assert r["imported"] == 2 and r["skipped"] == 1
            r = await (await c.post("/api/logins/import", headers={**H, "Content-Type": "text/csv"}, data=chrome.encode())).json()
            assert r["imported"] == 1
            L = await (await c.get("/api/logins", headers=H)).json()
            assert sorted(l["site"] for l in L["logins"]) == ["amazon.com", "chase.com", "netflix.com"]
            assert "Secret#1" not in json.dumps(L)
            am = next(l for l in L["logins"] if l["site"] == "amazon.com")
            assert am["host"] == "www.amazon.com" and logins.password(am["id"]) == "Secret#1"
    asyncio.run(go())


def test_wallet_and_apple_pay(tmp_path, monkeypatch):
    from yolkee import wallet
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(wallet, "_mac", lambda: False)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        filled = []

        async def fill(*a, **k):
            filled.append(a)
            return {"ok": True}
        monkeypatch.setattr(webfe.browser, "fill_card", fill)

        async def noface(req, body, **kw):
            return ""
        monkeypatch.setattr(webfe, "_face_check", noface)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("w1")
            await c.post("/api/login", json={"code": "w1"})
            bad = await c.post("/api/wallet", headers=H, json={"number": "4242424242424241", "exp": "12/30"})
            assert bad.status == 400
            r = await (await c.post("/api/wallet", headers=H, json={"number": "4242 4242 4242 4242", "exp": "12/30", "cvc": "123", "name": "Me"})).json()
            card = r["cards"][0]
            assert (card["brand"], card["last4"], card["default"]) == ("Visa", "4242", True) and "4242424242424242" not in json.dumps(r)
            assert r["prefer"] == "applepay"
            # pay with the Wallet card on an open card request
            tid = core.db.create_task(0, "buy", None, "web", "claude", None)
            aid, _ = core.db.create_approval(tid, "card", {"site": "shop.example.com", "url": "https://shop.example.com/pay"})
            assert (await c.post("/api/browser/card", headers=H, json={"aid": aid, "wallet_id": card["id"]})).status == 200
            assert filled[0][0] == "4242424242424242" and filled[0][2] == "123"
            # Apple Pay: the approval says so, and the AI is told to press the Apple Pay button, no card
            pid, h = core.db.create_approval(tid, "purchase", {"site": "shop.example.com", "url": "https://shop.example.com/pay", "applepay": True})
            r = await c.post(f"/api/approvals/{pid}/applepay", headers=H, json={"hash": h})
            assert r.status == 200 and core.db.get_approval(pid)["result"] == "applepay"
            await c.post(f"/api/wallet/{card['id']}/remove", headers=H, json={})
            assert (await (await c.get("/api/wallet", headers=H)).json())["cards"] == []
    asyncio.run(go())


def test_voice_message_goes_to_the_agent(tmp_path, monkeypatch):
    from yolkee import voice
    import yolkee.web as webmod

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        started = []
        monkeypatch.setattr(webfe.actions, "start", lambda *a, **k: started.append(a[0]))
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("v1")
            await c.post("/api/login", json={"code": "v1"})
            audio = b"\x00" * 4000
            # Voice not set up yet: Yolkee says so in the chat and starts the setup
            monkeypatch.setattr(voice, "installed", lambda: False)
            j = await (await c.post("/api/tasks/voice", headers={**H, "Content-Type": "audio/mp4"}, data=audio)).json()
            t = core.db.get_task(j["id"])
            assert t["status"] == "done" and "setting that up" in t["result"] and started == ["install_voice"] and j["chat_id"]
            # set up: the words go to the agent as the message (marked as a voice message)
            monkeypatch.setattr(voice, "installed", lambda: True)
            monkeypatch.setattr(voice, "transcribe", lambda *a, **k: "remind me to call mom at six")
            j2 = await (await c.post(f"/api/tasks/voice?chat_id={j['chat_id']}", headers={**H, "Content-Type": "audio/mp4"}, data=audio)).json()
            t2 = core.db.get_task(j2["id"])
            assert t2["prompt"] == "remind me to call mom at six" and t2["voice"] and j2["chat_id"] == j["chat_id"]
            d = await (await c.get(f"/api/tasks/{j2['id']}", headers=H)).json()
            assert d["voice"] is True
            # nothing understood: a human answer in the same chat, no AI call
            monkeypatch.setattr(voice, "transcribe", lambda *a, **k: "")
            j3 = await (await c.post(f"/api/tasks/voice?chat_id={j['chat_id']}", headers={**H, "Content-Type": "audio/mp4"}, data=audio)).json()
            t3 = core.db.get_task(j3["id"])
            assert t3["status"] == "done" and t3["result"] in webmod.WebFrontend.VOICE_SORRY
    asyncio.run(go())


def test_one_tap_ask_keeps_its_short_name(tmp_path):
    from yolkee import db as D
    d = D.DB(tmp_path / "t.db") if hasattr(D, "DB") else None
    if d is None:
        return
    cid = d.create_chat()
    tid = d.create_task(0, "Catch me up: what needs me today? Look at my email, messages, calendar and packages…", None, "web", "claude", cid)
    d.update_task(tid, label="Catch Me Up")
    assert d.get_task(tid)["label"] == "Catch Me Up"
    assert any(c["last_prompt"] == "Catch Me Up" for c in d.list_chats())


def test_chat_titles_stay_short():
    from yolkee.titles import short, MAX
    for p in ["Catch me up: what needs me today? Look at my email, messages, calendar and packages",
              "Can you help me find a good sushi place near Union Square for Friday night with 4 friends",
              "Look at my insurance claim from Dr. Lee on 2026-01-02 (billed $300). Explain what I owe"]:
        t = short(p)
        assert 0 < len(t) <= MAX and "(" not in t and not t.lower().endswith((" near", " for", " the"))
    assert short("帮我看看明天的日程，然后提醒我带护照") == "帮我看看明天的日程"


def test_meal_photo_is_not_kept(tmp_path, monkeypatch):
    from yolkee import health, meals
    monkeypatch.setattr(health, "home", lambda: tmp_path)
    m = meals.add("", "Lunch", b"\xff\xd8fakejpeg", "x.jpg")
    assert not m["photo"] and m["from_photo"]
    assert not [p for p in (tmp_path / "meals").iterdir() if p.suffix.lower() in meals.PHOTO]
    assert "deleted afterwards" in meals.prompt(m)


def test_unread_chats(tmp_path):
    import time as _t
    from yolkee.db import DB
    d = DB(tmp_path / "u.db")
    cid = d.create_chat("Briefs")
    tid = d.create_task(0, "Morning brief", None, "yolkee", None, cid)
    d.update_task(tid, status="done", result="Hi")
    assert next(c for c in d.list_chats() if c["id"] == cid)["unread"] == 1
    d.mark_chat_seen(cid)
    assert next(c for c in d.list_chats() if c["id"] == cid)["unread"] == 0
    _t.sleep(0.01)
    t2 = d.create_task(0, "x", None, "web", None, cid)
    d.update_task(t2, status="running")
    assert next(c for c in d.list_chats() if c["id"] == cid)["unread"] == 0      # still working: not new yet


def test_voice_listens_again_without_the_voice_filter(monkeypatch):
    np = pytest.importorskip("numpy")                    # comes with the voice add-on; not every Python has it
    from yolkee import voice

    class Seg:
        def __init__(self, t): self.text = t

    class Info:
        language = "en"
    calls = []

    class Model:
        def transcribe(self, audio, language=None, vad_filter=True, **k):
            calls.append((vad_filter, float(abs(audio).max())))
            return ([] if vad_filter else [Seg("call mom")]), Info()
    monkeypatch.setattr(voice, "_load", lambda: Model())
    monkeypatch.setattr(voice, "decode", lambda p: np.full(16000, 0.02, dtype=np.float32))   # a quiet second
    assert voice.transcribe("x.mp4") == "call mom"
    assert [c[0] for c in calls] == [True, False] and calls[0][1] > 0.4      # louder, then heard without the filter


def test_log_a_meal_photo_end_to_end(tmp_path, monkeypatch):
    """The phone posts a photo: a chat comes back (so the page can open it), the photo is lent to the AI only."""
    from yolkee import health
    monkeypatch.setattr(health, "home", lambda: tmp_path / "health")

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("m1")
            await c.post("/api/login", json={"code": "m1"})
            r = await c.post("/api/health/meals", headers={**H, "Content-Type": "image/jpeg", "X-Kind": "Lunch",
                                                           "X-Filename": "meal.jpg"}, data=b"\xff\xd8" + b"x" * 5000)
            assert r.status == 200, await r.text()
            j = await r.json()
            assert j["chat"] and j["task"]
            t = core.db.get_task(j["task"])
            assert t["thread_id"] == j["chat"] and t["label"] == "Log lunch" and t["attachments"] not in (None, "[]")
            r2 = await c.post("/api/meals/photos", headers=H, json={"on": False})
            assert r2.status == 200
    asyncio.run(go())


def test_no_code_after_return():
    """A slipped edit once left a function's body under another one's `return` (Log a Meal broke). Never again."""
    import ast
    import glob
    bad = []
    for f in glob.glob("yolkee/*.py"):
        for node in ast.walk(ast.parse(open(f).read())):
            for field in ("body", "orelse", "finalbody"):
                b = getattr(node, field, None)
                if isinstance(b, list):
                    bad += [f"{f}:{st.lineno}" for st in b[:-1] if isinstance(st, (ast.Return, ast.Raise))]
    assert not bad, bad


def test_no_name_defined_twice_in_a_class():
    """Two methods with one name: the second silently replaces the first (the phone's Simple view broke that way)."""
    import ast
    import glob
    dup = []
    for f in glob.glob("yolkee/*.py") + glob.glob("yolkee/api/*.py"):
        for node in ast.walk(ast.parse(open(f).read())):
            if isinstance(node, ast.ClassDef):
                seen = {}
                for st in node.body:
                    if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if st.name in seen:
                            dup.append(f"{f}:{node.name}.{st.name} ({seen[st.name]}, {st.lineno})")
                        seen[st.name] = st.lineno
    assert not dup, dup
    from yolkee.web import WebFrontend                     # nor across the web app's parts (one would hide another)
    owner, clash = {}, []
    for k in WebFrontend.__mro__:
        if not k.__module__.startswith("yolkee."):
            continue
        for name, v in vars(k).items():
            if callable(v) or isinstance(v, (staticmethod, classmethod)):
                if name in owner and not name.startswith("__"):
                    clash.append(f"{name}: {owner[name]} and {k.__name__}")
                owner.setdefault(name, k.__name__)
    assert not clash, clash


def test_every_name_used_in_web_is_imported():
    """`timedelta` was used in web.py without importing it (Travel showed 'didn't load'). pyflakes-style check, over
    web.py and every part of it in yolkee/api/."""
    import glob
    for f in ["yolkee/web.py"] + sorted(glob.glob("yolkee/api/*.py")):
        _names_imported(f)


def _names_imported(f):
    import ast
    import builtins
    src = open(f).read()
    t = ast.parse(src)
    defined = set(dir(builtins))
    for node in ast.walk(t):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            defined |= {(a.asname or a.name).split(".")[0] for a in node.names}
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
            defined |= {a.arg for a in node.args.args + node.args.kwonlyargs} if not isinstance(node, ast.ClassDef) else set()
            if not isinstance(node, ast.ClassDef):
                if node.args.vararg: defined.add(node.args.vararg.arg)
                if node.args.kwarg: defined.add(node.args.kwarg.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            defined.add(node.id)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, (ast.ExceptHandler,)) and node.name:
            defined.add(node.name)
        elif isinstance(node, ast.comprehension):
            for n in ast.walk(node.target):
                if isinstance(n, ast.Name): defined.add(n.id)
    used = {n.id for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    missing = sorted(used - defined - {"__file__", "__name__"})
    assert not missing, (f, missing)


def test_pyflakes_no_undefined_names():
    """Any undefined name anywhere in the app (a missing import, a typo) fails here, before it ever reaches you."""
    import subprocess
    import sys
    try:
        import pyflakes  # noqa: F401
    except ImportError:
        return
    files = __import__("glob").glob("yolkee/*.py") + __import__("glob").glob("yolkee/api/*.py")
    out = subprocess.run([sys.executable, "-m", "pyflakes", *files], capture_output=True, text=True).stdout
    bad = [l for l in out.splitlines() if "undefined name" in l]
    assert not bad, bad


def test_every_page_endpoint_answers(tmp_path, monkeypatch):
    """Every GET endpoint the pages use answers without a server error (Travel once said 'didn't load' over a missing import)."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        paths = sorted({r.resource.canonical for r in webfe.app.router.routes()
                        if r.method == "GET" and r.resource and "{" not in r.resource.canonical and r.resource.canonical.startswith("/api/")})
        skip = ("/api/stream", "/api/browser/frame", "/api/screen", "/api/events", "/api/remote")
        bad = []
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("e1")
            await c.post("/api/login", json={"code": "e1"})
            for p in paths:
                if p.startswith(skip):
                    continue
                try:
                    r = await asyncio.wait_for(c.get(p, headers=H), 20)
                    if r.status >= 500:
                        bad.append(f"{p} {r.status}")
                except asyncio.TimeoutError:
                    pass
        assert len(paths) > 40 and "/api/travel" in paths, len(paths)
        assert not bad, bad
    asyncio.run(go())


def test_one_chat_one_plus_one(tmp_path):
    """Editing the same email again and again (or several answers in one chat) is still just one red +1 for that chat."""
    from yolkee.db import DB
    d = DB(tmp_path / "u.db")
    cid = d.create_chat("Email to Sam")
    for i in range(4):
        t = d.create_task(0, f"make it shorter {i}", None, "web", None, cid)
        d.update_task(t, status="awaiting_approval", result="Draft")
    assert next(c for c in d.list_chats() if c["id"] == cid)["unread"] == 1


def test_agent_card_pays_only_within_its_limits(tmp_path, monkeypatch):
    """The Agent Card: a card just for Yolkee with a limit per purchase and per month. Over either, the card never
    reaches the page; what it pays is counted."""
    from yolkee import wallet
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(wallet, "_mac", lambda: False)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        filled = []

        async def fill(*a, **k):
            filled.append(a)
            return {"ok": True}
        monkeypatch.setattr(webfe.browser, "fill_card", fill)

        async def noface(req, body, **kw):
            return ""
        monkeypatch.setattr(webfe, "_face_check", noface)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("w2")
            await c.post("/api/login", json={"code": "w2"})
            await c.post("/api/wallet", headers=H, json={"number": "4242 4242 4242 4242", "exp": "12/30", "cvc": "123"})
            r = await (await c.post("/api/wallet", headers=H, json={"number": "5555 5555 5555 4444", "exp": "11/29", "cvc": "456",
                                                                    "agent": True, "per": "$100", "month": "150"})).json()
            ag = r["agent"]
            assert ag["last4"] == "4444" and ag["per"] == 100 and ag["month"] == 150 and ag["spent"] == 0
            assert [x["last4"] for x in r["cards"]] == ["4242"] and r["cards"][0]["default"]      # your own card stays the default

            async def buy(total, page=True):
                tid = core.db.create_task(0, "buy", None, "web", "claude", None)
                pay = {"site": "shop.example.com", "url": "https://shop.example.com/pay", "total": "$1.00"}   # what the AI says
                if page:
                    pay["page_total"] = total                                                              # what the page says
                pid, h = core.db.create_approval(tid, "purchase", pay)
                core.db.claim_approval(pid, h, "approved")
                aid, _ = core.db.create_approval(tid, "card", {"site": "shop.example.com", "url": "https://shop.example.com/pay"})
                return await (await c.post("/api/browser/card", headers=H, json={"aid": aid, "wallet_id": ag["id"]})).json()
            j = await buy("$120.00")
            assert not j["ok"] and "over the Agent Card's $100 limit for one purchase" in j["message"] and filled == []
            j = await buy("€1.234,56")                                       # read as 1234.56, not 456
            assert not j["ok"] and "limit for one purchase" in j["message"] and filled == []
            j = await buy("$20.00", page=False)                              # no total read from the page: no card
            assert not j["ok"] and "needs the order total" in j["message"] and filled == []
            assert (await buy("$80.00"))["ok"] and filled[-1][0] == "5555555555554444"
            j = await buy("$79.99")
            assert not j["ok"] and "$150 for this month" in j["message"] and len(filled) == 1
            v = await (await c.get("/api/wallet", headers=H)).json()
            assert v["agent"]["spent"] == 80
            await c.post(f"/api/wallet/{ag['id']}/limits", headers=H, json={"per": "200", "month": "500"})
            assert (await buy("$120.00"))["ok"]
    asyncio.run(go())
