"""Private info (passport number, date of birth, frequent-flyer numbers…), kept in the macOS Keychain.

A vault: the AI only sees the *names* of what you saved ("Passport number: saved"). To use a value it
must ask with `use_private_info`; you get a card on your phone (Face ID if you turned it on) and the value is
handed over once, for that task only. Values are scrubbed from Yolkee's own logs and replies.
Never for passwords or card numbers: Yolkee won't store those.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
from datetime import date
from pathlib import Path

from . import keychain

SERVICE = "yolkee-vault"
SUGGESTED = ["Date of birth", "Passport number", "Passport expiry", "Known Traveler Number", "Frequent flyer number",
             "Driver's license", "Student ID"]
BLOCKED = re.compile(r"password|passcode|\bpin\b|card number|credit card|cvv|cvc|security code|ssn|social security",
                     re.I)
_lock = threading.Lock()


def _home() -> Path:
    return Path(os.environ.get("YOLKEE_HOME") or os.environ.get("WORK_ROOT") or str(Path.home() / "Yolkee")).expanduser()


def _index() -> Path:
    return _home() / "identity" / "vault.json"


def _mac() -> bool:
    return bool(shutil.which("security")) and os.uname().sysname == "Darwin"


def _fallback() -> Path:          # only off macOS (tests): a private file
    return _home() / "identity" / ".vault-values.json"


def items() -> list[dict]:
    try:
        return json.loads(_index().read_text())
    except (OSError, ValueError):
        return []


def _save(rows: list[dict]) -> None:
    p = _index()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, indent=1))
    os.chmod(p, 0o600)


def _slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:40] or "item"


def hint(value: str) -> str:
    v = value.strip()
    return "•••• " + v[-2:] if len(v) > 4 else "••••"


def put(label: str, value: str) -> dict:
    label, value = label.strip()[:60], value.strip()
    if not label or not value:
        raise ValueError("Add a name and a value.")
    if BLOCKED.search(label):
        raise ValueError("Yolkee doesn't store passwords, PINs or card numbers. Approve those yourself when paying.")
    if len(value) > 500:
        raise ValueError("That's too long.")
    key = _slug(label)
    with _lock:
        if _mac():
            keychain.set(SERVICE, key, value, f"Yolkee: {label}")
        else:
            f = _fallback()
            f.parent.mkdir(parents=True, exist_ok=True)
            try:
                data = json.loads(f.read_text())
            except (OSError, ValueError):
                data = {}
            data[key] = value
            f.write_text(json.dumps(data))
            os.chmod(f, 0o600)
        rows = [r for r in items() if r["key"] != key]
        rows.append({"key": key, "label": label, "hint": hint(value), "added": date.today().isoformat()})
        _save(rows)
    return {"key": key, "label": label}


def get(key: str) -> str:
    if _mac():
        return keychain.get(SERVICE, key)
    try:
        return json.loads(_fallback().read_text()).get(key, "")
    except (OSError, ValueError):
        return ""


def remove(key: str) -> None:
    with _lock:
        if _mac():
            keychain.delete(SERVICE, key)
        else:
            try:
                data = json.loads(_fallback().read_text())
                data.pop(key, None)
                _fallback().write_text(json.dumps(data))
            except (OSError, ValueError):
                pass
        _save([r for r in items() if r["key"] != key])


def find(name: str) -> dict | None:
    """Match what the AI asked for ("passport", "Passport number") to a saved item."""
    n = _slug(name)
    rows = items()
    for r in rows:
        if r["key"] == n:
            return r
    for r in rows:
        if n and (n in r["key"] or r["key"] in n):
            return r
    return None


def scrub(text: str) -> str:
    """Hide saved values if they ever show up in a reply or a log line."""
    if not text:
        return text
    for r in items():
        v = get(r["key"])
        if v and len(v) >= 4 and v in text:
            text = text.replace(v, f"[{r['label']}]")
    return text


def prompt_block() -> str:
    rows = items()
    if not rows:
        return ""
    names = ", ".join(r["label"] for r in rows)
    return ("PRIVATE INFO (saved, hidden from you): " + names + ". When a task truly needs one (for example a booking "
            "form), call `use_private_info` with its name and the reason; the user approves on their phone. Use it only "
            "for that step, never repeat it in your reply, never save it to Memory, and never share it with anyone "
            "the user didn't approve.")
