import pytest

from yolkee import switches


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)


def test_rss_and_atom_feeds_are_read():
    from yolkee import feed
    rss = b"""<?xml version="1.0"?><rss><channel><item><title>Mars rover finds &amp; maps ice</title><link>https://ex.org/a</link>
      <pubDate>Fri, 16 Oct 2026 10:00:00 GMT</pubDate><description>&lt;p&gt;Big news&lt;/p&gt;</description></item></channel></rss>"""
    atom = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>New paper</title><link href="https://ex.org/b"/>
      <updated>2026-10-16T09:00:00Z</updated><summary>Short</summary></entry></feed>"""
    a, b = feed.parse_feed(rss, "Ex"), feed.parse_feed(atom, "Ex")
    assert a[0]["title"] == "Mars rover finds & maps ice" and a[0]["summary"] == "Big news" and a[0]["ts"] > 0
    assert b[0]["link"] == "https://ex.org/b" and b[0]["title"] == "New paper"
    assert feed.parse_feed(b'<!DOCTYPE x [<!ENTITY a "aaaa">]><rss/>', "x") == []


def test_feed_addresses_must_be_public_https():
    from yolkee import feed
    for bad in ("http://ex.org/feed", "https://127.0.0.1/feed", "https://localhost/feed", "https://192.168.1.10/rss", "file:///etc/passwd"):
        with pytest.raises(ValueError):
            feed._safe_url(bad)


def test_trips_merge_and_split_upcoming_past():
    from yolkee import trips
    v = trips.save([{"place": "Tokyo", "start": "2099-03-01", "end": "2099-03-08",
                     "items": [{"kind": "flight", "title": "UA 837 SFO → NRT", "when": "2099-03-01T11:00", "conf": "ABC123"}]}])
    v = trips.save([{"place": "Tokyo", "start": "2099-03-02", "items": [{"kind": "stay", "title": "Park Hyatt", "when": "2099-03-01T15:00"},
                                                                    {"kind": "flight", "title": "UA 837 SFO → NRT", "when": "2099-03-01T11:00"}]}])
    t = v["upcoming"][0]
    assert len(v["upcoming"]) == 1 and [i["kind"] for i in t["items"]] == ["flight", "stay"]      # merged, no duplicate flight
    trips.save([{"place": "Paris", "start": "2001-05-01", "end": "2001-05-04"}])
    v = trips.pack(t["id"], add="Passport")
    assert v["upcoming"][0]["packing"][0]["text"] == "Passport" and v["past"][0]["place"] == "Paris"
    assert trips.remove(t["id"])["upcoming"] == []


def test_goals_steps_progress_and_horizons():
    from yolkee import goals
    g = goals.add("Save $500", "", "you", "short", "money")
    goals.update(g["id"], steps=["Cook at home 4 nights", "Cancel one subscription"])
    goals.update(g["id"], step=1)
    v = goals.view()
    assert v["short"][0]["progress"] == 50 and v["short"][0]["area"] == "money" and v["long"] == []


def test_browser_tabs_each_task_gets_its_own():
    import asyncio
    from yolkee import browser as br

    class Page:
        def __init__(self, url="about:blank"):
            self.url, self.closed = url, False
        def is_closed(self):
            return self.closed
        async def title(self):
            return self.url
        async def close(self):
            self.closed = True
        async def bring_to_front(self):
            pass
        async def goto(self, u):
            self.url = u

    class Ctx:
        def __init__(self):
            self.pages = [Page("https://www.linkedin.com/feed/")]
        async def new_page(self):
            p = Page()
            self.pages.append(p)
            return p

    b = br.Browser(None)
    b.ctx = Ctx()
    b.page = b.ctx.pages[0]
    async def ensure():
        return b.page
    b.ensure = ensure
    async def run():
        mine = b.page
        await b.for_task(7, "open")                    # the assistant opens a site: a new tab, not yours
        assert b.page is not mine and b.ai_tab[id(b.page)] == 7
        ai = b.page
        await b.switch_tab(str(id(mine)))              # you go back to your tab
        await b.for_task(7, "click")                   # its next step goes back to its own tab
        assert b.page is ai
        await b.switch_tab(str(id(mine)))
        b.ai_tab[id(mine)] = 9                          # "ask about this page": you hand your tab over…
        b.given.add(id(mine))
        await b.for_task(9, "read")                    # …so it reads the tab you're on, marked while it works
        assert b.page is mine and b.ai_tab[id(mine)] == 9
        t = await b.tabs()
        assert [x["task"] for x in t] == [9, 7] and [x["active"] for x in t] == [True, False] and t[0]["given"]
        b.task_done({7})                               # task 9 finished: its mark goes, your tab stays
        assert [x["task"] for x in await b.tabs()] == [0, 7]
        assert await b.close_tab(str(id(ai))) and len(await b.tabs()) == 1
    asyncio.run(run())


def test_google_style_codes_are_found():
    from yolkee import otp
    assert otp.pick("G-482915 is your Google verification code.") == "482915"
    assert otp.pick("Your Microsoft security code is 7731") == "7731"
    assert otp.pick("Call 555-1234 about your order, code word: none") == ""        # a phone number isn't a code
    assert otp.pick("Your verification code: 019283. Expires in 10 min") == "019283"


def test_browser_sound_follows_the_screen(monkeypatch):
    import asyncio
    from yolkee import browser as br
    b = br.Browser.__new__(br.Browser)
    b.ctx = None
    b.sound = True
    asyncio.run(b.set_sound(False))
    assert b.sound is False
    assert "--mute-audio" in open(br.__file__).read()      # Playwright mutes Chrome by default; we let it play


def test_login_saved_by_itself_only_the_one_that_worked(tmp_path, monkeypatch):
    """The app saves on its own once the site has let you in twice in a row; the right password, the right name."""
    import asyncio
    from yolkee import logins
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(logins, "_mac", lambda: False)
    from yolkee import browser as br
    b = br.Browser.__new__(br.Browser)
    b.captured, b.capture_site, b.ai_tab = {}, "", {}
    w = WebFrontend.__new__(WebFrontend)
    w.browser = b

    class P:
        def __init__(self, u):
            self.url = u

    async def go():
        await b._on_login({"page": P("https://accounts.google.com/v3/signin/identifier")}, {"u": "me@example.com"})
        await b._on_login({"page": P("https://accounts.google.com/v3/signin/challenge/pwd")}, {"p": "wrong"})
        await b._on_login({"page": P("https://accounts.google.com/v3/signin/challenge/pwd")}, {"p": "right"})
        st = {"open": True, "url": "https://www.youtube.com/", "signed_in": True}
        assert await w._autosave_login(st) == ""                  # seen once: wait for a second look
        assert await w._autosave_login(st) == "google.com"
    asyncio.run(go())
    rows = logins.items()
    assert [(r["site"], r["username"], r["host"]) for r in rows] == [("google.com", "me@example.com", "accounts.google.com")]
    assert logins.password(rows[0]["id"]) == "right"
    assert rows[0].get("also") == ["youtube.com"]
    # a later "no password" save (signed in with Google) never downgrades it, nor adds an empty row
    logins.put("https://google.com", "", "")
    assert len(logins.items()) == 1 and not logins.items()[0].get("nopw")

def test_take_back_stops_the_task():
    import asyncio
    from yolkee import browser as br
    b = br.Browser.__new__(br.Browser)
    page = object()
    b.page, b.released, b.ai_tab = page, set(), {id(page): 7}
    b.find_tab = lambda tid: page
    assert b.take_back("x") == 7 and not b.ai_tab
    try:
        asyncio.run(b.for_task(7, "click"))
        assert False
    except br.Blocked as e:
        assert "took the page back" in str(e)


def test_passkey_request_is_noticed_and_window_mode():
    import time
    from yolkee import browser as br
    b = br.Browser.__new__(br.Browser)
    b._passkey_mode = False
    b._on_passkey(None, "https://accounts.google.com/v3/signin/challenge/pk")
    assert b.passkey_wanted[0].startswith("https://accounts.google.com") and time.time() - b.passkey_wanted[1] < 2
    assert "__yolkeePasskey" in br.Browser.NO_PICKER_JS
    b._passkey_mode, b.passkey_wanted = True, ("", 0.0)
    b._on_passkey(None, "https://x.com/")                 # already in the window: nothing to offer
    assert b.passkey_wanted[0] == ""


def test_task_shot_follows_the_tasks_tab():
    import asyncio
    from yolkee import browser as br

    class P:
        def __init__(self, n):
            self.n = n

        def is_closed(self):
            return False

        async def screenshot(self, **k):
            return self.n.encode()
    a, b = P("mine"), P("task")
    x = br.Browser.__new__(br.Browser)
    x.page, x.ai_tab = a, {id(b): 7}
    x._pages = lambda: [a, b]
    assert asyncio.run(x.task_shot(7)) == b"task"
    assert asyncio.run(x.task_shot(0)) == b"mine"
