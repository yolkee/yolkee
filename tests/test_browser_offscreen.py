"""Yolkee's browser never appears on your screen: Chrome runs without a window, looks like normal Chrome, and
patient portals stay read-only."""
import asyncio

from yolkee import browser, switches


def test_ua_looks_like_mac_chrome(monkeypatch):
    ua = browser.mac_chrome_ua()
    assert "Macintosh" in ua and "Chrome/" in ua and "Headless" not in ua


def test_popup_gets_same_identity(monkeypatch):
    seen = []
    b = browser.Browser.__new__(browser.Browser)
    b.page, b._headless = None, True

    async def same(pg):
        seen.append(pg)
    monkeypatch.setattr(b, "_same_chrome", same)

    class Popup:
        async def opener(self):
            return None

    async def go():
        b._on_new_page(Popup())
        await asyncio.sleep(0.05)
    asyncio.run(go())
    assert len(seen) == 1


def test_portal_buttons_that_change_things_are_blocked():
    for t in ("Send message", "Schedule appointment", "Pay now", "Request refill", "Confirm", "Cancel visit"):
        assert browser.PORTAL_CHANGE.search(t), t
    for t in ("Test Results", "Visits", "Messages", "Sign in", "Next page", "Medications"):
        assert not browser.PORTAL_CHANGE.search(t), t


def test_live_frames_wait_for_the_next_one(monkeypatch):
    b = browser.Browser(None)

    async def ens():
        return None

    async def cast():
        return None
    monkeypatch.setattr(b, "ensure", ens)
    monkeypatch.setattr(b, "_cast", cast)
    b._frame, b._seq = b"jpg1", 3

    async def go():
        assert await b.next_frame(1) == (3, b"jpg1")          # newer than what you have: right away

        async def later():
            await asyncio.sleep(0.05)
            b._frame, b._seq = b"jpg2", 4
            ev, b._fev = b._fev, asyncio.Event()
            ev.set()
        asyncio.get_running_loop().create_task(later())
        assert await b.next_frame(3, wait=2) == (4, b"jpg2")  # waits for the page to change
        assert await b.next_frame(4, wait=0.05) == (4, b"")   # nothing new: "no change"
    asyncio.run(go())


class _Pg:
    def __init__(self, url, login=False, code=False, bad=False):
        self.url, self.f, self.frames = url, {"login": login, "code": code, "bad": bad}, []

    def is_closed(self):
        return False

    async def evaluate(self, js, *a):
        return dict(self.f)

    async def title(self):
        return ""


def _st(b, page):
    b.page = page
    return asyncio.run(b.state())


def test_capture_keeps_the_password_that_worked(monkeypatch):
    """Google: email page, a wrong password, the right one, then YouTube. Only the last password, with the email."""
    b = browser.Browser(None)
    em = _Pg("https://accounts.google.com/v3/signin/identifier")
    asyncio.run(b._on_login({"page": em}, {"u": "me@example.com", "p": ""}))
    pw = _Pg("https://accounts.google.com/v3/signin/challenge/pwd", login=True)
    asyncio.run(b._on_login({"page": pw}, {"u": "", "p": "wrong"}))
    pw.f["bad"] = True
    assert not _st(b, pw)["signed_in"]
    asyncio.run(b._on_login({"page": pw}, {"u": "", "p": "right"}))
    code = _Pg("https://accounts.google.com/v3/signin/challenge/totp", code=True)
    asyncio.run(b._on_login({"page": code}, {"u": "123456", "p": ""}))      # the code never replaces the email
    assert not _st(b, code)["signed_in"]
    yt = _Pg("https://www.youtube.com/")
    st = _st(b, yt)
    assert st["signed_in"]
    cap = b.take()
    assert (cap["u"], cap["p"], cap["site"], cap["host"]) == ("me@example.com", "right", "google.com", "accounts.google.com")


def test_capture_ignores_yolkees_tabs_and_goes_stale(monkeypatch):
    b = browser.Browser(None)
    ai = _Pg("https://shop.example.com/login", login=True)
    b.ai_tab[id(ai)] = 5
    asyncio.run(b._on_login({"page": ai}, {"u": "x", "p": "y"}))
    assert not b.captured                                   # Yolkee's tab: not yours
    b.waiting = lambda t: t == 5                           # …unless it's waiting for you to sign in there
    asyncio.run(b._on_login({"page": ai}, {"u": "x", "p": "y"}))
    assert b.captured["p"] == "y"
    b.captured["ts"] -= 1000                               # forgotten after a few minutes
    assert not _st(b, _Pg("https://shop.example.com/home"))["signed_in"] and not b.captured


def test_failed_login_page_is_not_signed_in():
    b = browser.Browser(None)
    pg = _Pg("https://shop.example.com/login", login=True)
    asyncio.run(b._on_login({"page": pg}, {"u": "me", "p": "nope"}))
    assert not _st(b, _Pg("https://shop.example.com/login?error=1"))["signed_in"]
    assert not _st(b, _Pg("https://shop.example.com/account", bad=True))["signed_in"]
    b.captured["ts"] -= 10
    assert _st(b, pg)["save_offer"] == "example.com"      # still on the form after a while: you can choose to save


def test_saved_login_only_types_on_its_own_site():
    assert browser.host_ok("www.amazon.com", "www.amazon.com", "amazon.com")
    assert browser.host_ok("smile.amazon.com", "www.amazon.com", "amazon.com")
    assert not browser.host_ok("evil.com", "www.amazon.com", "amazon.com")
    assert not browser.host_ok("sites.google.com", "accounts.google.com", "google.com")
    assert not browser.host_ok("me.github.io", "", "github.io")


def test_window_sites(monkeypatch):
    b = browser.Browser(None)
    monkeypatch.setattr(switches, "get", lambda k, *a: ["whoop.com"] if k == "window_sites" else False)
    assert b.window_site("https://app.whoop.com/login")
    assert not b.window_site("https://cloud.ouraring.com/")


def test_switching_to_a_window_restarts(monkeypatch):
    b = browser.Browser(None)
    closed = []

    class Ctx:
        async def close(self):
            closed.append(1)
    monkeypatch.setattr(switches, "get", lambda k, *a: k == "browser")
    b.ctx, b._headless, b._force_window = Ctx(), True, True
    monkeypatch.setattr(browser, "installed", lambda: False)        # stop right after the restart

    async def go():
        try:
            await b.ensure()
        except browser.BrowserOff:
            pass
    asyncio.run(go())
    assert closed == [1] and b.ctx is None


def test_your_keys_dont_wait_behind_long_work(monkeypatch):
    import time as _t
    b = browser.Browser(None)
    typed = []

    class KB:
        async def type(self, t):
            typed.append(t)

    class Page:
        keyboard = KB()

    async def ens():
        return Page()
    monkeypatch.setattr(b, "ensure", ens)

    async def go():
        await b.lock.acquire()                 # Yolkee is busy filling something slow
        t0 = _t.time()
        await b.keys(text="a")
        return _t.time() - t0
    took = asyncio.run(go())
    assert typed == ["a"] and took < 2.5
