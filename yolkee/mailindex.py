"""Reading your mail fast, straight from Mail's own index on the Mac (read-only).

Apple Mail keeps a small database of every message (who, subject, date, read) and the messages themselves as
files. With 100,000+ messages, asking the Mail app over AppleScript can take minutes; reading the index takes
milliseconds. This needs Full Disk Access for Yolkee (Settings → Allow All). Nothing is ever written here.
"""
from __future__ import annotations

import email
import email.policy
import glob
import os
import re
import sqlite3
import subprocess
import time
from pathlib import Path

MAIL = Path.home() / "Library" / "Mail"
INBOX_SQL = "(mb.url LIKE '%/INBOX' OR mb.url LIKE '%/Inbox' OR mb.url LIKE '%/INBOX/%')"


class Unavailable(Exception):
    pass


class NoAccess(Unavailable):
    """Mail's folder is there but macOS won't let Yolkee in: Full Disk Access is off."""


def _db_path() -> Path:
    try:
        os.listdir(MAIL)
    except PermissionError as e:
        raise NoAccess("Full Disk Access is off") from e
    except OSError:
        pass
    found = sorted(glob.glob(str(MAIL / "V*" / "MailData" / "Envelope Index")),
                   key=lambda p: int(re.search(r"/V(\d+)/", p).group(1)) if re.search(r"/V(\d+)/", p) else 0)
    if not found:
        raise Unavailable("no Mail index")
    return Path(found[-1])


def _connect() -> sqlite3.Connection:
    p = _db_path()
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
        con.execute("SELECT 1 FROM messages LIMIT 1")
        return con
    except PermissionError as e:
        raise NoAccess(str(e)) from e
    except sqlite3.Error as e:
        if "authoriz" in str(e) or "unable to open" in str(e):
            raise NoAccess(str(e)) from e
        raise Unavailable(str(e)) from e
    except OSError as e:
        raise Unavailable(str(e)) from e


def _cols(con, table: str) -> set[str]:
    return {r[1] for r in con.execute(f"PRAGMA table_info({table})")}


def account_kind(url: str) -> str:
    """Which email account a mailbox belongs to, from Mail's mailbox address (imap://me%40gmail.com@imap.gmail.com/INBOX)."""
    u = (url or "").lower()
    if "gmail" in u or "googlemail" in u:
        return "gmail"
    if "mail.me.com" in u or "icloud" in u or "%40me.com" in u or "%40mac.com" in u:
        return "icloud"
    if u.startswith("ews:") or "outlook" in u or "office365" in u or "hotmail" in u or "live.com" in u:
        return "outlook"
    if "yahoo" in u:
        return "yahoo"
    return "mail"


def _rows(where: str, args: tuple, limit: int) -> list[dict]:
    con = _connect()
    try:
        mc = _cols(con, "messages")
        deleted = "AND m.deleted = 0" if "deleted" in mc else ""
        sql = f"""SELECT m.ROWID, m.date_received, a.address, a.comment, s.subject, m.read, mb.url
                  FROM messages m
                  LEFT JOIN subjects s ON m.subject = s.ROWID
                  LEFT JOIN addresses a ON m.sender = a.ROWID
                  LEFT JOIN mailboxes mb ON m.mailbox = mb.ROWID
                  WHERE {INBOX_SQL} {deleted} AND {where}
                  ORDER BY m.date_received DESC LIMIT ?"""
        out = []
        for rid, ts, addr, name, subj, read, url in con.execute(sql, (*args, limit)):
            sender = f"{name} <{addr}>" if name and addr else (addr or name or "")
            out.append({"id": str(rid), "ts": float(ts or 0), "date": time.strftime("%a %b %d %H:%M", time.localtime(ts or 0)),
                        "from": sender, "subject": subj or "", "read": bool(read), "acct": account_kind(url or "")})
        return out
    except sqlite3.Error as e:
        raise Unavailable(str(e)) from e
    finally:
        con.close()


