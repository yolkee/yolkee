"""Kept sites: a website you pin in Browser (signed in to Starbucks once) stays under the page, on the Mac and the
iPhone, and opens where you left off. Only the address is kept, never a sign-in code in it, cookies or passwords."""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee import kept  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402


def test_keep_follow_the_last_page_and_let_go(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    s = kept.keep("https://www.starbucks.com/menu#top")
    assert s["host"] == "starbucks.com" and s["title"] == "Starbucks" and s["url"] == "https://www.starbucks.com/menu"
    kept.seen("https://www.starbucks.com/account/order?store=123")
    assert kept.items()[0]["url"] == "https://www.starbucks.com/account/order?store=123"   # where you left off
    kept.seen("https://www.starbucks.com/signin/callback?code=abc&state=xyz")
    assert kept.items()[0]["url"] == "https://www.starbucks.com/signin/callback"        # never a sign-in code
    kept.seen("https://www.google.com/search?q=x")                                    # not kept: nothing changes
    assert [r["host"] for r in kept.items()] == ["starbucks.com"]
    kept.keep("https://www.ubereats.com/", "Uber Eats")
    kept.keep("https://starbucks.com/")                                               # again: to the front, once
    assert [r["host"] for r in kept.items()] == ["starbucks.com", "ubereats.com"]
    for bad in ("", "chrome://settings", "file:///etc/passwd", "javascript:alert(1)"):
        with pytest.raises(ValueError):
            kept.keep(bad)
    assert kept.remove("starbucks.com") and [r["host"] for r in kept.items()] == ["ubereats.com"]


def test_sites_api_and_the_last_page_from_browser(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)
        async with TestClient(TestServer(fe.app)) as c:
            assert (await c.get("/api/chrome/sites")).status == 401
            core.db.add_login_code("s1")
            await c.post("/api/login", json={"code": "s1"})
            H = {"X-Yolkee": "1"}
            r = await c.post("/api/chrome/sites", json={"url": "https://www.starbucks.com/menu"}, headers=H)
            assert (await r.json())["sites"][0]["host"] == "starbucks.com"
            assert (await c.post("/api/chrome/sites", json={"url": "about:blank"}, headers=H)).status == 400
            fe.chrome.has = lambda task: True                     # you're on Starbucks's order page in Browser

            async def tab(task, create=True):
                return 7

            async def url(t):
                return "https://www.starbucks.com/account/order"
            fe.chrome.tab, fe.chrome._url = tab, url
            await c.get(f"/api/chrome/url?task={fe.chrome.YOU}", headers=H)
            assert (await (await c.get("/api/chrome/sites")).json())["sites"][0]["url"] == "https://www.starbucks.com/account/order"
            r = await c.delete("/api/chrome/sites?host=starbucks.com", headers=H)
            assert (await r.json())["sites"] == []
    asyncio.run(go())
