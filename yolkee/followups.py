"""Waiting on someone: questions you sent that haven't been answered yet.

Yolkee notices on its own when you asked someone something (an email or a text with a question in it) and they
haven't replied after a few days, and you can also say "remind me if Alex hasn't replied by Friday". Those show up
on the home screen with a Nudge button that drafts a friendly follow-up for you to approve. Everything is read
from the Mac's own Mail and Messages; nothing is sent without your OK.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import date, datetime
from pathlib import Path

from . import switches

log = logging.getLogger("yolkee.followups")
EMAIL_WAIT = 3 * 86400
TEXT_WAIT = 86400
SKIP_TO = re.compile(r"no-?reply|donotreply|notifications?@|support@|help@|billing@|orders?@|receipts?@|info@|team@", re.I)


def _file() -> Path:
    d = switches.home() / "home"
    d.mkdir(parents=True, exist_ok=True)
    return d / "followups.json"


def state() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {"manual": [], "done": [], "pushed": []}


def save(st: dict) -> None:
    st["done"] = st.get("done", [])[-500:]
    st["pushed"] = st.get("pushed", [])[-500:]
    _file().write_text(json.dumps(st, ensure_ascii=False))


def _asks(text: str) -> str:
    """The question in what you wrote (ignoring the quoted earlier messages), or ''."""
    body = re.split(r"\n\s*(On .{5,80} wrote:|-----Original Message-----|From: )", text or "", maxsplit=1)[0]
    body = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith(">"))
    qs = [s.strip() for s in re.findall(r"[^.!?\n]{6,160}\?", body)]
    return qs[0] if qs else ""


# ------------------------------------------------------------------------------------------------ email
def _sent_emails(days: int = 10) -> list[dict]:
    from . import mailindex
    con = mailindex._connect()
    try:
        cols = mailindex._cols(con, "recipients")
        mcol = "message" if "message" in cols else "message_id"
        since = time.time() - days * 86400
        rows = con.execute(f"""
            SELECT m.ROWID, m.date_received, s.subject, a.address, a.comment FROM messages m
            JOIN mailboxes mb ON m.mailbox = mb.ROWID
            LEFT JOIN subjects s ON m.subject = s.ROWID
            JOIN recipients r ON r.{mcol} = m.ROWID JOIN addresses a ON a.ROWID = r.address
            WHERE (mb.url LIKE '%Sent%' OR mb.url LIKE '%sent%') AND m.date_received > ?
              AND COALESCE(r.type, 0) = 0 ORDER BY m.date_received DESC LIMIT 60""", (since,)).fetchall()
        out = []
        for rid, ts, subj, addr, name in rows:
            if not addr or SKIP_TO.search(addr):
                continue
            later = con.execute(f"""
                SELECT COUNT(*) FROM messages m JOIN addresses a ON m.sender = a.ROWID
                JOIN mailboxes mb ON m.mailbox = mb.ROWID
                WHERE lower(a.address) = lower(?) AND m.date_received > ? AND {mailindex.INBOX_SQL}""",
                                (addr, ts)).fetchone()[0]
            out.append({"rid": str(rid), "ts": float(ts or 0), "subject": subj or "", "to": addr, "name": name or addr,
                        "answered": bool(later)})
        return out
    finally:
        con.close()


def auto_email() -> list[dict]:
    from . import mailindex
    try:
        sent = _sent_emails()
    except Exception:
        return []
    out, seen = [], set()
    for m in sent:
        if m["answered"] or time.time() - m["ts"] < EMAIL_WAIT or m["to"].lower() in seen:
            continue
        seen.add(m["to"].lower())
        try:
            q = _asks(mailindex.read(m["rid"], 6000)["body"])
        except Exception:
            q = "?" in m["subject"] and m["subject"]
        if not q:
            continue
        out.append({"id": f"fu-e{m['rid']}", "kind": "email", "who": m["name"], "contact": m["to"], "mid": str(m["rid"]),
                    "about": m["subject"] or q, "asked": q[:140], "since": m["ts"]})
    return out[:8]


# ------------------------------------------------------------------------------------------------ texts
def auto_text() -> list[dict]:
    from . import messages
    try:
        ts = messages.threads(days=7, limit=60)
        known = messages.names()
    except Exception:
        return []
    out = []
    for t in ts:
        if not t["from_me"] or t["group"] or t["short_code"] or time.time() - t["ts"] < TEXT_WAIT:
            continue
        if known and messages._key(t["handle"]) not in known:
            continue
        q = _asks(t["last"])
        if q:
            out.append({"id": f"fu-t{t['id']}", "kind": "text", "who": t["with"], "contact": t["handle"],
                        "about": q[:140], "asked": q[:140], "since": t["ts"]})
    return out[:8]


# ------------------------------------------------------------------------------------------------ the ones you asked for
def add(who: str, about: str, by: str = "") -> dict:
    _memo["t"] = 0
    who = " ".join(str(who).split())[:80]
    if not who:
        raise ValueError("Who are you waiting on?")
    try:
        by_d = date.fromisoformat(str(by)[:10]).isoformat() if by else ""
    except ValueError:
        by_d = ""
    st = state()
    item = {"id": f"fu-m{int(time.time() * 1000)}", "kind": "manual", "who": who, "about": " ".join(str(about).split())[:160],
            "by": by_d, "since": time.time()}
    st["manual"].append(item)
    save(st)
    return item


def _heard_from(who: str, since: float) -> bool:
    """Did this person write or text after `since`? (by name, email or number)"""
    w = who.lower()
    try:
        from . import messages
        for t in messages.threads(days=14, limit=80):
            if not t["from_me"] and t["ts"] > since and (w in t["with"].lower() or w in (t["handle"] or "").lower()):
                return True
    except Exception:
        pass
    try:
        from . import mailindex
        for r in mailindex._rows("m.date_received > ?", (since,), 200):
            if w in r["from"].lower():
                return True
    except Exception:
        pass
    return False


_memo: dict = {"t": 0, "v": []}


def due(now: float | None = None) -> list[dict]:
    """Everything you're still waiting on, oldest first (worked out at most every 5 minutes)."""
    if now is None and time.time() - _memo["t"] < 300:
        done_now = set(state().get("done", []))
        return [x for x in _memo["v"] if x["id"] not in done_now]
    v = _due(now)
    _memo.update(t=time.time(), v=v)
    return v


