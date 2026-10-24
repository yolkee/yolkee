"""Yolkee's browser: AI tools go through a local, secret-protected door; sign-ins come from the phone only;
order/pay buttons stay blocked until the user approves."""
import asyncio
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import browser as br, browser_tools  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}


class FakeBrowser:
    def __init__(self, db):
        self.db, self.filled, self.ctx = db, None, True
        self.page = {"url": "https://www.starbucks.com/account/signin", "title": "Sign in",
                     "elements": [{"ref": 1, "tag": "input", "kind": "email", "label": "Email", "password": False},
                                  {"ref": 2, "tag": "input", "kind": "password", "label": "", "password": True},
                                  {"ref": 3, "tag": "button", "kind": "", "label": "Place order", "password": False}],
                     "text": "Sign in to Starbucks", "login_form": True}

    async def open(self, url):
        return self.page

    async def read(self, task=0):
        return self.page

    async def state(self):
        return {"open": True, "url": self.page["url"], "title": "Sign in"}

    def take(self):
        return {}

    def purchase_approval(self, task_id, url=""):
        return br.Browser.purchase_approval(self, task_id, url)

    async def click(self, ref, task_id=0):
        if ref == 3 and not br.Browser.purchase_allowed(self, task_id):
            raise br.Blocked("This button pays or places an order. First call browser_request_purchase")
        return {**self.page, "text": "Order placed"}

    async def checkout_facts(self, task=0):
        return {"url": self.page["url"], "host": "www.starbucks.com", "total": "$6.45"}

    async def fill_card(self, number, exp, cvc, name="", task=0, site=""):
        self.card = (number, exp, cvc)
        return {"ok": True, "message": "Card added."}

    async def sign_in(self, username, password, host="", site="", task=0):
        self.filled = (username, password)
        return {"ok": True, "url": "https://www.starbucks.com/", "message": "Signed in."}


def test_browser_flow(tmp_path, monkeypatch):
    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        fake = FakeBrowser(core.db)
        webfe.browser = fake
        async with TestClient(TestServer(webfe.app)) as c:
            # the internal door needs the secret
            assert (await c.post("/internal/browser", json={"op": "read"})).status == 403
            from yolkee import secret as _s; secret = {"X-Yolkee-Internal": _s.INTERNAL}
            port = c.server.port
            monkeypatch.setenv("YOLKEE_PORT", str(port))
            tid = core.db.create_task(0, "order my usual latte", None, "web", "claude", None)
            monkeypatch.setenv("YOLKEE_TASK_ID", str(tid))

            out = await asyncio.to_thread(browser_tools.browser_read)
            assert "[2] input password" in out and "browser_sign_in" in out
            # order button blocked before approval
            out = await asyncio.to_thread(browser_tools.browser_click, 3)
            assert out.startswith("Error:") and "browser_request_purchase" in out

            # sign-in: AI asks, phone answers with username + password (the AI never gets them)
            core.db.add_login_code("bw1")
            await c.post("/api/login", json={"code": "bw1"})
            res = {}
            th = threading.Thread(target=lambda: res.update(s=browser_tools.browser_sign_in(core.db, tid, "Starbucks")))
            th.start()
            for _ in range(50):
                ap = (await (await c.get("/api/approvals")).json())["approvals"]
                if ap:
                    break
                await asyncio.sleep(0.1)
            assert ap[0]["kind"] == "signin" and ap[0]["payload"]["site"] == "Starbucks"
            r = await c.post("/api/browser/signin", headers=H, json={"aid": ap[0]["id"], "username": "me@x.com",
                                                                      "password": "hunter2!"})
            assert (await r.json())["ok"] and fake.filled == ("me@x.com", "hunter2!")
            await asyncio.to_thread(th.join, 10)
            assert "finished signing in" in res["s"] and "hunter2" not in res["s"]
            assert "hunter2" not in str([dict(e) for e in core.db.events_for_task(tid)])

            # purchase approval unlocks the order button
            th = threading.Thread(target=lambda: res.update(p=browser_tools.browser_request_purchase(
                core.db, tid, "Starbucks", "Grande cold brew, pickup Main St", "$6.45")))
            th.start()
            for _ in range(50):
                ap = [a for a in (await (await c.get("/api/approvals")).json())["approvals"] if a["kind"] == "purchase"]
                if ap:
                    break
                await asyncio.sleep(0.1)
            assert ap[0]["payload"]["total"] == "$6.45"
            assert (await c.post(f"/api/approvals/{ap[0]['id']}/approve", headers=H, json={"hash": ap[0]["hash"]})).status == 200
            await asyncio.to_thread(th.join, 10)
            assert res["p"].startswith("Approved")
            out = await asyncio.to_thread(browser_tools.browser_click, 3)
            assert "Order placed" in out

            # card from the phone, straight into the page
            th = threading.Thread(target=lambda: res.update(c=browser_tools.browser_request_card(core.db, tid, "Starbucks")))
            th.start()
            for _ in range(50):
                ap = [a for a in (await (await c.get("/api/approvals")).json())["approvals"] if a["kind"] == "card"]
                if ap:
                    break
                await asyncio.sleep(0.1)
            r = await c.post("/api/browser/card", headers=H, json={"aid": ap[0]["id"], "number": "4242 4242 4242 4242",
                                                                    "exp": "12/29", "cvc": "123"})
            assert (await r.json())["ok"] and fake.card[0] == "4242 4242 4242 4242"
            await asyncio.to_thread(th.join, 10)
            assert "added their card" in res["c"] and "4242" not in res["c"]

            # or pay on the iPhone with Apple Pay
            th = threading.Thread(target=lambda: res.update(h=browser_tools.browser_request_purchase(
                core.db, tid, "Starbucks", "Latte", "$6.45")))
            th.start()
            for _ in range(50):
                ap = [a for a in (await (await c.get("/api/approvals")).json())["approvals"] if a["kind"] == "purchase"]
                if ap:
                    break
                await asyncio.sleep(0.1)
            assert ap[0]["payload"]["url"].startswith("https://www.starbucks.com")
            r = await c.post(f"/api/approvals/{ap[0]['id']}/handoff", headers=H, json={"hash": ap[0]["hash"]})
            assert r.status == 200
            await asyncio.to_thread(th.join, 10)
            assert "Apple Pay" in res["h"]
    asyncio.run(go())


