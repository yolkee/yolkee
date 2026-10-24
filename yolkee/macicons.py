"""The real icons of the apps on this Mac (Mail, Shortcuts, System Settings…), for the rows that stand for them.

They're read from the apps already installed on the Mac, the way Finder shows them, and kept in a small cache. Nothing
is downloaded and no icon ships with Yolkee. Only the apps listed below can be asked for; when one isn't installed the
page shows its own simple icon instead.
"""
from __future__ import annotations

import logging
import subprocess
import threading
from pathlib import Path

from . import switches

log = logging.getLogger("yolkee.macicons")

# key -> apps to try, first one found wins
APPS: dict[str, list[str]] = {
    "mail": ["/System/Applications/Mail.app"],
    "browser": ["/Applications/Google Chrome.app", "/Applications/Safari.app"],
    "screen": ["/System/Library/CoreServices/Applications/Screen Sharing.app", "/System/Applications/Utilities/Screen Sharing.app"],
    "voice": ["/System/Applications/VoiceMemos.app", "/System/Applications/Voice Memos.app"],
    "settings": ["/System/Applications/System Settings.app", "/System/Applications/System Preferences.app"],
    "shortcuts": ["/System/Applications/Shortcuts.app"],
    "siri": ["/System/Applications/Siri.app"],
    "calendar": ["/System/Applications/Calendar.app"],
    "maps": ["/System/Applications/Maps.app"],
    "messages": ["/System/Applications/Messages.app"],
    "phone": ["/System/Applications/Phone.app", "/System/Applications/FaceTime.app"],
    "notes": ["/System/Applications/Notes.app"],
    "contacts": ["/System/Applications/Contacts.app"],
    "health": ["/System/Applications/Health.app"],
    "findmy": ["/System/Applications/FindMy.app"],
    "tailscale": ["/Applications/Tailscale.app"],
    "claude": ["/Applications/Claude.app"],
    "chatgpt": ["/Applications/ChatGPT.app"],
    # devices: this Mac's own picture, and an iPhone from the Mac's built-in device pictures
    "mac": ["named:NSComputer"],
    "iphone": ["glob:/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/com.apple.iphone*.icns",
               "glob:/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/*iPhone*.icns"],
}

# Draw the app's icon (as Finder shows it) into a 256×256 PNG.
_DRAW = r'''
use AppleScript version "2.4"
use framework "Foundation"
use framework "AppKit"
on run argv
  set p to item 1 of argv
  set outPath to item 2 of argv
  if p starts with "named:" then
    set img to current application's NSImage's imageNamed:(text 7 thru -1 of p)
  else if p ends with ".icns" then
    set img to current application's NSImage's alloc()'s initWithContentsOfFile:p
  else
    set img to current application's NSWorkspace's sharedWorkspace()'s iconForFile:p
  end if
  set rep to current application's NSBitmapImageRep's alloc()'s initWithBitmapDataPlanes:(missing value) pixelsWide:256 pixelsHigh:256 bitsPerSample:8 samplesPerPixel:4 hasAlpha:true isPlanar:false colorSpaceName:(current application's NSDeviceRGBColorSpace) bytesPerRow:0 bitsPerPixel:0
  current application's NSGraphicsContext's saveGraphicsState()
  current application's NSGraphicsContext's setCurrentContext:(current application's NSGraphicsContext's graphicsContextWithBitmapImageRep:rep)
  img's drawInRect:{{0, 0}, {256, 256}} fromRect:(current application's NSZeroRect) operation:(current application's NSCompositingOperationSourceOver) fraction:1.0
  current application's NSGraphicsContext's restoreGraphicsState()
  set png to rep's representationUsingType:(current application's NSBitmapImageFileTypePNG) |properties|:(current application's NSDictionary's dictionary())
  png's writeToFile:outPath atomically:true
end run
'''
_lock = threading.Lock()


def _dir() -> Path:
    d = switches.home() / "cache" / "macicons"
    d.mkdir(parents=True, exist_ok=True)
    return d


def find(key: str) -> str | None:
    for p in APPS.get(key, []):
        if p.startswith("named:"):
            return p
        if p.startswith("glob:"):
            pat = Path(p[5:])
            hits = sorted(pat.parent.glob(pat.name)) if pat.parent.exists() else []
            if hits:
                return str(hits[-1])           # the newest model sorts last
            continue
        if Path(p).exists():
            return p
    return None


def icon(key: str) -> bytes | None:
    """PNG bytes of that app's icon, or None (not a known key, or the app isn't on this Mac)."""
    if key not in APPS:
        return None
    out = _dir() / f"{key}.png"
    if out.exists() and out.stat().st_size > 100:
        return out.read_bytes()
    app = find(key)
    if not app:
        return None
    with _lock:
        if not out.exists():
            try:
                subprocess.run(["osascript", "-e", _DRAW, app, str(out)], capture_output=True, timeout=20)
            except (OSError, subprocess.SubprocessError) as e:
                log.info("icon %s: %s", key, e)
    try:
        b = out.read_bytes()
        if b.startswith(b"\x89PNG"):
            return b
    except OSError:
        pass
    (_dir() / f"{key}.none").write_bytes(b"")     # couldn't draw it: the page keeps its own icon
    return None


def available() -> list[str]:
    d = _dir()
    return [k for k in APPS if find(k) and not (d / f"{k}.none").exists()]


def warm() -> None:
    """Make every icon once in the background, so pages open with them."""
    for k in APPS:
        try:
            icon(k)
        except Exception as e:      # never let an icon stop the app
            log.info("warm %s: %s", k, e)
