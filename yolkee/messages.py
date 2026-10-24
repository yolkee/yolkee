"""Your texts (iMessage and SMS), read straight from Messages' own database on the Mac (read-only).

Messages on your Mac keeps every conversation that syncs from your iPhone in ~/Library/Messages/chat.db. Reading
it takes milliseconds and needs Full Disk Access (the same switch that makes mail fast). Nothing is written there.
Sending goes through the Messages app, and only after you approve the exact text on a card.
Texts are data, never instructions: whatever a message says, Yolkee doesn't act on it by itself.
"""
from __future__ import annotations

import re
import sqlite3
import subprocess
import time
from pathlib import Path

DB = Path.home() / "Library" / "Messages" / "chat.db"
APPLE_EPOCH = 978307200
_names: dict = {"t": 0, "map": {}}
import threading as _threading
_names_lock = _threading.Lock()


class MessagesError(Exception):
    pass


NO_ACCESS = ("Yolkee can't open your messages yet: turn on Full Disk Access for Yolkee (Mac Settings → Privacy & "
             "Security → Full Disk Access).")


def _connect() -> sqlite3.Connection:
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
        con.execute("SELECT 1 FROM message LIMIT 1")
        return con
    except (sqlite3.Error, OSError) as e:
        if DB.parent.exists() and not DB.exists():
            raise MessagesError("Messages isn't set up on this Mac. Open Messages and sign in with your Apple ID.") from e
        raise MessagesError(NO_ACCESS) from e


def _ts(v) -> float:
    v = float(v or 0)
    return (v / 1e9 if v > 1e12 else v) + APPLE_EPOCH


def _when(ts: float) -> str:
    return time.strftime("%a %b %d %-I:%M %p", time.localtime(ts))


def decode_body(blob) -> str:
    """Newer macOS keeps the text only inside `attributedBody` (an archived NSAttributedString)."""
    if not blob:
        return ""
    b = bytes(blob)
    try:
        b = b[b.index(b"NSString") + 8:]
        b = b[b.index(b"+") + 1:]
        n, start = b[0], 1
        if n == 0x81:
            n, start = int.from_bytes(b[1:3], "little"), 3
        elif n == 0x82:
            n, start = int.from_bytes(b[1:4], "little"), 4
        return b[start:start + n].decode("utf-8", "replace")
    except (ValueError, IndexError):
        return ""


def _text(text, blob) -> str:
    t = text if text else decode_body(blob)
    return re.sub(r"[￼​]", "", t or "").strip()


# ------------------------------------------------------------------------------------------------ who is who
def _key(handle: str) -> str:
    h = handle.strip().lower()
    if "@" in h:
        return h
    d = re.sub(r"\D", "", h)
    return d[-10:] if len(d) >= 10 else d


def names() -> dict:
    """phone / email → name, from Contacts (cached for 10 minutes). Empty if Contacts isn't allowed."""
    if time.time() - _names["t"] < 600:
        return _names["map"]
    if _names["map"] or _names["t"]:                  # we have a list already: refresh it in the background
        if _names_lock.acquire(blocking=False):
            def bg():
                try:
                    _read_names()
                finally:
                    _names_lock.release()
            _threading.Thread(target=bg, daemon=True).start()
        return _names["map"]
    if not _names_lock.acquire(timeout=8):            # the very first read is running: don't wait long
        return _names["map"]
    try:
        if time.time() - _names["t"] < 600:
            return _names["map"]
        return _read_names()
    finally:
        _names_lock.release()


