"""Zoom's meeting notes, in your Notes. With Zoom's AI Companion on, Zoom emails a summary after each meeting
(from zoom.us: "Meeting summary for Lab sync"). Yolkee keeps each one as a note, once, so it sits with your other
notes and your AI can find it later. No Zoom sign-in and no password: it's the email you already get.
"""
from __future__ import annotations

import json
import re

from . import switches

FROM = re.compile(r"@(?:[\w-]+\.)*zoom\.(?:us|com)\b", re.I)
SUBJ = re.compile(r"^\s*(?:(?:re|fwd?):\s*)?(?:\[[^\]]{1,40}\]\s*)?(?:meeting (?:summary|assets|recap)|summary|recap)"
                  r"(?: with zoom ai companion)?\s*(?:for|:|-|–)\s*(.{1,160}?)\s*$", re.I)
CUT = re.compile(r"\n\s*(?:was this (?:summary )?helpful|please rate|share this summary|edit summary|"
                 r"ai-generated content may be inaccurate|unsubscribe|you are receiving this|copyright ©|"
                 r"zoom video communications)", re.I)


def topic(sender: str, subject: str) -> str:
    """The meeting's name when this is Zoom's summary email, else ""."""
    if not FROM.search(sender or ""):
        return ""
    m = SUBJ.match(subject or "")
    return m.group(1).strip(" \"'“”") if m else ""


def _seen_path():
    return switches.home() / "home" / "zoomnotes.json"


def save(row: dict, body: str) -> str | None:
    """Keep Zoom's summary as a note (once per email). Returns the note's id, or None if it isn't one or is kept."""
    name = topic(row.get("from", ""), row.get("subject", ""))
    text = (body or "").replace("\r", "")
    if not name or len(text.strip()) < 40:
        return None
    p = _seen_path()
    try:
        seen = json.loads(p.read_text())
    except (OSError, ValueError):
        seen = []
    if row.get("id") in seen:
        return None
    m = CUT.search(text)
    text = re.sub(r"\n{3,}", "\n\n", text[:m.start()] if m else text).strip()[:20000]
    from . import notebook
    nid = notebook.save_note(f"{name} · Zoom notes", text)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps((seen + [row.get("id")])[-500:]))
    return nid