def test_purchase_words():
    for t in ("Place order", "Pay now", "Buy now", "Complete purchase", "Confirm and pay", "Place your order",
              "Subscribe", "提交订单", "立即支付", "Pay $42.10"):
        assert br.PURCHASE.search(t), t
    for t in ("Add to order", "Checkout", "Menu", "Sign in", "Customize", "Continue to payment", "Use this payment method",
              "Payment methods", "Buy it again"):
        assert not br.PURCHASE.search(t), t
    for t in ("Continue to payment", "Use this payment method", "Proceed to checkout", "Review order"):   # need an OK to exist
        assert br.CHECKOUT_STEP.search(t), t
    assert br.money_value("$1,234.50") == 1234.5 and br.money_value("1.234,50 €") == 1234.5


def test_saved_logins(tmp_path, monkeypatch):
    from yolkee import logins
    monkeypatch.setattr(logins, "_mac", lambda: False)
    assert logins.site_of("https://www.starbucks.com/account/signin") == "starbucks.com"
    assert logins.site_of("https://app.bbc.co.uk/x") == "bbc.co.uk"

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        fake = FakeBrowser(core.db)
        webfe.browser = fake
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("sl1")
            await c.post("/api/login", json={"code": "sl1"})
            r = await (await c.post("/api/browser/signin", headers=H, json={"username": "me@x.com", "password": "pw!", "save": True})).json()
            assert r["saved"]
            L = (await (await c.get("/api/logins", params={"url": "https://www.starbucks.com/menu"})).json())["logins"]
            assert L[0]["username"] == "me@x.com" and "pw!" not in str(L)
            assert "pw!" not in (tmp_path / "home" / "identity" / "logins.json").read_text() if (tmp_path / "home" / "identity" / "logins.json").exists() else True
            fake.filled = None
            r = await (await c.post("/api/browser/signin_saved", headers=H, json={"id": L[0]["id"]})).json()
            assert r["ok"] and fake.filled == ("me@x.com", "pw!")
            # wrong site: nothing typed
            fake.page["url"] = "https://evil.example.com/login"
            fake.filled = None
            assert (await c.post("/api/browser/signin_saved", headers=H, json={"id": L[0]["id"]})).status == 409
            assert fake.filled is None
            # seeing the password from a phone without Face ID Lock is refused
            webfe.on_mac = staticmethod(lambda request: False)
            assert (await c.post(f"/api/logins/{L[0]['id']}/reveal", headers=H, json={})).status == 403
    asyncio.run(go())


def test_calendar_tools(tmp_path, monkeypatch):
    from yolkee import apple, apple_tools
    monkeypatch.setattr(apple, "list_events", lambda s, e, q="": [{"title": "Lab meeting", "start": "2026-10-19T10:00",
                                                                    "end": "2026-10-19T11:00", "calendar": "Work"}])
    added = {}
    monkeypatch.setattr(apple, "add_event", lambda *a: added.update(a=a) or {"title": a[0], "start": a[1]})
    monkeypatch.setattr(apple, "list_reminders", lambda d="": (_ for _ in ()).throw(apple.AppleError("Yolkee isn't allowed to use Reminders yet.")))

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            monkeypatch.setenv("YOLKEE_PORT", str(c.server.port))
            out = await asyncio.to_thread(apple_tools.calendar_events, "2026-10-19T00:00", "2026-10-26T00:00")
            assert "Lab meeting" in out
            out = await asyncio.to_thread(apple_tools.calendar_add, "Dinner", "2026-10-17T19:00", "", "Juniper")
            assert "Dinner" in out and added["a"][3] == "Juniper"
            out = await asyncio.to_thread(apple_tools.reminders_list)
            assert out.startswith("Error:") and "Reminders" in out
            assert (await c.post("/internal/apple", json={"op": "events"})).status == 403      # needs the secret
    asyncio.run(go())
