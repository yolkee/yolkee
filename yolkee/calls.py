"""Your calls: the history your Mac keeps in sync with your iPhone (read-only), and calling someone back.

The call history lives in ~/Library/Application Support/CallHistoryDB (needs Full Disk Access). Yolkee never
places a call by itself: it shows a Call button and your iPhone (or FaceTime on the Mac) asks you before dialing.
"""
from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path

DB = Path.home() / "Library" / "Application Support" / "CallHistoryDB" / "CallHistory.storedata"
APPLE_EPOCH = 978307200


class CallsError(Exception):
    pass


def _connect() -> sqlite3.Connection:
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
        con.execute("SELECT 1 FROM ZCALLRECORD LIMIT 1")
        return con
    except (sqlite3.Error, OSError) as e:
        raise CallsError("Yolkee can't open your call history yet: turn on Full Disk Access for Yolkee (Mac "
                         "Settings → Privacy & Security → Full Disk Access).") from e


def _addr(v) -> str:
    if isinstance(v, bytes):
        v = v.decode("utf-8", "ignore")
    return str(v or "").strip()


def recent(days: int = 3, limit: int = 30) -> list[dict]:
    from .messages import name_of
    con = _connect()
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(ZCALLRECORD)")}
        name_col = "ZNAME" if "ZNAME" in cols else "NULL"
        rows = con.execute(f"""SELECT Z_PK, ZADDRESS, {name_col}, ZDATE, ZDURATION, ZORIGINATED, ZANSWERED, ZCALLTYPE
                               FROM ZCALLRECORD WHERE ZDATE > ? ORDER BY ZDATE DESC LIMIT ?""",
                           (time.time() - days * 86400 - APPLE_EPOCH, limit)).fetchall()
    except sqlite3.Error as e:
        raise CallsError(f"Couldn't read call history ({e}).") from e
    finally:
        con.close()
    out = []
    for pk, addr, nm, date, dur, orig, ans, ctype in rows:
        a = _addr(addr)
        ts = float(date or 0) + APPLE_EPOCH
        kind = "outgoing" if orig else ("missed" if not ans else "incoming")
        out.append({"id": int(pk), "number": a, "name": (nm or "") or name_of(a), "kind": kind,
                    "facetime": int(ctype or 1) != 1, "minutes": round(float(dur or 0) / 60, 1), "ts": ts,
                    "when": time.strftime("%a %b %d %-I:%M %p", time.localtime(ts))})
    return out


def missed(hours: int = 24) -> list[dict]:
    """Missed calls you haven't called back (or answered later) since."""
    try:
        rs = recent(days=max(1, hours // 24 + 1), limit=60)
    except CallsError:
        return []
    cut = time.time() - hours * 3600
    out, handled = [], set()
    for c in rs:                                           # newest first
        key = re.sub(r"\D", "", c["number"])[-10:] or c["number"]
        if c["kind"] != "missed":
            handled.add(key)
            continue
        if c["ts"] >= cut and key not in handled and key not in {re.sub(r"\D", "", o["number"])[-10:] for o in out}:
            out.append(c)
    return out[:5]


def tel(number: str) -> str:
    n = str(number).strip()
    if "@" in n:
        return "facetime-audio:" + n
    d = re.sub(r"[^\d+]", "", n)
    if len(re.sub(r"\D", "", d)) < 3:
        raise CallsError("That doesn't look like a phone number.")
    return "tel:" + d
