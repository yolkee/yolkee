"""One-click setup actions behind the Setup page buttons, so nobody has to type Terminal commands.

Each action runs as a background job; the page polls its status and shows the latest output line.
"""
from __future__ import annotations

import asyncio
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

from . import runners, setup_check, voice
from .config import Config

LOCAL_BIN = Path.home() / ".local/bin"
TAILSCALE_WEB = "https://tailscale.com/download/mac"
SETTINGS_URLS = {
    "battery": ["x-apple.systempreferences:com.apple.Battery-Settings.extension",
                "x-apple.systempreferences:com.apple.preference.battery"],
    "automation": ["x-apple.systempreferences:com.apple.preference.security?Privacy_Automation"],
}
ALLOWED_OPEN = ("https://login.tailscale.com/",)
# Which Settings row a job belongs to, so every device shows the same progress.
ITEM = {"install_claude": "claude", "login_claude": "claude", "login_claude_terminal": "claude",
        "install_codex": "codex", "login_codex": "codex", "tailscale_store": "tailscale", "tailscale_open": "tailscale",
        "tailscale_up": "tailscale", "serve_on": "tailscale", "install_voice": "voice", "install_natural": "natvoice", "autostart": "autostart",
        "settings": "power", "allow_all": "perms", "update": "update", "install_browser": "browser", "local_ai": "ollama"}
MAC_ONLY = {"tailscale_store", "tailscale_open", "settings", "login_claude_terminal"}
URL_RE = re.compile(r"https://[^\s\x1b\"'<>]+")
DEVICE_CODE_RE = re.compile(r"\b([A-Z0-9]{4}-[A-Z0-9]{4,5})\b")


class Job:
    def __init__(self, action: str):
        self.id = uuid.uuid4().hex[:12]
        self.action = action
        self.status = "running"      # running / done / failed / waiting (needs the user to do something)
        self.lines: list[str] = []
        self.message = ""
        self.link = ""               # a URL the user must open (e.g. enable Tailscale Serve, or a sign-in page)
        self.link_label = ""
        self.fix = ""                # a page that fixes why sign-in can't work yet
        self.code = ""               # a one-time code to type on the sign-in page (device sign-in)
        self.ask = ""                # when set, the page shows a box for the user to paste something back
        self.here = False            # started from the Mac itself (not the phone)
        self.mac_only = False        # needs someone at the Mac (App Store, System Settings, macOS prompts)
        self.started = time.time()
        self._input: asyncio.Queue[str] = asyncio.Queue()

    def log(self, line: str) -> None:
        line = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", line).strip()
        if line:
            self.lines = (self.lines + [line])[-40:]

    def to_dict(self) -> dict:
        return {"id": self.id, "action": self.action, "item": ITEM.get(self.action, ""), "status": self.status,
                "message": self.message, "link": self.link, "link_label": self.link_label, "code": self.code, "fix": self.fix,
                "ask": self.ask, "mac_only": self.mac_only, "started": self.started,
                "last": self.lines[-1] if self.lines else "", "lines": self.lines[-8:]}


