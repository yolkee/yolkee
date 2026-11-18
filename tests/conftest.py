import os
import sys
from pathlib import Path

import pytest

# The tests never see the settings of the Yolkee that runs them (on your Mac they'd inherit its port, its folders,
# its address, its update feed…): same clean start as anywhere.
_MINE = {"ALLOWED_DIRS", "ALLOW_PYTHON", "CODEX_WEB_SEARCH", "DEFAULT_AI", "MAIL_FROM", "MAX_TURNS", "TAILSCALE_LOGIN",
         "TASK_PYTHON", "TASK_TIMEOUT_SEC", "TELEGRAM_ALLOWED_USER_ID", "TELEGRAM_BOT_TOKEN", "VOICE_MODEL", "WEB_PORT",
         "WEB_URL", "WHISPER_BIN", "WHISPER_MODEL", "WORK_ROOT"}
for _k in list(os.environ):
    if _k in _MINE or (_k.startswith("YOLKEE_") and _k not in ("YOLKEE_DEV_INSIDE",)):
        os.environ.pop(_k, None)
os.environ["YOLKEE_NO_DOTENV"] = "1"
# …and never look inside your real home folder (Mail, Messages, Contacts, Library…): a fresh, empty one, as on a
# new computer. Inside the Mac's test sandbox those folders are closed anyway, and looking would just fail.
import tempfile as _tf  # noqa: E402
_REAL_HOME = os.environ.get("HOME", "")
import site as _site  # noqa: E402
os.environ.setdefault("PYTHONUSERBASE", _site.getuserbase())   # Pythons the tests start still find their packages
os.environ["HOME"] = _tf.mkdtemp(prefix="yolkee-test-home-")
try:                                                           # git still knows who commits in the tests
    if _REAL_HOME and Path(_REAL_HOME, ".gitconfig").is_file():
        Path(os.environ["HOME"], ".gitconfig").write_text(Path(_REAL_HOME, ".gitconfig").read_text())
except OSError:                                                # a closed home folder: the fallback names below do it
    pass
os.environ.setdefault("GIT_AUTHOR_NAME", "Yolkee Tests")
os.environ.setdefault("GIT_AUTHOR_EMAIL", "tests@yolkee.local")
os.environ.setdefault("GIT_COMMITTER_NAME", "Yolkee Tests")
os.environ.setdefault("GIT_COMMITTER_EMAIL", "tests@yolkee.local")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# The tests run the same on a Mac as anywhere: Apple's frameworks (Touch ID, Contacts, Calendar, Photos, the
# screen…) are left out, so a test never opens a dialog, reads your real data, or behaves differently on the Mac.
for _m in ("Foundation", "AppKit", "Quartz", "LocalAuthentication", "Security", "Contacts", "EventKit",
           "CoreLocation", "Photos", "ApplicationServices", "Vision", "ScreenCaptureKit", "AVFoundation", "objc"):
    sys.modules.setdefault(_m, None)


MAC_TOOLS = {"open", "osascript", "shortcuts", "tccutil", "screencapture", "say", "afplay", "sips", "mdfind", "mdls",
             "security", "launchctl", "defaults", "pbcopy", "pbpaste", "ditto", "xattr", "sw_vers", "system_profiler",
             "networksetup", "scutil", "ioreg", "pmset", "caffeinate", "codesign", "spctl", "plutil", "tailscale",
             "xcode-select", "softwareupdate", "dscl", "lsappinfo", "mdutil", "qlmanage", "textutil", "pkgutil"}


QUIET = {"open", "say", "afplay", "caffeinate"}


def _mac_only(args) -> bool:
    import os.path
    argv = list(args) if isinstance(args, (list, tuple)) else str(args).split()
    if not argv:
        return False
    first = str(argv[0])
    return (os.path.basename(first) in MAC_TOOLS or first.startswith(("/Applications/", "/System/"))
            or any("/System/Library/Frameworks" in str(a) for a in argv[1:]))


@pytest.fixture(autouse=True)
def _no_mac_tools(monkeypatch):
    no_mac_tools(monkeypatch)


def no_mac_tools(monkeypatch):   # also used by tests/ui/live/yserve.py, which runs outside pytest
    """On a Mac the tests behave as if macOS's own tools weren't there (the same as anywhere else): no System
    Settings windows, no Touch ID or privacy prompts, nothing opened, read or changed on the real Mac."""
    import asyncio
    import shutil
    import subprocess
    real_init, real_which, real_exec = subprocess.Popen.__init__, shutil.which, asyncio.create_subprocess_exec

    def init(self, args, *a, **k):
        if _mac_only(args):
            first = __import__("os").path.basename(str((list(args) if isinstance(args, (list, tuple)) else str(args).split())[0]))
            if first in QUIET:                             # opening a window, a sound: it "works" and does nothing
                return real_init(self, ["true"], *a, **{x: v for x, v in k.items() if x != "shell"})
            raise FileNotFoundError(2, "No such file or directory (macOS tool, not used in tests)", str(args))
        return real_init(self, args, *a, **k)

    async def cexec(prog, *a, **k):
        if _mac_only([prog, *a]):
            raise FileNotFoundError(2, "No such file or directory (macOS tool, not used in tests)", str(prog))
        return await real_exec(prog, *a, **k)
    monkeypatch.setattr(subprocess.Popen, "__init__", init)
    monkeypatch.setattr(shutil, "which", lambda cmd, *a, **k: None if __import__("os").path.basename(str(cmd)) in MAC_TOOLS else real_which(cmd, *a, **k))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", cexec)


@pytest.fixture(autouse=True)
def _plain_run(monkeypatch):
    """Inside Yolkee's own sandboxed test run on the Mac, the tests still behave as anywhere else."""
    monkeypatch.delenv("YOLKEE_DEV_INSIDE", raising=False)
    from yolkee import runners
    monkeypatch.setattr(runners, "setting_sources", lambda binary: [])   # never asks a real Claude Code


@pytest.fixture(autouse=True)
def _no_real_keychain(monkeypatch):
    no_real_keychain(monkeypatch)


def no_real_keychain(monkeypatch):
    """Tests never touch the Mac's real Keychain (on a Mac they would: dialogs, and test secrets in your login
    keychain). Each test gets an empty, in-memory one."""
    from yolkee import keychain
    box: dict = {}
    monkeypatch.setattr(keychain, "set", lambda service, account, value, label="": box.__setitem__((service, account), value))
    monkeypatch.setattr(keychain, "_get", lambda service, account: box.get((service, account), ""))
    monkeypatch.setattr(keychain, "_sec", lambda: (None, None))
    from yolkee import config
    monkeypatch.setattr(config, "_keychain", lambda service: None)
    monkeypatch.setattr(keychain, "delete", lambda service, account: box.pop((service, account), None))
    monkeypatch.setattr(keychain, "delete_service", lambda service: len([box.pop(k) for k in list(box) if k[0] == service]))
    monkeypatch.setattr(keychain, "_run_sec", lambda *a, **k: __import__("subprocess").CompletedProcess(a, 1, "", ""))


@pytest.fixture(autouse=True)
def _isolated_switches(tmp_path, monkeypatch):
    """Each test gets its own switches.json, with Mail already turned on (as after the user flips it once)."""
    from yolkee import switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setitem(switches.DEFAULTS, "mail", True)


def pytest_configure(config):
    """Failure reasons in full in the one-line summary (Developer mode logs them, so they can be fixed)."""
    tr = config.pluginmanager.get_plugin("terminalreporter")
    try:
        tr._tw.fullwidth = 320
    except Exception:
        pass
