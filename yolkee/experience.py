"""The model on this Mac gets better at this user's tasks by learning from what worked, without any training.

When the user approves a card, changes a draft, or turns a card down, Yolkee keeps one short lesson here: the kind
of request, what was proposed, and what the user did with it. When a stronger AI gets a request right, the steps it
took (which tools, in order; never what they returned) are kept the same way (practice.py). Before a model on this Mac answers, the few lessons
most like the new request are shown to it as examples ("last time a request like this, the user approved this";
"the user changed 'Hi Dana' to 'Hey Dana'"). Small models follow examples well, so the same small model does
better every week.

Kept only on this Mac (~/Yolkee/experience.jsonl), shown only to models on this Mac, never to a cloud model.
Identifiers (email addresses, phone numbers, card numbers) are removed before a lesson is kept. The user can see
how many there are and clear them from Memory.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

MAX = 300
SHOW = 3
_lock = threading.Lock()
_WORD = re.compile(r"[a-z0-9一-鿿]+")
_STOP = set("a an the to of for and or in on at is are be it this that my me i you your please can could would will "
            "with from about".split())


def _file() -> Path:
    from . import switches
    return switches.home() / "experience.jsonl"


def _clean(text: str, n: int = 300) -> str:
    """One line, no identifiers, short."""
    from . import masks
    t = " ".join(str(text or "").split())
    for kind, rx in masks.PATTERNS:
        t = rx.sub(f"<{kind}>", t)
    return t[:n]


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(str(text).lower()) if w not in _STOP and len(w) > 1}


def all_lessons() -> list[dict]:
    try:
        lines = _file().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def add(request: str, outcome: str, proposed: str, kind: str = "", note: str = "") -> None:
    """outcome: "approved", "edited", "declined", or "solved" (proposed: the steps a stronger AI took, practice.py).
    proposed: what the AI put on the card, in a line."""
    from . import switches
    if not switches.get("learn_examples") or not str(request or "").strip():
        return
    item = {"at": time.time(), "kind": kind, "request": _clean(request), "outcome": outcome,
            "proposed": _clean(proposed, 240), "note": _clean(note, 240)}
    with _lock:
        items = all_lessons()[-(MAX - 1):] + [item]
        f = _file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(f)


def clear() -> None:
    with _lock:
        try:
            _file().unlink()
        except OSError:
            pass


def similar(request: str, n: int = SHOW) -> list[dict]:
    """The lessons most like this request (shared words), newest first among equals."""
    want = _words(request)
    if not want:
        return []
    scored = []
    for i in all_lessons():
        have = _words(i.get("request", ""))
        s = len(want & have) / max(1, len(want | have))
        if s >= 0.15:
            scored.append((s, i.get("at", 0), i))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [i for _, _, i in scored[:n]]


def prompt_block(request: str) -> str:
    """Examples for a model on this Mac. Never call this for a cloud model."""
    got = similar(request)
    if not got:
        return ""
    say = {"approved": "the user approved", "edited": "the user changed it before approving", "declined": "the user said no to",
           "solved": "a stronger AI got it right with these steps:"}
    lines = ["WHAT WORKED BEFORE FOR THIS USER (examples from their own approvals; follow the pattern, not the details)"]
    for i in got:
        line = f"- Request like \"{i['request']}\": {say.get(i['outcome'], i['outcome'])} {i['proposed']}"
        if i.get("note"):
            line += f" ({i['note']})"
        lines.append(line)
    return "\n".join(lines) + "\n\n"


def card_line(kind: str, p: dict) -> str:
    """What a card proposed, in one line."""
    if kind == "send_email":
        return f"an email \"{p.get('subject', '')}\": {p.get('body', '')[:160]}"
    if kind == "send_message":
        return f"a text to {p.get('name') or p.get('to', '')}: {p.get('text', '')[:160]}"
    if kind == "purchase":
        return f"an order at {p.get('site', '')}: {p.get('summary', '')[:120]} ({p.get('total', '')})"
    if kind in ("calendar_change", "add_event", "files_change"):
        return f"{kind.replace('_', ' ')}: {json.dumps(p, ensure_ascii=False)[:160]}"
    return kind.replace("_", " ")
