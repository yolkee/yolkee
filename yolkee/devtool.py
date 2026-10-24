"""yolkee-dev: the one command the developer AI uses in Developer mode (devmode.py).

    yolkee-dev test [pytest args]   run Yolkee's tests (default: -q -x tests)
    yolkee-dev ui <name>            run one UI test (tests/ui/<name>.js), if jsdom is installed
    yolkee-dev check                compile-check the Python files that changed
    yolkee-dev status               what changed so far
    yolkee-dev diff [file]          the changes, line by line
    yolkee-dev log                  the last saved changes
    yolkee-dev save "message"       copy the app page to the iPhone shell, then git add -A && git commit

Always in the source folder you chose, never anywhere else. Tests run code the AI wrote, so on macOS they run inside the
Mac's own sandbox: no reading or writing your Yolkee data, Mail, Messages, keychains or Chrome profile, and no internet
(only this Mac itself, for the tests' own little servers).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import devmode


_HARD = ("(deny lsopen)(deny appleevent-send)"                       # no opening apps (Terminal…) or scripting other apps
         '(deny mach-lookup (global-name "com.apple.coreservices.appleevents") (global-name "com.apple.pasteboard.1")'
         ' (global-name "com.apple.coreservices.launchservicesd"))'
         '(deny process-exec (literal "/usr/bin/osascript") (literal "/usr/bin/open") (literal "/usr/bin/ssh")'
         ' (literal "/usr/bin/curl") (literal "/usr/bin/nc") (literal "/usr/bin/pbcopy") (literal "/usr/bin/pbpaste")'
         ' (literal "/bin/launchctl") (literal "/usr/bin/nohup") (literal "/usr/sbin/scutil") (literal "/usr/bin/dig")'
         ' (literal "/usr/bin/nslookup") (literal "/usr/bin/host"))')
_SOCK = ('(deny network-outbound (remote unix-socket (path-regex #"^/")))'   # no local sockets (SSH agent, Tailscale…),
         '(deny mach-lookup (global-name "com.apple.dnssd.service") (global-name "com.apple.mDNSResponder"))')   # no DNS
_CHECKED: dict = {}


def _base() -> str:
    home = str(Path.home())
    try:
        from . import switches
        mine = [str(Path(switches.home()).resolve())]        # wherever your Yolkee data really is
    except Exception:
        mine = []
    private = mine + [f"{home}/Yolkee", f"{home}/Library/Mail", f"{home}/Library/Messages", f"{home}/Library/Keychains",
               f"{home}/Library/Cookies", f"{home}/Library/Application Support", f"{home}/Library/Safari",
               f"{home}/Library/Calendars", f"{home}/Library/Containers", f"{home}/Library/Group Containers",
               f"{home}/Pictures", f"{home}/.ssh", f"{home}/.claude", f"{home}/.codex", f"{home}/.config",
               f"{home}/.aws", f"{home}/.gnupg", f"{home}/.netrc", f"{home}/.zsh_history", f"{home}/.bash_history",
               f"{home}/.zsh_sessions", f"{home}/.bash_sessions", f"{home}/.python_history", f"{home}/.node_repl_history",
               f"{home}/.lesshst", f"{home}/.viminfo", f"{home}/.git-credentials", f"{home}/.npmrc", f"{home}/.pypirc",
               f"{home}/.docker", f"{home}/.kube", f"{home}/.azure", f"{home}/.gcloud", f"{home}/.terraform.d",
               f"{home}/Library/Mobile Documents", f"{home}/Library/Accounts",
               f"{home}/Library/HTTPStorages", f"{home}/Library/Cookies", f"{home}/Library/Preferences/com.apple.security",
               f"{home}/Documents", f"{home}/Desktop", f"{home}/Downloads"]
    deny = " ".join(f'(subpath "{p}")' for p in private)
    runtime = f"{home}/Library/Application Support/Yolkee/runtime"   # the Python the tests run with
    return ("(version 1)(allow default)"
            "(deny file-write*)"
            '(allow file-write* (subpath "/private/var/folders") (subpath "/private/tmp") (subpath "/dev"))'
            f"(deny file-read* file-write* {deny})"
            f'(deny file-read* (subpath "{home}"))'          # nothing of your home folder at all (shell files, keys…)
            f'(allow file-read* (literal "{home}") (subpath "{runtime}"))'
            '(deny network-outbound (remote ip "*:*"))'
            '(allow network-outbound (remote ip "localhost:*"))')


def _sandboxed() -> bool:
    """Already inside macOS's sandbox (Yolkee's own test run): a folder every Mac has can't be listed from in here."""
    if sys.platform != "darwin":
        return False
    try:
        import pwd
        real = Path(pwd.getpwuid(os.getuid()).pw_dir)        # the real home, even when HOME points elsewhere
        os.listdir(real / "Library" / "Keychains")
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _works(p: str) -> bool:
    try:
        return subprocess.run(["/usr/bin/sandbox-exec", "-p", p, "/usr/bin/true"], capture_output=True,
                              timeout=20).returncode == 0
    except Exception:
        return False


