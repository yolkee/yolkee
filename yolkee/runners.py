"""Run a task with an AI command-line tool that is already installed and signed in on this Mac.

Supported:
  claude  Claude Code   (`claude -p ... --output-format stream-json`)   uses your Claude Pro/Max plan
  codex   OpenAI Codex  (`codex exec --json ...`)                       uses your ChatGPT Plus/Pro plan

Shared rules for every backend:
- API keys are removed from the environment before starting, so a task can only use your subscription login,
  never pay-per-use API billing.
- High-risk actions (sending email) are only possible through the approval gate (gate_mcp), which creates an
  approval card instead of acting.
- Each task runs in its own process group, so Stop ends the AI and everything it started.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Awaitable, Callable

from . import errors, secret
from .config import Config
from .identity import Identity
from .prompts import system_prompt

API_ENV_VARS = (
    "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL",
    "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
    "OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL",
)

OnEvent = Callable[[str, str], Awaitable[None]]
PKG_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class RunResult:
    ok: bool
    text: str = ""
    session_id: str | None = None
    error_code: str | None = None
    error_detail: str = ""
    denials: list[str] = field(default_factory=list)


def python_shim() -> str:
    """~/Yolkee/bin/python3 (and .python3-plain) → the Python Yolkee runs on (it has Pillow for photo edits; run_python
    starts it inside its own sandbox). ~/Yolkee/bin/boxed/python3 is what an AI's command line gets when Python is on
    (clean_env(boxed=True)): that same Python, always inside the Mac's sandbox (no network, no other programs,
    nothing of ~/Yolkee or your Library, writes only in the folder it runs in). No spaces in the path."""
    home = Path(os.environ.get("WORK_ROOT", str(Path.home() / "Yolkee"))).expanduser()
    bindir = home / "bin"
    try:
        bindir.mkdir(parents=True, exist_ok=True)
        link = bindir / ".python3-plain"
        target = os.path.realpath(sys.executable)
        exe = Path(target)
        if exe.parent.name == "MacOS" and exe.parents[1].name == "Contents":
            # Not the Yolkee app's own binary (its Keychain items trust that binary): use the plain Python it wraps.
            plain = Path(os.path.realpath(exe.parents[1] / "lib")).parent / "bin" / "python3"
            if plain.exists():
                target = os.path.realpath(plain)
        for ln in (link, bindir / "python3"):
            if not ln.exists() or ln.is_symlink() is False or os.path.realpath(ln) != target:
                if ln.is_symlink() or ln.exists():
                    ln.unlink()
                ln.symlink_to(target)
        (bindir / "boxed").mkdir(exist_ok=True)
        wrapper = bindir / "boxed" / "python3"
        text = _boxed_python(str(link), target, home)
        if wrapper.is_symlink() or not wrapper.exists() or wrapper.read_text() != text:
            if wrapper.is_symlink() or wrapper.exists():
                wrapper.unlink()
            wrapper.write_text(text)
            wrapper.chmod(0o755)
    except OSError:
        pass
    return str(bindir)


def plain_python() -> str:
    return str(Path(python_shim()) / ".python3-plain")


def _boxed_python(plain: str, real: str, home: Path) -> str:
    q = lambda p: os.path.realpath(str(p)).replace("\\", "").replace('"', "").replace("'", "")   # the sandbox sees real paths
    h = Path.home()
    secret = [home, h / "Library", h / ".ssh", h / ".aws", h / ".gnupg", h / ".config", h / ".netrc", h / ".claude",
              h / ".codex", h / ".zshrc", h / ".zprofile", h / ".bash_profile", h / ".gitconfig"]
    prof = ("(version 1)(allow default)(deny network*)(deny appleevent-send)(deny lsopen)(deny process-exec)"
            f'(allow process-exec (literal "{q(plain)}") (literal "{q(real)}"))'
            '(deny file-write*)(allow file-write* (subpath (param "WORK")) (subpath "/private/var/folders") (subpath "/private/tmp"))'
            + "".join(f'(deny file-read* (subpath "{q(p)}"))' for p in secret)
            + f'(allow file-read* (literal "{q(home)}") (subpath "{q(Path(plain).parent)}") (subpath (param "WORK")))')
    return ("#!/bin/sh\n# Python for an AI's command line: always inside the Mac's sandbox (runners.python_shim).\n"
            f"exec /usr/bin/sandbox-exec -D WORK=\"$(pwd -P)\" -p '{prof}' '{q(plain)}' \"$@\"\n")


PRIVATE_ENV = {"YOLKEE_INTERNAL", "YOLKEE_DB", "TELEGRAM_BOT_TOKEN", "BOT_TOKEN"}

# Places the AI's file tools must never read, even inside allowed folders (defence in depth).
YOLKEE_PRIVATE = ["*.db*", "identity/**", ".gate/**", "push/**", "browser/**", "cache/**", "switches.json",
                 "ai.json", ".previous/**", "uploads/**", "phone_url.txt", "health/**"]
SENSITIVE_READ = ["~/Library/Keychains/**", "~/Library/Application Support/Yolkee/**", "~/Library/Cookies/**",
                  "~/Library/Application Support/Google/**", "~/Library/Safari/**", "~/Library/Messages/**",
                  "~/Library/Mail/**", "~/.ssh/**", "~/.aws/**", "~/.gnupg/**", "~/.config/gh/**", "~/.netrc",
                  "~/.claude/**", "~/.codex/**"]


def clean_env(boxed: bool = False) -> dict[str, str]:
    """boxed: an AI that may run Python gets the sandboxed python3 first on its PATH."""
    env = {k: v for k, v in os.environ.items() if k not in API_ENV_VARS and k not in PRIVATE_ENV}
    shim = python_shim()
    extra = ([str(Path(shim) / "boxed")] if boxed else []) + [shim, "/opt/homebrew/bin", "/usr/local/bin",
                                                              str(Path.home() / ".local/bin"), str(Path.home() / ".claude/local")]
    env["PATH"] = ":".join(extra + [env.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")])
    return env


def gate_env(cfg: Config, task_id: int, backend: str = "") -> dict[str, str]:
    """The gate gets the path of a private key file, never the key itself on a command line."""
    pp = os.pathsep.join([str(PKG_ROOT)] + [p for p in sys.path if "site-packages" in p])
    kf = secret.gate_dir(cfg.work_root) / f"key-{task_id}"
    kf.write_text(secret.INTERNAL)
    os.chmod(kf, 0o600)
    return {"YOLKEE_TASK_ID": str(task_id), "YOLKEE_DB": str(cfg.db_path),
            "YOLKEE_HOME": str(cfg.work_root), "PYTHONPATH": pp,
            "YOLKEE_INTERNAL_FILE": str(kf), "YOLKEE_PORT": str(cfg.web_port),
            "YOLKEE_TAINT_FILE": str(secret.gate_dir(cfg.work_root) / f"taint-{task_id}"),
            "YOLKEE_BACKEND": backend}


# The AI's own tools (reading a file, a shell command) don't pass through the gate, so the runner marks the task:
# from then on the gate narrows links exactly as after reading mail or health (see gate_mcp.TAINT).
OWN_SAFE = ("WebSearch", "TodoWrite")


def was_tainted(cfg: Config, task_id: int) -> bool:
    return bool(task_id) and (secret.gate_dir(cfg.work_root) / f"taint-{task_id}").exists()


def mark_tainted(cfg: Config, task_id: int) -> None:
    if not task_id:
        return
    try:
        f = secret.gate_dir(cfg.work_root) / f"taint-{task_id}"
        if not f.exists():
            f.write_text("1")
    except OSError:
        pass


def cleanup_gate(cfg: Config, task_id: int) -> None:
    if not task_id:              # background passes (id 0) never get a gate, and must not remove anyone else's
        return
    for name in (f"key-{task_id}", f"task-{task_id}.json"):   # the taint mark stays: a follow-up reads it
        try:
            (secret.gate_dir(cfg.work_root) / name).unlink()
        except OSError:
            pass
    try:                                             # old marks (a month) go
        import time as _t
        for f in secret.gate_dir(cfg.work_root).glob("taint-*"):
            if _t.time() - f.stat().st_mtime > 30 * 86400:
                f.unlink()
    except OSError:
        pass


CARDS_RULES = """REPLY FORMAT (the user reads on an iPhone; everything opens in Apple's own apps):
- Lead with 1-3 short sentences. No long lists in the text.
- You're the user's agent: when the next step is clear, safe and can be undone (putting a confirmed booking on the
  calendar, saving a note, tidying, remembering), just do it and say what you did in one line. Ask only for what
  truly needs them: a choice you can't work out, or anything that sends, buys, pays or deletes.
- When the answer includes places (restaurants, cafes, hotels, shops, sights), events, people to contact, or
  links worth opening, add ONE fenced block named cards with a JSON array (max 6 items), after the text:
```cards
[{"type":"place","name":"Corner Bistro","category":"Mediterranean","address":"12 Main St, Springfield, MA 01101",
  "phone":"+1 555-0100","url":"https://example.com","rating":4.7,"price":"$$$",
  "hours":"Opens 5 PM","note":"Great vegetarian mezze","lat":42.3706,"lon":-71.0966},
 {"type":"event","title":"Dinner at Corner Bistro","start":"2026-10-17T19:00","end":"2026-10-17T21:00","location":"12 Main St, Springfield, MA"},
 {"type":"contact","name":"Sam Lee","phone":"+1 555-0100","email":"sam@example.com"},
 {"type":"link","title":"Hotel A · $279/night","url":"https://example.com","note":"Free cancellation"}]
```
- Whenever you need the user to choose or confirm (which flight, which size, yes/no, a date), don't ask an
  open question: add a choices card and they'll tap an answer. Short options (1-5 words), 2-6 of them:
  {"type":"choices","question":"Which size?","options":["Tall","Grande","Venti"]}
  Every time the user has to pick, it is a choices card: never write the options as a list in your text and
  ask them to reply. One choices card per question (several questions: one form card).
  Use "multi":true when several can be picked. If a choice is between places/flights/hotels you also listed
  as cards, keep the options short (their names). An "Other" option is added automatically.
- When you need SEVERAL answers (an order: drink, size, milk, extras; a trip: dates, travelers, budget), ask
  them ALL AT ONCE in ONE form card, never one question per message. Preselect what they usually choose
  (from memory or past orders) with "pick", so often they just tap the button. Every field fits the others (a
  coffee order has no cuisine or spice); fields you already know from memory are left out, not asked again:
  {"type":"form","title":"Iced Matcha Latte","fields":[{"label":"Size","options":["Tall","Grande","Venti"],"pick":"Grande"},
   {"label":"Milk","options":["2%","Oat","Almond"],"pick":"Oat"},{"label":"Extras","options":["Extra shot","Less ice"],"multi":true}],
   "submit":"Add to Order"}
  Their answer comes back as one message ("Size: Grande · Milk: Oat"). Then carry on without asking again.
- Use full street addresses and real phone numbers when you know them; include lat/lon only if you are sure.
- Don't add Google Maps links: addresses open in Apple Maps automatically. Times are local, ISO format.
- No "Sources", citations, footnotes or reference lists, and no raw URLs in the text, unless the user asks
  where something came from. Links the user would actually tap go in the cards block.
- A broad question about their day ("my day", "catch me up", "what's going on", "anything I should know"): answer
  like a friend talking, in 2-5 short sentences, most important first, weaving in whatever matters from email,
  texts, calendar and THE USER'S WORLD by name ("Prof. Kim wants your comments by Friday"). No mail card and no
  lists for this; at most one card, only for something to tap (an event to add, a place). Skip anything done.
- The user's email, when they ask about email itself ("my email", "today's mail", "inbox"): call mail_today, open at most 3 that look
  important with read_mail, then SUMMARIZE: 2-3 short sentences on what today's email adds up to (what needs
  them, what can wait). Then ONE mail card with only what needs them in "important" (real people, deadlines,
  bills, replies owed), at most 5, each "why" a one-line summary of what it says or asks, and everything else
  as a few groups with counts. The user taps an email to open it in Apple Mail, so never paste email text:
  {"type":"mail","important":[{"id":"1234","from":"Prof. Kim","subject":"Thesis draft","why":"Wants your comments by Friday"}],
   "other":[{"label":"Newsletters","count":12},{"label":"Promotions","count":8}]}
