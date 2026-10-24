"""What Yolkee did by itself, in one place: each line says what happened and, when it can be put back, how.

Anything that acts without asking writes here (the calendar keeping itself, an item marked done from a chat, a
plugin's routine). The Activity page shows the last two weeks, newest first, with Undo where it applies.

What may happen without asking is yours to decide (TRUST below, switches in Settings). Sending, buying, paying and
deleting your things are never on that list: they always ask.
"""
from __future__ import annotations

import json
import secrets
import time
from pathlib import Path

from . import switches

# what Yolkee may do quietly, each one a switch you can turn off (all start on: they're safe and can be undone)
TRUST = [
    ("auto_cal_add", "Add confirmed bookings to my calendar", "Flights, reservations and appointments from email"),
    ("auto_cal_dedupe", "Remove duplicate events", "When the same event shows up twice"),
    ("auto_cal_links", "Add missing meeting links", "From the invitation email"),
    ("auto_world", "Mark things done when I say so", "\"I picked up the package\" updates everywhere"),
    ("night_tidy", "Tidy my memory overnight", "Merges repeats and lets go of old guesses"),
]
ALWAYS_ASK = "Sending, buying, paying and deleting always ask you first."


def allowed(key: str) -> bool:
    return bool(switches.get(key))


def trust() -> list[dict]:
    return [{"key": k, "label": l, "sub": s, "on": allowed(k)} for k, l, s in TRUST]


def set_trust(key: str, on: bool) -> None:
    if key not in {k for k, _, _ in TRUST}:
        raise ValueError("Unknown setting.")
    switches.put(key, bool(on))


def _file() -> Path:
    return switches.home() / "activity.json"


def _all() -> list[dict]:
    try:
        v = json.loads(_file().read_text())
        return v if isinstance(v, list) else []
    except (OSError, ValueError):
        return []


def _save(items: list[dict]) -> None:
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(items[:300]))


def add(kind: str, text: str, area: str = "", undo: dict | None = None) -> str:
    uid = secrets.token_hex(5)
    _save([{"id": uid, "kind": kind, "text": " ".join(str(text).split())[:200], "area": area, "undo": undo or None,
            "at": time.time()}] + _all())
    return uid


def recent(days: int = 14) -> list[dict]:
    cut = time.time() - days * 86400
    return [{k: x.get(k) for k in ("id", "kind", "text", "area", "at", "undone")} | {"can_undo": bool(x.get("undo")) and not x.get("undone")}
            for x in _all() if x.get("at", 0) > cut]


def undo(uid: str) -> str:
    items = _all()
    x = next((i for i in items if i.get("id") == uid), None)
    if not x or not x.get("undo") or x.get("undone"):
        raise ValueError("That can't be undone anymore.")
    u = x["undo"]
    if u.get("type") == "calendar":
        from . import cal_tidy
        cal_tidy.undo_uid(u["uid"])
    elif u.get("type") == "memory":
        from .identity import Identity
        Identity(switches.home()).untidy(u.get("removed") or [], u.get("added") or [])
    elif u.get("type") == "package":
        from . import packages
        packages.restore(u["id"], u.get("prev", ""))
    else:
        raise ValueError("That can't be undone anymore.")
    x["undone"] = True
    _save(items)
    return "Undone."