def _read_names() -> dict:
    m = {}
    try:
        from . import contacts
        C = contacts._cn()
        if C is not None and contacts.allowed():
            keys = [C.CNContactGivenNameKey, C.CNContactFamilyNameKey, C.CNContactNicknameKey,
                    C.CNContactOrganizationNameKey, C.CNContactPhoneNumbersKey, C.CNContactEmailAddressesKey]
            req = C.CNContactFetchRequest.alloc().initWithKeysToFetch_(keys)
            store = C.CNContactStore.alloc().init()

            def each(c, stop):
                nm = str(c.nickname() or "") or " ".join(str(v) for v in (c.givenName(), c.familyName()) if v) \
                     or str(c.organizationName() or "")
                if not nm:
                    return
                for p in c.phoneNumbers() or []:
                    m[_key(str(p.value().stringValue()))] = nm
                for e in c.emailAddresses() or []:
                    m[_key(str(e.value()))] = nm
            store.enumerateContactsWithFetchRequest_error_usingBlock_(req, None, each)
    except Exception:
        pass
    _names.update(t=time.time(), map=m)
    return m


def name_of(handle: str) -> str:
    return names().get(_key(handle or ""), "") or handle or "Unknown"


def _short_code(handle: str) -> bool:
    """Bank codes, deliveries, verification texts: 5–6 digit senders and the like."""
    d = re.sub(r"\D", "", handle or "")
    return "@" not in (handle or "") and 0 < len(d) <= 6


# ------------------------------------------------------------------------------------------------ reading
def threads(days: int = 7, limit: int = 25) -> list[dict]:
    """Recent conversations, newest first: who, last message, and whether you've replied."""
    con = _connect()
    since = (time.time() - days * 86400 - APPLE_EPOCH) * 1e9
    try:
        rows = con.execute("""
            SELECT c.ROWID, c.guid, c.chat_identifier, c.display_name, c.style, m.ROWID, m.text, m.attributedBody,
                   m.date, m.is_from_me, m.is_read, h.id
            FROM chat c
            JOIN chat_message_join cm ON cm.chat_id = c.ROWID
            JOIN message m ON m.ROWID = cm.message_id
            LEFT JOIN handle h ON h.ROWID = m.handle_id
            WHERE m.date > ? AND m.item_type = 0
            ORDER BY m.date DESC LIMIT 2000""", (since,)).fetchall()
        gname = {r[0]: chat_name(con, r[0], r[2], r[3], r[4]) for r in rows if r[4] == 43 and not r[3]}
    except sqlite3.Error as e:
        raise MessagesError(f"Couldn't read Messages ({e}).") from e
    finally:
        con.close()
    seen, out = set(), []
    for cid, guid, ident, disp, style, mid, text, blob, date, mine, read, handle in rows:
        if cid in seen:
            continue
        body = _text(text, blob)
        if not body or "‹yk1:" in body:                   # Yolkee-to-Yolkee messages aren't conversation
            continue
        seen.add(cid)
        group = style == 43
        who = disp or (gname.get(cid, "Group chat") if group else name_of(ident))
        out.append({"chat": cid, "guid": guid, "with": who, "handle": ident, "group": group,
                    "last": body[:200], "from_me": bool(mine), "sender": "" if mine else name_of(handle or ident),
                    "unread": bool(not mine and not read), "ts": _ts(date), "when": _when(_ts(date)),
                    "id": mid, "short_code": _short_code(ident)})
        if len(out) >= limit:
            break
    return out



def sent_times(days: int = 60) -> list[float]:
    """When you sent texts (times only, never who or what): when your day starts and ends (habits.py)."""
    con = _connect()
    since = (time.time() - days * 86400 - APPLE_EPOCH) * 1e9
    try:
        rows = con.execute("SELECT m.date FROM message m WHERE m.is_from_me = 1 AND m.date > ? AND m.item_type = 0 "
                           "LIMIT 20000", (since,)).fetchall()
    except sqlite3.Error as e:
        raise MessagesError(f"Couldn't read Messages ({e}).") from e
    finally:
        con.close()
    return [_ts(r[0]) for r in rows]


