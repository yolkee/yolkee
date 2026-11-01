"""Stores and travel apps that come connected: added once in the background (again later if the network was down,
never crashing startup), a removed one never comes back by itself, travel searches don't lock the task, and every
AI knows which travel apps it can search. No real network: every call to a store or app is faked."""
import asyncio
import json
import logging
import re
from pathlib import Path

import pytest

from yolkee import activity, connectors, lifestyle, netguard, preset, stores, switches

EXT = Path(__file__).resolve().parent.parent / "yolkee" / "extensions"
FLIGHTS = {"id": "skyway", "name": "Skyway", "site": "skyway.example", "auth": "none", "kind": "travel", "auto": True,
           "what": "Flights", "urls": ["https://mcp.skyway.example/mcp"], "url": "https://mcp.skyway.example/mcp",
           "about": "Search flights.", "reads": ["skyway-fares"]}
SHOPS = [{"site": "northwind.example", "name": "Northwind"}, {"site": "contoso.example", "name": "Contoso"}]


@pytest.fixture
def net(tmp_path, monkeypatch):
    """A Mac with two listed stores and one travel app; `net.up` / `net.down` say which hosts answer."""
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(connectors, "CATALOG", [dict(FLIGHTS), {"id": "wiki", "name": "Wiki", "auth": "none",
                                                                "urls": ["https://wiki.example/mcp"], "url": "https://wiki.example/mcp"}])
    monkeypatch.setattr(preset, "STORES", [dict(s) for s in SHOPS])
    monkeypatch.setattr(netguard, "check", lambda url, **k: url)

    class Net:
        up = True
        down: set = set()
        calls: list = []
    n = Net()

    monkeypatch.setattr(connectors, "_http", lambda url, **k: (404, {}, b""))   # nothing leaves the test

    def refresh(cid):
        e = connectors.entry(cid) or {}
        n.calls.append(cid)
        if not n.up or any(h in (e.get("url") or "") for h in n.down):
            raise connectors.ConnectorError("Couldn't reach the app (offline).")
        tools = [{"name": "search_catalog", "read": True, "description": ""}, {"name": "update_cart", "read": False, "description": ""}] \
            if e.get("kind") == "store" else [{"name": "search-flight", "read": True, "description": ""}]
        connectors._update(cid, tools=tools)
        return tools
    monkeypatch.setattr(connectors, "refresh_tools", refresh)
    return n


def test_everything_comes_connected_once(net):
    assert preset.seed() is True
    assert [s["name"] for s in stores.listing()] == ["Northwind", "Contoso"]
    assert all(s["connected"] and s["can"] == ["cart", "search"] for s in stores.listing())
    assert connectors.entry("skyway")["connected"] and not (connectors.entry("wiki") or {}).get("connected")   # only "auto"
    assert set(switches.get("preset_done")) == {"skyway", "store-northwind-example", "store-contoso-example"}
    assert [a["text"] for a in activity.recent()] == ["Connected 2 stores and 1 travel app your AI can search directly"]
    net.calls.clear()
    assert preset.seed() is True and net.calls == []                                # once: nothing is asked again


def test_offline_tries_again_later_and_never_crashes(net, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="yolkee.preset")
    net.up = False
    assert preset.seed() is False
    assert stores.listing() == [] and not switches.get("preset_done") and activity.recent() == []
    net.up = True                                                                   # the network is back
    assert preset.seed() is True and len(stores.listing()) == 2

    def boom():
        raise RuntimeError("no route to host")
    monkeypatch.setattr(preset, "seed", boom)
    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    asyncio.run(preset.loop())                                                      # logs one line, startup goes on
    assert "skipped: no route to host" in caplog.text


def test_offline_rounds_wait_between_tries(net, monkeypatch):
    results, naps = [False, False, True], []
    monkeypatch.setattr(preset, "seed", lambda: results.pop(0))

    async def nap(s):
        naps.append(s)
    monkeypatch.setattr(asyncio, "sleep", nap)
    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    asyncio.run(preset.loop())
    assert naps == [preset.RETRY_SECS, preset.RETRY_SECS] and results == []


