"""Control your Mac from your phone or another of your devices: taps and clicks become clicks, the keyboard types on the Mac.

Only after you start it (with Face ID when you've set it up, or allowed from the iPhone that has it), only from that
device, and only for 10 minutes without a touch. While it's on, a banner at the top of the Mac's screen says so (with
a Stop button), and the Mac stays awake. The same code runs on another Mac of yours that joined as a node and allowed
it there (node.py), with its own banner.
Clicks and keys are sent with macOS's own input events (System Settings → Privacy & Security → Accessibility
→ Yolkee). It can't unlock a locked Mac: macOS doesn't let apps type on the lock screen.
"""
from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

log = logging.getLogger("yolkee.remote")
IDLE = 600
AX_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
KEYS = {"return": 36, "enter": 36, "tab": 48, "space": 49, "delete": 51, "backspace": 51, "escape": 53, "esc": 53,
        "forwarddelete": 117, "left": 123, "right": 124, "down": 125, "up": 126, "home": 115, "end": 119,
        "pageup": 116, "pagedown": 121,
        "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12, "w": 13,
        "e": 14, "r": 15, "y": 16, "t": 17, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, "n": 45,
        "m": 46, "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26, "8": 28, "9": 25, "0": 29,
        "-": 27, "=": 24, "[": 33, "]": 30, ";": 41, "'": 39, ",": 43, ".": 47, "/": 44, "\\": 42, "`": 50,
        "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101, "f10": 109,
        "f11": 103, "f12": 111}
MODS = {"cmd": 0x100000, "shift": 0x20000, "opt": 0x80000, "alt": 0x80000, "ctrl": 0x40000}
# Not sent: ⌃⌘Q locks the Mac, and nothing can type on the lock screen, so control would be lost for good
BLOCKED = {("q", frozenset({"cmd", "ctrl"}))}
ASK_TTL = 120


class RemoteError(Exception):
    pass


# ------------------------------------------------------------------------------------------------ permission
def trusted() -> bool:
    """Accessibility permission, asked in a fresh process (macOS caches the answer inside a running one)."""
    code = ("import ctypes;f=ctypes.CDLL('/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')"
            ".AXIsProcessTrusted;f.restype=ctypes.c_bool;print(int(f()))")
    try:
        p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=8,
                           env={k: v for k, v in os.environ.items() if k != "PYTHONHOME"})
        if p.stdout.strip() in ("0", "1"):
            return p.stdout.strip() == "1"
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        lib = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        lib.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(lib.AXIsProcessTrusted())
    except (OSError, AttributeError):
        return False


def ask() -> None:
    """macOS's own prompt (adds Yolkee to the Accessibility list), and the settings pane to flip it on."""
    try:
        import ApplicationServices as AS
        AS.AXIsProcessTrustedWithOptions({AS.kAXTrustedCheckOptionPrompt: True})
    except Exception:
        pass
    subprocess.run(["open", AX_PANE], capture_output=True)


# ------------------------------------------------------------------------------------------------ the screen
def bounds() -> tuple[float, float, float, float]:
    import Quartz
    b = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
    return b.origin.x, b.origin.y, b.size.width, b.size.height


def frame(quality: float = 0.5) -> bytes:
    """The main display, at its normal (point) size, as a JPEG. Fast: no helper process."""
    import Quartz
    from AppKit import NSBitmapImageRep
    x, y, w, h = bounds()
    img = Quartz.CGWindowListCreateImage(Quartz.CGRectMake(x, y, w, h), Quartz.kCGWindowListOptionOnScreenOnly,
                                         Quartz.kCGNullWindowID, Quartz.kCGWindowImageNominalResolution)
    if img is None:
        raise RemoteError("Couldn't capture the screen.")
    rep = NSBitmapImageRep.alloc().initWithCGImage_(img)
    data = rep.representationUsingType_properties_(3, {"NSImageCompressionFactor": quality})
    return bytes(data)


def to_point(nx: float, ny: float) -> tuple[float, float]:
    """A spot on the phone's picture (0–1 across, 0–1 down) → a point on the Mac's main display."""
    x, y, w, h = bounds()
    nx, ny = min(max(float(nx), 0.0), 1.0), min(max(float(ny), 0.0), 1.0)
    return x + nx * (w - 1), y + ny * (h - 1)


# ------------------------------------------------------------------------------------------------ input
def _post(ev) -> None:
    import Quartz
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)


def click(nx: float, ny: float, button: str = "left", count: int = 1) -> None:
    import Quartz
    p = to_point(nx, ny)
    right = button == "right"
    down = Quartz.kCGEventRightMouseDown if right else Quartz.kCGEventLeftMouseDown
    up = Quartz.kCGEventRightMouseUp if right else Quartz.kCGEventLeftMouseUp
    btn = Quartz.kCGMouseButtonRight if right else Quartz.kCGMouseButtonLeft
    _post(Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, p, btn))
    time.sleep(0.02)
    for n in range(1, max(1, min(count, 3)) + 1):
        for kind in (down, up):
            ev = Quartz.CGEventCreateMouseEvent(None, kind, p, btn)
            Quartz.CGEventSetIntegerValueField(ev, Quartz.kCGMouseEventClickState, n)
            _post(ev)
            time.sleep(0.01)