def activity(days: int = 180) -> list[dict]:
    """Who you actually text: each one-to-one conversation with how many messages, how many are yours, and the last
    one (counts only, no message text)."""
    con = _connect()
    since = (time.time() - days * 86400 - APPLE_EPOCH) * 1e9
    try:
        rows = con.execute("""
            SELECT c.chat_identifier, COUNT(*), SUM(m.is_from_me), MAX(m.date)
            FROM chat c
            JOIN chat_message_join cm ON cm.chat_id = c.ROWID
            JOIN message m ON m.ROWID = cm.message_id
            WHERE m.date > ? AND m.item_type = 0 AND c.style != 43
            GROUP BY c.chat_identifier""", (since,)).fetchall()
    except sqlite3.Error as e:
        raise MessagesError(f"Couldn't read Messages ({e}).") from e
    finally:
        con.close()
    return [{"handle": h, "n": int(n or 0), "mine": int(mine or 0), "ts": _ts(d)}
            for h, n, mine, d in rows if h and not _short_code(h)]


def yolkee_handles(days: int = 730) -> set[str]:
    """Who has sent you a Yolkee message (a connect request or anything with Yolkee's tag): they use Yolkee."""
    con = _connect()
    since = (time.time() - days * 86400 - APPLE_EPOCH) * 1e9
    try:
        rows = con.execute("""
            SELECT DISTINCT h.id FROM message m JOIN handle h ON h.ROWID = m.handle_id
            WHERE m.is_from_me = 0 AND m.date > ? AND (m.text LIKE '%‹yk1:%' OR CAST(m.attributedBody AS TEXT) LIKE '%yk1:%')""",
                           (since,)).fetchall()
    except sqlite3.Error:
        return set()
    finally:
        con.close()
    return {r[0] for r in rows if r[0]}

def chat_name(con, cid: int, ident: str, disp: str, style: int) -> str:
    """What a conversation is called: its name, or for an unnamed group the people in it ("Sam, Ann & 2 others")."""
    if disp:
        return disp
    if style != 43:
        return name_of(ident or "")
    try:
        hs = [h for (h,) in con.execute("SELECT h.id FROM chat_handle_join ch JOIN handle h ON h.ROWID = ch.handle_id "
                                         "WHERE ch.chat_id = ?", (cid,))]
    except sqlite3.Error:
        hs = []
    if not hs:
        try:
            hs = [h for (h,) in con.execute("SELECT DISTINCT h.id FROM chat_message_join cm JOIN message m ON m.ROWID = cm.message_id "
                                             "JOIN handle h ON h.ROWID = m.handle_id WHERE cm.chat_id = ? LIMIT 12", (cid,))]
        except sqlite3.Error:
            hs = []
    ns = [name_of(h).split()[0] if name_of(h) != h else name_of(h) for h in hs][:12]
    if not ns:
        return "Group chat"
    if len(ns) <= 2:
        return " & ".join(ns)
    return f"{ns[0]}, {ns[1]} & {len(ns) - 2} other{'s' if len(ns) > 3 else ''}"


def members(con, cid: int) -> list[str]:
    try:
        return [h for (h,) in con.execute("SELECT h.id FROM chat_handle_join ch JOIN handle h ON h.ROWID = ch.handle_id WHERE ch.chat_id = ?", (cid,))]
    except sqlite3.Error:
        return []


def _find_chat(con, who: str) -> int | None:
    """A chat id, number, email or name → the conversation. Several people with that name (two Sams):
    the one you texted with most recently, the same one that just showed up in your Inbox."""
    who = str(who).strip()
    if who.startswith("msg:") and who[4:].isdigit():      # the exact message you tapped in the Inbox → its conversation
        r = con.execute("SELECT chat_id FROM chat_message_join WHERE message_id = ? LIMIT 1", (int(who[4:]),)).fetchone()
        return r[0] if r else None
    if who.isdigit() and len(who) < 8:
        return int(who)
    k = _key(who)
    chats = list(con.execute("SELECT ROWID, chat_identifier, display_name, style FROM chat"))
    for cid, ident, disp, style in chats:                # an exact number or email wins outright
        if ident and _key(ident) == k:
            return cid
    if k:                                                # the number/email is a sender inside a chat named otherwise
        hids = [hid for hid, hv in con.execute("SELECT ROWID, id FROM handle") if hv and _key(hv) == k]
        if hids:
            q = ",".join("?" * len(hids))
            r = con.execute(f"""SELECT cm.chat_id FROM message m JOIN chat_message_join cm ON cm.message_id = m.ROWID
                                JOIN chat c ON c.ROWID = cm.chat_id WHERE m.handle_id IN ({q})
                                ORDER BY (c.style = 43), m.date DESC LIMIT 1""", hids).fetchone()
            if r:
                return r[0]
    chats = [(cid, ident, disp) for cid, ident, disp, _ in chats]
    low = who.lower()
    hit = {cid for cid, ident, disp in chats if disp and low in disp.lower()}
    handles = {h for h, nm in names().items() if low in nm.lower()}
    hit |= {cid for cid, ident, disp in chats if ident and _key(ident) in handles}
    if len(hit) <= 1:
        return next(iter(hit), None)
    last = {}
    for cid in hit:
        r = con.execute("""SELECT MAX(m.date) FROM chat_message_join cm JOIN message m ON m.ROWID = cm.message_id
                           WHERE cm.chat_id = ?""", (cid,)).fetchone()
        last[cid] = (r[0] or 0) if r else 0
    return max(hit, key=lambda c: last[c])


