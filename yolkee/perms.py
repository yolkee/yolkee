"""Everything Yolkee may need on this Mac, asked for once, up front, so a task never stalls on a pop-up while
you're away. macOS doesn't let any app grant itself permissions: you click Allow once per item.

Permissions belong to the "Yolkee" helper app, and everything Yolkee runs (Claude, ChatGPT, scripts) inherits them.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from . import mailer, screen, switches

HOME = Path.home()
FDA_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"
AUTOMATION_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation"
FOLDERS = ("Desktop", "Documents", "Downloads")


def agent_app() -> Path | None:
    exe = Path(os.path.realpath(sys.executable))
    app = exe.parents[2] if len(exe.parents) > 2 else None
    return app if app and app.suffix == ".app" else None


def _readable(p: Path) -> bool:
    try:
        next(iter(os.scandir(p)), None)
        return True
    except (PermissionError, FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return False


def full_disk() -> bool:
    """Protected places only Full Disk Access can read."""
    for p in (HOME / "Library/Safari", HOME / "Library/Mail", HOME / "Library/Messages"):
        if p.exists():
            return _readable(p)
    return False


def folders() -> bool:
    return all(_readable(HOME / f) for f in FOLDERS if (HOME / f).exists())


_LIVE = r"""
import json, sys
out = {}
try:
    import Contacts
    out["contacts"] = int(Contacts.CNContactStore.authorizationStatusForEntityType_(0)) in (3, 4)
except Exception:
    pass
try:
    import EventKit
    for k, t in (("calendar", 0), ("reminders", 1)):
        out[k] = int(EventKit.EKEventStore.authorizationStatusForEntityType_(t)) == 3
except Exception:
    pass
print(json.dumps(out))
"""


def live() -> dict:
    """Asked in a fresh process, like Screen: macOS can cache answers inside a long-running one, so a switch
    you just turned on in System Settings shows up right away."""
    import json
    try:
        p = subprocess.run([sys.executable, "-c", _LIVE], capture_output=True, text=True, timeout=10,
                           env={k: v for k, v in os.environ.items() if k != "PYTHONHOME"})
        return json.loads(p.stdout.strip() or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}


def status() -> dict:
    sw = switches.load()
    fda = full_disk()
    now = live()
    for k in ("contacts", "calendar", "reminders"):
        if k in now and bool(sw.get("perm_" + k)) != now[k]:
            switches.put("perm_" + k, now[k])
            sw["perm_" + k] = now[k]
    return {
        "files": fda or folders(),
        "full_disk": fda,
        "mail": bool(sw.get("perm_mail")),
        "messages": bool(sw.get("perm_messages")),
        "notes": bool(sw.get("perm_notes")),
        "contacts": bool(sw.get("perm_contacts")),
        "calendar": bool(sw.get("perm_calendar")),
        "reminders": bool(sw.get("perm_reminders")),
        "screen": screen.allowed(),
    }


def _osa(script: str, timeout: int = 60) -> tuple[bool, str]:
    try:
        p = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    return p.returncode == 0, p.stderr.strip()


def ask_mail() -> bool:
    try:
        mailer.check_access()
        ok = True
    except Exception:
        ok = False
    switches.put("perm_mail", ok)
    if ok:
        switches.put("mail", True)
    return ok


def ask_messages() -> bool:
    ok, _ = _osa('tell application "Messages" to get name')
    switches.put("perm_messages", ok)
    return ok


AGENT_ID = "app.yolkee.agent"


def _fresh(code: str, timeout: int = 70) -> str:
    try:
        p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=timeout,
                           env={k: v for k, v in os.environ.items() if k != "PYTHONHOME"})
        return p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _reset(service: str) -> None:
    """Clears Yolkee's own entry for one permission so macOS asks again. Used only when the answer is "no" even
    though the switch looks on: that's a leftover entry from an older copy of Yolkee, which macOS keeps showing
    but no longer applies. Never touches other apps."""
    if agent_app():
        try:
            subprocess.run(["tccutil", "reset", service, AGENT_ID], capture_output=True, timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            pass


_ASK_CONTACTS = r"""
import threading, Contacts
d = threading.Event(); o = {}
def cb(g, e):
    o["ok"] = bool(g); d.set()
Contacts.CNContactStore.alloc().init().requestAccessForEntityType_completionHandler_(0, cb)
d.wait(60); print(int(o.get("ok", False)))
"""


def ask_notes() -> bool:
    ok, _ = _osa('tell application "Notes" to get name of default account')
    switches.put("perm_notes", ok)
    return ok


def ask_contacts() -> bool:
    from . import contacts
    ok = contacts.ask()
    if not ok and contacts.allowed() is False:
        _reset("AddressBook")
        ok = _fresh(_ASK_CONTACTS) == "1"
    if contacts.allowed() is None:              # no Contacts framework here: fall back to the scripting bridge
        ok, err = _osa('tell application "Contacts" to get name')
    switches.put("perm_contacts", ok)
    return ok


def ask_calendar() -> bool:
    from . import apple
    for kind, key in (("events", "perm_calendar"), ("reminders", "perm_reminders")):
        try:
            apple.store(kind)
            switches.put(key, True)
        except Exception:
            switches.put(key, False)
    return bool(switches.get("perm_calendar"))


def ask_folders() -> bool:
    for f in FOLDERS:
        _readable(HOME / f)          # each first read shows macOS's "allow access to…" prompt
    return folders()


def ask_screen(open_pane: bool = True) -> bool:
    if screen.allowed():
        switches.put("screen", True)
        return True
    _reset("ScreenCapture")
    _fresh("import ctypes;f=ctypes.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')"
           ".CGRequestScreenCaptureAccess;f.restype=ctypes.c_bool;print(int(f()))", timeout=15)
    if open_pane:
        subprocess.run(["open", screen.PRIVACY_PANE])
    return screen.allowed()


def open_full_disk() -> None:
    """Full Disk Access can't be requested with a pop-up: open the pane and show the Yolkee app to drag in."""
    subprocess.run(["open", FDA_PANE])
    app = agent_app()
    if app:
        subprocess.run(["open", "-R", str(app)])