def move(nx: float, ny: float) -> None:
    import Quartz
    _post(Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, to_point(nx, ny), Quartz.kCGMouseButtonLeft))


def drag(nx0: float, ny0: float, nx1: float, ny1: float) -> None:
    import Quartz
    a, b = to_point(nx0, ny0), to_point(nx1, ny1)
    L = Quartz.kCGMouseButtonLeft
    _post(Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventLeftMouseDown, a, L))
    for i in range(1, 11):
        t = i / 10
        _post(Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventLeftMouseDragged, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), L))
        time.sleep(0.012)
    _post(Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventLeftMouseUp, b, L))


def scroll(dx: float, dy: float, nx: float | None = None, ny: float | None = None) -> None:
    import Quartz
    if nx is not None and ny is not None:
        move(nx, ny)
    ev = Quartz.CGEventCreateScrollWheelEvent(None, Quartz.kCGScrollEventUnitPixel, 2, int(-dy), int(-dx))
    _post(ev)


def type_text(text: str) -> None:
    """Any text, any language (each character is sent as itself, not as a key on a keyboard layout)."""
    import Quartz
    for chunk in [text[i:i + 16] for i in range(0, len(text[:2000]), 16)]:
        for down in (True, False):
            ev = Quartz.CGEventCreateKeyboardEvent(None, 0, down)
            Quartz.CGEventKeyboardSetUnicodeString(ev, len(chunk), chunk)
            _post(ev)
        time.sleep(0.01)


def key(name: str, mods: list[str] | None = None) -> None:
    code = KEYS.get(str(name).lower())
    if code is None:
        raise RemoteError(f"Unknown key {name}.")
    names = frozenset("opt" if str(m).lower() == "alt" else str(m).lower() for m in mods or [])
    if (str(name).lower(), names) in BLOCKED:
        raise RemoteError("That would lock the Mac, and control can't unlock it.")
    import Quartz
    flags = 0
    for m in mods or []:
        flags |= MODS.get(str(m).lower(), 0)
    for down in (True, False):
        ev = Quartz.CGEventCreateKeyboardEvent(None, code, down)
        if flags:
            Quartz.CGEventSetFlags(ev, flags)
        _post(ev)
        time.sleep(0.01)


# ------------------------------------------------------------------------------------------------ the session
BANNER_JS = r"""
ObjC.import('Cocoa');
function run(argv) {
  const stop = argv[0], label = argv[1];
  const app = $.NSApplication.sharedApplication; app.setActivationPolicy(1);
  const fm = $.NSFileManager.defaultManager;
  ObjC.registerSubclass({name: 'YolkeeStop', methods: {'stop:': {types: ['void', ['id']], implementation: function (s) {
    fm.removeItemAtPathError(stop, null); }}}});
  const scr = $.NSScreen.mainScreen.frame, W = 520, H = 34;
  const win = $.NSPanel.alloc.initWithContentRectStyleMaskBackingDefer($.NSMakeRect((scr.size.width - W) / 2, scr.size.height - H - 34, W, H), 128, 2, false);
  win.level = 25; win.opaque = false; win.hasShadow = true; win.becomesKeyOnlyIfNeeded = true;
  win.collectionBehavior = 1 | 16 | 256;
  win.backgroundColor = $.NSColor.clearColor;
  const t = $.NSTextField.labelWithString(label);
  t.font = $.NSFont.systemFontOfSizeWeight(13, 0.3); t.textColor = $.NSColor.whiteColor; t.alignment = 1;
  t.frame = $.NSMakeRect(10, 8, W - 90, 18); win.contentView.addSubview(t);
  const target = $.YolkeeStop.alloc.init;
  const b = $.NSButton.buttonWithTitleTargetAction('Stop', target, 'stop:');
  b.frame = $.NSMakeRect(W - 76, 4, 68, 26); win.contentView.addSubview(b);
  win.contentView.wantsLayer = true; win.contentView.layer.cornerRadius = 10;
  win.contentView.layer.backgroundColor = $.NSColor.colorWithSRGBRedGreenBlueAlpha(0.13, 0.13, 0.15, 0.92).CGColor;
  win.orderFrontRegardless;
  while (true) {
    $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.5));
    if (!fm.fileExistsAtPath(stop)) break;
  }
}
"""