def max_rowid() -> int:
    con = _connect()
    try:
        return int(con.execute("SELECT COALESCE(MAX(ROWID),0) FROM messages").fetchone()[0])
    except sqlite3.Error as e:
        raise Unavailable(str(e)) from e
    finally:
        con.close()


def today(limit: int = 150) -> list[dict]:
    t = time.localtime()
    start = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    return _rows("m.date_received >= ?", (start,), limit)


def recent(limit: int = 200) -> list[dict]:
    return _rows("m.date_received >= ?", (time.time() - 30 * 86400,), limit)


def search(query: str, limit: int = 10) -> list[dict]:
    q = f"%{query.strip()}%"
    return _rows("m.date_received >= ? AND (s.subject LIKE ? OR a.address LIKE ? OR a.comment LIKE ?)",
                 (time.time() - 365 * 86400, q, q, q), limit)


SKIP_BOXES = ("trash", "deleted", "junk", "spam", "drafts", "bin", "outbox")


def _box(url: str) -> str:
    """The mailbox's own name, as Mail shows it: Inbox, Sent, Archive…"""
    from urllib.parse import unquote
    name = unquote((url or "").rstrip("/").rsplit("/", 1)[-1])
    return "Inbox" if name.upper() == "INBOX" else name.replace("[Gmail]", "").strip("/ ") or "Mail"