def _profile() -> str:
    """The Mac's sandbox for code the developer AI wrote: it may write only to temporary folders (never the app, your
    LaunchAgents or the real repo), can't read your private folders or keys, can't reach the internet or local
    sockets, and can't open other apps or script them (no Terminal, no Mail through AppleScript).
    The strictest form this Mac's sandbox understands is used (checked once)."""
    base = _base()
    if sys.platform != "darwin" or not Path("/usr/bin/sandbox-exec").exists():
        return base + _HARD + _SOCK
    if _sandboxed():                                   # can't start a sandbox inside one: just the text
        return base + _HARD + _SOCK
    if base not in _CHECKED:
        _CHECKED[base] = next((p for p in (base + _HARD + _SOCK, base + _HARD) if _works(p)), base)
    return _CHECKED[base]


def _run(cmd: list[str], src: Path, sandbox: bool = True, quiet: bool = False) -> int:
    """Run inside the sandbox, on a copy of the source in a plain temporary folder (the sandbox, and macOS itself,
    keep Desktop/Documents/Downloads closed; and nothing the run writes lands in your source folder)."""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="yolkee-dev-run-"))
    try:
        work = src
        if sandbox and sys.platform == "darwin" and not _sandboxed():     # (inside the sandbox already: run as is)
            if not Path("/usr/bin/sandbox-exec").exists():       # never run the AI's code without the sandbox
                print("Can't run this safely: the Mac's sandbox (sandbox-exec) is missing.")
                return 3
            work = tmp / "src"
            shutil.copytree(src, work, symlinks=True, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "*.pyc", ".pytest_cache", "node_modules", ".yolkee-dev", "dist", "build"))
            cmd = ["/usr/bin/sandbox-exec", "-p", _profile(), *cmd]
        env = dict(os.environ)
        env["PYTHONPATH"] = str(work) + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONPYCACHEPREFIX"] = str(tmp / "pycache")              # compiled files go to the temporary folder
        env["YOLKEE_HOME"] = str(tmp / "home")                          # never your real ~/Yolkee
        out = subprocess.DEVNULL if quiet else None
        return subprocess.call(cmd, cwd=str(work), env=env, stdout=out, stderr=out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _make_page(src: Path) -> str:
    """index.html is made from yolkee/static/page/ (page.py). A hand edit to index.html itself would be lost, so it
    stops here and says where the change belongs. '' when the page is ready."""
    from . import page
    parts = src / "yolkee" / "static" / "page" / "page.html"
    shipped = src / "yolkee" / "static" / "index.html"
    if not parts.is_file():                             # an older source folder: one file, copied to the iPhone shell
        ios = src / "ios" / "Yolkee" / "Web" / "index.html"
        if ios.parent.is_dir() and shipped.is_file():
            shutil.copy2(shipped, ios)
        return ""
    if not page.stale(src):
        return ""
    try:
        saved = devmode.git("show", "HEAD:yolkee/static/index.html", cwd=src)
    except Exception:
        saved = None
    if shipped.is_file() and saved is not None and shipped.read_text(encoding="utf-8").rstrip("\n") != saved.rstrip("\n"):
        return ("yolkee/static/index.html was edited directly, but it's made from yolkee/static/page/ (page.html, "
                "style.css and the .js files). Make the same change there, put index.html back with "
                "`git checkout yolkee/static/index.html`, and try again.")
    page.write(src)
    return ""


def main(argv: list[str]) -> int:
    if not _sandboxed():                               # only Yolkee's own sandboxed run may say it's inside
        os.environ.pop("YOLKEE_DEV_INSIDE", None)
    if sys.platform == "darwin":
        os.environ.pop("YOLKEE_DEV_FAKE_SANDBOX", None)
    if argv[:1] == ["--repo"]:                         # the folder comes in the command itself (yolkee-dev)
        os.environ["YOLKEE_DEV_REPO"] = argv[1] if len(argv) > 1 else ""
        argv = argv[2:]
    want = os.environ.get("YOLKEE_DEV_REPO", "")
    src = devmode.repo()
    if not src:
        why = devmode.looks_like_source(Path(want)) if want else ""
        print(f"Can't use {want}: {why}" if want else
              "Developer mode has no source folder. Choose it on the Mac: Profile → Developer.")
        return 2
    os.chdir(src)
    what, args = (argv[0] if argv else "help"), argv[1:]
    if what == "test":
        if args:                                         # one test or a few: just run them
            return _run([devmode.python(), "-m", "pytest", "-q", *args], src)
        base = "HEAD" if devmode.unsaved(src) else "HEAD~1"      # the version before this change
        ok, summary = devmode.safe_tests(src, base)
        print(("Tests OK. " if ok else "Tests failed. ") + summary)
        return 0 if ok else 1
    if what == "ui":
        if not args:
            print("Which one? yolkee-dev ui <name>  (tests/ui/<name>.js)")
            return 2
        name = Path(args[0]).name.removesuffix(".js")
        node = shutil.which("node")
        has_jsdom = node and _run([node, "-e", "require('jsdom')"], src, quiet=True) == 0   # asked inside the sandbox too
        if not has_jsdom:
            print("Skipped: UI tests need Node.js with jsdom on this Mac. That's fine: the Python tests are enough to save.")
            return 0
        err = _make_page(src)
        if err:
            print(err)
            return 1
        return _run([node, f"tests/ui/{name}.js", "yolkee/static/index.html"], src)
    if what == "check":
        changed = [ln[3:].strip() for ln in devmode.git("status", "--porcelain", cwd=src).splitlines()]
        py = [f for f in changed if f.endswith(".py") and (src / f).exists()]
        return _run([devmode.python(), "-m", "py_compile", *py], src) if py else 0
    if what == "status":
        print(devmode.git("status", "--short", cwd=src) or "Nothing changed yet.")
        try:
            print(devmode.git("diff", "--stat", cwd=src))
        except RuntimeError:
            pass
        return 0
    if what == "diff":
        f = [a for a in args[:1] if not a.startswith("-") and ".." not in a]   # a file in this folder, nothing else
        print(devmode.git("diff", "--no-ext-diff", "--", *f, cwd=src)[:60000] or "No changes.")
        return 0
    if what == "log":
        print(devmode.git("log", "-15", "--format=%h %ad %s", "--date=short", cwd=src))
        return 0
    if what == "save":
        msg = " ".join(args).strip() or "Developer mode change"
        err = _make_page(src)                           # the page (and the iPhone shell's copy) from its parts
        if err:
            print(err)
            return 1
        if not devmode.unsaved(src):
            print("Nothing to save.")
            return 0
        devmode.git("add", "-A", cwd=src)
        try:
            devmode.git("commit", "-q", "-m", msg[:300], cwd=src)
        except RuntimeError as e:                       # git doesn't know who you are yet: commit as Yolkee
            if "identity" not in str(e).lower() and "user.email" not in str(e):
                raise
            devmode.git("-c", "user.name=Yolkee Developer", "-c", "user.email=dev@yolkee.local",
                        "commit", "-q", "-m", msg[:300], cwd=src)
        print("Saved: " + devmode.git("log", "-1", "--format=%h %s", cwd=src))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