def _due(now: float | None = None) -> list[dict]:
    now = now or time.time()
    st = state()
    done = set(st.get("done", []))
    items = []
    for m in st["manual"]:
        if m["id"] in done:
            continue
        if _heard_from(m["who"], m["since"]):
            st["done"].append(m["id"])
            continue
        if m.get("by") and date.fromisoformat(m["by"]) > date.today():
            continue
        items.append(m)
    st["manual"] = [m for m in st["manual"] if m["id"] not in set(st["done"])]
    save(st)
    if switches.get("followups"):
        items += [x for x in auto_email() + auto_text() if x["id"] not in done]
    for x in items:
        days = max(1, int((now - x["since"]) // 86400))
        x["text"] = (f"No reply yet · {days} day{'s' if days > 1 else ''}" + (f" · {x['about']}" if x.get("about") else ""))[:150]
    return sorted(items, key=lambda x: x["since"])[:8]


def done(iid: str) -> None:
    st = state()
    st["done"].append(iid)
    save(st)


def new_to_push() -> list[dict]:
    st = state()
    pushed = set(st.get("pushed", []))
    fresh = [x for x in due() if x["id"] not in pushed]
    st = state()
    st["pushed"] = list(pushed | {x["id"] for x in fresh})
    save(st)
    return fresh


async def loop(notify) -> None:
    await asyncio.sleep(120)
    while True:
        try:
            if 9 <= datetime.now().hour < 21:              # never at night
                for x in (await asyncio.to_thread(new_to_push))[:2]:
                    await notify("Still waiting", f"{x['who']} hasn't replied" + (f" about {x['about']}" if x.get("about") else "") + ".",
                                 "/#/chat", x["id"])
        except Exception as e:
            log.warning("followups: %s", e)
        await asyncio.sleep(3600)