def find(query: str, limit: int = 20) -> list[dict]:
    """Every message, in every mailbox but Trash, Junk and Drafts, from any time, where each word of `query` is in
    the subject, the sender or the first lines of the message (Mail's own summary, where it keeps one). Newest
    first; a message Gmail files twice (Inbox and All Mail) shows once."""
    words = [w for w in re.split(r"\s+", (query or "").strip()) if w][:8]
    con = _connect()
    try:
        mc = _cols(con, "messages")
        summary = "summary" in mc and bool(con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='summaries'").fetchone())
        deleted = "AND m.deleted = 0" if "deleted" in mc else ""
        hay = "COALESCE(s.subject,'') || ' ' || COALESCE(a.address,'') || ' ' || COALESCE(a.comment,'')" + \
              (" || ' ' || COALESCE(sm.summary,'')" if summary else "")
        skip = " AND ".join(f"LOWER(COALESCE(mb.url,'')) NOT LIKE '%{b}%'" for b in SKIP_BOXES)
        where = " AND ".join([f"({hay}) LIKE ?"] * len(words)) or "1"
        sql = f"""SELECT m.ROWID, m.date_received, a.address, a.comment, s.subject, m.read, mb.url
                  FROM messages m
                  LEFT JOIN subjects s ON m.subject = s.ROWID
                  LEFT JOIN addresses a ON m.sender = a.ROWID
                  LEFT JOIN mailboxes mb ON m.mailbox = mb.ROWID
                  {"LEFT JOIN summaries sm ON m.summary = sm.ROWID" if summary else ""}
                  WHERE {skip} {deleted} AND {where}
                  ORDER BY m.date_received DESC LIMIT ?"""
        out, seen = [], set()
        for rid, ts, addr, name, subj, read, url in con.execute(sql, (*[f"%{w}%" for w in words], limit * 3)):
            key = (int(ts or 0), addr or "", subj or "")
            if key in seen:
                continue
            seen.add(key)
            sender = f"{name} <{addr}>" if name and addr else (addr or name or "")
            out.append({"id": str(rid), "ts": float(ts or 0), "date": time.strftime("%a %b %d %Y %H:%M", time.localtime(ts or 0)),
                        "from": sender, "subject": subj or "", "read": bool(read), "box": _box(url or ""),
                        "acct": account_kind(url or "")})
            if len(out) >= limit:
                break
        return out
    except sqlite3.Error as e:
        raise Unavailable(str(e)) from e
    finally:
        con.close()


_found: dict[str, str] = {}


def _mailbox_dir(rid: str) -> Path | None:
    """Where Mail keeps this message's mailbox on disk, from the index (no searching)."""
    from urllib.parse import unquote, urlparse
    try:
        con = _connect()
        try:
            row = con.execute("SELECT mb.url FROM messages m JOIN mailboxes mb ON m.mailbox = mb.ROWID WHERE m.ROWID = ?",
                              (int(rid),)).fetchone()
        finally:
            con.close()
    except Unavailable:
        return None
    if not row or not row[0]:
        return None
    u = urlparse(row[0])
    parts = [unquote(p) for p in u.path.strip("/").split("/") if p]
    version_dir = _db_path().parent.parent
    return version_dir / u.netloc / "/".join(p + ".mbox" for p in parts) if parts else None


def _find_file(rid: str) -> str:
    rid = str(int(rid))
    if rid in _found and os.path.exists(_found[rid]):
        return _found[rid]
    names = (f"{rid}.emlx", f"{rid}.partial.emlx")
    box = _mailbox_dir(rid)
    if box and box.is_dir():
        n = int(rid) // 1000                       # Mail files message 123456 under Data/3/2/1/Messages
        sub = "/".join(reversed(str(n))) if n else ""
        for pat in [f"*/Data/{sub}/Messages/" if sub else "*/Data/Messages/", "*/Data/**/Messages/", "**/Messages/"]:
            for name in names:
                hits = glob.glob(str(box / pat / name), recursive=True)
                if hits:
                    _found[rid] = hits[0]
                    return hits[0]
    try:                                            # Spotlight, quick
        p = subprocess.run(["mdfind", "-onlyin", str(MAIL), f'kMDItemFSName == "{rid}.emlx" || kMDItemFSName == "{rid}.partial.emlx"'],
                           capture_output=True, text=True, timeout=4)
        for line in p.stdout.splitlines():
            if line.endswith(tuple("/" + n for n in names)):
                _found[rid] = line
                return line
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ""


def _text(msg) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        body = part.get_content()
    except Exception:
        body = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
    if part.get_content_type() == "text/html":
        body = re.sub(r"(?is)<(script|style).*?</\1>", " ", body)
        body = re.sub(r"""(?is)<a\s[^>]*?href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", r" \2 \1 ", body)   # keep the link behind a button
        body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", body)
        body = re.sub(r"<[^>]+>", " ", body)
        import html
        body = html.unescape(body)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", body)).strip()


def message_link(rid: str) -> str:
    """message://<id> opens this email in Apple Mail, on the Mac or the iPhone, ready to read or reply."""
    from urllib.parse import quote
    path = _find_file(rid)
    if not path:
        raise Unavailable("message file not found")
    raw = Path(path).read_bytes()[:65536]
    first, _, rest = raw.partition(b"\n")              # skip .emlx's byte-count line
    head = (rest if first.strip().isdigit() else raw).replace(b"\r\n", b"\n").split(b"\n\n", 1)[0]
    msg = email.message_from_bytes(head + b"\n\n", policy=email.policy.default)
    mid = str(msg.get("Message-ID", "")).strip()
    if not mid:
        raise Unavailable("no Message-ID")
    if not mid.startswith("<"):
        mid = f"<{mid}>"
    return "message://" + quote(mid, safe="@")


def read(rid: str, max_chars: int = 8000) -> dict:
    path = _find_file(rid)
    if not path:
        raise Unavailable("message file not found")
    raw = Path(path).read_bytes()
    first, _, rest = raw.partition(b"\n")              # .emlx: a byte count line, the message, then Apple's plist
    n = int(first.strip() or 0) if first.strip().isdigit() else len(rest)
    msg = email.message_from_bytes(rest[:n], policy=email.policy.default)
    body = _text(msg)
    if len(body) > max_chars:
        body = body[:max_chars] + "\n… (truncated)"
    return {"from": str(msg.get("From", "")), "date": str(msg.get("Date", "")), "subject": str(msg.get("Subject", "")),
            "to": str(msg.get("To", "")), "cc": str(msg.get("Cc", "")), "body": body}