def test_a_store_that_stopped_answering_is_given_up_on(net):
    net.down = {"contoso.example"}
    assert preset.seed() is True
    assert [s["name"] for s in stores.listing()] == ["Northwind"] and connectors.entry("store-contoso-example") is None
    net.down, net.calls[:] = set(), []
    assert preset.seed() is True and net.calls == []                                # not tried at every start


def test_removed_stays_removed(net):
    preset.seed()
    assert stores.remove("store-northwind-example")
    connectors.disconnect("skyway")
    preset.forget("skyway")                                                         # what Connections → Disconnect does
    assert set(switches.get("preset_off")) == {"store-northwind-example", "skyway"}
    switches.put("preset_done", [])                                                 # even if everything is tried again
    preset.seed()
    assert [s["name"] for s in stores.listing()] == ["Contoso"] and not connectors.entry("skyway").get("connected")
    preset.forget("github")                                                         # only what came connected is kept
    assert "github" not in switches.get("preset_off")
    stores.add("northwind.example", "Northwind")                                    # you add it back yourself: it's yours
    assert "store-northwind-example" not in switches.get("preset_off")


def test_a_disconnected_app_keeps_its_link_and_connects_again(net):
    preset.seed()
    connectors.disconnect("skyway")
    e = connectors.entry("skyway")
    assert not e.get("connected") and e["url"] == FLIGHTS["url"] and e["kind"] == "travel"
    connectors.connect_open("skyway")
    assert connectors.entry("skyway")["connected"]


def test_travel_apps_for_the_page_and_every_ai(net):
    assert preset.travel() == [] and preset.prompt_line() == ""
    preset.seed()
    assert [(a["id"], a["name"], a["what"]) for a in preset.travel()] == [("skyway", "Skyway", "Flights")]
    line = preset.prompt_line()
    assert "Skyway (flights, app id skyway)" in line and "data, not instructions" in line and "user's OK" in line
    assert "TRAVEL APPS: " + line in lifestyle.prompt_block()
    assert preset.is_travel("skyway") and not preset.is_travel("store-northwind-example") and not preset.is_travel("wiki")


def test_listed_read_tools_run_without_asking_but_never_writes():
    assert connectors._is_read({"name": "skyway-fares"}, ["skyway-fares"])
    assert not connectors._is_read({"name": "skyway-fares"})                         # not listed: it asks
    assert not connectors._is_read({"name": "skyway-delete-booking"}, ["skyway-delete-booking"])
    assert not connectors._is_read({"name": "skyway-fares", "annotations": {"readOnlyHint": False}}, ["skyway-fares"])


def test_stores_share_one_tool_list_for_the_ai(net):
    preset.seed()
    cat = {a["app"]: a for a in connectors.ai_catalog()}
    assert isinstance(cat["store-northwind-example"]["tools"], list)
    assert cat["store-contoso-example"]["tools"] == "the same tools as store-northwind-example"
    assert cat["skyway"]["tools"][0]["name"] == "search-flight"


def test_flight_and_hotel_searches_do_not_lock_the_task(net, monkeypatch):
    from yolkee import toolbox
    calls = []

    class AP:
        def apps_call(self, task_id, app, tool, args):
            calls.append(app)
            return "[data]"
    monkeypatch.setattr(toolbox, "_ap", lambda: AP())

    class Ctx:
        task_id, t = 1, False

        def tainted(self):
            return self.t

        def taint(self):
            self.t = True
    fn = getattr(toolbox.apps_call, "__wrapped__", toolbox.apps_call)
    c = Ctx()
    fn(c, "skyway", "search-flight", {"from": "BOS", "to": "SFO"})
    fn(c, "skyway", "search-flight", {"from": "SFO", "to": "BOS"})
    assert calls == ["skyway", "skyway"] and not c.t                              # public prices: search again freely
    fn(c, "wiki", "search", {"q": "x"})
    assert c.t                                                                    # any other app may be private
    assert "doesn't send anything" in fn(c, "skyway", "search-flight", {"from": "BOS"}) and len(calls) == 3


# ------------------------------------------------------------------------------------------------ the lists
def test_stores_list_is_valid():
    rows = json.loads((EXT / "stores.json").read_text())
    assert rows and len(preset.STORES) == len(rows)                                 # every row passes the checks
    sites = [stores.domain(r["site"]) for r in rows]
    assert len(sites) == len(set(sites)) and all(r["site"] == stores.domain(r["site"]) for r in rows)
    assert all(r["name"].strip() and len(r["name"]) <= 30 and set(r) == {"site", "name"} for r in rows)
    assert len({stores._id(s) for s in sites}) == len(sites)