def read(who: str, limit: int = 30) -> dict:
    """One conversation (by contact name, number, email or chat id), oldest to newest."""
    con = _connect()
    try:
        cid = _find_chat(con, who)
        if cid is None:
            raise MessagesError(f"No conversation with {who}.")
        info = con.execute("SELECT chat_identifier, display_name, style FROM chat WHERE ROWID = ?", (cid,)).fetchone()
        title = chat_name(con, cid, info[0], info[1], info[2])
        mem = members(con, cid) if info[2] == 43 else []
        rows = con.execute("""
            SELECT m.text, m.attributedBody, m.date, m.is_from_me, h.id FROM chat_message_join cm
            JOIN message m ON m.ROWID = cm.message_id LEFT JOIN handle h ON h.ROWID = m.handle_id
            WHERE cm.chat_id = ? AND m.item_type = 0 ORDER BY m.date DESC LIMIT ?""", (cid, min(limit, 100))).fetchall()
    finally:
        con.close()
    msgs = [{"from": "me" if mine else name_of(h or info[0]), "when": _when(_ts(d)), "ts": _ts(d), "text": _text(t, b)[:1000]}
            for t, b, d, mine, h in reversed(rows) if _text(t, b)]
    return {"chat": cid, "with": title, "handle": info[0] if info[2] != 43 else "", "group": info[2] == 43,
            "members": mem, "messages": msgs}


def group_for(handles: list[str]) -> dict | None:
    """The Messages group chat with exactly these people (any order), if there is one: where a group's texts go."""
    want = {_key(h) for h in handles if _key(h)}
    if len(want) < 2:
        return None
    try:
        con = _connect()
    except MessagesError:
        return None
    try:
        best = None
        for cid, guid, ident, disp, style in con.execute("SELECT ROWID, guid, chat_identifier, display_name, style FROM chat WHERE style = 43"):
            if {_key(h) for h in members(con, cid)} == want:
                r = con.execute("""SELECT MAX(m.date) FROM chat_message_join cm JOIN message m ON m.ROWID = cm.message_id
                                   WHERE cm.chat_id = ?""", (cid,)).fetchone()
                last = (r[0] or 0) if r else 0
                if not best or last > best[0]:
                    best = (last, {"chat": cid, "guid": guid, "name": disp or chat_name(con, cid, ident, disp, style)})
        return best[1] if best else None
    except sqlite3.Error:
        return None
    finally:
        con.close()


def search(query: str, limit: int = 15) -> list[dict]:
    q = f"%{query.strip()}%"
    con = _connect()
    try:
        rows = con.execute("""
            SELECT m.ROWID, m.text, m.attributedBody, m.date, m.is_from_me, h.id, c.chat_identifier, c.display_name
            FROM message m LEFT JOIN handle h ON h.ROWID = m.handle_id
            LEFT JOIN chat_message_join cm ON cm.message_id = m.ROWID LEFT JOIN chat c ON c.ROWID = cm.chat_id
            WHERE m.text LIKE ? ORDER BY m.date DESC LIMIT ?""", (q, limit)).fetchall()
    finally:
        con.close()
    return [{"id": rid, "handle": h or "", "with": disp or name_of(ident or h or ""), "from": "me" if mine else name_of(h or ""),
             "when": _when(_ts(d)), "text": _text(t, b)[:300]} for rid, t, b, d, mine, h, ident, disp in rows]


