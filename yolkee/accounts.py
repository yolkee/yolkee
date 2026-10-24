"""Your Google account, connected the Mac's own way.

Add Google once in System Settings → Internet Accounts. macOS then syncs Gmail into Mail, Google Calendar into
Calendar and Google Contacts into Contacts, and Yolkee reads them through those apps. Yolkee never sees or stores a
Google password or token. Google Drive is read from the Google Drive app's folder when it's installed.
"""
from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path

from . import switches

PANES = ["x-apple.systempreferences:com.apple.Internet-Accounts-Settings.extension",
         "x-apple.systempreferences:com.apple.preferences.internetaccounts"]
GOOGLE_HINTS = ("gmail", "google", "googlemail")

_MAIL = r'''
set FS to (ASCII character 31)
set RS to (ASCII character 30)
set out to ""
tell application "Mail"
  repeat with a in every account
    set srv to ""
    try
      set srv to (server name of a) as string
    end try
    set ems to ""
    try
      set AppleScript's text item delimiters to ","
      set ems to (email addresses of a) as string
      set AppleScript's text item delimiters to ""
    end try
    set out to out & (name of a) & FS & srv & FS & ems & RS
  end repeat
end tell
return out
'''

_cache: dict = {"at": 0.0, "data": None}
log = logging.getLogger("yolkee.accounts")
_mail_seen: list = []
_cal_seen: list = []


def _is_google(*texts: str) -> bool:
    t = " ".join(texts).lower()
    return any(h in t for h in GOOGLE_HINTS)


def mail_accounts() -> list[dict]:
    if not (switches.get("mail") and switches.get("perm_mail")):
        return []
    try:
        p = subprocess.run(["osascript", "-e", _MAIL], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if p.returncode != 0:
        log.info("mail accounts: %s", p.stderr.strip()[:200])
    out = []
    for rec in p.stdout.split("\x1e"):
        parts = rec.strip("\n").split("\x1f")
        if len(parts) == 3:
            emails = [e.strip().lower() for e in parts[2].split(",") if "@" in e]
            out.append({"name": parts[0], "server": parts[1], "emails": emails,
                        "google": _is_google(parts[0], parts[1], *emails)})
    return out


def calendar_sources() -> list[str]:
    if not switches.get("perm_calendar"):
        return []
    try:
        from . import apple
        apple.store("events")                       # makes sure access is granted
        import EventKit
        s = EventKit.EKEventStore.alloc().init()    # a fresh store: a long-lived one doesn't see accounts added later
        out = [str(src.title() or "") for src in (s.sources() or [])]
        for cal in s.calendarsForEntityType_(0) or []:          # Google calendars often sit under a source named for the address
            src = cal.source()
            if src is not None:
                out.append(str(src.title() or ""))
        return sorted(set(out))
    except Exception as e:
        log.info("calendar sources: %s", e)
        return []


def drive_dirs() -> list[Path]:
    """Google Drive app folders, e.g. ~/Library/CloudStorage/GoogleDrive-you@gmail.com/My Drive."""
    root = Path.home() / "Library" / "CloudStorage"
    try:
        found = sorted(root.glob("GoogleDrive-*"))
    except OSError:
        return []
    out = []
    for d in found:
        mine = d / "My Drive"
        out.append(mine if mine.is_dir() else d)
    return out


def google(force: bool = False) -> dict:
    """{"accounts": [{"email", "mail", "calendar", "drive"}], "drive_app": bool}. Cached for a minute."""
    if not force and _cache["data"] is not None and time.time() - _cache["at"] < 60:
        return _cache["data"]
    accts: dict[str, dict] = {}
    mails, cals = mail_accounts(), calendar_sources()
    global _mail_seen, _cal_seen
    _mail_seen = [a["server"] or a["name"] for a in mails]
    _cal_seen = cals
    for a in mails:
        if a["google"]:
            for e in a["emails"] or [a["name"]]:
                accts.setdefault(e, {"email": e, "mail": False, "calendar": False, "drive": False})["mail"] = True
    for title in cals:
        t = title.lower()
        hit = [e for e in accts if e == t] or ([t] if "@" in t and _is_google(t) else [])
        if not hit and _is_google(t):
            hit = list(accts)[:1] or ["Google"]
        for e in hit:
            accts.setdefault(e, {"email": e, "mail": False, "calendar": False, "drive": False})["calendar"] = True
    drives = drive_dirs()
    for d in drives:
        name = (d.parent if d.name == "My Drive" else d).name
        e = name.split("-", 1)[1].lower() if "-" in name else ""
        if e:
            accts.setdefault(e, {"email": e, "mail": False, "calendar": False, "drive": False})["drive"] = True
    data = {"accounts": [v for k, v in accts.items() if k != "Google" or len(accts) == 1], "drive_app": bool(drives)}
    log.info("google check: %d account(s); %d mail server(s); %d calendar source(s)", len(data["accounts"]),
             len(_mail_seen or []), len(_cal_seen or []))
    _cache.update(at=time.time(), data=data)
    return data


def open_settings() -> bool:
    """Opens System Settings → Internet Accounts on the Mac, where Google is added with Apple's own sign-in."""
    for pane in PANES:
        try:
            if subprocess.run(["open", pane], capture_output=True, timeout=10).returncode == 0:
                _cache["data"] = None
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    return False