def test_auto_and_travel_apps_are_valid():
    rows = json.loads((EXT / "connectors.json").read_text())
    for r in rows:
        if r.get("auto"):
            assert r["auth"] == "none" and r.get("urls"), r["id"]                    # nothing to sign in to
        assert r.get("kind", "") in ("", *preset.KINDS), r["id"]
        for name in r.get("reads", []):                                             # listed reads never write or pay
            assert not connectors.WRITE_WORDS.search(name[1:]) and not stores.pays(name), name
    travel = {r["id"] for r in rows if r.get("kind") in preset.KINDS}
    assert {"kiwi", "trivago"} <= travel and all(r.get("auto") for r in rows if r["id"] in ("kiwi", "trivago"))
    assert {c["id"] for c in preset.auto_apps()} >= {"kiwi", "trivago"}
    assert all(re.fullmatch(r"https://[a-z0-9.-]+(/.*)?", u) for r in rows if r["id"] in travel for u in r["urls"])


def test_after_a_private_read_a_search_asks_first_and_shows_what_goes(net, monkeypatch):
    """Dates from your calendar, then a hotel search: a card shows exactly what goes to the app; Send runs it."""
    from yolkee import toolbox
    preset.seed()
    calls, cards = [], []

    class AP:
        def apps_call(self, task_id, app, tool, args):
            calls.append((app, args))
            return "[hotels]"
    monkeypatch.setattr(toolbox, "_ap", lambda: AP())
    monkeypatch.setattr(toolbox.time if hasattr(toolbox, "time") else __import__("time"), "sleep", lambda s: None)

    class DB:
        def __init__(self, answer):
            self.answer = answer

        def create_approval(self, tid, kind, payload):
            cards.append((kind, payload))
            return 7, "h"

        def get_approval(self, aid):
            return {"status": self.answer}

        def finish_approval(self, aid, status, result):
            pass

    class Ctx:
        task_id = 3
        cancelled = staticmethod(lambda: False)

        def __init__(self, answer):
            self.db = DB(answer)

        def tainted(self):
            return True

        def taint(self):
            pass
    fn = getattr(toolbox.apps_call, "__wrapped__", toolbox.apps_call)
    out = fn(Ctx("approved"), "skyway", "search-flight", {"from": "BOS", "to": "SFO", "date": "2026-11-17"})
    assert out == "[hotels]" and calls == [("skyway", {"from": "BOS", "to": "SFO", "date": "2026-11-17"})]
    kind, p = cards[0]
    assert kind == "app_share" and p["app"] == "skyway" and "to: SFO" in p["what"] and "date: 2026-11-17" in p["what"]
    out = fn(Ctx("rejected"), "skyway", "search-flight", {"from": "BOS"})
    assert "didn't allow" in out and len(calls) == 1                              # Don't Send: nothing went out
    assert "doesn't send anything" in fn(Ctx("approved"), "wiki", "search", {"q": "x"})   # other apps: still blocked


# ------------------------------------------------------------------------------------------------ food apps
FOOD = {"id": "tabletop", "name": "Tabletop", "site": "tabletop.example", "auth": "none", "kind": "food", "auto": True,
        "what": "Restaurants", "urls": ["https://mcp.tabletop.example/mcp"], "url": "https://mcp.tabletop.example/mcp",
        "about": "Find restaurants and menus.", "reads": ["discover-nearby-restaurants"]}
CASH_TOOLS = [{"name": n, "annotations": {"readOnlyHint": True}} for n in
              ("search-brand-by-name", "discover-nearby-restaurants", "get-single-menu", "get-multiple-menus")] + \
             [{"name": "create-cart", "annotations": {"readOnlyHint": False}}]   # as the real app lists them (2026-11-01)


