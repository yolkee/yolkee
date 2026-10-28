"""Read and send email through the Mac's built-in Mail app.

All values are passed to AppleScript as arguments, never pasted into the script text, so quotes or other
characters in an email can't change what the script does. The first time, macOS asks whether Yolkee may
control Mail: click Allow.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

SEP = "\x1f"   # field separator
RSEP = "\x1e"  # record separator

_SEND = r'''
on splitText(t, d)
  set AppleScript's text item delimiters to d
  set parts to text items of t
  set AppleScript's text item delimiters to ""
  return parts
end splitText

on run argv
  set theSubject to item 1 of argv
  set theBody to item 2 of argv
  set toList to item 3 of argv
  set ccList to item 4 of argv
  set fromAddr to item 5 of argv
  set attachList to ""
  if (count of argv) > 5 then set attachList to item 6 of argv
  tell application "Mail"
    set m to make new outgoing message with properties {subject:theSubject, content:theBody, visible:false}
    tell m
      if attachList is not "" then
        repeat with f in my splitText(attachList, linefeed)
          if (contents of f) is not "" then make new attachment with properties {file name:(POSIX file (contents of f))} at after the last paragraph
        end repeat
      end if
      repeat with a in my splitText(toList, ",")
        if (contents of a) is not "" then make new to recipient at end of to recipients with properties {address:(contents of a)}
      end repeat
      if ccList is not "" then
        repeat with a in my splitText(ccList, ",")
          if (contents of a) is not "" then make new cc recipient at end of cc recipients with properties {address:(contents of a)}
        end repeat
      end if
      if fromAddr is not "" then set sender to fromAddr
    end tell
    send m
  end tell
  return "ok"
end run
'''

_READ = r'''
on run argv
  set theId to (item 1 of argv) as integer
  set FS to (ASCII character 31)
  tell application "Mail"
    set m to first message of inbox whose id is theId
    return (sender of m) & FS & ((date received of m) as string) & FS & (subject of m) & FS & (content of m)
  end tell
end run
'''


class MailError(RuntimeError):
    pass


def _log(what: str, seconds: float, err: str = "") -> None:
    """~/Yolkee/mail.log: how long each mail read took, and any error (no message content)."""
    try:
        import os
        from datetime import datetime
        from pathlib import Path
        home = Path(os.environ.get("YOLKEE_HOME") or Path.home() / "Yolkee")
        with open(home / "mail.log", "a") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {what} {seconds:.1f}s {err[:300]}\n")
    except OSError:
        pass


def _osa(script: str, *args: str, timeout: int = 90) -> str:
    import time as _t
    t0 = _t.time()
    try:
        out = _osa_raw(script, *args, timeout=timeout)
    except MailError as e:
        _log("applescript", _t.time() - t0, str(e))
        raise
    _log("applescript", _t.time() - t0)
    return out


def _osa_raw(script: str, *args: str, timeout: int = 90) -> str:
    try:
        out = subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as e:
        raise MailError("osascript not found (Yolkee needs macOS)") from e
    except subprocess.TimeoutExpired as e:
        raise MailError("Mail didn't respond in time") from e
    if out.returncode != 0:
        err = out.stderr.strip()
        if "-1743" in err or "Not authorized" in err:
            raise MailError("Yolkee isn't allowed to control Mail. Open System Settings → Privacy & Security → Automation and allow it.")
        raise MailError(err or "AppleScript failed")
    return out.stdout.rstrip("\n")


def check_access() -> str:
    """Harmless test used by the Setup page: count Mail accounts (triggers the macOS permission prompt)."""
    n = _osa('tell application "Mail" to return (count of accounts) as string', timeout=30)
    return n


# The same message, opened as a draft window in Apple Mail for you to finish and send yourself.
_DRAFT = _SEND.replace("visible:false", "visible:true").replace("    send m\n  end tell", "    activate\n  end tell")


def open_draft(to: list[str], subject: str, body: str, cc: list[str] | None = None, sender: str = "") -> str:
    return _osa(_DRAFT, subject, body, ",".join(to or []), ",".join(cc or []), sender)


# A reply to the original email, so it stays in the same conversation (Re:, In-Reply-To, the quoted message).
# Recipients, subject and text are set to exactly what you approved.
_REPLY = r'''
on splitText(t, d)
  set AppleScript's text item delimiters to d
  set parts to text items of t
  set AppleScript's text item delimiters to ""
  return parts
end splitText

on run argv
  set theId to (item 1 of argv) as integer
  set theBody to item 2 of argv
  set toList to item 3 of argv
  set ccList to item 4 of argv
  set fromAddr to item 5 of argv
  set theSubject to item 6 of argv
  set showIt to item 7 of argv
  tell application "Mail"
    try
      set m to first message of inbox whose id is theId
    on error
      return "notfound"
    end try
    set r to reply m without opening window
    delete every to recipient of r
    delete every cc recipient of r
    repeat with a in my splitText(toList, ",")
      if (contents of a) is not "" then make new to recipient at end of to recipients of r with properties {address:(contents of a)}
    end repeat
    if ccList is not "" then
      repeat with a in my splitText(ccList, ",")
        if (contents of a) is not "" then make new cc recipient at end of cc recipients of r with properties {address:(contents of a)}
      end repeat
    end if
    if theSubject is not "" then set subject of r to theSubject
    if fromAddr is not "" then set sender of r to fromAddr
    set content of r to theBody
    if showIt is "1" then
      set visible of r to true
      activate
    else
      send r
    end if
  end tell
  return "ok"
end run
'''


def _quoted(mail_id: str) -> str:
    """The original email under your reply, the way Mail quotes it."""
    try:
        from . import mailindex
        o = mailindex.read(str(mail_id), 4000)
    except Exception:
        return ""
    lines = "\n".join("> " + x for x in (o.get("body") or "").strip().splitlines())
    return f"\n\nOn {o.get('date', '')}, {o.get('from', '')} wrote:\n\n{lines}" if lines else ""


def _clipboard(text: str) -> None:
    try:
        subprocess.run(["pbcopy"], input=text, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass


def reply_email(mail_id: str, to: list[str], subject: str, body: str, cc: list[str] | None = None, sender: str = "",
                show: bool = False) -> bool:
    """Reply in the original thread. False: that email isn't in the inbox anymore (send a new one instead).
    show: open it in Mail for you to finish (your text is also put on the clipboard, in case Mail drops it)."""
    if not str(mail_id).isdigit() or not to:
        return False
    if show:
        _clipboard(body)
    out = _osa(_REPLY, str(int(mail_id)), body + _quoted(mail_id), ",".join(to), ",".join(cc or []), sender, subject,
               "1" if show else "0")
    return out.strip() == "ok"


def send_email(to: list[str], subject: str, body: str, cc: list[str] | None = None, sender: str = "",
               attach: list[str] | None = None) -> str:
    """attach: files to send with it (a calendar invite); each must exist."""
    if not to:
        raise MailError("No recipient")
    files = [str(f) for f in (attach or []) if Path(f).is_file()]
    return _osa(_SEND, subject, body, ",".join(to), ",".join(cc or []), sender, "\n".join(files))


def _require_on() -> None:
    from . import switches
    if not switches.get("mail"):
        raise MailError(switches.MAIL_OFF)


_LIST_SLOW = r'''
on run argv
  set scanN to (item 1 of argv) as integer
  set FS to (ASCII character 31)
  set RS to (ASCII character 30)
  set cutoff to current date
  set time of cutoff to 0
  set out to ""
  tell application "Mail"
    set total to count of messages of inbox
    if total < scanN then set scanN to total
    repeat with i from 1 to scanN
      set m to message i of inbox
      set oneDate to date received of m
      if oneDate < cutoff then
        set flagText to "0"
      else
        set flagText to "1"
      end if
      set out to out & ((id of m) as string) & FS & (oneDate as string) & FS & (sender of m) & FS & (subject of m) & FS & ((read status of m) as string) & FS & flagText & RS
    end repeat
  end tell
  return out
end run
'''


def _list(scan: int, today: bool) -> list[dict]:
    raw = _osa(_LIST_SLOW, str(min(scan, 40)), timeout=150)   # one at a time: a range over a huge inbox stalls Mail
    rows = []
    for rec in raw.split(RSEP):
        p = rec.split(SEP)
        if len(p) == 6 and (not today or p[5] == "1"):
            rows.append({"id": p[0], "date": p[1], "from": p[2], "subject": p[3], "read": p[4] == "true"})
    return rows


NO_ACCESS = ("Yolkee can't open your mail yet: turn on Full Disk Access for Yolkee (Mac Settings → Privacy & "
             "Security → Full Disk Access), then ask again. Without it, reading 100,000+ emails through Mail takes minutes.")


def _index(fn, *args):
    """Mail's own on-disk index first (milliseconds); None means use the Mail app instead."""
    import time as _t
    from . import mailindex
    t0 = _t.time()
    try:
        out = fn(*args)
        _log(f"index {fn.__name__}", _t.time() - t0)
        return out
    except mailindex.NoAccess as e:
        _log(f"index {fn.__name__}", _t.time() - t0, f"no access: {e}")
        raise MailError(NO_ACCESS) from e
    except Exception as e:
        _log(f"index {fn.__name__}", _t.time() - t0, f"unavailable: {e}")
        return None