class Actions:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.jobs: dict[str, Job] = {}

    def get(self, jid: str) -> Job | None:
        return self.jobs.get(jid)

    def active(self) -> list[Job]:
        """Jobs still in progress, or finished in the last minute: shown on every device."""
        now = time.time()
        return [j for j in self.jobs.values() if j.status == "running" or now - j.started < 60
                or (j.status == "waiting" and now - j.started < 900)]

    def give(self, jid: str, text: str) -> bool:
        job = self.jobs.get(jid)
        if not job or not job.ask:
            return False
        job._input.put_nowait(text)
        return True

    def start(self, action: str, arg: str = "", here: bool = True) -> Job:
        fn = getattr(self, f"do_{action}", None)
        if not fn:
            raise ValueError("Unknown action")
        # one sign-in/install per row at a time: a second tap (from any device) joins the running one
        item = ITEM.get(action)
        for j in self.jobs.values():
            if item and ITEM.get(j.action) == item and j.status in ("running", "waiting") and j.action == action:
                return j
        job = Job(action)
        job.here = here
        job.mac_only = action in MAC_ONLY
        self.jobs[job.id] = job
        asyncio.get_running_loop().create_task(self._run(job, fn, arg))
        return job

    async def _run(self, job: Job, fn, arg: str) -> None:
        try:
            await fn(job, arg)
            if job.status == "running":
                job.status = "done"
        except Exception as e:
            job.status, job.message = "failed", str(e) or e.__class__.__name__

    async def _sh(self, job: Job, cmd: list[str], timeout: int = 600, watch=None) -> int:
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                                                    stdin=asyncio.subprocess.DEVNULL, env=runners.clean_env())

        async def pump():
            async for raw in proc.stdout:
                line = raw.decode("utf-8", "replace")
                job.log(line)
                if watch:
                    watch(line)
        try:
            await asyncio.wait_for(pump(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            raise RuntimeError("Timed out")
        return await proc.wait()

    @staticmethod
    def _open(target: str, app: str | None = None) -> None:
        subprocess.Popen(["open", "-a", app, target] if app else ["open", target])

    # ------------------------------------------------------------------ Claude Code
    async def do_install_claude(self, job: Job, _):
        job.message = "Installing…"
        code = await self._sh(job, ["bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"])
        if code != 0:
            raise RuntimeError("The installer didn't finish. Check your internet connection and try again.")
        if (LOCAL_BIN / "claude").exists():
            self.cfg.claude_bin = str(LOCAL_BIN / "claude")
        job.message = "Installed."

    async def _pty(self, job: Job, cmd: list[str], on_text, timeout: int = 900, env_extra: dict | None = None) -> int:
        """Run an interactive sign-in in a pseudo-terminal so it can be finished from any device:
        we read the sign-in link it prints and type back what the user pastes."""
        import fcntl
        import pty
        import struct
        import termios
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 1000, 0, 0))   # wide, so links don't wrap
        env = {**runners.clean_env(), "TERM": "xterm-256color", "COLUMNS": "1000", **(env_extra or {})}
        proc = await asyncio.create_subprocess_exec(*cmd, stdin=slave, stdout=slave, stderr=slave, env=env,
                                                    start_new_session=True)
        os.close(slave)
        loop = asyncio.get_running_loop()
        buf: list[str] = []
        got = asyncio.Event()

        def readable():
            try:
                data = os.read(master, 65536)
            except OSError:
                data = b""
            if not data:
                loop.remove_reader(master)
                got.set()
                return
            buf.append(data.decode("utf-8", "replace"))
            got.set()
        loop.add_reader(master, readable)
        seen = ""
        deadline = time.time() + timeout
        try:
            while proc.returncode is None and time.time() < deadline:
                waiters = [asyncio.ensure_future(got.wait()), asyncio.ensure_future(job._input.get()),
                           asyncio.ensure_future(proc.wait())]
                done, pending = await asyncio.wait(waiters, timeout=2, return_when=asyncio.FIRST_COMPLETED)
                for w in pending:
                    w.cancel()
                for w in done:
                    if w is waiters[1]:                      # the user pasted something on their phone or Mac
                        os.write(master, (w.result().strip() + "\r").encode())
                        job.ask = ""
                        job.message = "Checking…"
                if buf:
                    got.clear()
                    chunk = "".join(buf)
                    buf.clear()
                    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07", "", chunk)
                    seen = (seen + text)[-20000:]
                    for line in re.split(r"[\r\n]+", text):
                        job.log(line)
                    reply = on_text(seen, text)
                    if reply is not None:
                        os.write(master, reply.encode())
            if proc.returncode is None:
                proc.kill()
                raise RuntimeError("Sign-in timed out. Try again.")
            return await proc.wait()
        finally:
            try:
                loop.remove_reader(master)
            except Exception:
                pass
            os.close(master)

    async def do_login_claude(self, job: Job, _):
        """Sign in to Claude from whichever device you're holding. Claude Code prints a sign-in link; open it,
        approve, and paste the code it shows back into Yolkee. On the Mac the browser usually finishes by itself."""
        job.message = ""
        state = {"picked": False}

        def on_text(seen: str, new: str):
            low = seen.lower()
            if not state["picked"] and ("select login method" in low or "claude account with subscription" in low):
                state["picked"] = True
                return "\r"                                   # first choice: your Claude subscription
            if not job.link:
                for u in URL_RE.findall(seen):
                    if "oauth" in u or "authorize" in u:
                        job.link = u.rstrip(".,)")
                        job.link_label = "Open Claude Sign-In"
                        job.ask = "Paste the code from the sign-in page"
                        job.message = ""
            if "login successful" in low or "logged in" in low and "not logged in" not in low:
                job.ask = ""
            if "invalid" in new.lower() and "code" in new.lower():
                job.ask = "That code didn't work. Paste it again (whole thing, including after #)"
            return None
        quiet = {} if job.here else {"BROWSER": "/usr/bin/true"}   # from the phone: don't pop a tab on the Mac
        code = await self._pty(job, [self.cfg.claude_bin, "auth", "login"], on_text, env_extra=quiet)
        job.ask = ""
        if code != 0 or setup_check.claude_signed_in(self.cfg.claude_bin) == "no":
            raise RuntimeError("Sign-in didn't finish. Try again.")
        job.link = ""
        job.message = "Signed in."

    async def do_login_claude_terminal(self, job: Job, _):
        # Fallback on the Mac: Claude Code's own sign-in in a small Terminal window. No typing needed:
        # pick your Claude subscription, approve in the browser, and the window closes itself.
        claude = self.cfg.claude_bin
        script = f"clear; '{claude}' auth login || '{claude}'; exit"
        subprocess.run(["osascript", "-e", 'tell application "Terminal" to activate',
                        "-e", f'tell application "Terminal" to do script "{script}"'], check=False)
        job.status = "waiting"
        job.message = ("A sign-in window opened on your Mac. Choose your Claude subscription (not API / Console) "
                       "and approve in the browser.")

    # ------------------------------------------------------------------ Codex
    async def do_local_ai(self, job: Job, tag: str):
        """One tap: Ollama (if needed), then the model, then Yolkee uses it. Runs on the Mac; any device can watch."""
        from . import localai, providers
        tag = (tag or "").strip().lower()
        if not localai.valid_tag(tag):
            raise RuntimeError("That isn't a model name Ollama knows (for example qwen3:8b).")
        say = lambda m: setattr(job, "message", m)
        if not localai.ollama_running():
            if not (localai.ollama_app() or shutil.which("ollama")) or localai.ollama_broken():
                say("Downloading Ollama…")
                await asyncio.to_thread(localai.install_ollama, say)
            say("Starting Ollama…")
            if not await asyncio.to_thread(localai.start_ollama):
                raise RuntimeError("Ollama didn't start. Open Ollama from Applications (if your Mac asks, choose "
                                   "Open), wait until its icon shows in the menu bar, then try again.")
        await asyncio.to_thread(localai.pull, tag, say)
        providers.update("ollama", enabled=True, model=tag)
        say(f"Ready. {tag} runs on this Mac.")

    async def do_install_codex(self, job: Job, _):
        arch = "aarch64" if platform.machine() in ("arm64", "aarch64") else "x86_64"
        url = f"https://github.com/openai/codex/releases/latest/download/codex-{arch}-apple-darwin.tar.gz"
        job.message = "Installing…"
        job.log(url)
        with tempfile.TemporaryDirectory() as d:
            tgz = Path(d) / "codex.tar.gz"
            await asyncio.to_thread(urllib.request.urlretrieve, url, tgz)
            with tarfile.open(tgz) as tf:
                members = [m for m in tf.getmembers() if m.isfile()]
                if len(members) != 1:
                    raise RuntimeError("Unexpected download contents")
                member = members[0]
                member.name = "codex"
                tf.extract(member, d)
            LOCAL_BIN.mkdir(parents=True, exist_ok=True)
            dest = LOCAL_BIN / "codex"
            shutil.move(str(Path(d) / "codex"), dest)
            dest.chmod(0o755)
        subprocess.run(["xattr", "-d", "com.apple.quarantine", str(dest)], capture_output=True)
        self.cfg.codex_bin = str(dest)
        job.message = "Installed."

    async def do_login_codex(self, job: Job, _):
        """On the Mac: the normal browser sign-in. From the phone: a one-time code you enter on OpenAI's page."""
        if runners.CodexRunner(self.cfg).login_kind() == "apikey":
            await self._sh(job, [self.cfg.codex_bin, "logout"], timeout=30)
        if job.here:
            job.message = ""
            code = await self._sh(job, [self.cfg.codex_bin, "login"], timeout=600)
        else:
            code = await self._codex_device(job)
            if code == "update":                       # older Codex without phone sign-in: update, then try again
                job.message = "Updating ChatGPT sign-in…"
                await self.do_install_codex(job, "")
                job.message = ""
                code = await self._codex_device(job)
            if code == "update":
                raise RuntimeError("This version of Codex can't sign in from a phone. Sign in from your Mac instead.")
        if code != 0 or runners.CodexRunner(self.cfg).login_kind() != "chatgpt":
            raise RuntimeError(job.message if job.fix else "Sign-in didn't finish. Try again."
                               + (f" ({job.lines[-1][:140]})" if job.lines else ""))
        job.link = job.code = ""
        job.message = "Signed in."

    async def _codex_device(self, job: Job):
        """`codex login --device-auth`: read the link and one-time code it prints, then wait for you to finish.
        Gives up quickly (with the reason) instead of hanging if no code appears."""
        proc = await asyncio.create_subprocess_exec(
            self.cfg.codex_bin, "login", "--device-auth", stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT, stdin=asyncio.subprocess.DEVNULL,
            env={**runners.clean_env(), "NO_COLOR": "1", "TERM": "dumb"})
        verdict = {"v": None}

        def look(raw: str):
            line = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", raw)          # colours would hide the code
            job.log(line)
            low = line.lower()
            u = URL_RE.search(line)
            if u and not job.link and "localhost" not in u.group(0) and "oauth/authorize" not in u.group(0):
                job.link, job.link_label = u.group(0).rstrip(".,)"), "Open ChatGPT Sign-In"
            c = re.search(r"\b([A-Z0-9]{4,}-[A-Z0-9]{4,})\b", line)
            if c and not job.code:
                job.code = c.group(1)
            if "unexpected argument" in low or "unrecognized" in low or "found argument" in low:
                verdict["v"] = "update"
            elif "localhost:1455" in low or "oauth/authorize" in low or ("device" in low and (
                    "not enabled" in low or "disabled" in low or "not allowed" in low)):
                verdict["v"] = "disabled"

        async def pump():
            async for raw in proc.stdout:
                look(raw.decode("utf-8", "replace"))
                if verdict["v"]:
                    return
        reader = asyncio.ensure_future(pump())
        started = time.time()
        try:
            while True:
                if verdict["v"] or reader.done():
                    break
                if not job.code and time.time() - started > 25:
                    verdict["v"] = "nocode"
                    break
                if time.time() - started > 900:
                    verdict["v"] = "timeout"
                    break
                await asyncio.sleep(0.3)
            if verdict["v"]:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
            await proc.wait()
        finally:
            reader.cancel()
        v = verdict["v"]
        if v == "update":
            job.code = job.link = ""
            return "update"
        if v == "disabled":
            job.code = job.link = ""
            job.fix = "https://chatgpt.com/#settings/Security"
            job.message = "Turn on “Device code login” in ChatGPT → Settings → Security, then try again."
            raise RuntimeError(job.message)
        if v == "nocode":
            raise RuntimeError("ChatGPT didn't send a sign-in code. Try again in a moment."
                               + (f" ({job.lines[-1][:140]})" if job.lines else ""))
        if v == "timeout":
            raise RuntimeError("The code expired. Try again.")
        return proc.returncode

    # ------------------------------------------------------------------ Tailscale
    async def do_tailscale_store(self, job: Job, _):
        self._open(TAILSCALE_WEB)
        job.status = "waiting"
        job.message = ("Tailscale's download page opened. Install it, open it and sign in." if job.here else
                       "This one needs your Mac: Tailscale's download page opened there. Install it and sign in.")

    async def do_tailscale_open(self, job: Job, _):
        subprocess.Popen(["open", "-a", "Tailscale"])
        job.status = "waiting"
        job.message = ("Sign in from the Tailscale icon in the menu bar." if job.here else
                       "This one needs your Mac: sign in from the Tailscale icon in its menu bar.")

    async def do_tailscale_up(self, job: Job, _):
        ts = setup_check.tailscale_bin()
        if not ts:
            raise RuntimeError("Tailscale isn't installed yet.")
        subprocess.Popen(["open", "-a", "Tailscale"])
        job.message = "Connecting…"
        code = await self._sh(job, [ts, "up"], timeout=120)
        if code != 0:
            raise RuntimeError("Tailscale didn't connect. Click its menu bar icon and choose Connect. "
                               + (job.lines[-1] if job.lines else ""))
        job.message = "Connected."

    async def do_serve_on(self, job: Job, _):
        ts = setup_check.tailscale_bin()
        if not ts:
            raise RuntimeError("Tailscale isn't installed yet.")
        job.message = "Turning on…"

        def watch(line: str):
            m = re.search(r"https://login\.tailscale\.com/\S+", line)
            if m:
                job.link = m.group(0)
                job.status = "waiting"
                job.message = "Open the Tailscale page and choose Enable."
        code = await self._sh(job, [ts, "serve", "--bg", str(self.cfg.web_port)], timeout=900, watch=watch)
        if code != 0:
            raise RuntimeError("Tailscale couldn't turn on the private link.")
        job.status, job.link = "done", ""
        st = setup_check.tailscale_state(self.cfg.web_port)
        if st.get("dns"):
            self.cfg.web_url = f"https://{st['dns']}"
        job.message = "On."

    async def do_open_link(self, job: Job, url: str):
        if not url.startswith(ALLOWED_OPEN):
            raise RuntimeError("Not allowed")
        self._open(url)
        job.status = "done"

    # ------------------------------------------------------------------ Mac
    async def do_settings(self, job: Job, which: str):
        for url in SETTINGS_URLS.get(which, []):
            if subprocess.run(["open", url]).returncode == 0:
                break
        job.status = "done"

    async def do_autostart(self, job: Job, on: str):
        plist = setup_check.LAUNCH_AGENT
        if not plist.exists():
            raise RuntimeError("Start Yolkee from the Yolkee app once to set this up.")
        text = plist.read_text()
        want = "<true/>" if on == "on" else "<false/>"
        text = re.sub(r"(<key>RunAtLoad</key>\s*)<(true|false)/>", rf"\g<1>{want}", text)
        plist.write_text(text)
        job.message = ""

    # ------------------------------------------------------------------ web browser add-on
    async def do_install_browser(self, job: Job, _):
        from . import browser, switches
        if not browser.installed():
            job.message = "Installing… (about a minute)"
            voice.ADDONS.mkdir(parents=True, exist_ok=True)
            code = await self._sh(job, [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                                        "--only-binary=:all:", "--target", str(voice.ADDONS), "--upgrade", "playwright"],
                                  timeout=1200)
            if code != 0:
                raise RuntimeError("Couldn't install the web browser add-on. Check your internet connection.")
        if not os.path.exists(browser.CHROME):            # no Google Chrome: fetch a private copy of Chromium
            job.message = "Downloading a browser…"
            env = {**runners.clean_env(), "PYTHONPATH": str(voice.ADDONS)}
            p = await asyncio.create_subprocess_exec(sys.executable, "-m", "playwright", "install", "chromium", env=env,
                                                     stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            if await p.wait() != 0:
                raise RuntimeError("Couldn't download the browser. Install Google Chrome and try again.")
        switches.put("browser", True)
        job.message = ""

    # ------------------------------------------------------------------ updates
    async def do_update(self, job: Job, _):
        from . import updater
        info = await asyncio.to_thread(updater.check, True)       # you tapped Update Now: no waiting period
        if not info["available"]:
            job.message = "You're up to date."
            return
        def log(m):
            job.message = m
        await asyncio.to_thread(updater.install, info, log)
        job.message = "Restarting…"

    # ------------------------------------------------------------------ allow everything at once
    async def do_allow_all(self, job: Job, _):
        """Walk through every macOS permission Yolkee can use, one pop-up after another, so tasks never stall later."""
        from . import perms
        if not job.here:
            job.mac_only = True
        steps = [("Files on your Mac", perms.ask_folders), ("Mail", perms.ask_mail), ("Messages", perms.ask_messages), ("Notes", perms.ask_notes), ("Contacts", perms.ask_contacts), ("Calendar & Reminders", perms.ask_calendar),
                 ("Screen", perms.ask_screen)]
        for label, fn in steps:
            job.message = f"{label}: click Allow on your Mac…"
            await asyncio.to_thread(fn)
        st = await asyncio.to_thread(perms.status)
        if not st["full_disk"]:
            job.message = ("Last one: in the window that opened, turn on Yolkee under Full Disk Access "
                           "(or drag Yolkee in from the Finder window).")
            await asyncio.to_thread(perms.open_full_disk)
            for _ in range(120):                       # wait up to 2 minutes for the switch
                await asyncio.sleep(1)
                if await asyncio.to_thread(perms.full_disk):
                    break
        missing = [k for k, v in (await asyncio.to_thread(perms.status)).items() if not v and k != "files"]
        job.message = "All set." if not missing else "Done. You can allow the rest any time."

    # ------------------------------------------------------------------ natural voices (natural.py)
    async def do_install_natural(self, job: Job, _):
        from . import natural
        job.message = "Downloading natural voices… a few minutes"
        voice.ADDONS.mkdir(parents=True, exist_ok=True)
        if not natural.installed():
            code = await self._sh(job, [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                                        "--only-binary=:all:", "--target", str(voice.ADDONS), *natural.PACKAGES], timeout=1800)
            if code != 0:
                raise RuntimeError("Couldn't install natural voices. Check your internet connection and try again.")
        if not natural.zh_installed():   # Mandarin spelled out properly (one of them has no ready-made build: that's fine)
            await self._sh(job, [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-deps",
                                 "--target", str(voice.ADDONS), *natural.ZH_PACKAGES], timeout=900)
        def prog(f):
            job.message = f"Downloading the voice model… {round(f * 100)}%"
        await asyncio.to_thread(natural.download, prog)
        job.message = "Trying it out…"
        await asyncio.to_thread(natural.wav, "Hi! This is how I sound now.")
        job.message = "Natural voices are on."

    # ------------------------------------------------------------------ voice
    async def do_install_voice(self, job: Job, _):
        job.message = "Downloading… a few minutes"
        voice.ADDONS.mkdir(parents=True, exist_ok=True)
        code = await self._sh(job, [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                                    "--only-binary=:all:", "--target", str(voice.ADDONS), "--upgrade", "faster-whisper"], timeout=1800)
        if code != 0:
            raise RuntimeError("Couldn't install the voice add-on. Check your internet connection and try again.")
        job.message = "Almost done…"
        job.log("Downloading model")
        await asyncio.to_thread(voice.warm_up)
        job.message = ""