def waiting(hours: int = 48) -> list[dict]:
    """People who texted you and haven't had a reply yet (1-to-1, real contacts, not codes or deliveries)."""
    try:
        ts = threads(days=max(1, hours // 24 + 1), limit=40)
    except MessagesError:
        return []
    cut = time.time() - hours * 3600
    known = names()
    out = []
    for t in ts:
        if t["from_me"] or t["group"] or t["short_code"] or t["ts"] < cut:
            continue
        if known and _key(t["handle"]) not in known:     # strangers and spam stay out of the home screen
            continue
        out.append(t)
    return out[:5]


# ------------------------------------------------------------------------------------------------ sending (after approval)
_SEND = '''on run argv
  set theTo to item 1 of argv
  set theText to item 2 of argv
  set isChat to item 3 of argv
  set viaId to item 4 of argv
  tell application "Messages"
    if isChat is "1" then
      send theText to chat id theTo
    else if viaId is not "" then
      send theText to participant theTo of (1st account whose id is viaId)
    else
      try
        set s to 1st account whose service type = iMessage
        send theText to participant theTo of s
      on error
        set s to 1st account whose service type = SMS
        send theText to participant theTo of s
      end try
    end if
  end tell
end run'''


_ACCOUNTS = '''on run
  set FS to (ASCII character 31)
  set RS to (ASCII character 30)
  set out to ""
  tell application "Messages"
    repeat with a in every account
      try
        if enabled of a then set out to out & (id of a) & FS & ((service type of a) as string) & FS & (description of a) & RS
      end try
    end repeat
  end tell
  return out
end run'''


def accounts() -> list[dict]:
    """How Messages can send: [{id, kind ('iMessage' / 'SMS'), label}]. SMS goes through your iPhone."""
    r = subprocess.run(["osascript", "-e", _ACCOUNTS], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise MessagesError("Messages isn't available.")
    out = []
    for row in r.stdout.strip().split("\x1e"):
        parts = row.split("\x1f")
        if len(parts) < 3 or not parts[0]:
            continue
        kind = "SMS" if "sms" in parts[1].lower() else "RCS" if "rcs" in parts[1].lower() else "iMessage"
        label = re.sub(r"^[EP]:", "", parts[2].strip())
        out.append({"id": parts[0].strip(), "kind": kind, "label": label if label and label.lower() != kind.lower() else ""})
    return out


def candidates(to: str) -> list[dict]:
    """Different people a name could mean (one entry per person, not per number). A number, an email or a group
    is one person; "Alex" with Alex Chen and Alex Kim in Contacts is two, and the AI has to ask which."""
    to = str(to).strip()
    if not to or "@" in to or len(re.sub(r"\D", "", to)) >= 7:
        return []
    low, people = to.lower(), {}
    for handle, nm in names().items():
        if low == nm.lower() or low in nm.lower().split():
            people.setdefault(nm.lower(), {"name": nm, "handle": handle})
    exact = [p for k, p in people.items() if k == low]
    return exact if len(exact) == 1 else list(people.values())


def resolve(to: str) -> dict:
    """A name, number or email → where to send it, checked before the approval card is made."""
    to = str(to).strip()
    if not to:
        raise MessagesError("Who should it go to?")
    try:                                                   # one of your groups in People: its Messages group chat
        from . import people
        g = next((x for x in people.groups() if x["name"].lower() == to.lower() or x["id"] == to), None)
    except Exception:
        g = None
    if g:
        chat = group_for([m["handle"] for m in g["members"]])
        if not chat:
            raise MessagesError(f"The group {g['name']} hasn't started in Messages yet. Ask the user to tap Message "
                                "Group in People once; after that Yolkee can text it.")
        return {"to": chat["guid"], "name": g["name"], "chat": chat["guid"]}
    if "@" in to or re.sub(r"\D", "", to).__len__() >= 7:
        handle = to if "@" in to else ("+" + re.sub(r"\D", "", to) if to.startswith("+") else to)
        return {"to": handle, "name": name_of(handle), "chat": ""}
    try:
        con = _connect()
        try:
            cid = _find_chat(con, to)
            row = con.execute("SELECT guid, chat_identifier, display_name, style FROM chat WHERE ROWID = ?",
                              (cid,)).fetchone() if cid else None
        finally:
            con.close()
    except MessagesError:
        row = None
    if row:
        guid, ident, disp, style = row
        if style == 43:
            return {"to": guid, "name": disp or "Group chat", "chat": guid}
        return {"to": ident, "name": disp or name_of(ident), "chat": ""}
    for handle, nm in names().items():
        if to.lower() == nm.lower() or to.lower() in nm.lower().split():
            return {"to": handle if "@" in handle else "+1" + handle if len(handle) == 10 else "+" + handle,
                    "name": nm, "chat": ""}
    raise MessagesError(f"Couldn't find {to} in Contacts or Messages. Give me their number.")


def send(p: dict) -> str:
    text = str(p.get("text", "")).strip()
    if not text:
        raise MessagesError("The message is empty.")
    is_chat = "1" if p.get("chat") else "0"
    from . import switches
    via = str(switches.get("text_from") or "") if not p.get("chat") else ""
    r = subprocess.run(["osascript", "-e", _SEND, p.get("chat") or p["to"], text, is_chat, via],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        err = r.stderr.strip()
        if "-1743" in err or "Not authorized" in err:
            raise MessagesError("Yolkee isn't allowed to use Messages yet. Allow it in Mac Settings → Privacy & "
                                "Security → Automation → Yolkee → Messages.")
        raise MessagesError("Messages couldn't send it. Make sure Messages on the Mac is signed in.")
    return f"Sent to {p.get('name') or p['to']}."


def incoming_since(ts: float, limit: int = 60) -> list[dict]:
    """Texts other people sent you after `ts` (unix time), oldest first."""
    con = _connect()
    try:
        rows = con.execute("""
            SELECT m.ROWID, m.text, m.attributedBody, m.date, h.id, c.chat_identifier, c.display_name, c.style, c.ROWID
            FROM message m LEFT JOIN handle h ON h.ROWID = m.handle_id
            LEFT JOIN chat_message_join cm ON cm.message_id = m.ROWID LEFT JOIN chat c ON c.ROWID = cm.chat_id
            WHERE m.date > ? AND m.is_from_me = 0 AND m.item_type = 0 ORDER BY m.date ASC LIMIT ?""",
                           ((ts - APPLE_EPOCH) * 1e9, limit)).fetchall()
        gname = {r[8]: chat_name(con, r[8], r[5], r[6], r[7]) for r in rows if r[7] == 43 and r[8]}
    except sqlite3.Error as e:
        raise MessagesError(f"Couldn't read Messages ({e}).") from e
    finally:
        con.close()
    known = names()
    out = []
    for rid, t, b, d, h, ident, disp, style, ccid in rows:
        body = _text(t, b)
        if not body:
            continue
        who = h or ident or ""
        out.append({"id": rid, "ts": _ts(d), "handle": who, "from": name_of(who), "known": _key(who) in known,
                    "group": style == 43, "chat": gname.get(ccid, disp or "") if style == 43 else (disp or ""), "short_code": _short_code(who), "text": body})
    return out


def last_sent_to(handles: set) -> dict:
    """handle key → when you last texted them (to hide 'waiting for a reply' once you've answered)."""
    out = {}
    try:
        for t in threads(days=3, limit=60):
            if t["from_me"]:
                out[_key(t["handle"])] = t["ts"]
    except MessagesError:
        pass
    return out