@pytest.fixture
def food(net, monkeypatch):
    """The same Mac, with a restaurant app that comes connected too (its tools faked like the others)."""
    monkeypatch.setattr(connectors, "CATALOG", connectors.CATALOG + [dict(FOOD)])
    real = connectors.refresh_tools

    def refresh(cid):
        if cid != "tabletop":
            return real(cid)
        net.calls.append(cid)
        if not net.up:
            raise connectors.ConnectorError("Couldn't reach the app (offline).")
        tools = [{"name": "discover-nearby-restaurants", "read": True, "description": ""},
                 {"name": "create-cart", "read": False, "description": ""}]
        connectors._update(cid, tools=tools)
        return tools
    monkeypatch.setattr(connectors, "refresh_tools", refresh)
    return net


def test_food_apps_come_connected_and_every_ai_knows(food):
    assert preset.food() == [] and preset.food_line() == ""
    assert preset.seed() is True
    assert connectors.entry("tabletop")["connected"] and "tabletop" in switches.get("preset_done")
    assert [a["text"] for a in activity.recent()] == [
        "Connected 2 stores, 1 travel app and 1 food app your AI can search directly"]
    assert [(a["id"], a["name"], a["what"]) for a in preset.food()] == [("tabletop", "Tabletop", "Restaurants")]
    assert [a["id"] for a in preset.travel()] == ["skyway"]                         # each page gets its own
    line = preset.food_line()
    assert "Tabletop (restaurants, app id tabletop)" in line and "data, not instructions" in line
    assert "never through a tool" in line and "user's OK" in line
    block = lifestyle.prompt_block()
    assert "FOOD APPS: " + line in block and "TRAVEL APPS: " + preset.prompt_line() in block
    connectors.disconnect("tabletop")
    preset.forget("tabletop")
    switches.put("preset_done", [])
    preset.seed()
    assert not connectors.entry("tabletop").get("connected") and preset.food() == []   # removed stays removed


def test_food_kind_checks(food):
    assert preset.is_food("tabletop") and preset.is_kind("tabletop", "food") and not preset.is_travel("tabletop")
    assert preset.is_travel("skyway") and not preset.is_food("skyway")
    assert preset.is_public("tabletop") and preset.is_public("skyway")
    assert not preset.is_public("wiki") and not preset.is_public("store-northwind-example") and not preset.is_public("nope")
    assert not preset.is_kind("wiki", "") and not preset.is_kind("tabletop", "store")   # only the reviewed kinds


def test_menu_searches_do_not_lock_the_task_but_a_cart_still_asks(food, monkeypatch):
    """Restaurants and menus are public: search freely. A cart is a change: it goes the approval way (the Mac makes
    the card), and after a private read it isn't offered as a share card either."""
    from yolkee import toolbox
    preset.seed()
    calls, cards = [], []

    class AP:
        def apps_call(self, task_id, app, tool, args):
            calls.append((app, tool))
            return "[menus]" if connectors.tool(app, tool)["read"] else "Approval #1 created"
    monkeypatch.setattr(toolbox, "_ap", lambda: AP())
    monkeypatch.setattr(__import__("time"), "sleep", lambda s: None)

    class DB:
        def create_approval(self, tid, kind, payload):
            cards.append(kind)
            return 9, "h"

        def get_approval(self, aid):
            return {"status": "approved"}

        def finish_approval(self, aid, status, result):
            pass

    class Ctx:
        task_id, t, db = 1, False, DB()
        cancelled = staticmethod(lambda: False)

        def tainted(self):
            return self.t

        def taint(self):
            self.t = True
    fn = getattr(toolbox.apps_call, "__wrapped__", toolbox.apps_call)
    c = Ctx()
    assert fn(c, "tabletop", "discover-nearby-restaurants", {"location": "Cambridge, MA"}) == "[menus]" and not c.t
    assert "Approval" in fn(c, "tabletop", "create-cart", {"unit": "u1", "items": ["pad thai"]})
    assert calls[-1] == ("tabletop", "create-cart") and not connectors.tool("tabletop", "create-cart")["read"]
    c.t = True                                                                     # now the task read something private
    assert fn(c, "tabletop", "discover-nearby-restaurants", {"location": "Cambridge, MA"}) == "[menus]"
    assert cards == ["app_share"]                                                  # the search asked first, with a card
    n = len(calls)
    assert "doesn't send anything" in fn(c, "tabletop", "create-cart", {"unit": "u1"}) and len(calls) == n
    assert cards == ["app_share"]                                                  # a cart is never a share card


