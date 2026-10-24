"""Your usual orders: kept after an order goes through, one tap to order again from the phone (on the Mac's Chrome,
paying still a card), never holding card numbers or passwords."""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee import usuals  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402


def test_keep_update_and_never_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    u = usuals.save("https://www.ubereats.com/store/x", "Thai Basil", "Pad thai (spicy), spring rolls",
                    ["Search Thai Basil", "Pad thai, spicy", "Deliver to Home"], "$28.40")
    assert u["site"] == "ubereats.com" and u["count"] == 1
    again = usuals.save("ubereats.com", "thai basil", "Pad thai (spicy)", [], "$19.10")
    assert again["id"] == u["id"] and again["count"] == 2 and again["steps"] == u["steps"]   # the same usual, counted
    for bad in (["Card 4111 1111 1111 1111"], ["Password is hunter2"], ["CVV 123"]):
        with pytest.raises(ValueError):
            usuals.save("ubereats.com", "Thai", "x", bad)
    p = usuals.prompt(usuals.get(u["id"]))
    assert "ubereats.com" in p and "browser_request_purchase" in p and "follow the page, not the clicks" in p
    assert usuals.remove(u["id"]) and usuals.items() == []


def test_order_again_starts_a_chat_on_the_mac(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    u = usuals.save("ubereats.com", "Thai Basil", "Pad thai", ["Search Thai Basil"], "$28.40")

    async def go():
        core = Core(make_cfg(tmp_path))
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            assert (await c.post(f"/api/usuals/{u['id']}/order", headers={"X-Yolkee": "1"})).status == 401
            core.db.add_login_code("u1")
            await c.post("/api/login", json={"code": "u1"})
            j = await (await c.post(f"/api/usuals/{u['id']}/order", headers={"X-Yolkee": "1"})).json()
            t = core.db.get_task(j["task"])
            assert t["thread_id"] == j["chat"] and "Thai Basil" in t["prompt"] and "browser_request_purchase" in t["prompt"]
            assert (await (await c.get("/api/usuals")).json())["usuals"][0]["title"] == "Thai Basil"
    asyncio.run(go())