def search_mail(query: str, limit: int = 10, scan: int = 300) -> list[dict]:
    """All your mail, any mailbox but Trash and Junk, any time: each word in the subject, sender or first lines.
    Only when Mail's index can't be read (Full Disk Access off) does it fall back to the last `scan` inbox messages."""
    _require_on()
    from . import mailindex
    rows = _index(mailindex.find, query, limit)
    if rows is not None:
        return [{k: r[k] for k in ("id", "date", "from", "subject", "box")} for r in rows]
    q = query.lower().strip()
    hits = [r for r in _list(scan, False) if not q or q in r["subject"].lower() or q in r["from"].lower()]
    return [{k: r[k] for k in ("id", "date", "from", "subject")} for r in hits[:limit]]


def mail_today(limit: int = 150) -> list[dict]:
    """Every email that arrived in the inbox today (newest first). A handful of bulk requests to Mail, so it takes
    seconds even with thousands of messages; open one with read_mail for its text."""
    _require_on()
    from . import mailindex
    rows = _index(mailindex.today, limit)
    if rows is None:
        rows = _list(40, True)[:limit]
    return [{"id": r["id"], "time": r["date"], "from": r["from"], "subject": r["subject"], "read": r["read"],
             "preview": ""} for r in rows]


def read_mail(message_id: str, max_chars: int = 8000) -> dict:
    _require_on()
    from . import mailindex
    m = _index(mailindex.read, message_id, max_chars)
    if m is not None:
        return m
    raw = _osa(_READ, str(int(message_id)))
    parts = raw.split(SEP, 3)
    if len(parts) < 4:
        raise MailError("Email not found")
    body = parts[3]
    if len(body) > max_chars:
        body = body[:max_chars] + "\n… (truncated)"
    return {"from": parts[0], "date": parts[1], "subject": parts[2], "body": body}


