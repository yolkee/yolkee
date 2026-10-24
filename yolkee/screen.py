"""Watch your Mac's screen from your phone. View only: nothing can be clicked or typed from the phone.

Uses macOS's own `screencapture`. macOS asks once for Screen Recording permission.
"""
from __future__ import annotations

import ctypes
import io
import os
import subprocess
import tempfile
import time

PRIVACY_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"


def _cg(name: str):
    lib = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    fn = getattr(lib, name)
    fn.restype = ctypes.c_bool
    return fn


def allowed() -> bool:
    """Asked in a fresh helper process: macOS caches the answer inside a running process, so after you allow
    Yolkee in System Settings, only a new process sees it. No restart needed this way."""
    import sys
    code = ("import ctypes;f=ctypes.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')"
            ".CGPreflightScreenCaptureAccess;f.restype=ctypes.c_bool;print(int(f()))")
    try:
        p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=8,
                           env={k: v for k, v in os.environ.items() if k != "PYTHONHOME"})
        if p.stdout.strip() in ("0", "1"):
            return p.stdout.strip() == "1"
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        return bool(_cg("CGPreflightScreenCaptureAccess")())
    except (OSError, AttributeError):
        return False


def ask() -> bool:
    """Shows macOS's permission prompt the first time; afterwards the user flips it in System Settings."""
    try:
        return bool(_cg("CGRequestScreenCaptureAccess")())
    except (OSError, AttributeError):
        return False


_wake = {"p": None}


def wake(seconds: int = 90) -> bool:
    """Turn the display on (if it went to sleep) and keep it on while you're watching from your phone. Each look
    extends it; when you stop watching, the display sleeps again on its own. True if it was just woken."""
    p = _wake["p"]
    if p is not None and p.poll() is None and getattr(p, "_until", 0) - time.time() > seconds / 2:
        return False
    if p is not None and p.poll() is None:
        p.terminate()
    if not os.path.exists("/usr/bin/caffeinate"):
        return False
    try:
        _wake["p"] = subprocess.Popen(["/usr/bin/caffeinate", "-d", "-u", "-t", str(seconds)],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _wake["p"]._until = time.time() + seconds
        return p is None or p.poll() is not None
    except OSError:
        return False


def lid_closed() -> bool:
    """A closed MacBook lid turns the built-in screen off; no app can show it then."""
    try:
        out = subprocess.run(["/usr/sbin/ioreg", "-r", "-k", "AppleClamshellState", "-d", "4"], capture_output=True,
                             text=True, timeout=5).stdout
        return '"AppleClamshellState" = Yes' in out
    except (OSError, subprocess.TimeoutExpired):
        return False


def is_dark(jpeg: bytes) -> bool:
    """A frame that's all black: the display is off (asleep or the lid is closed)."""
    from PIL import Image, ImageStat
    im = Image.open(io.BytesIO(jpeg)).convert("L").resize((64, 40))
    return ImageStat.Stat(im).extrema[0][1] < 12


def capture(max_width: int = 1600) -> bytes:
    fd, path = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    try:
        p = subprocess.run(["/usr/sbin/screencapture", "-x", "-C", "-t", "jpg", path], capture_output=True, timeout=10)
        if p.returncode != 0 or os.path.getsize(path) == 0:
            raise RuntimeError("Couldn't capture the screen.")
        from PIL import Image
        im = Image.open(path)
        im.thumbnail((max_width, max_width))
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=62, optimize=True)
        return out.getvalue()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
