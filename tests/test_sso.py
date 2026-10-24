"""Sign-in card: Google / Apple one tap (no password). The page's own buttons are found and clicked only after you tap."""
import asyncio
import re

from yolkee.browser import Browser


class Loc:
    def __init__(self, items, log):
        self.items, self.log = items, log
        self.first = self

    async def count(self):
        return len(self.items)

    async def inner_text(self, timeout=0):
        if not self.items:
            raise TimeoutError
        return self.items[0]

    async def click(self, timeout=0):
        self.log.append(self.items[0])


class Frame:
    def __init__(self, url, texts, log):
        self.url, self.texts, self.log = url, texts, log

    def get_by_text(self, pat):
        return Loc([t for t in self.texts if pat.search(t)], self.log)


class Page:
    def __init__(self, onetap=True):
        self.log, self.url = [], "https://auth.uber.com/login"
        self.buttons = ["Continue", "Continue with Google", "Continue with Apple", "Log in with QR code"]
        self.frames = [self] + ([Frame("https://accounts.google.com/gsi/iframe", ["Continue as Alex"], self.log)] if onetap else [])

    def get_by_role(self, role, name):
        return Loc([b for b in self.buttons if role == "button" and name.search(b)], self.log)

    async def wait_for_load_state(self, *a, **k):
        self.url = "https://www.ubereats.com/"


def run(onetap, kind):
    b = Browser.__new__(Browser)
    pg = Page(onetap)

    async def pick(task=0):
        return pg
    b._pick = pick

    async def go():
        opts = await b.sso_options(1)
        res = await b.sso_click(kind, 1)
        return opts, res, pg.log
    import yolkee.browser as bm
    real = bm.asyncio.sleep

    async def fast(_):
        return None
    bm.asyncio.sleep = fast
    try:
        return asyncio.run(go())
    finally:
        bm.asyncio.sleep = real


def test_google_one_tap_and_apple_are_offered_and_clicked_only_when_asked():
    opts, res, log = run(True, "google")
    assert opts[0] == {"kind": "google", "label": "Continue as Alex", "onetap": True}
    assert any(o["kind"] == "apple" for o in opts)
    assert log == ["Continue as Alex"] and res["ok"]                  # Google's own prompt, as Alex
    opts, res, log = run(False, "google")
    assert opts[0]["label"] == "Continue with Google" and log == ["Continue with Google"]
    _, res, log = run(False, "apple")
    assert log == ["Continue with Apple"] and res["ok"]
    assert not Browser.SSO[0][1].search("Continue") and not Browser.SSO[0][1].search("Log in with QR code")
    assert re.search(Browser.SSO[0][1], "Sign in with Google")


class Tab:
    def __init__(self, url="about:blank"):
        self.url, self.closed = url, False

    def is_closed(self):
        return self.closed

    async def close(self):
        self.closed = True


def test_yolkees_tabs_never_take_over_your_browser():
    b = Browser.__new__(Browser)
    b.ai_tab, b.given, b.released, b.user_page = {}, set(), set(), None
    mine = Tab("https://news.ycombinator.com")
    tabs = [mine]
    b.page = mine

    class Ctx:
        async def new_page(self):
            t = Tab()
            tabs.append(t)
            return t
    b.ctx = Ctx()
    b._pages = lambda: [t for t in tabs if not t.closed]

    async def ensure():
        return b.page
    b.ensure = ensure

    async def go():
        await b.for_task(7, "open")                    # Yolkee starts working: its own new tab
        assert b.page is not mine and b.ai_tab[id(b.page)] == 7
        task_tab = b.page
        b.back_to_user(7)                              # after the step, your Browser shows your tab again
        assert b.page is mine
        await b.for_task(7, "click")                   # next step: back in its own tab
        assert b.page is task_tab
        b.back_to_user(7)
        b.task_done(set())                             # task finished: its tab closes, yours stays
        await asyncio.sleep(0)
        assert task_tab.closed and not mine.closed and b.page is mine
        # a tab you hand over yourself stays shared and open
        b.ai_tab[id(mine)] = 9
        b.given.add(id(mine))
        await b.for_task(9, "read")
        assert b.page is mine
        b.task_done(set())
        await asyncio.sleep(0)
        assert not mine.closed
    asyncio.run(go())
