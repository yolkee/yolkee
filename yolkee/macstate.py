"""How your Mac is doing right now, for the phone: lid, screen, lock, power, when it was last used.

Read from macOS itself (ioreg, pmset and two CoreGraphics calls) in a fresh helper process, because macOS can
cache some answers inside a long-running one. Nothing here changes anything on the Mac.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

_HELPER = r"""
import ctypes, ctypes.util, json
out = {}
try:
    cg = ctypes.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')
    cg.CGMainDisplayID.restype = ctypes.c_uint32
    cg.CGDisplayIsAsleep.restype = ctypes.c_bool
    cg.CGDisplayIsAsleep.argtypes = [ctypes.c_uint32]
    out["display_asleep"] = bool(cg.CGDisplayIsAsleep(cg.CGMainDisplayID()))
except Exception:
    pass
try:
    from Quartz import CGSessionCopyCurrentDictionary
    d = CGSessionCopyCurrentDictionary() or {}
    out["locked"] = bool(d.get("CGSSessionScreenIsLocked", 0))
    out["logged_in"] = bool(d.get("kCGSSessionOnConsoleKey", 1))
except Exception:
    pass
print(json.dumps(out))
"""


def _run(args: list[str], timeout: int = 5) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def parse_batt(text: str) -> dict:
    """`pmset -g batt` → power source, percent, charging."""
    out = {"source": "ac" if "AC Power" in text else "battery" if "Battery Power" in text else ""}
    m = re.search(r"(\d+)%;\s*([a-zA-Z ]+?);", text)
    if m:
        out["percent"] = int(m.group(1))
        out["charging"] = m.group(2).strip().lower() in ("charging", "charged", "finishing charge")
    return out


def parse_sleep(text: str) -> dict:
    """`pmset -g` → minutes before the display and the Mac sleep (0 = never)."""
    g = lambda k: int(m.group(1)) if (m := re.search(rf"^\s*{k}\s+(\d+)", text, re.M)) else None
    return {"display_sleep": g("displaysleep"), "sleep": g("sleep")}


def idle_seconds(text: str) -> int | None:
    m = re.search(r'"HIDIdleTime" = (\d+)', text)
    return int(m.group(1)) // 1_000_000_000 if m else None


def read() -> dict:
    s: dict = {}
    s["lid_closed"] = '"AppleClamshellState" = Yes' in _run(["/usr/sbin/ioreg", "-r", "-k", "AppleClamshellState", "-d", "4"])
    s["idle"] = idle_seconds(_run(["/usr/sbin/ioreg", "-c", "IOHIDSystem", "-d", "4"]))
    s["power"] = parse_batt(_run(["/usr/bin/pmset", "-g", "batt"]))
    s.update(parse_sleep(_run(["/usr/bin/pmset", "-g"])))
    try:
        p = subprocess.run([sys.executable, "-c", _HELPER], capture_output=True, text=True, timeout=8,
                           env={k: v for k, v in os.environ.items() if k != "PYTHONHOME"})
        s.update(json.loads(p.stdout.strip() or "{}"))
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    return s


def diagnose(s: dict, screen_on: bool, accessibility: bool | None = None) -> list[dict]:
    """Plain reasons, most likely first, each with what to do. Empty when all looks fine."""
    out = []
    if not screen_on:
        out.append({"id": "screen_view", "title": "Screen View is off",
                    "fix": "Turn it on in Settings → Permissions → Mac (it needs Screen Recording permission)."})
    if s.get("lid_closed"):
        out.append({"id": "lid", "title": "The lid is closed",
                    "fix": "A MacBook's own screen is off with the lid closed. Open the lid, or connect a display. "
                           "Mail, Calendar and reports still work."})
    elif s.get("display_asleep"):
        out.append({"id": "display", "title": "The screen is asleep",
                    "fix": "Yolkee wakes it when you look. If it stays black, the Mac may be locked with the display "
                           "off: try again in a few seconds."})
    if s.get("locked"):
        out.append({"id": "locked", "title": "The Mac is locked",
                    "fix": "You'll see the lock screen. macOS doesn't let any app unlock it from afar."})
    p = s.get("power") or {}
    if p.get("source") == "battery":
        pct = p.get("percent")
        out.append({"id": "battery", "title": f"On battery{f' ({pct}%)' if pct is not None else ''}",
                    "fix": "On battery the Mac can go to sleep and go offline. Plug it in to keep it reachable."})
    if accessibility is False:
        out.append({"id": "accessibility", "title": "Control isn't allowed yet",
                    "fix": "To click and type from the phone, allow Yolkee in System Settings → Privacy & Security → "
                           "Accessibility."})
    return out
