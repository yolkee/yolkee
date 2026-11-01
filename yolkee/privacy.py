"""Private memory and cloud AI: shared when it helps, with the user's yes, and no more than needed.

A model can only reason about what it can read, so encryption can't hide a fact from the model that uses it.
Instead Yolkee decides how much of a private fact a cloud model ever sees:

  1. Only when it helps. Private memory (health, money, family, ID details, other personal things) isn't in a cloud
     model's picture. The model sees which kinds exist ("health notes: 2") and asks with private_notes when the
     request needs them (booking dinner → allergies).
  2. With the user's yes. The first time, the phone asks: Allow (this task), Always (this kind, from now on) or
     Not Now. "Always" can be taken back from Memory.
  3. No more than needed. If a model runs on this Mac, it reads the notes and hands the cloud model only what the
     request needs ("avoid peanuts", not the medical history).
Models on this Mac always see everything; nothing private leaves the Mac without one of these steps.
"""
from __future__ import annotations

import json
import re
import urllib.request

CATEGORIES = {
    "health": (r"\b(health|medical|medic|diagnos|allerg|pregnan|therap|depress|anxiety|disease|surgery|prescri|"
               r"medication|blood|doctor|clinic|symptom|vaccin|diet(ary)?|vegan|gluten|lactose|kosher|halal)\w*"),
    "money": r"\b(salary|income|debt|loan|bank|account number|credit|mortgage|rent|savings|invest|tax|budget|paid)\w*",
    "documents": r"\b(passport|visa|ssn|social security|driver.?s licen|license number|known traveler|tsa|member id)\w*",
    "family": r"\b(wife|husband|partner|son|daughter|mother|father|mom|dad|sister|brother|kid|child|baby|parent)s?\b",
    "personal": r"\b(religio|church|mosque|temple|sexual|gay|lesbian|divorc|lawsuit|arrest|immigra|password)\w*",
}
LABELS = {"health": "health notes", "money": "money notes", "documents": "ID details", "family": "family notes",
          "personal": "personal notes"}
_RX = {k: re.compile(v, re.I) for k, v in CATEGORIES.items()}


def category(text: str) -> str:
    """The private kind a memory line belongs to, or "" if it isn't private."""
    for k, rx in _RX.items():
        if rx.search(text or ""):
            return k
    from . import masks                                   # a phone number, an address, a card: private too
    if any(k != "number" and rx.search(text or "") for k, rx in masks.PATTERNS):
        return "personal"
    return ""


# ---------------------------------------------------------------------------------------------- the user's yes
def always() -> dict:
    from . import switches
    v = switches.get("private_share")
    return v if isinstance(v, dict) else {}


def set_always(cat: str, on: bool) -> dict:
    from . import switches
    cur = always()
    if on:
        cur[cat] = True
    else:
        cur.pop(cat, None)
    switches.put("private_share", cur)
    return cur


def granted(db, task_id: int, cat: str) -> bool:
    from . import switches, taskstate
    if switches.get("memory_private_cloud") or always().get(cat):
        return True
    return bool(task_id) and db.get_setting(f"share:{taskstate.job_of(db, task_id)}:{cat}") == "1"


def grant_task(db, task_id: int, cat: str) -> None:
    from . import taskstate
    db.set_setting(f"share:{taskstate.job_of(db, task_id)}:{cat}", "1")


# ---------------------------------------------------------------------------------------------- no more than needed
def minimal(lines: list[str], reason: str) -> str:
    """Ask a model on this Mac to pass on only what the reason needs. Without one, the lines as they are."""
    raw = "\n".join(lines)
    if not lines:
        return ""
    try:
        from . import models, providers, whichai
        pid = whichai.local_model()                        # the Local AI you picked; with it Off, any model on this
        if not pid:                                        # Mac still trims private notes (nothing leaves the Mac for it)
            pid = next((p for p in providers.configured() if models.is_local(providers.base_url(p))), None)
        if not pid:
            return raw
        body = {"model": providers.model(pid), "max_tokens": 120, "messages": [
            {"role": "system", "content": "You pass on private notes about a person to another assistant. Write only "
             "what it needs for the reason given, in one or two short lines, in English. Leave out diagnoses, "
             "numbers and names unless the reason needs them. If nothing is needed, write: Nothing relevant."},
            {"role": "user", "content": f"Reason: {reason}\n\nNotes:\n{raw}"}]}
        req = urllib.request.Request(providers.base_url(pid) + "/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=40) as r:
            out = ((json.loads(r.read()).get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        out = " ".join(out.split())[:400]
        return f"{out} (summarized on the user's Mac)" if out else raw
    except Exception:
        return raw