# ------------------------------------------------------------------------------------- which address it sends from
_ACCOUNTS = r'''
on run
  set FS to (ASCII character 31)
  set RS to (ASCII character 30)
  set out to ""
  tell application "Mail"
    repeat with a in every account
      try
        if enabled of a then
          repeat with e in (email addresses of a)
            set out to out & (name of a) & FS & (contents of e) & RS
          end repeat
        end if
      end try
    end repeat
  end tell
  return out
end run
'''

_RECEIVED_BY = r'''
on run argv
  set theId to (item 1 of argv) as integer
  tell application "Mail"
    set m to first message of inbox whose id is theId
    set a to account of mailbox of m
    set addrs to email addresses of a
    set rcpts to {}
    repeat with r in (to recipients of m)
      set end of rcpts to (address of r)
    end repeat
    repeat with r in (cc recipients of m)
      set end of rcpts to (address of r)
    end repeat
    repeat with x in addrs
      if rcpts contains (contents of x) then return (contents of x)
    end repeat
    return item 1 of addrs
  end tell
end run
'''
_received: dict[str, str] = {}
_acc = {"at": 0.0, "v": []}


_MEMO: dict = {}


def _memo(key, ttl: float, fn):
    """Mail answers slowly (and sometimes not at all); an address doesn't change minute to minute, so screens never wait."""
    import time as _t
    hit = _MEMO.get(key)
    if hit and _t.time() - hit[0] < ttl:
        return hit[1]
    v = fn()
    _MEMO[key] = (_t.time(), v)
    return v


def accounts() -> list[dict]:
    return _memo("accounts", 600, _accounts)


def _accounts() -> list[dict]:
    """Every address Mail can send from: [{name, email}], in Mail's order (the first one is Mail's default)."""
    import time as _t
    if _acc["v"] and _t.time() - _acc["at"] < 600:
        return _acc["v"]
    out, seen = [], set()
    for row in _osa(_ACCOUNTS, timeout=30).split("\x1e"):
        if "\x1f" not in row:
            continue
        name, email = row.split("\x1f", 1)
        e = email.strip().lower()
        if "@" in e and e not in seen:
            seen.add(e)
            out.append({"name": name.strip(), "email": e})
    _acc.update(at=_t.time(), v=out)
    return out


def received_by(mail_id) -> str:
    return _memo(("rcv", str(mail_id)), 3600, lambda: _received_by(mail_id))


def _received_by(mail_id) -> str:
    """The address an email was sent to (so a reply goes out from that same address, like Mail does)."""
    k = str(mail_id)
    if k not in _received:
        try:
            _received[k] = _osa(_RECEIVED_BY, str(int(mail_id)), timeout=20).strip().lower()
        except (MailError, ValueError):
            _received[k] = ""
    return _received[k]