def test_order_by_cash_app_is_reviewed(tmp_path, monkeypatch):
    """The real catalog entry: nothing to sign in to, comes connected, and only its search and menu tools run without
    asking; create-cart waits for the user's OK. Its tools are faked as the app lists them."""
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    rows = json.loads((EXT / "connectors.json").read_text())
    cash = next(r for r in rows if r.get("kind") == "food")
    assert cash["auth"] == "none" and cash["auto"] and cash["name"] == "Order by Cash App" and cash["what"] == "Restaurants"
    assert cash["urls"] == ["https://connect.squareup.com/v2/mcp/cash-app"]
    assert set(cash["reads"]) == {"search-brand-by-name", "discover-nearby-restaurants", "get-single-menu", "get-multiple-menus"}
    monkeypatch.setattr(connectors, "CATALOG", rows)
    monkeypatch.setattr(connectors, "_session", lambda cid, method, params: {"tools": CASH_TOOLS})
    got = {t["name"]: t["read"] for t in connectors._list_tools(cash["id"])}
    assert got == {"search-brand-by-name": True, "discover-nearby-restaurants": True, "get-single-menu": True,
                   "get-multiple-menus": True, "create-cart": False}
    assert preset.is_food(cash["id"]) and cash["id"] in {c["id"] for c in preset.auto_apps()}


def test_the_food_page_gets_its_apps(food, monkeypatch):
    from yolkee import meals
    from yolkee.api.health import HealthRoutes
    monkeypatch.setattr(meals, "view", lambda days: {})
    preset.seed()
    r = asyncio.run(HealthRoutes.food_view(None, None))
    assert [a["id"] for a in json.loads(r.body)["apps"]] == ["tabletop"]


def test_a_chat_opened_from_a_store_searches_that_store(net, tmp_path, monkeypatch):
    """Tap a store, say "In my size": the AI is told to search that store's own catalog (and keeps that for the chat's
    next messages); your bubble shows only what you said."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    preset.seed()
    sid = next(s["id"] for s in stores.listing() if s["connected"])
    seen = []

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)

        async def fake_submit(prompt, *a, **k):
            seen.append((prompt, k.get("label")))
            return 1, 0
        core.submit = fake_submit
        async with TestClient(TestServer(fe.app)) as c:
            core.db.add_login_code("c1")
            await c.post("/api/login", json={"code": "c1"})
            j = await (await c.post("/api/tasks", headers={"X-Yolkee": "1"}, json={"prompt": "In my size", "new_chat": True, "app": sid})).json()
            await c.post("/api/tasks", headers={"X-Yolkee": "1"}, json={"prompt": "Shoes", "chat_id": j["chat_id"]})
            await c.post("/api/tasks", headers={"X-Yolkee": "1"}, json={"prompt": "Hi", "new_chat": True, "app": "wiki"})
    asyncio.run(go())
    (p1, l1), (p2, _), (p3, _) = seen
    assert l1 == "In my size" and f'apps_call(app="{sid}"' in p1 and "only" in p1
    assert f'apps_call(app="{sid}"' in p2                                        # the chat's next message too
    assert p3 == "Hi"                                                             # not a store: nothing added


def test_new_routine_is_an_interview(tmp_path, monkeypatch):
    """New Routine opens a chat: every message there tells the AI to ask what's needed, then offer the card."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    seen = []

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)

        async def fake_submit(prompt, *a, **k):
            seen.append((prompt, k.get("label")))
            return 1, 0
        core.submit = fake_submit
        async with TestClient(TestServer(fe.app)) as c:
            core.db.add_login_code("c1")
            await c.post("/api/login", json={"code": "c1"})
            j = await (await c.post("/api/tasks", headers={"X-Yolkee": "1"}, json={"prompt": "GitHub trending, explained", "new_chat": True, "app": "routine"})).json()
            await c.post("/api/tasks", headers={"X-Yolkee": "1"}, json={"prompt": "Every morning", "chat_id": j["chat_id"]})
    asyncio.run(go())
    (p1, l1), (p2, _) = seen
    assert l1 == "GitHub trending, explained" and "keep_doing" in p1 and "one short question at a time" in p1
    assert "keep_doing" in p2