class Control:
    """One device at a time can control the Mac. local=False: the gateway's record of who controls another Mac of
    yours (that Mac shows its own banner and keeps its own time limit too)."""

    def __init__(self, local: bool = True):
        self.local = local
        self.owner = ""            # the controlling device's sign-in session
        self.last = 0.0
        self.started = 0.0
        self._banner = None
        self._stopfile = ""
        self._awake = None
        self._lock = threading.Lock()

    def active(self, owner: str = "") -> bool:
        if self.owner and time.time() - self.last > IDLE:
            self.end("idle")
        if self.owner and self._stopfile and not os.path.exists(self._stopfile):
            self.end("stopped on the Mac")          # Stop on the banner
        return bool(self.owner) and (not owner or owner == self.owner)

    def remaining(self) -> int:
        return max(0, int(IDLE - (time.time() - self.last))) if self.owner else 0

    def start(self, owner: str, device: str = "your iPhone") -> None:
        self.active()                               # an idle or stopped one ends first (and its banner goes)
        with self._lock:
            if self.owner and self.owner != owner and time.time() - self.last < IDLE:
                raise RemoteError("Another device is controlling the Mac right now.")
            same = self.owner == owner
            self.owner, self.last, self.started = owner, time.time(), time.time()
            if self.local and not same:
                self._show_banner(f"{device} is controlling this Mac  ·  Yolkee")
                self._keep_awake()
        log.info("remote control started")

    def touch(self) -> None:
        self.last = time.time()
        if self.local and (not self._awake or self._awake.poll() is not None):
            self._keep_awake()

    def end(self, why: str = "") -> None:
        with self._lock:
            if not self.owner:
                return
            self.owner = ""
            if self._stopfile:
                try:
                    os.remove(self._stopfile)
                except OSError:
                    pass
                self._stopfile = ""
            if self._awake and self._awake.poll() is None:
                self._awake.terminate()
            self._awake = None
        log.info("remote control ended %s", why)

    def _keep_awake(self) -> None:
        if os.path.exists("/usr/bin/caffeinate"):
            try:      # display on and "the user is here" for as long as control can last
                self._awake = subprocess.Popen(["/usr/bin/caffeinate", "-d", "-u", "-t", str(IDLE + 30)],
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                self._awake = None

    def _show_banner(self, label: str) -> None:
        try:
            d = Path(tempfile.gettempdir())
            js = d / "yolkee-banner.js"
            js.write_text(BANNER_JS)
            stop = str(d / f"yolkee-control-{os.getpid()}")
            Path(stop).write_text("on")
            self._stopfile = stop
            self._banner = subprocess.Popen(["/usr/bin/osascript", "-l", "JavaScript", str(js), self._stopfile, label],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            log.info("banner: %s", e)


control = Control()


# ------------------------------------------------------------------------------------------------ allowed from the iPhone
# A device without Face ID (a Mac window, a browser on another computer) asks; the iPhone that has Face ID Lock sees
# "Allow?" and confirms with Face ID; then that one device may start, once, within two minutes.
ASKS: dict[str, dict] = {}


def ask_for(by: str, target: str, device: str, target_name: str) -> str:
    import secrets
    now = time.time()
    for k in [k for k, a in ASKS.items() if a["until"] < now or (a["by"] == by and a["target"] == target)]:
        ASKS.pop(k, None)
    aid = secrets.token_urlsafe(9)
    ASKS[aid] = {"by": by, "target": target, "device": device[:60], "name": target_name[:60], "until": now + ASK_TTL,
                 "ok": False}
    return aid


def asks_waiting(me: str) -> list[dict]:
    now = time.time()
    return [{"id": k, "device": a["device"], "name": a["name"]} for k, a in ASKS.items()
            if a["until"] > now and not a["ok"] and a["by"] != me]


def allow(aid: str, me: str, yes: bool = True) -> bool:
    a = ASKS.get(str(aid))
    if not a or a["until"] < time.time() or a["by"] == me:   # never your own ask: it needs the other device
        return False
    if yes:
        a["ok"] = True
    else:
        ASKS.pop(str(aid), None)
    return True


def take_ask(aid: str, by: str, target: str) -> str:
    """'ok' (used up now), 'waiting', or '' (no such ask: expired, turned down, or someone else's)."""
    a = ASKS.get(str(aid))
    if not a or a["by"] != by or a["target"] != target or a["until"] < time.time():
        return ""
    if not a["ok"]:
        return "waiting"
    ASKS.pop(str(aid), None)
    return "ok"


def handle(ev: dict) -> None:
    """One input from the phone."""
    t = str(ev.get("type", ""))
    if t == "click":
        click(ev["x"], ev["y"], "left", 1)
    elif t == "double":
        click(ev["x"], ev["y"], "left", 2)
    elif t == "right":
        click(ev["x"], ev["y"], "right", 1)
    elif t == "move":
        move(ev["x"], ev["y"])
    elif t == "drag":
        drag(ev["x0"], ev["y0"], ev["x"], ev["y"])
    elif t == "scroll":
        scroll(float(ev.get("dx", 0)), float(ev.get("dy", 0)), ev.get("x"), ev.get("y"))
    elif t == "text":
        type_text(str(ev.get("text", ""))[:2000])
    elif t == "key":
        key(str(ev.get("key", "")), [str(m) for m in (ev.get("mods") or [])][:4])
    else:
        raise RemoteError("Unknown input.")