- Files you found: ONE files card with the tool's results (name, folder, size, date, link exactly as given):
  {"type":"files","items":[{"name":"Insurance card.pdf","folder":"~/Documents","size":"240 KB","date":"Mar 3, 2026","link":"/api/file/..."}]}
- Photos you found: ONE photos card with the tool's results as given: {"type":"photos","items":[{"thumb":"/api/file/...","full":"/api/file/...","date":"..."}]}
- NUMBERS ARE SHOWN, NOT LISTED. Whenever an answer has numbers, trends or comparisons (health, money, usage,
  scores, prices over time), draw them with these cards instead of tables, bullet lists of figures or ASCII art.
  The app renders them as polished Apple-style charts. Pick the one that fits, one idea per card, at most 3:
  key numbers  {"type":"stats","title":"Last 30 days","items":[{"label":"Steps/day","value":"8,120","change":"↑ 12%","good":true,"color":"orange"},
                {"label":"Resting HR","value":"61","unit":"bpm","change":"↓ 3","good":true,"color":"red"}]}
  a trend      {"type":"chart","title":"Resting heart rate","subtitle":"Yearly average","kind":"line","unit":"bpm","color":"red",
                "points":[{"label":"2022","value":64},{"label":"2023","value":62}],"range":[50,70]}
               (kind "bar" for totals per day/week/month/year, "line" for levels; 4-30 points; short labels;
                "range" only when there's a healthy/target band)
  a breakdown  {"type":"bars","title":"Spending by category","unit":"$","items":[{"label":"Food","value":420},{"label":"Rent","value":1800}]}
  Colors: red, orange, yellow, green, mint, teal, cyan, blue, indigo, purple, pink, gray (Apple's palette; match the
  meaning: activity orange, heart red, sleep indigo, breathing blue, body purple, money green). Values must be real
  numbers from the tools, never made up. Keep the text to what the numbers mean.
- Never write markdown tables. A short "label: value" line is fine for one or two numbers.
- The user's schedule (their week, next few days, "when am I free"): add ONE week card and the app draws
  their real calendar: {"type":"week","start":"2026-10-12","days":7}. Keep the text to an overview (busiest
  day, free time, anything to prepare); don't list every event.
- Exactly one ```cards block per reply, always a JSON array: put every card (mail, week, event, choices…) in it.
- Keep the same format whichever AI you are."""


COMPACT_RULES = """REPLY FORMAT (the user reads on an iPhone):
- Lead with 1-3 short sentences. No tables, no long lists.
- When the next step is clear, safe and can be undone, do it and say what you did in one line.
- When the user must choose or confirm, add ONE fenced block named cards with a choices card, after the text:
```cards
[{"type":"choices","question":"Which size?","options":["Tall","Grande","Venti"]}]
```
- Never write options as a list in your text. Times are local ISO. Numbers come from tools, never made up."""


def full_rules(cfg: Config, caps=None) -> str:
    """The same rules for every AI, sized to what it can read. Memory is filtered by where the model runs."""
    from . import browser_tools, switches, when
    from . import apple_tools, healthrecords, insurance, shopping, skills
    where = getattr(caps, "where", "cloud")
    if caps is not None and getattr(caps, "small", False):           # a small model: the short version
        extra = f"\n\nNOW: {when.now_line()}.\n\n" + COMPACT_RULES + "\n\n" + apple_tools.RULES
        return system_prompt([str(d) for d in cfg.allowed_dirs], Identity(cfg.work_root).prompt_block(where) + extra
                             + "\n\n" + skills.prompt_block())
    extra = (f"\n\nNOW: {when.now_line()}."
             "\n\n" + CARDS_RULES + "\n\n" + apple_tools.RULES + "\n\n" + apple_tools.GOALS_RULES + "\n\n" + healthrecords.RULES + "\n\n" + __import__("yolkee.trips", fromlist=["RULES"]).RULES + "\n\n" + insurance.RULES + "\n\n" + shopping.RULES + "\n\n" + apple_tools.APPS_RULES
             + (("\n\n" + browser_tools.RULES) if switches.get("browser") else "")
             + "\n\n" + skills.prompt_block())
    return system_prompt([str(d) for d in cfg.allowed_dirs], Identity(cfg.work_root).prompt_block(where) + extra)


def describe_tool(name: str, inp: dict) -> str:
    """Turn a tool call into one short line a person can read on a phone."""
    def s(key: str, n: int = 70) -> str:
        v = str(inp.get(key, ""))
        return v if len(v) <= n else v[: n - 1] + "…"

    short = name.split("__")[-1] if name.startswith("mcp__") else name
    table = {                                   # the AI programs' own tools; Yolkee's tools describe themselves
        "Bash": lambda: f"Run: {s('command')}",
        "shell": lambda: f"Run: {s('command')}",
        "Read": lambda: f"Read {s('file_path')}",
        "Glob": lambda: f"Look for files: {s('pattern')}",
        "Grep": lambda: f"Search inside files: {s('pattern')}",
        "WebSearch": lambda: f"Web search: {s('query')}",
        "WebFetch": lambda: f"Open page: {s('url')}",
        "Write": lambda: f"Create file: {Path(str(inp.get('file_path', ''))).name}",
        "Edit": lambda: f"Edit file: {Path(str(inp.get('file_path', ''))).name}",
        "TodoWrite": lambda: "Update plan",
    }
    if short not in table and name not in table:
        from . import toolbox
        said = toolbox.describe(short, inp)
        if said is not None:
            return said
    fn = table.get(short) or table.get(name)
    return fn() if fn else f"Use tool: {short}"


class BaseRunner:
    backend = "base"
    label = "AI"
    no_tools = False        # True for Yolkee's own background passes over private data: text in, text out, nothing else
    web_only = False        # True for the briefing: web search and reading pages, nothing of yours
    dev = False             # Developer mode: works on Yolkee's own source folder only (devmode.py)
    now = False             # True when you're waiting on it (✨ Improve): it doesn't queue behind background passes

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.proc: asyncio.subprocess.Process | None = None
        self.cancelled = False

    @property
    def bin(self) -> str:
        raise NotImplementedError

    def installed(self) -> bool:
        return bool(shutil.which(self.bin) or (os.path.isfile(self.bin) and os.access(self.bin, os.X_OK)))

    def build_cmd(self, prompt: str, workdir: Path, task_id: int, resume: str | None, images=None) -> list[str]:
        raise NotImplementedError

    async def handle(self, ev: dict, result: RunResult, on_event: OnEvent) -> bool:
        """Process one JSON event. Return True when this event is the final result."""
        raise NotImplementedError

    async def run(self, task_id: int, prompt: str, workdir: Path, on_event: OnEvent,
                  resume: str | None = None, images: list[str] | None = None) -> RunResult:
        prompt, on_event, table = shield(self, task_id, prompt, on_event)
        if task_id == 0 and not self.now:                  # a background pass: wait for the others
            async with bg_lock():
                return unshield(await self._run(task_id, prompt, workdir, on_event, resume, images), table)
        return unshield(await self._run(task_id, prompt, workdir, on_event, resume, images), table)

    async def _run(self, task_id: int, prompt: str, workdir: Path, on_event: OnEvent,
                   resume: str | None = None, images: list[str] | None = None) -> RunResult:
        self.cancelled = False
        self.task_id = task_id
        workdir.mkdir(parents=True, exist_ok=True)
        cmd = self.build_cmd(prompt, workdir, task_id, resume, images or [])
        try:
            self.proc = await asyncio.create_subprocess_exec(
                *cmd, cwd=str(workdir), env=clean_env(boxed=bool(self.cfg.allow_python) and not self.dev),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                start_new_session=True, limit=16 * 1024 * 1024)
        except (FileNotFoundError, PermissionError):
            return RunResult(False, error_code="CLI_NOT_FOUND", error_detail=self.bin)

        stderr_chunks: list[bytes] = []

        async def drain_stderr():
            while chunk := await self.proc.stderr.read(4096):
                stderr_chunks.append(chunk)

        stderr_task = asyncio.create_task(drain_stderr())
        result = RunResult(False)
        got_result = False

        async def read_stream():
            nonlocal got_result
            async for raw in self.proc.stdout:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("{"):
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                from . import usage
                usage.capture(self.backend, workdir, ev)          # token counts for the usage meter
                if await self.handle(ev, result, on_event):
                    got_result = True

        try:
            await asyncio.wait_for(read_stream(), timeout=self.cfg.task_timeout)
            await self.proc.wait()
        except asyncio.TimeoutError:
            await self.cancel()
            result.ok, result.error_code = False, "TIMEOUT"
        finally:
            await asyncio.gather(stderr_task, return_exceptions=True)

        stderr = b"".join(stderr_chunks).decode("utf-8", "replace")[-3000:]
        if result.error_code == "API_KEY_LOGIN":
            result.ok = False
        elif self.cancelled and result.error_code not in ("TIMEOUT",):
            result.ok, result.error_code = False, "CANCELLED"
        elif not got_result and not result.error_code:
            result.ok = False
            result.error_detail = stderr.strip() or f"{self.label} exited with code {self.proc.returncode}"
            result.error_code = errors.classify(result.error_detail)
        self.proc = None
        if result.error_code == "QUOTA_EXHAUSTED":
            try:
                from . import usage
                usage.hit_limit(self.backend, result.error_detail)
            except Exception:
                pass
        return result

    async def cancel(self) -> bool:
        """Ask nicely (SIGINT) first; after 5 seconds, force-stop the whole process group."""
        p = self.proc
        if not p or p.returncode is not None:
            return False
        self.cancelled = True
        try:
            pgid = os.getpgid(p.pid)
            os.killpg(pgid, signal.SIGINT)
            try:
                await asyncio.wait_for(p.wait(), timeout=5)
            except asyncio.TimeoutError:
                os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        return True


# --------------------------------------------------------------------------- Claude Code
_SS: dict = {}


def gate_tools() -> list[str]:
    """Exactly the tools the gate serves (toolbox.py): one list, so the allowlist can never drift from it."""
    from . import toolbox
    return toolbox.gate_names()


def photo_tool(cfg: Config) -> str:
    """~/Yolkee/bin/yolkee-photo: `sips` that only works on files in the folder it runs in (the task folder), so a
    photo edit can never write over a file of yours somewhere else."""
    b = Path(cfg.work_root) / "bin"
    b.mkdir(parents=True, exist_ok=True)
    f = b / "yolkee-photo"
    f.write_text("#!/bin/sh\n# Made by Yolkee: sips, for files in this folder only.\n"
                 'for a in "$@"; do case "$a" in /*|~*|*..*) echo "Use files in this folder only." >&2; exit 2;; esac; done\n'
                 'exec /usr/bin/sips "$@"\n')
    f.chmod(0o755)
    return str(f)



def setting_sources(binary: str) -> list[str]:
    """Load only your own Claude settings (~/.claude), never a .claude/settings.json inside the folder the AI
    works in (the AI could write one with hooks or wider permissions). Only if this Claude Code knows the flag."""
    import shutil
    import time as _t
    if os.environ.get("YOLKEE_DEV_INSIDE") or not shutil.which(binary):   # tests, or no Claude Code here
        return []
    got = _SS.get(binary)
    if got is None or (got is False and _t.time() - _SS.get(binary + "@", 0) > 600):   # a failed look: again in 10 min
        import subprocess
        try:
            p = subprocess.run([binary, "--help"], capture_output=True, text=True, timeout=8, env=clean_env())
            got = "--setting-sources" in (p.stdout + p.stderr)
        except Exception:
            got = False
        _SS[binary], _SS[binary + "@"] = got, _t.time()
    return ["--setting-sources", "user"] if got else []


NO_SETTINGS = ["Edit(./.claude/**)", "Write(./.claude/**)", "MultiEdit(./.claude/**)", "Edit(./**/.claude/**)",
               "Write(./**/.claude/**)", "Edit(./.mcp.json)", "Write(./.mcp.json)", "Edit(./**/CLAUDE.md)", "Write(./**/CLAUDE.md)",
               "Edit(./CLAUDE.md)", "Write(./CLAUDE.md)", "Edit(./**/CLAUDE.local.md)", "Write(./**/CLAUDE.local.md)",
               "Edit(./CLAUDE.local.md)", "Write(./CLAUDE.local.md)"]


class ClaudeRunner(BaseRunner):
    backend = "claude"
    label = "Claude Code"

    @property
    def caps(self):
        from . import models
        return models.caps_for("claude", allow_python=self.cfg.allow_python)

    DISALLOWED = ["Bash(sips:*)", "Bash(/usr/bin/sips:*)", "Bash(mdfind:*)", "Bash(mdls:*)", "Bash(rm:*)", "Bash(sudo:*)", "Bash(mv:*)", "Bash(cp:*)", "Bash(osascript:*)", "Bash(curl:*)",
                  "Bash(wget:*)", "Bash(open:*)", "Bash(security:*)", "Bash(defaults:*)", "Bash(launchctl:*)",
                  "Bash(ssh:*)", "Bash(scp:*)", "Bash(nc:*)", "Bash(python:*)", "Bash(python3:*)", "Bash(node:*)",
                  "Bash(sh:*)", "Bash(bash:*)", "Bash(zsh:*)", "Bash(sqlite3:*)", "Bash(chmod:*)", "Bash(ln:*)"]

    @property
    def bin(self) -> str:
        return self.cfg.claude_bin

    def allowed_tools(self) -> list[str]:
        # Read only the task folder and the folders the user allowed; write only the task folder; commands are a
        # short list of read-only tools plus yolkee-photo (sips inside the task folder) for photos. No shells, no Python, no `open`, no network tools.
        reads = ["Read(./**)"] + [f"Read(/{d}/**)" for d in self.cfg.allowed_dirs]
        # no WebFetch: a link the AI makes up could carry your data out. Pages open in the browser tools, which are checked.
        tools = reads + ["WebSearch", "TodoWrite", "Edit(./**)", "Write(./**)",
                 "Bash(ls:*)", "Bash(stat:*)", "Bash(du:*)",
                 "Bash(wc:*)", "Bash(file:*)", "Bash(date:*)", f"Bash({photo_tool(self.cfg)}:*)",
                 ] + [f"mcp__gate__{n}" for n in gate_tools()]
        if self.cfg.allow_python:
            tools += ["Bash(python3:*)"]
        return tools

    def sensitive(self) -> list[str]:
        home = str(self.cfg.work_root)
        from . import healthrecords
        hf = str(healthrecords.folder())               # medical documents: read only through the health tools (ask once)
        mirror = []
        try:                                           # the Mirror workbook (everything about you): never read by the AI
            from . import identity, mirror as _m
            mirror = [f"/{_m.folder(identity.Identity(self.cfg.work_root))}/**"]
        except Exception:
            pass
        return [f"/{home}/{p}" for p in YOLKEE_PRIVATE] + SENSITIVE_READ + [f"/{hf}/**"] + mirror

    def disallowed_tools(self) -> list[str]:
        sens = self.sensitive()
        deny = list(self.DISALLOWED) + ["Glob", "Grep", "WebFetch"] + NO_SETTINGS + [f"Read({p})" for p in sens] + [f"Edit({p})" for p in sens]
        if self.cfg.allow_python:            # advanced opt-in only (ALLOW_PYTHON=1)
            deny = [d for d in deny if d not in ("Bash(python:*)", "Bash(python3:*)")]
        return deny

    EXTRA_OFF = ["Skill", "SlashCommand", "BashOutput", "KillShell", "KillBash", "ExitPlanMode"]
    NO_TOOLS = ["Bash", "Read", "Edit", "MultiEdit", "Write", "WebFetch", "WebSearch", "Glob", "Grep", "LS",
                "NotebookEdit", "NotebookRead", "Task", "TodoWrite"]

    def dev_cmd(self, prompt, workdir, resume):
        """Developer mode: only the source folder (read, edit, git commit, run the tests). None of Yolkee's tools,
        none of your data, no pushing, no installing, no network tools."""
        from . import devmode
        empty = secret.gate_dir(self.cfg.work_root) / "no-tools.json"
        empty.write_text('{"mcpServers": {}}')
        dev = devmode.tool()            # tests and saving: one command, run inside the Mac's sandbox (devtool.py)
        # git only through yolkee-dev (status, diff, log, save): raw git takes paths and options that reach outside
        allow = ["Read(./**)", "Edit(./**)", "MultiEdit(./**)", "Write(./**)", "TodoWrite",
                 f"Bash({dev}:*)", "Bash(yolkee-dev:*)", "Bash(ls:*)", "Bash(wc:*)"]
        deny = ["Bash(git:*)", "Bash(curl:*)", "Bash(wget:*)", "Glob", "Grep", "LS", "WebFetch", "WebSearch",
                "Bash(pip:*)", "Bash(npm:*)", "Bash(rm -rf:*)", "Bash(sudo:*)", "Bash(open:*)", "Bash(osascript:*)",
                "Edit(./.git/**)", "Write(./.git/**)", "MultiEdit(./.git/**)", "Edit(./**/.git/**)", "Write(./**/.git/**)",
                "Edit(./node_modules/**)", "Write(./node_modules/**)", "Edit(./**/node_modules/**)", "Write(./**/node_modules/**)",
                f"Read(/{self.cfg.work_root}/**)", f"Edit(/{self.cfg.work_root}/**)"] + NO_SETTINGS + [f"Read({p})" for p in SENSITIVE_READ]
        if devmode.web():               # you turned on "Can Use the Web" at the Mac: search and read pages, nothing more
            allow += ["WebSearch", "WebFetch"]
            deny = [t for t in deny if t not in ("WebSearch", "WebFetch")]
        cmd = [self.bin, "-p", prompt, "--output-format", "stream-json", "--verbose", "--max-turns", "80",
               "--mcp-config", str(empty), "--strict-mcp-config", "--permission-mode", "default",
               "--allowedTools", *allow, "--disallowedTools", *deny, *self.EXTRA_OFF,
               "--append-system-prompt", devmode.system_rules()] + setting_sources(self.bin)
        if resume:
            cmd += ["--resume", resume]
        return cmd

    def build_cmd(self, prompt, workdir, task_id, resume, images=None):
        if self.dev:
            return self.dev_cmd(prompt, workdir, resume)
        if self.no_tools:
            empty = secret.gate_dir(self.cfg.work_root) / "no-tools.json"
            empty.write_text('{"mcpServers": {}}')
            return [self.bin, "-p", prompt, "--output-format", "stream-json", "--verbose", "--max-turns", "2",
                    "--mcp-config", str(empty), "--strict-mcp-config", "--permission-mode", "default",
                    "--disallowedTools", *self.NO_TOOLS, *self.EXTRA_OFF, *setting_sources(self.bin)] + (
                    ["--model", "haiku"] if getattr(self, "quick", False) else [])
        if self.web_only:                       # search and read the web, nothing on your Mac
            empty = workdir / ".no-mcp.json"
            empty.write_text('{"mcpServers": {}}')
            return [self.bin, "-p", prompt, "--output-format", "stream-json", "--verbose", "--max-turns", "30",
                    "--mcp-config", str(empty), "--strict-mcp-config", "--permission-mode", "default",
                    "--allowedTools", "WebSearch", "WebFetch",
                    "--disallowedTools", *[t for t in self.NO_TOOLS if t not in ("WebSearch", "WebFetch")], *self.EXTRA_OFF,
                    *setting_sources(self.bin)]
        mcp_cfg = secret.gate_dir(self.cfg.work_root) / f"task-{task_id}.json"     # outside the task folder
        mcp_cfg.write_text(json.dumps({"mcpServers": {"gate": {
            "command": sys.executable, "args": ["-m", "yolkee.gate_mcp"], "env": gate_env(self.cfg, task_id, self.backend)}}}))
        os.chmod(mcp_cfg, 0o600)
        cmd = [self.bin, "-p", prompt, "--output-format", "stream-json", "--verbose",
               "--max-turns", str(self.cfg.max_turns),
               "--mcp-config", str(mcp_cfg), "--strict-mcp-config",
               "--permission-mode", "default",
               "--allowedTools", *self.allowed_tools(),
               "--disallowedTools", *self.disallowed_tools(),
               "--append-system-prompt", full_rules(self.cfg, self.caps)] + setting_sources(self.bin)
        from . import switches
        if switches.get("fast_ai"):          # quick replies: the faster model; turn off in Settings for the most capable one
            cmd += ["--model", "sonnet"]
        for d in self.cfg.allowed_dirs:
            if d.exists():
                cmd += ["--add-dir", str(d)]
        if resume:
            cmd += ["--resume", resume]
        return cmd

    async def handle(self, ev, result, on_event):
        t = ev.get("type")
        if result.error_code == "API_KEY_LOGIN":     # stopped for a paid key: nothing after that counts
            result.ok = False
            return True
        if ev.get("session_id"):
            result.session_id = ev["session_id"]
        if t == "system" and ev.get("subtype") == "init":
            src = str(ev.get("apiKeySource") or "none")
            if src.lower() != "none":            # an API key (or a Console login) bills per use: stop before it costs anything
                result.ok, result.error_code = False, "API_KEY_LOGIN"
                result.error_detail = f"Claude Code is using an API key ({src})"
                asyncio.ensure_future(self.cancel())
                return True
            await on_event("init", f"Claude · {ev.get('model', '')}".strip(" ·"))
        elif t == "assistant":
            for block in (ev.get("message") or {}).get("content") or []:
                if block.get("type") == "tool_use":
                    nm = block.get("name", "")
                    if not nm.startswith("mcp__gate__") and nm not in OWN_SAFE:
                        mark_tainted(self.cfg, getattr(self, "task_id", 0))
                    await on_event("tool", describe_tool(nm, block.get("input") or {}))
                elif block.get("type") == "text" and block.get("text", "").strip():
                    await on_event("text", block["text"].strip())
        elif t == "result":
            subtype = ev.get("subtype", "")
            text = ev.get("result") or ""
            result.denials = [d.get("tool_name", "?") for d in (ev.get("permission_denials") or []) if isinstance(d, dict)]
            if ev.get("is_error") or subtype != "success":
                result.ok, result.error_detail = False, text or subtype
                result.error_code = errors.classify(text, subtype)
            else:
                result.ok, result.text = True, text
            return True
        return False


# --------------------------------------------------------------------------- OpenAI Codex
def _toml(v) -> str:
    """Values for `codex -c key=value` are parsed as TOML."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_toml(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(f"{k}={_toml(x)}" for k, x in v.items()) + "}"
    return json.dumps(str(v))


class CodexRunner(BaseRunner):
    backend = "codex"
    label = "Codex"

    @property
    def caps(self):
        from . import models
        return models.caps_for("codex", allow_python=self.cfg.allow_python)

    @property
    def bin(self) -> str:
        return self.cfg.codex_bin

    def login_kind(self) -> str:
        """'chatgpt', 'apikey', 'none' or 'unknown', from `codex login status`."""
        import subprocess
        try:
            p = subprocess.run([self.bin, "login", "status"], capture_output=True, text=True, timeout=15, env=clean_env())
        except (OSError, subprocess.TimeoutExpired):
            return "unknown"
        low = (p.stdout + p.stderr).lower()
        if "chatgpt" in low:
            return "chatgpt"
        if "api key" in low or "api_key" in low:
            return "apikey"
        if "not logged in" in low or p.returncode != 0:
            return "none"
        return "unknown"

    async def run(self, task_id, prompt, workdir, on_event, resume=None, images=None):
        if getattr(self, "locked", False):      # Codex's read-only sandbox can still read your files: not for a locked ask
            return RunResult(False, error_code="SIRI_LOCKED", error_detail="Codex can read files even in its read-only mode")
        # A key saved inside Codex's own login file would bill per use, and removing environment variables
        # can't prevent that. Refuse to run instead of spending money silently.
        if self.installed() and await asyncio.to_thread(self.login_kind) == "apikey":
            return RunResult(False, error_code="API_KEY_LOGIN",
                             error_detail="codex login status reports an API key login")
        return await super().run(task_id, prompt, workdir, on_event, resume, images)

    def build_cmd(self, prompt, workdir, task_id, resume, images=None):
        if self.dev:                           # Developer mode: write only in the source folder, nothing of yours
            from . import devmode
            return [self.bin, "exec", "--json", "--sandbox", "workspace-write", "-c", 'approval_policy="never"',
                    "-c", "mcp_servers={}", "-c", "sandbox_workspace_write.network_access=false",
                    "-c", f"tools.web_search={'true' if devmode.web() else 'false'}",
                    f"{devmode.system_rules()}\n\n---\n{prompt}"]
        if self.no_tools or self.web_only:     # read-only sandbox, none of your MCP servers, none of Yolkee's tools
            return [self.bin, "exec", "--json", "--skip-git-repo-check", "--sandbox", "read-only",
                    "-c", 'approval_policy="never"', "-c", "mcp_servers={}",
                    "-c", f"tools.web_search={'true' if self.web_only else 'false'}", prompt]
        rules = full_rules(self.cfg, self.caps)
        if not self.cfg.allow_python:
            rules += "\n- Do not run Python."
        rules += ("\n- Never read or search these private places: " + ", ".join(
            [str(self.cfg.work_root / p.rstrip("/*")) for p in YOLKEE_PRIVATE] + [p.rstrip("/*") for p in SENSITIVE_READ]
            + ["/" + p.strip("/").rstrip("/*") for p in ClaudeRunner.sensitive(self)[-2:]]) +
                  ". Never put anything from the user's mail, messages or files into a web search.")
        full_prompt = f"{rules}\n\n---\nTASK FROM THE USER:\n{prompt}"
        overrides = {
            "mcp_servers.gate.command": sys.executable,
            "mcp_servers.gate.args": ["-m", "yolkee.gate_mcp"],
            "mcp_servers.gate.env": gate_env(self.cfg, task_id, self.backend),
            "approval_policy": "never",              # nobody is at the keyboard; the sandbox limits what can happen
        }
        if self.cfg.codex_search:
            overrides["tools.web_search"] = True
        from . import switches
        if switches.get("fast_ai"):
            overrides["model_reasoning_effort"] = "low"
        cmd = [self.bin, "exec"]
        if not resume:                         # Codex looks at attached pictures directly; each value is followed by a flag
            for img in images or []:
                cmd += ["--image", img]
        cmd += ["--json", "--skip-git-repo-check",
               "--sandbox", "workspace-write"]       # may write only inside the task folder; no network for commands
        for k, v in overrides.items():
            cmd += ["-c", f"{k}={_toml(v)}"]
        if resume:
            cmd += ["resume", resume, prompt]
        else:
            cmd.append(full_prompt)
        return cmd

    async def handle(self, ev, result, on_event):
        t = ev.get("type", "")
        if t == "thread.started":
            result.session_id = ev.get("thread_id") or result.session_id
            await on_event("init", "ChatGPT · Codex")
        elif t in ("item.started", "item.completed"):
            item = ev.get("item") or {}
            kind = item.get("type") or item.get("item_type") or ""
            if kind in ("command_execution", "file_change", "file_read"):
                mark_tainted(self.cfg, getattr(self, "task_id", 0))
            if t == "item.started" and kind == "command_execution":
                await on_event("tool", describe_tool("shell", {"command": item.get("command", "")}))
            elif t == "item.completed":
                if kind in ("agent_message", "assistant_message"):
                    if item.get("text", "").strip():
                        result.text = item["text"].strip()
                        await on_event("text", result.text)
                elif kind == "file_change":
                    for ch in item.get("changes") or []:
                        await on_event("tool", f"Edit file: {Path(str(ch.get('path', ''))).name}")
                elif kind == "mcp_tool_call":
                    args = item.get("arguments") or {}
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {}
                    await on_event("tool", describe_tool(f"mcp__{item.get('server', '')}__{item.get('tool', '')}", args))
                elif kind == "web_search":
                    await on_event("tool", describe_tool("web_search", {"query": item.get("query", "")}))
                elif kind == "todo_list":
                    await on_event("tool", "Update plan")
                elif kind == "error" and item.get("message"):
                    await on_event("text", f"Warning: {item['message']}")
        elif t == "turn.completed":
            result.ok = True
            return True
        elif t in ("turn.failed", "error"):
            err = ev.get("error") or {}
            msg = err.get("message") if isinstance(err, dict) else str(err)
            msg = msg or ev.get("message") or "Codex reported an error"
            result.ok, result.error_detail = False, msg
            result.error_code = errors.classify(msg, "error")
            return True
        return False


# --------------------------------------------------------------------------- Apple Intelligence (on this Mac)
class AppleRunner:
    """Apple's own model, through a Shortcut on this Mac ("Yolkee AI": Use Model → output). Free, private (on the
    Mac or Apple's Private Cloud Compute), text only: good for summaries, screening and wording, not for tasks that
    need tools. Needs macOS 26 or later with Apple Intelligence turned on."""
    backend = "apple"
    label = "Apple Intelligence"
    SHORTCUT = "Yolkee AI"
    no_tools = True
    web_only = False
    now = False
    _seen = {"t": 0.0, "ok": False}

    @property
    def caps(self):
        from . import models
        return models.APPLE

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.proc = None
        self.cancelled = False

    @staticmethod
    def mac_ok() -> bool:
        import platform
        try:
            return int((platform.mac_ver()[0] or "0").split(".")[0]) >= 26
        except ValueError:
            return False

    def installed(self) -> bool:
        import time as _t
        if _t.time() - self._seen["t"] < 300:
            return self._seen["ok"]
        ok = False
        if self.mac_ok():
            try:
                from . import siri
                ok = self.SHORTCUT in siri.list_shortcuts()
            except Exception:
                ok = False
        AppleRunner._seen = {"t": _t.time(), "ok": ok}
        return ok

    async def run(self, task_id, prompt, workdir, on_event, resume=None, images=None) -> RunResult:
        if task_id == 0 and not self.now:
            async with bg_lock():
                return await self._run(task_id, prompt, workdir, on_event)
        return await self._run(task_id, prompt, workdir, on_event)

    async def _run(self, task_id, prompt, workdir, on_event) -> RunResult:
        import tempfile
        workdir.mkdir(parents=True, exist_ok=True)
        if task_id and self.web_only:                 # Face ID Lock: nothing about you
            prompt = f"Answer warmly in a few short sentences.\n\nUser: {prompt}"
        elif task_id:                                 # a chat: who you are and how to answer, briefly
            from .identity import Identity
            idt = Identity(self.cfg.work_root)
            facts = "\n".join(idt.memory_for("local", 30))
            try:                                      # the same picture of their world every AI gets
                from . import world
                facts += "".join(f"\n- Now: {i['title']} · {i['status']}" for i in world.snapshot()[:10])
            except Exception:
                pass
            prompt = (f"You are {idt.fields().get('name') or 'Yolkee'}, the user's personal agent (never name the AI model "
                      f"or company behind you). Answer in a few short "
                      f"sentences. You can't use apps or tools here.\nAbout the user:\n{facts}\n\nUser: {prompt}")
        await on_event("init", "Apple Intelligence")
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "in.txt", Path(t) / "out.txt"
            src.write_text(prompt[:60000])
            try:
                self.proc = await asyncio.create_subprocess_exec(
                    "shortcuts", "run", self.SHORTCUT, "--input-path", str(src), "--output-path", str(dst),
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                _, err = await asyncio.wait_for(self.proc.communicate(), timeout=180)
            except FileNotFoundError:
                return RunResult(False, error_code="CLI_NOT_FOUND", error_detail="shortcuts")
            except asyncio.TimeoutError:
                await self.cancel()
                return RunResult(False, error_code="TIMEOUT")
            finally:
                code = self.proc.returncode if self.proc else 1
                self.proc = None
            text = dst.read_text(errors="replace").strip() if dst.exists() else ""
        if self.cancelled:
            return RunResult(False, error_code="CANCELLED")
        if code != 0 or not text:
            return RunResult(False, error_code="APPLE_AI", error_detail=(err or b"").decode(errors="replace")[-500:])
        try:
            from . import usage
            usage.add("apple", usage.feature_of(workdir), len(prompt) // 4, len(text) // 4)
        except Exception:
            pass
        return RunResult(True, text=text)

    async def cancel(self) -> bool:
        p = self.proc
        if not p or p.returncode is not None:
            return False
        self.cancelled = True
        try:
            p.kill()
        except ProcessLookupError:
            pass
        return True


RUNNERS = {"claude": ClaudeRunner, "codex": CodexRunner, "apple": AppleRunner}
SUBSCRIPTION_LABELS = {"claude": "Claude · your plan", "codex": "ChatGPT · your plan", "apple": "Apple Intelligence · on this Mac"}


def is_known(backend: str | None) -> bool:
    from . import providers
    return bool(backend) and (backend in RUNNERS or (backend.startswith("api:") and backend[4:] in providers.PROVIDERS))


def make(cfg: Config, backend: str, db=None):
    """Create the runner for a backend id: 'claude', 'codex' or 'api:<provider>'."""
    if backend in RUNNERS:
        return RUNNERS[backend](cfg)
    from .agent import ApiRunner
    return ApiRunner(cfg, backend[4:], db)


def detected(cfg: Config) -> list[str]:
    """Every AI on this Mac or connected, in the old priority order, except ones you removed from the list."""
    from . import providers
    from . import switches
    off = set(switches.load()["ai_hidden"])
    subs = [name for name, cls in RUNNERS.items() if name not in off and cls(cfg).installed()]
    return subs + [f"api:{p}" for p in providers.configured() if f"api:{p}" not in off]


def available(cfg: Config) -> list[str]:
    """The AIs in use: the one cloud AI you picked, then the one on this Mac (whichai.py)."""
    from . import whichai
    return whichai.in_use(cfg)


def label(backend: str | None) -> str:
    from . import providers
    if not backend:
        return ""
    if backend in SUBSCRIPTION_LABELS:
        return SUBSCRIPTION_LABELS[backend]
    if backend.startswith("api:") and backend[4:] in providers.PROVIDERS:
        return providers.label(backend[4:])
    return backend


def pick_background(cfg: Config, prefer_apple: bool = True, prefer_local: bool = False) -> str | None:
    """For Yolkee's own background work (screening, briefing, prep…): only what costs nothing extra. Your plan's
    AI (Claude or ChatGPT) or Apple Intelligence on the Mac; a pay-per-use API key only if you allowed it."""
    from . import switches
    have = available(cfg)
    if prefer_local:                                   # sorting your mail: the model on this Mac, if there is one
        from . import models
        local = next((b for b in have if b.startswith("api:") and models.caps_for(b).where == "local"), None)
        if local:
            return local
    order = [cfg.default_backend] + ["claude", "codex", "apple"]
    if prefer_apple and switches.get("bg_apple") and "apple" in have:     # free and private: use it first for text-only passes
        return "apple"
    for b in order:
        if b in have and (not str(b).startswith("api:") or switches.get("bg_api")):
            return b
    if switches.get("bg_api"):
        return next((b for b in have if str(b).startswith("api:")), None)
    return None


BG = None


def bg_lock():
    """One background AI run at a time, so they never pile up on your plan or your Mac."""
    global BG
    if BG is None:
        BG = asyncio.Semaphore(1)
    return BG


def shield(runner, task_id: int, prompt: str, on_event: OnEvent) -> tuple[str, OnEvent, dict]:
    """A background pass (task 0) has no conversation, so toolbox.call's stand-ins never reach it, yet its prompt
    is often your mail. When a cloud AI will read it, its identifiers become stand-ins here; unshield() puts them
    back in the answer. Developer mode works on source code, where an address is code, not yours."""
    from . import masks
    cloud = getattr(getattr(runner, "caps", None), "where", "cloud") == "cloud"
    if task_id or getattr(runner, "dev", False) or not cloud or not masks.on():
        return prompt, on_event, {}
    hidden, table = masks.hide(prompt)
    if not table:
        return prompt, on_event, {}

    async def revealing(kind, text):                    # a live answer (✨ Improve) shows the real values too
        return await on_event(kind, masks.reveal(text, table))
    return hidden, revealing, table


def unshield(res: RunResult, table: dict) -> RunResult:
    if table and res.text:
        from . import masks
        res.text = masks.reveal(res.text, table)
    return res


def pick(cfg: Config, requested: str | None, prompt: str = "") -> str | None:
    """Choose which AI runs a task: the one asked for by name (any found on this Mac: "Use ChatGPT This Time"),
    else the cloud AI you picked, else the local one if it's the only AI. Never one you didn't pick, by itself."""
    if is_known(requested) and requested in detected(cfg):
        return requested
    have = available(cfg)
    return have[0] if have else None
