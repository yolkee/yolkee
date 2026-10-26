"""'Set it up for me' for Oura / WHOOP: fixed code drives the developer page; the keys go straight to the Keychain."""
import asyncio

from yolkee import wearables, wearsetup

REDIRECT = "https://mac.example.ts.net/connect/callback"
ID, SECRET = "ABCDEF1234567890XYZ", "sEcReT0987654321abcdQ"


class FakeDB:
    def __init__(self):
        self.events, self.tasks = [], {}

    def add_event(self, tid, kind, text):
        self.events.append(text)

    def update_task(self, tid, **kw):
        self.tasks.setdefault(tid, {}).update(kw)


class FakeCore:
    def __init__(self):
        self.db, self.running, self.emitted = FakeDB(), {}, []

    async def emit(self, kind, tid, **data):
        self.emitted.append(kind)


class FakeChrome:
    """Oura's site in four pages: the app list, the form, the app's keys, the Allow page."""

    def __init__(self, signin_first=False):
        self.page, self.held, self.signin, self.url = "list", set(), signin_first, ""
        self.clicks = []
        self.connected = True

    async def tab(self, task):
        return 7

    async def show(self, task, url):
        return {"ok": True}

    async def _settle(self, t, first=0.6):
        pass

    async def call(self, cmd, **kw):
        if cmd == "navigate":
            self.url, self.page = kw["url"], "allow"
        return {}

    async def _click_at(self, t, x, y):
        self.clicks.append(self.page)
        self.page = {"list": "form", "form": "keys"}.get(self.page, self.page)
        if self.page == "allow":
            state = self.url.split("state=")[1].split("&")[0]
            self.url, self.page = f"{REDIRECT}?code=abc&state={state}", "back"

    async def eval(self, t, js, arg=None):
        if js == wearsetup.SIGNIN_JS:
            if self.signin:
                self.signin = False          # you signed in (Take Over) while it waited
                return True
            return False
        if js == wearsetup.KEYS_JS:
            return {"id": ID, "secret": SECRET} if self.page == "keys" else {}
        if js == wearsetup.REVEAL_JS:
            return 0
        if js == wearsetup.URL_JS:
            return self.url
        if js == wearsetup.FILL_JS:
            return {"filled": ["redirect", "privacy", "terms", "email", "about", "website", "name"], "fields": 7} \
                if self.page == "form" else {"filled": [], "fields": 0}
        if js == wearsetup.FIND_JS:
            if arg == rf"^{wearsetup.NAME}$":
                return None
            want = {"list": wearsetup.CREATE, "form": wearsetup.SUBMIT, "allow": wearsetup.ALLOW}.get(self.page)
            return {"x": 5, "y": 5, "label": "x"} if arg == want else None
        raise AssertionError("unknown page function")


def _run(monkeypatch, ch):
    saved, finished = {}, {}
    monkeypatch.setattr(wearables, "set_app", lambda pid, i, s: saved.update(pid=pid, id=i, secret=s))
    monkeypatch.setattr(wearables, "finish", lambda st, code: finished.update(state=st, code=code) or "oura")
    monkeypatch.setattr(wearables, "_get", lambda pid: {"client_id": ID})
    monkeypatch.setattr(wearables, "check", lambda pid: {"name": "Oura", "ok": False, "values": {}})
    monkeypatch.setattr(wearsetup.asyncio, "sleep", _nosleep)
    core = FakeCore()
    job = wearsetup.Setup(core, ch, "oura", REDIRECT, "me@example.com", 1, 42)
    asyncio.run(job.go())
    return core, saved, finished


async def _nosleep(*a, **k):
    return None


def test_makes_the_app_saves_keys_and_allows(monkeypatch):
    ch = FakeChrome()
    core, saved, finished = _run(monkeypatch, ch)
    assert saved == {"pid": "oura", "id": ID, "secret": SECRET}
    assert finished["code"] == "abc"
    assert core.db.tasks[42]["status"] == "done" and "connected" in core.db.tasks[42]["result"]
    assert ch.clicks == ["list", "form", "allow"]
    assert 42 not in core.running and core.emitted[0] == "started" and core.emitted[-1] == "finished"


def test_keys_never_reach_the_chat(monkeypatch):
    core, _, _ = _run(monkeypatch, FakeChrome())
    shown = " ".join(core.db.events) + str(core.db.tasks)
    assert ID not in shown and SECRET not in shown


def test_waits_for_you_to_sign_in(monkeypatch):
    core, saved, _ = _run(monkeypatch, FakeChrome(signin_first=True))
    assert any(e.startswith("Sign in to Oura") for e in core.db.events) and saved


def test_an_unknown_page_ends_with_the_by_hand_steps(monkeypatch):
    ch = FakeChrome()
    ch.page = "elsewhere"
    core, saved, _ = _run(monkeypatch, ch)
    assert not saved and "(#/health)" in core.db.tasks[42]["result"]


def test_stop_in_the_chat_stops_it(monkeypatch):
    ch = FakeChrome()
    orig = ch.eval

    async def ev(t, js, arg=None):
        for r in core_ref[0].running.values():
            await r.cancel()
        return await orig(t, js, arg)
    ch.eval = ev
    core_ref = [None]
    real = FakeCore

    class C(real):
        def __init__(self):
            super().__init__()
            core_ref[0] = self
    monkeypatch.setattr(__import__(__name__), "FakeCore", C)
    core, saved, _ = _run(monkeypatch, ch)
    assert core.db.tasks[42]["status"] == "cancelled" and not saved


def test_form_rules_put_the_name_last():
    r = wearsetup.rules("Oura", "a@b.c", REDIRECT, "https://x")
    assert r[-1]["k"] == "name" and r[0]["v"] == REDIRECT


def test_chrome_gone_quiet_is_restarted(monkeypatch):
    ch = FakeChrome()
    ch.connected = False

    async def wake():
        return False
    ch.wake = wake

    def restart():
        ch.connected = True
    ch.restart_quiet = restart
    core, saved, _ = _run(monkeypatch, ch)
    assert core.db.events[:2] == ["Connecting to Chrome", "Restarting Chrome"] and saved


def test_chrome_never_answers(monkeypatch):
    ch = FakeChrome()
    ch.connected = False

    async def wake():
        return False
    ch.wake = wake
    ch.restart_quiet = lambda: None
    core, saved, _ = _run(monkeypatch, ch)
    assert not saved and "isn't answering" in core.db.tasks[42]["result"]
