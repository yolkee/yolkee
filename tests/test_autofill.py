"""Yolkee does as much as it can by itself: your own phone/email fill forms without asking, and a texted or
emailed sign-in code goes into whichever tab is waiting for it (yours or Yolkee's own)."""
import asyncio

from yolkee import browser_tools, identity
from yolkee.identity import Identity


def test_own_phone_fills_forms_without_asking(tmp_path, monkeypatch):
    monkeypatch.setitem(identity._own, "at", 1e18)
    monkeypatch.setitem(identity._own, "v", {"phone": "+1 617 555 0199", "email": "me@example.com"})
    b = Identity(tmp_path).profile_block("local")
    assert "+1 617 555 0199" in b and "me@example.com" in b
    assert "FILL THEM IN YOURSELF" in b and "never ask the user for these" in b
    assert "only inside actions the user approves" not in b
    assert "(4) Keep going on your own" in browser_tools.RULES and "captcha" in browser_tools.RULES


def test_cloud_models_get_stand_ins_for_your_own_details(tmp_path, monkeypatch):
    from yolkee import masks
    from yolkee.db import DB
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setitem(identity._own, "at", 1e18)
    monkeypatch.setitem(identity._own, "v", {"phone": "+1 617 555 0199", "email": "me@example.com"})
    me = Identity(tmp_path)
    me.set_address("Home", {"street": "12 Elm Street", "city": "Springfield", "state": "IL", "zip": "62701"})
    cloud = me.profile_block("cloud")
    assert "555 0199" not in cloud and "me@example.com" not in cloud and "Elm" not in cloud
    assert "«my-phone»" in cloud and "«my-email»" in cloud and "«my-home-address» (in Springfield, IL)" in cloud
    assert "555 0199" not in me.prompt_block("cloud") and "Elm" not in me.prompt_block("cloud")
    assert "Elm Street" in me.prompt_block("local")
    db = DB(tmp_path / "y.db")
    filled = masks.unmask(db, 1, {"phone": "«my-phone»", "to": "«my-home-address»"})
    assert filled["phone"] == "+1 617 555 0199" and "12 Elm Street" in filled["to"]


class Tab:
    def __init__(self, url, asks):
        self.url, self.asks = url, asks

    def is_closed(self):
        return False

    async def evaluate(self, js):
        assert "one-time-code" in js
        return self.asks


class Ctx:
    def __init__(self, pages):
        self.pages = pages


def test_code_tab_found_in_yolkees_own_tab():
    from yolkee.browser import Browser
    mine, task = Tab("https://www.google.com/", False), Tab("https://auth.uber.com/v2/", True)
    b = Browser.__new__(Browser)
    b.ctx, b.page = Ctx([mine, task]), mine      # your Browser shows your tab; Yolkee's waits in the background
    assert asyncio.run(b.code_tabs()) == [task]
