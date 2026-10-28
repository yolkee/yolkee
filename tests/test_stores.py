"""Stores your AI shops at directly: added by their website, the store's own connection found (its profile, then
Shopify's paths), kept only if it can search a catalog; never a link into your own network; and a store's public
catalog doesn't lock the task the way private data does."""
import json

import pytest

from yolkee import connectors, netguard, stores, switches


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(connectors, "CATALOG", [])
    monkeypatch.setattr(netguard, "check", lambda url, **k: url)
    return tmp_path


def test_a_website_is_a_store_domain():
    assert stores.domain("https://www.Northwind-Shop.com/collections/lamps?x=1") == "www.northwind-shop.com"
    assert stores.domain("northwind.example") == "northwind.example"
    for bad in ("", "lamps", "http://", "javascript:alert(1)", "a" * 300 + ".com"):
        with pytest.raises(stores.StoreError):
            stores.domain(bad)


def test_the_store_profile_first_and_only_its_own_links(home, monkeypatch):
    prof = {"services": {"shopping": {"mcp": "https://shop.example/agents/mcp", "other": "https://evil.example/mcp"}},
            "store": "https://northwind.myshopify.com/api/ucp/mcp"}
    monkeypatch.setattr(connectors, "_http", lambda url, **k: (200, {}, json.dumps(prof).encode()) if url.endswith("/.well-known/ucp") else (404, {}, b""))
    assert stores.candidates("shop.example") == ["https://shop.example/agents/mcp", "https://northwind.myshopify.com/api/ucp/mcp",
                                                 "https://shop.example/api/ucp/mcp", "https://shop.example/api/mcp"]


def test_adding_a_store_keeps_it_only_if_it_can_search(home, monkeypatch):
    monkeypatch.setattr(connectors, "_http", lambda url, **k: (404, {}, b""))
    tools = {"store-shop-example": [{"name": "search_catalog", "read": True}, {"name": "update_cart", "read": False}]}

    def refresh(cid):
        connectors._update(cid, tools=tools.get(cid, []))
        return tools.get(cid, [])
    monkeypatch.setattr(connectors, "refresh_tools", refresh)
    s = stores.add("https://shop.example/lamps")
    assert s["id"] == "store-shop-example" and s["connected"] and s["can"] == ["cart", "search"] and s["site"] == "shop.example"
    e = connectors.entry("store-shop-example")
    assert e["auth"] == "none" and e["kind"] == "store" and e["url"] == "https://shop.example/api/ucp/mcp"
    assert [x["id"] for x in stores.listing()] == ["store-shop-example"] and stores.is_store("store-shop-example")
    assert "Shop (shop.example, app id store-shop-example)" in stores.prompt_line()
    with pytest.raises(stores.StoreError, match="doesn't offer a shopping connection"):
        stores.add("plain.example")
    assert connectors.entry("store-plain-example") is None                        # nothing kept
    assert stores.remove("store-shop-example") and stores.listing() == []
    assert not stores.remove("github")                                            # only stores


def test_never_a_store_inside_your_network(home, monkeypatch):
    def blocked(url, **k):
        raise netguard.Blocked("That address is inside your own network.")
    monkeypatch.setattr(netguard, "check", blocked)
    with pytest.raises(stores.StoreError, match="inside your own network"):
        stores.add("router.example")


def test_a_store_catalog_does_not_lock_the_task(home, monkeypatch):
    from yolkee import toolbox
    calls = []

    class AP:
        def apps_call(self, task_id, app, tool, args):
            calls.append((app, tool, args))
            return "[data]"
    monkeypatch.setattr(toolbox, "_ap", lambda: AP())
    monkeypatch.setattr(stores, "is_store", lambda cid: cid.startswith("store-"))

    class Ctx:
        task_id, t = 1, False

        def tainted(self):
            return self.t

        def taint(self):
            self.t = True
    fn = getattr(toolbox.apps_call, "__wrapped__", toolbox.apps_call)
    c = Ctx()
    fn(c, "store-shop-example", "search_catalog", {"query": "desk lamp"})
    fn(c, "store-shop-example", "search_catalog", {"query": "floor lamp"})
    assert len(calls) == 2 and not c.t                                            # searching a store twice is fine
    fn(c, "notion", "search", {"q": "x"})
    assert c.t                                                                    # another app's answer may be private
    out = fn(c, "store-shop-example", "search_catalog", {"query": "lamp"})
    assert "doesn't send anything" in out and len(calls) == 3                     # and then nothing goes out


def test_paying_is_never_a_store_tool(home, monkeypatch):
    from yolkee import toolbox
    monkeypatch.setattr(stores, "is_store", lambda cid: True)
    monkeypatch.setattr(toolbox, "_ap", lambda: (_ for _ in ()).throw(AssertionError("called the store")))

    class Ctx:
        task_id = 1

        def tainted(self):
            return False

        def taint(self):
            pass
    fn = getattr(toolbox.apps_call, "__wrapped__", toolbox.apps_call)
    for name in ("complete_checkout", "completeCheckout", "place_order", "pay", "submit_order"):
        assert "browser_request_purchase" in fn(Ctx(), "store-x", name, {"id": "1"})
    assert not stores.pays("search_catalog") and not stores.pays("update_cart") and not stores.pays("get_checkout")


def test_each_store_call_says_who_is_asking(home, monkeypatch):
    connectors._update("store-shop-example", id="store-shop-example", kind="store", auth="none", url="https://shop.example/api/ucp/mcp")
    sent = []
    monkeypatch.setattr(connectors, "_session", lambda cid, m, p: sent.append(p) or {"content": [{"type": "text", "text": "ok"}]})
    connectors.call("store-shop-example", "search_catalog", {"catalog": {"query": "lamp"}})
    assert sent[0]["arguments"] == {"catalog": {"query": "lamp"}, "meta": {"ucp-agent": {"profile": stores.PROFILE}}}
    with pytest.raises(connectors.ConnectorError):
        connectors.call("store-shop-example", "complete_checkout", {"id": "1"})
    assert len(sent) == 1
