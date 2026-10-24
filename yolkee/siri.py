"""Siri and Shortcuts.

"Hey Siri, Ask Yolkee": a Shortcut on your iPhone listens, sends what you said to Yolkee on your Mac through its
own private link, and reads the answer back. Anything that needs your OK (sending, buying, deleting) still waits
for you on a card.
Yolkee can also run the Shortcuts on your Mac (lights, Focus, scenes): it asks first, and you can say
"always allow" for the ones you use a lot.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path

from . import switches


def _dir() -> Path:
    d = switches.home() / "siri"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def token() -> str:
    p = _dir() / "token"
    try:
        t = p.read_text().strip()
        if len(t) >= 32:
            return t
    except OSError:
        pass
    return new_token()


def new_token() -> str:
    p = _dir() / "token"
    t = secrets.token_urlsafe(32)
    p.write_text(t)
    os.chmod(p, 0o600)
    return t


def spoken(text: str) -> str:
    """An answer made for the ear: no cards, links, markdown or long lists."""
    t = re.sub(r"```[\s\S]*?(```|$)", "", text or "")
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[*_#`>|]+", "", t)
    t = re.sub(r"^\s*[-•]\s*", "", t, flags=re.M)
    t = re.sub(r"\n{2,}", "\n", t).strip()
    return t[:600] or "Done."


# ------------------------------------------------------------------------------------------------ the Shortcut
def _uuid() -> str:
    import uuid
    return str(uuid.uuid4()).upper()


def _var(uid: str, name: str) -> dict:
    return {"Value": {"string": "￼", "attachmentsByRange": {"{0, 1}": {"OutputUUID": uid, "OutputName": name,
                                                                            "Type": "ActionOutput"}}},
            "WFSerializationType": "WFTextTokenString"}


def shortcut_plist(url: str) -> bytes:
    import plistlib
    a, b = _uuid(), _uuid()
    actions = [
        # Ask for Input, not Dictate Text: Siri hears the answer by voice, and it needs no Dictation setting.
        {"WFWorkflowActionIdentifier": "is.workflow.actions.ask",
         "WFWorkflowActionParameters": {"UUID": a, "WFInputType": "Text", "WFAskActionPrompt": "What can I do for you?"}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl", "WFWorkflowActionParameters": {
            "UUID": b, "WFURL": url, "WFHTTPMethod": "POST", "WFHTTPBodyType": "JSON",
            "WFJSONValues": {"Value": {"WFDictionaryFieldValueItems": [
                {"WFItemType": 0, "WFKey": {"Value": {"string": "text", "attachmentsByRange": {}}, "WFSerializationType": "WFTextTokenString"},
                 "WFValue": _var(a, "Provided Input")}]}, "WFSerializationType": "WFDictionaryFieldValue"}}},
        {"WFWorkflowActionIdentifier": "is.workflow.actions.speaktext",
         "WFWorkflowActionParameters": {"UUID": _uuid(), "WFText": _var(b, "Contents of URL")}},
    ]
    wf = {"WFWorkflowActions": actions, "WFWorkflowClientVersion": "2302.0.4", "WFWorkflowMinimumClientVersion": 900,
          "WFWorkflowMinimumClientVersionString": "900", "WFWorkflowName": "Ask Yolkee",
          "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4292093695, "WFWorkflowIconGlyphNumber": 59446},
          "WFWorkflowImportQuestions": [], "WFWorkflowInputContentItemClasses": [], "WFWorkflowTypes": [],
          "WFWorkflowOutputContentItemClasses": [], "WFWorkflowHasShortcutInputVariables": False}
    return plistlib.dumps(wf, fmt=plistlib.FMT_BINARY)


def signed_shortcut(url: str) -> bytes:
    """Signed by macOS (`shortcuts sign`), so the iPhone accepts it with one tap (kept, retried)."""
    from . import shortcut_sign
    return shortcut_sign.sign("Ask Yolkee", shortcut_plist(url), key=url)


# ------------------------------------------------------------------------------------------------ your Mac's Shortcuts
def _allowed_file() -> Path:
    return _dir() / "always.json"


def always() -> list[str]:
    try:
        return json.loads(_allowed_file().read_text())
    except (OSError, ValueError):
        return []


def set_always(name: str, on: bool = True) -> None:
    cur = [n for n in always() if n != name] + ([name] if on else [])
    _allowed_file().write_text(json.dumps(cur[-100:]))


def list_shortcuts() -> list[str]:
    try:
        p = subprocess.run(["shortcuts", "list"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [l.strip() for l in p.stdout.splitlines() if l.strip()][:300]


def find(name: str) -> str:
    names = list_shortcuts()
    n = name.strip().lower()
    return next((x for x in names if x.lower() == n), "") or next((x for x in names if n and n in x.lower()), "")


def run(name: str, text: str = "") -> str:
    args = ["shortcuts", "run", name]
    tmp = None
    if text:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        tmp.write(text)
        tmp.close()
        args += ["--input-path", tmp.name]
    try:
        p = subprocess.run(args + ["--output-path", "-"], capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        return f"“{name}” is taking a while; it's still running on the Mac."
    finally:
        if tmp:
            os.unlink(tmp.name)
    if p.returncode != 0:
        return f"“{name}” didn't run: {(p.stderr or 'unknown error').strip()[:160]}"
    out = (p.stdout or "").strip()
    return f"Ran “{name}”." + (f" It said: {out[:300]}" if out else "")
