"""Start Over on This Mac: Yolkee as it was before its first setup, without a terminal.

Only from the Mac itself, after Touch ID (or the Mac's password). It takes out everything Yolkee keeps on this Mac:
the Keychain items it made (passwords, API keys, private details, cards, connections), the Yolkee folder (chats,
memory, mail index, its own Chrome profile, phones it paired with) goes to the Trash, so a mistake can still be
undone from there, and the macOS permissions given to Yolkee are reset. Then the service restarts and setup begins
again. The installed app and its downloaded runtime stay, so nothing needs downloading again except your add-ons.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
import time
from pathlib import Path

log = logging.getLogger("yolkee.startover")
BUNDLES = ("app.yolkee.mac", "app.yolkee.agent")


def services() -> list[str]:
    """Every Keychain service Yolkee writes to (and the names Yolkee had before)."""
    from . import connectors, feed, friends, logins, money, providers, vault, wallet, wearables
    out = [connectors.SERVICE, feed.KEY_SERVICE, friends.KEY_SERVICE, logins.SERVICE, money.SERVICE,
           providers.SERVICE, vault.SERVICE, wallet.SERVICE, wearables.SERVICE]
    return out + ["ollie-" + s[len("yolkee-"):] for s in out if s.startswith("yolkee-")]


def safe_folder(root: Path) -> bool:
    """Only a folder that is Yolkee's (it holds Yolkee's database): never your home folder or anything above it."""
    root = root.expanduser().resolve()
    home = Path.home().resolve()
    return root != home and root not in home.parents and (root / "yolkee.db").is_file()


def trash_name(root: Path) -> Path:
    return Path.home() / ".Trash" / f"{root.name} before Start Over {time.strftime('%Y-%m-%d %H.%M.%S')}"


def wipe(root: Path, window: Path | None = None) -> dict:
    """Do it. Returns what was done; the caller restarts the service."""
    from . import keychain
    root = root.expanduser()
    if not safe_folder(root):
        raise ValueError("That doesn't look like Yolkee's folder, so nothing was touched.")
    gone = 0
    for s in services():
        gone += keychain.delete_service(s)
    to = trash_name(root)
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(root), str(to))
    root.mkdir(parents=True, exist_ok=True)              # the service's log goes here when it comes back
    if window and window.exists():                       # the Mac window's own saved pages and sign-in
        shutil.move(str(window), str(to / "window"))
    for b in BUNDLES:
        try:
            subprocess.run(["tccutil", "reset", "All", b], capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass
    log.info("started over: %d Keychain items removed, folder moved to %s", gone, to)
    return {"keychain": gone, "trash": str(to)}
