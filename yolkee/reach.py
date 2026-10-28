"""How Yolkee reaches you: one rule for every nudge, in place of each part deciding for itself.

Where things go:
  Chat (the one conversation) → what Yolkee has to SAY or ASK you: briefs, weekly money, goal check-ins, calendar
                                 changes waiting for your OK. A message, like a person would send.
  Home                        → what's true RIGHT NOW: today, who's waiting, what to look at. It updates itself,
                                 never a message.
  Phone notification          → only what's worth interrupting you for, and only a few a day.

What Yolkee finds about you (a delivery on its way, ready to pick up…) is always said, never only filed away on a
page: speakup.py holds those rules.

The notification rule (every notification goes through `Gate`):
  - Time-bound ones (a meeting in 15 minutes, time to leave, an odd charge, a page you're watching) always go.
  - The rest wait out your night (learned from when you're quiet) and come as one line when you're up.
  - At most DAILY of the rest a day; past that they're still on Home or in Chat, just not buzzing.
  - The same words twice within 6 hours go once.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime

log = logging.getLogger("yolkee.reach")

DAILY = 8
URGENT = ("now-", "prep-", "leave", "travel", "flag-", "watch-", "bill-", "ask-", "task-", "dev-", "hello")
SAME = 6 * 3600


def urgent(tag: str) -> bool:
    return bool(tag) and tag.startswith(URGENT)


def main_chat(db) -> int:
    """The one conversation Chat opens on (made if there's none yet). Yolkee's own messages go here too."""
    from . import devmode
    try:
        dev = set(devmode.dev_chats())
    except Exception:
        dev = set()
    have = {c["id"] for c in db.list_chats()}
    v = db.get_setting("main_chat")
    if v.isdigit() and int(v) in have and int(v) not in dev:
        return int(v)
    last = db.last_user_chat()
    if last in have and last not in dev:
        return last
    cid = db.create_chat()
    db.set_setting("main_chat", str(cid))
    return cid


class Gate:
    def __init__(self, send, clock=time.time) -> None:
        self.send, self.clock = send, clock
        self.sent: list[tuple[float, str]] = []      # (when, body) of the non-urgent ones today
        self.held: list[tuple[str, str, str]] = []   # waiting for the morning: (title, body, url)
        self.day = ""

    def _asleep(self) -> bool:
        from . import habits
        try:
            return habits.asleep(datetime.fromtimestamp(self.clock()).hour)
        except Exception:
            return False

    async def _out(self, title: str, body: str, url: str, tag: str) -> None:
        await self.send(title, body, url, tag)

    async def __call__(self, title: str, body: str, url: str = "/", tag: str = "") -> bool:
        now = self.clock()
        day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        if day != self.day:
            self.day, self.sent = day, []
        if urgent(tag):
            await self._out(title, body, url, tag)
            return True
        if any(b == body and now - t < SAME for t, b in self.sent):
            return False
        if self._asleep():
            if len(self.held) < 20:
                self.held.append((title, body, url))
            return False
        if len([1 for t, _ in self.sent if t > now - 86400]) >= DAILY:
            return False
        self.sent.append((now, body))
        await self._out(title, body, url, tag)
        return True

    async def morning(self) -> None:
        """Up again: what waited out the night, as one line."""
        if not self.held or self._asleep():
            return
        held, self.held = self.held, []
        if len(held) == 1:
            t, b, u = held[0]
            await self._out(t, b, u, "")
        else:
            await self._out("While you slept", "; ".join(b for _, b, _ in held[:3])[:170], "/", "")
        self.sent.append((self.clock(), "morning"))

    async def loop(self) -> None:
        while True:
            await asyncio.sleep(300)
            try:
                await self.morning()
            except Exception as e:
                log.info("morning notifications: %s", e.__class__.__name__)

