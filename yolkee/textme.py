"""Text your Yolkee from Messages: write to yourself (your own number or Apple ID email) and Yolkee answers there.

Only that one conversation counts: the chat with yourself. Nobody else can reach Yolkee by texting you, and what
other people send you is never treated as an ask. Yolkee's answers start with 🥚 so they're never read back as
a new ask. Anything that needs your OK (sending, buying, paying, deleting) waits in Yolkee as always; the answer
says so and links there. With Face ID Lock on, a text can only use the web (like Siri), since a text can't prove
it's you holding the phone. Updates come there too (your change is done, something needs you), so that one
conversation tells you when Yolkee has news, even with the app closed; email, texts and money alerts never do.

Off until you turn it on (Settings → Routines → Text Me).
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import sqlite3
import time
from pathlib import Path

from . import switches

log = logging.getLogger("yolkee.textme")
MARK = "🥚 "                       # every answer starts with this; a message that does is never an ask
PER_HOUR = 30


def _file() -> Path:
    return switches.home() / "textme.json"


def state() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {}


def save(st: dict) -> None:
    _file().write_text(json.dumps(st))


_KEYS: dict = {"at": 0.0, "v": set()}


def my_keys() -> set[str]:
    """Your own handles (phone and email), as Messages knows them (looked up at most every 10 minutes)."""
    if time.time() - _KEYS["at"] < 600 and _KEYS["v"]:
        return _KEYS["v"]
    from . import identity, messages
    keys = set()
    try:
        for a in messages.accounts():
            if a.get("label"):
                keys.add(messages._key(a["label"]))
    except Exception:
        pass
    try:                                                  # the addresses your Mac sends from: always yours
        con = messages._connect()
        try:
            for (h,) in con.execute("SELECT DISTINCT destination_caller_id FROM (SELECT destination_caller_id FROM "
                                    "message WHERE is_from_me = 1 ORDER BY ROWID DESC LIMIT 3000)"):
                if h:
                    keys.add(messages._key(h))
        finally:
            con.close()
    except Exception:
        pass
    me = identity.own_contact() or {}
    for v in (me.get("phone"), me.get("email")):
        if v:
            keys.add(messages._key(v))
    _KEYS.update(at=time.time(), v={k for k in keys if k})
    return _KEYS["v"]


def self_chats(keys: set[str]) -> list[tuple[int, str]]:
    from . import messages
    con = messages._connect()
    try:
        return [(cid, guid) for cid, guid, ident, style in
                con.execute("SELECT ROWID, guid, chat_identifier, style FROM chat")
                if style != 43 and ident and messages._key(ident) in keys]
    finally:
        con.close()


def new_asks(keys: set[str], after: int, limit: int = 20) -> tuple[list[dict], int]:
    """Messages in the chat with yourself after ROWID `after` that aren't Yolkee's own answers."""
    from . import messages
    con = messages._connect()
    try:
        chats = [(cid, guid, ident) for cid, guid, ident, style in
                 con.execute("SELECT ROWID, guid, chat_identifier, style FROM chat")
                 if style != 43 and ident and messages._key(ident) in keys]
        if not chats:
            return [], after
        q = ",".join("?" * len(chats))
        rows = con.execute(f"""SELECT m.ROWID, m.text, m.attributedBody, m.date, cm.chat_id FROM chat_message_join cm
                               JOIN message m ON m.ROWID = cm.message_id
                               WHERE cm.chat_id IN ({q}) AND m.ROWID > ? AND m.item_type = 0
                                 AND m.is_from_me = 1 AND m.service = 'iMessage'   -- you, not a text faking your number
                               ORDER BY m.ROWID ASC LIMIT ?""", [c[0] for c in chats] + [after, limit]).fetchall()
    except sqlite3.Error as e:
        raise messages.MessagesError(f"Couldn't read Messages ({e}).") from e
    finally:
        con.close()
    guid, idents = {c[0]: c[1] for c in chats}, {c[0]: c[2] for c in chats}
    out, last = [], after
    for rid, t, b, d, cid in rows:
        last = max(last, rid)
        body = messages._text(t, b).strip()
        if not body or body.startswith(MARK.strip()) or "‹yk1:" in body:
            continue
        ts = messages._ts(d)
        if _again(body, ts):
            continue
        out.append({"id": rid, "text": body[:2000], "chat": guid.get(cid, ""), "ident": idents.get(cid, ""), "ts": ts})
    return out, last


_RECENT: dict[str, float] = {}                            # text → when it was last asked
SAME = 120                                                # seconds within which the same text is one ask


def _again(body: str, ts: float) -> bool:
    """A text to yourself lands more than once (the sent copy, the copy you receive, one per address), often a few
    seconds and a poll or two apart. Remember recent asks across polls so each one is answered once."""
    for k, v in list(_RECENT.items()):
        if abs(ts - v) > SAME * 5:
            _RECENT.pop(k, None)
    seen = _RECENT.get(body)
    _RECENT[body] = ts if seen is None else max(seen, ts)
    return seen is not None and abs(ts - seen) <= SAME


def answer_text(task: dict, link: str) -> str:
    from . import siri
    if task["status"] == "awaiting_approval":
        return MARK + "It's ready for your OK in Yolkee." + (f" {link}" if link else "")
    if task["status"] == "done":
        return MARK + siri.spoken(task.get("result") or "Done.")
    return MARK + "I couldn't finish that. Open Yolkee to see why." + (f" {link}" if link else "")


async def handle(core, ask: dict, link_base: str = "") -> int:
    from . import messages
    locked = any(r["passkey"] for r in core.db.list_sessions())
    st = state()
    cid = int(st.get("chat") or 0)
    if not cid or not core.db.get_chat(cid):
        cid = core.db.create_chat("Messages")
        st["chat"] = cid
    if ask.get("chat") or ask.get("ident"):              # updates come back to the chat you text from
        st["to"] = {"chat": ask.get("chat") or "", "ident": ask.get("ident") or ""}
    save(st)
    tid, _ = await core.submit(ask["text"], "siri-locked" if locked else "imessage", core.cfg.allowed_user_id, thread_id=cid)
    for _ in range(600):                                  # up to 10 minutes; texts can wait longer than Siri
        t = core.db.get_task(tid)
        if t and t["status"] in ("done", "failed", "cancelled", "awaiting_approval"):
            break
        await asyncio.sleep(1)
    t = dict(core.db.get_task(tid) or {"status": "failed"})
    reply = answer_text(t, f"{link_base}/#/chat/{cid}" if link_base else "")
    await asyncio.to_thread(reply_to, ask, reply[:1500])
    return tid


TELL_PER_HOUR = 20
_TOLD: dict[str, float] = {}                              # what was just told → when


def _home_chat() -> dict:
    """Where updates go: the chat you last texted Yolkee from, else your first chat with yourself."""
    to = state().get("to")
    if to:
        return to
    try:
        chats = self_chats(my_keys())
    except Exception:
        return {}
    return {"chat": chats[0][1], "ident": chats[0][1].split(";")[-1]} if chats else {}


def tell(text: str, tag: str = "") -> bool:
    """An update from Yolkee (done, needs you) in your chat with yourself, so the phone buzzes with Yolkee closed.
    Only with Text Me on, only to you, the same update once, at most TELL_PER_HOUR an hour."""
    if not switches.get("text_me"):
        return False
    now, key = time.time(), f"{tag}|{text}"
    for k, v in list(_TOLD.items()):
        if now - v > 3600:
            _TOLD.pop(k, None)
    if key in _TOLD or len(_TOLD) >= TELL_PER_HOUR:
        return False
    to = _home_chat()
    if not to:
        return False
    _TOLD[key] = now
    reply_to(to, (MARK + text)[:600])
    return True


def reply_to(ask: dict, text: str) -> None:
    """Back into the same conversation. Messages names a chat differently from its database on some macOS versions,
    so try the chat, then the any;-; form, then the address itself (always your own)."""
    from . import messages
    guid, ident = ask.get("chat") or "", ask.get("ident") or ""
    tries = [{"chat": guid}] if guid else []
    if ident:
        tries += [{"chat": f"any;-;{ident}"}, {"to": ident}]
    last = None
    for t in tries:
        try:
            messages.send({"to": t.get("to") or t.get("chat"), "name": "you", "text": text, **t})
            return
        except messages.MessagesError as e:
            last = e
    log.info("text me: couldn't answer in Messages (%s)", last)


async def loop(core, link_base=lambda: "") -> None:
    await asyncio.sleep(20)
    hits: list[float] = []
    told = False
    while True:
        try:
            if switches.get("text_me"):
                keys = await asyncio.to_thread(my_keys)
                if not told:                              # once per start: enough to see where it's stuck
                    told = True
                    chats = await asyncio.to_thread(self_chats, keys)
                    log.info("text me: on; %d address(es) of yours (%d phone, %d email), %d chat(s) with yourself",
                             len(keys), sum("@" not in k for k in keys), sum("@" in k for k in keys), len(chats))
                st = state()
                if "after" not in st:                     # turned on just now: start from here, not from old texts
                    _, last = await asyncio.to_thread(new_asks, keys, 0, 1_000_000)
                    st["after"] = last
                    save(st)
                    log.info("text me: on, %d handle(s) of yours, starting after message %s", len(keys), last)
                asks, last = await asyncio.to_thread(new_asks, keys, int(st["after"]))
                if last != st["after"]:
                    st = state()                          # fresh: an answer may have saved where to reply meanwhile
                    st["after"] = last
                    save(st)
                for a in asks:
                    hits[:] = [h for h in hits if time.time() - h < 3600]
                    if len(hits) >= PER_HOUR:
                        log.info("text me: too many asks this hour, skipping one")
                        continue
                    hits.append(time.time())
                    log.info("text me: ask %s", a["id"])
                    asyncio.create_task(handle(core, a, link_base()))
            else:
                st = state()
                if "after" in st:                         # off: next time it's on, start fresh
                    st.pop("after", None)
                    save(st)
        except Exception as e:
            log.info("text me: %s", e)
        await asyncio.sleep(4)
