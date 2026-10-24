"""Mental health check-ins: the standard clinical questionnaires doctors use, taken in the app, scored the standard
way and kept as a history so you can see how you're doing over time.

PHQ-9 (mood) and GAD-7 (anxiety) were developed by Drs. Spitzer, Williams, Kroenke and colleagues with an
educational grant from Pfizer; no permission is required to reproduce, translate, display or distribute them.

Kept on this Mac only, in ~/Yolkee/health/mental.json (readable only by you). A screening score is not a diagnosis.
"""
from __future__ import annotations

import json
import os
import secrets
import time
from datetime import date

from . import health

OPTIONS = ["Not at all", "Several days", "More than half the days", "Nearly every day"]
STEM = "Over the last 2 weeks, how often have you been bothered by"

FORMS = {
    "phq9": {
        "name": "Mood", "test": "PHQ-9", "minutes": 2,
        "items": [
            "Little interest or pleasure in doing things",
            "Feeling down, depressed, or hopeless",
            "Trouble falling or staying asleep, or sleeping too much",
            "Feeling tired or having little energy",
            "Poor appetite or overeating",
            "Feeling bad about yourself — or that you are a failure or have let yourself or your family down",
            "Trouble concentrating on things, such as reading the newspaper or watching television",
            "Moving or speaking so slowly that other people could have noticed. Or the opposite — being so fidgety "
            "or restless that you have been moving around a lot more than usual",
            "Thoughts that you would be better off dead, or of hurting yourself in some way",
        ],
        # (top score of the band, label)
        "bands": [(4, "Minimal"), (9, "Mild"), (14, "Moderate"), (19, "Moderately severe"), (27, "Severe")],
    },
    "gad7": {
        "name": "Anxiety", "test": "GAD-7", "minutes": 2,
        "items": [
            "Feeling nervous, anxious, or on edge",
            "Not being able to stop or control worrying",
            "Worrying too much about different things",
            "Trouble relaxing",
            "Being so restless that it is hard to sit still",
            "Becoming easily annoyed or irritable",
            "Feeling afraid, as if something awful might happen",
        ],
        "bands": [(4, "Minimal"), (9, "Mild"), (14, "Moderate"), (21, "Severe")],
    },
}

NOTES = {
    "Minimal": "Your answers are in the lowest range. Keep doing what helps you feel like yourself.",
    "Mild": "A few things have been weighing on you. Sleep, moving a little each day and time with people you like "
            "often help. Check in again in a couple of weeks.",
    "Moderate": "This is worth talking about with your doctor or a counselor. You don't need to wait for it to get "
                "worse, and things like this are very treatable.",
    "Moderately severe": "Please talk with your doctor or a mental health professional soon. Support really helps, "
                         "and you don't have to manage this alone.",
    "Severe": "Please reach out to your doctor or a mental health professional soon. Support really helps, and you "
              "don't have to manage this alone.",
}


def _file():
    return health.home() / "mental.json"


def _all() -> list[dict]:
    try:
        d = json.loads(_file().read_text())
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _write(lst: list[dict]) -> None:
    p = _file()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(lst[-500:], ensure_ascii=False))
    os.chmod(tmp, 0o600)
    tmp.replace(p)


def band(kind: str, score: int) -> str:
    for top, label in FORMS[kind]["bands"]:
        if score <= top:
            return label
    return FORMS[kind]["bands"][-1][1]


def score(kind: str, answers) -> dict:
    f = FORMS.get(kind)
    if not f:
        raise ValueError("Unknown questionnaire")
    if not isinstance(answers, list) or len(answers) != len(f["items"]):
        raise ValueError("Please answer every question")
    try:
        a = [int(x) for x in answers]
    except (TypeError, ValueError):
        raise ValueError("Please answer every question")
    if any(x < 0 or x > 3 for x in a):
        raise ValueError("Please answer every question")
    total = sum(a)
    lvl = band(kind, total)
    return {"score": total, "max": 3 * len(a), "level": lvl, "note": NOTES[lvl],
            "safety": kind == "phq9" and a[8] > 0}


def save(kind: str, answers) -> dict:
    r = score(kind, answers)
    e = {"id": secrets.token_hex(5), "kind": kind, "day": date.today().isoformat(), "at": time.time(),
         "answers": [int(x) for x in answers], "score": r["score"], "level": r["level"]}
    lst = _all()
    lst.append(e)
    _write(lst)
    return {**r, "entry": e, **view()}


def remove(eid: str) -> dict:
    _write([e for e in _all() if e.get("id") != eid])
    return view()


def view() -> dict:
    lst = sorted(_all(), key=lambda e: e["at"])
    forms = []
    for k, f in FORMS.items():
        hist = [{"id": e["id"], "day": e["day"], "score": e["score"], "level": e["level"]} for e in lst if e["kind"] == k]
        last = hist[-1] if hist else None
        forms.append({"key": k, "name": f["name"], "test": f["test"], "minutes": f["minutes"], "items": f["items"],
                      "max": 3 * len(f["items"]), "bands": f["bands"], "history": hist, "latest": last,
                      "note": NOTES[last["level"]] if last else ""})
    return {"forms": forms, "options": OPTIONS, "stem": STEM}


def ai_text() -> str:
    """For the assistant, only after the user allowed it to read health records."""
    out = []
    for f in view()["forms"]:
        if f["latest"]:
            h = f["history"][-4:]
            out.append(f"{f['name']} check-in ({f['test']}): " + ", ".join(f"{x['day']} {x['score']}/{f['max']} {x['level']}" for x in h))
    return "; ".join(out)
