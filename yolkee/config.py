"""Settings: .env file + environment variables + macOS Keychain (for the Telegram token)."""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    if os.environ.get("YOLKEE_NO_DOTENV") or not path.exists():   # tests: never your own settings
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        if v:  # empty values in .env never override anything
            os.environ.setdefault(k.strip(), v)


_load_env_file(ROOT / ".env")


def _keychain(service: str) -> str | None:
    """Read a secret saved with: security add-generic-password -s <service> -a yolkee -w <token>"""
    if not shutil.which("security") or os.environ.get("YOLKEE_DEV_INSIDE"):   # test runs never read your Keychain
        return None
    try:
        out = subprocess.run(["security", "find-generic-password", "-s", service, "-w"],
                             capture_output=True, text=True, timeout=5)
    except Exception:
        return None
    if out.returncode != 0:
        return None
    return out.stdout.strip() or None


def _paths(raw: str) -> list[Path]:
    return [Path(p).expanduser() for p in raw.split(":") if p.strip()]


def find_bin(name: str, env_var: str, extra: list[str]) -> str:
    """Find a CLI even when launched from launchd, where PATH is very short."""
    if os.environ.get(env_var):
        return os.environ[env_var]
    found = shutil.which(name)
    if found:
        return found
    for p in extra:
        p = os.path.expanduser(p)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return name


COMMON_BIN_DIRS = ["/opt/homebrew/bin", "/usr/local/bin", "~/.local/bin", "~/.npm-global/bin", "~/.bun/bin"]


@dataclass
class Config:
    bot_token: str
    allowed_user_id: int
    work_root: Path
    allowed_dirs: list[Path]
    claude_bin: str
    codex_bin: str
    default_backend: str           # "auto", "claude" or "codex"
    codex_search: bool
    python_bin: str
    allow_python: bool
    task_timeout: int
    max_turns: int
    db_path: Path
    mail_from: str
    whisper_bin: str | None
    whisper_model: str | None
    web_port: int = 8787
    web_url: str = ""              # the address Tailscale Serve gives you, e.g. https://macbook.tail1234.ts.net
    tailscale_login: str = ""      # optional: only this Tailscale account may open the web app


def migrate_from_ollie() -> None:
    """Yolkee used to be called Ollie. Move old data (chats, memory, history) to the new home once."""
    old, new = Path.home() / "Ollie", Path.home() / "Yolkee"
    if old.is_dir() and not new.exists() and not os.environ.get("WORK_ROOT"):
        try:
            old.rename(new)
        except OSError:
            return
    for suffix in ("", "-wal", "-shm"):
        o, n = new / f"ollie.db{suffix}", new / f"yolkee.db{suffix}"
        if o.exists() and not n.exists():
            o.rename(n)
    for f in [*(new / "identity").glob("*.md"), *(new / "Memory").glob("*.md")]:
        try:
            txt = f.read_text(encoding="utf-8")
            if "Ollie" in txt:
                f.write_text(txt.replace("Ollie", "Yolkee"), encoding="utf-8")
        except OSError:
            pass


def _drive() -> list[Path]:
    """The Google Drive app's folder, when it's installed and the Drive switch is on."""
    try:
        from . import accounts, switches
        return accounts.drive_dirs() if switches.get("drive") else []
    except Exception:
        return []


def load() -> Config:
    migrate_from_ollie()
    token = os.environ.get("TELEGRAM_BOT_TOKEN") or _keychain("yolkee-telegram") or ""
    uid = os.environ.get("TELEGRAM_ALLOWED_USER_ID", "0")
    work_root = Path(os.environ.get("WORK_ROOT", "~/Yolkee")).expanduser()
    return Config(
        bot_token=token,
        allowed_user_id=int(uid) if uid.isdigit() else 0,
        work_root=work_root,
        allowed_dirs=_paths(os.environ.get("ALLOWED_DIRS", "~/Documents:~/Desktop:~/Downloads")) + _drive(),
        claude_bin=find_bin("claude", "CLAUDE_BIN",
                            [d + "/claude" for d in COMMON_BIN_DIRS] + ["~/.claude/local/claude"]),
        codex_bin=find_bin("codex", "CODEX_BIN", [d + "/codex" for d in COMMON_BIN_DIRS]),
        default_backend=os.environ.get("DEFAULT_AI", "auto").lower(),
        codex_search=os.environ.get("CODEX_WEB_SEARCH", "1") == "1",
        python_bin=os.environ.get("TASK_PYTHON", "python3"),
        allow_python=os.environ.get("ALLOW_PYTHON", "0") == "1",      # off by default: code can't be contained
        task_timeout=int(os.environ.get("TASK_TIMEOUT_SEC", "900")),
        max_turns=int(os.environ.get("MAX_TURNS", "40")),
        db_path=Path(os.environ.get("YOLKEE_DB", str(work_root / "yolkee.db"))).expanduser(),
        mail_from=os.environ.get("MAIL_FROM", ""),
        whisper_bin=os.environ.get("WHISPER_BIN") or shutil.which("whisper-cli"),
        whisper_model=os.environ.get("WHISPER_MODEL") or None,
        web_port=int(os.environ.get("WEB_PORT", "8787")),
        web_url=os.environ.get("WEB_URL", "").rstrip("/"),
        tailscale_login=os.environ.get("TAILSCALE_LOGIN", ""),
    )
