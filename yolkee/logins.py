"""Saved website logins for Yolkee's browser, kept in the macOS Keychain (encrypted by macOS, unlocked by your Mac
login). Yolkee only keeps the site and username in plain view; the password never leaves the Keychain except to be
typed into that same website's login form. The AI never sees it. Viewing a password needs Face ID (or the Mac)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from . import keychain

SERVICE = "yolkee-logins"
_lock = threading.Lock()
TWO_PART = {"co.uk", "com.au", "co.jp", "com.cn", "com.hk", "co.kr", "com.sg", "com.tw", "co.nz", "com.br"}


def _home() -> Path:
    return Path(os.environ.get("YOLKEE_HOME") or os.environ.get("WORK_ROOT") or str(Path.home() / "Yolkee")).expanduser()


def _index() -> Path:
    return _home() / "identity" / "logins.json"


def _mac() -> bool:
    return bool(shutil.which("security")) and os.uname().sysname == "Darwin"


def site_of(url: str) -> str:
    host = (urlparse(url if "://" in url else "https://" + url).hostname or "").lower()
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_PART:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def items(site: str | None = None) -> list[dict]:
    try:
        rows = json.loads(_index().read_text())
    except (OSError, ValueError):
        rows = []
    return [r for r in rows if not site or r["site"] == site]


def _save(rows: list[dict]) -> None:
    p = _index()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, indent=1))
    os.chmod(p, 0o600)


def _id(site: str, username: str) -> str:
    return hashlib.sha256(f"{site}|{username.lower()}".encode()).hexdigest()[:16]


def put(url: str, username: str, password: str, used_for: str = "", host: str = "") -> dict:
    site = site_of(url)
    if not site:
        raise ValueError("Nothing to save.")
    username = (username or "").strip()
    lid = _id(site, username)
    with _lock:
        if not password:                      # signed in another way (Google, Apple, passkey): just the site
            known = items(site)
            if any(not r.get("nopw") for r in known) or (not username and known):
                r0 = next((r for r in known if r["id"] == lid), known[0])   # never downgrade or duplicate a real login
                return {"id": r0["id"], "site": site, "username": r0.get("username", "")}
        elif _mac():
            keychain.set(SERVICE, lid, password, f"Yolkee: {site} ({username})")
        else:
            f = _home() / "identity" / ".login-values.json"
            f.parent.mkdir(parents=True, exist_ok=True)
            try:
                data = json.loads(f.read_text())
            except (OSError, ValueError):
                data = {}
            data[lid] = password
            f.write_text(json.dumps(data))
            os.chmod(f, 0o600)
        old = next((r for r in items() if r["id"] == lid), {})
        also = list(old.get("also", []))              # Google's sign-in also lets you into YouTube, Gmail…
        uf = site_of(used_for) if used_for else ""
        if uf and uf != site and uf not in also:
            also = (also + [uf])[-6:]
        rows = [r for r in items() if r["id"] != lid]
        h = (host or old.get("host", "")).lower()
        rows.append({"id": lid, "site": site, "username": username, "added": old.get("added", int(time.time())), "used": int(time.time()),
                     **({"host": h} if h else {}), **({"also": also} if also else {}), **({} if password else {"nopw": True}),
                     **({"auto": True} if old.get("auto") and password else {})})
        _save(rows)
    return {"id": lid, "site": site, "username": username}


def password(lid: str) -> str:
    if _mac():
        return keychain.get(SERVICE, lid)
    try:
        return json.loads((_home() / "identity" / ".login-values.json").read_text()).get(lid, "")
    except (OSError, ValueError):
        return ""


def get(lid: str) -> dict | None:
    return next((r for r in items() if r["id"] == lid), None)


def set_auto(lid: str, on: bool) -> bool:
    """Use this login automatically when a task reaches its site (the AI still never sees it), or ask first."""
    with _lock:
        rows = items()
        hit = False
        for r in rows:
            if r["id"] == lid:
                r["auto"] = bool(on)
                hit = True
        if hit:
            _save(rows)
    return hit


def auto_for(url: str) -> dict | None:
    """The saved login to use without asking on this page's site, if you chose that for it."""
    site = site_of(url or "")
    return next((r for r in items(site) if r.get("auto") and not r.get("nopw")), None) if site else None


def touch(lid: str) -> None:
    with _lock:
        rows = items()
        for r in rows:
            if r["id"] == lid:
                r["used"] = int(time.time())
        _save(rows)


def remove(lid: str) -> None:
    with _lock:
        if _mac():
            keychain.delete(SERVICE, lid)
        else:
            f = _home() / "identity" / ".login-values.json"
            try:
                data = json.loads(f.read_text())
                data.pop(lid, None)
                f.write_text(json.dumps(data))
            except (OSError, ValueError):
                pass
        _save([r for r in items() if r["id"] != lid])
