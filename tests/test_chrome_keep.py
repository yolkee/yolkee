"""Your next message in the same chat carries on on the same page (the menu, the open dish), instead of starting over;
a page nobody comes back to closes after a while. A button the page re-drew is found again by its words."""
import asyncio
import time

from yolkee import chrome


class Link(chrome.ChromeLink):
    def __init__(self):
        self.tabs, self.parked, self._refs, self.log = {}, {}, {}, []
        self.thread_of = {1: 50, 2: 50, 3: 60}.get

    async def call(self, cmd, timeout=30, **kw):
        self.log.append((cmd, kw.get("tab")))
        return {"tab": 99} if cmd == "newTab" else {"url": "https://food.example.com/"}


def test_same_chat_keeps_its_page(monkeypatch):
    monkeypatch.setattr(chrome, "_front_app", lambda: "")
    monkeypatch.setattr(chrome, "_keep_front", lambda f: None)

    async def go():
        ch = Link()
        ch.tabs[1] = 41
        await ch.task_done(set())                       # the answer is in: the page waits for the next message
        assert ch.parked == {50: (41, ch.parked[50][1])} and ("close", 41) not in ch.log
        assert await ch.tab(2) == 41                    # same chat: same page
        assert await ch.tab(3) == 99                    # another chat: its own page
        ch.tabs.pop(3)
        await ch.task_done(set())
        ch.parked[50] = (41, time.time() - ch.PARK - 1)
        await ch.task_done(set())
        assert ("close", 41) in ch.log and not ch.parked
    asyncio.run(go())


def test_redrawn_button_is_found_again():
    async def go():
        ch = Link()
        ch._refs[1] = {12: ("button", "Add to order")}

        async def read(task):
            return {"elements": [{"ref": 30, "tag": "button", "label": "Add to order"}, {"ref": 31, "tag": "button", "label": "Back"}]}
        ch.read = read
        assert await ch._refind(1, 12) == 30
        ch._refs[1] = {12: ("button", "Back to menu")}
        assert await ch._refind(1, 12) == 0             # not there anymore: no guessing
    asyncio.run(go())
