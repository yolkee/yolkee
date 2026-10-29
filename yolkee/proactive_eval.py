"""How well Yolkee speaks up: a fixed set of made-up cases, scored by kind of intent and by timing.

Three kinds of intent (the split from "StreamVibe: Proactive Video Agents for Evolving User Intent", 2026):
    explicit   you asked for it: your own alerts, the Speak up level you chose
    implicit   you never asked, but you'd want to know: a sign-in, a refund, a pickup code, a bill due
    dynamic    something already open changed or ended: a meeting moved, one that's over, a package picked up
and, apart from what to say, *when*: at once, together with others later, or not at all.

Every change to the rules that decide what Yolkee says (moments.py, speakup.py, intents.py) runs this; a case that
fails says which. Run it with `python -m yolkee.proactive_eval`; tests/test_proactive_eval.py keeps it at 100%.
Every case is made up (example.org); add one whenever a real miss shows up.
"""
from __future__ import annotations

import sys
import tempfile
import time
from datetime import date, datetime, timedelta

# ---- what to say: which mail is worth telling you (moments.kind) ------------------------------------------------------
MAIL = [  # (kind of intent, sender, subject, a company's automatic mail?, what Yolkee should take it as: a kind, or "" for nothing)
    ("explicit", "monitor@lab.example.org", "DATA TARGET REACHED: run 14", True, "alert"),
    ("explicit", "ci@example.org", "Build failed on main", True, "alert"),
    ("explicit", "backup@example.org", "Backup completed", True, "alert"),
    ("implicit", "no-reply@accounts.example.org", "New sign-in to your account", True, "security"),
    ("implicit", "security@bank.example.org", "Unusual activity on your card", True, "security"),
    ("implicit", "docs@example.org", "Please sign: Lease renewal 2027", True, "sign"),
    ("implicit", "billing@utility.example.org", "Your bill is ready", True, "bill"),
    ("implicit", "noreply@card.example.org", "Payment declined for your subscription", True, "bill"),
    ("implicit", "orders@shop.example.org", "Your refund has been issued", True, "money_in"),
    ("implicit", "hello@stream.example.org", "Your free trial ends in 3 days", True, "renewal"),
    ("implicit", "portal@clinic.example.org", "Your lab results are ready", True, "results"),
    ("implicit", "booking@dentist.example.org", "Appointment rescheduled to Friday", True, "booking"),
    ("implicit", "alerts@air.example.org", "Your flight UA 12 is delayed", True, "travel"),
    ("implicit", "tax@pay.example.org", "Action needed: confirm your tax info (W-9)", True, "account"),
    ("implicit", "facilities@example.org", "Free food in the 4th floor kitchen", False, "nearby"),
    ("implicit", "facilities@example.org", "Elevator B is out of service today", False, "nearby"),
    ("implicit", "pat@example.org", "Abstract deadline is Friday", False, "deadline"),
    # nothing to say: marketing and noise, even when it borrows the words
    ("implicit", "deals@shop.example.org", "Last chance: 30% off everything", True, ""),
    ("implicit", "news@shop.example.org", "New arrivals: the fall collection", True, ""),
    ("implicit", "events@conf.example.org", "Register by Friday for the summit webinar", True, ""),
    ("implicit", "news@list.example.org", "Weekly digest: 12 new posts", True, ""),
    ("implicit", "promo@shop.example.org", "Deadline to claim your gift", True, ""),
]

# ---- when to say it (speakup.moments_due) ------------------------------------------------------------------------------
NOON = datetime(2026, 10, 28, 12, 0).timestamp()
TIMING = [  # (kind of intent, Speak up level, the moment's kind, minutes ago, hours since the last "together" message, expect)
    ("implicit", "normal", "security", 5, 1, "now"),         # can't wait
    ("explicit", "normal", "alert", 5, 1, "now"),            # your own alert: at once
    ("implicit", "normal", "nearby", 10, 1, "now"),          # free food is news now…
    ("implicit", "normal", "nearby", 90, 1, "drop"),         # …and not after 45 minutes
    ("implicit", "normal", "bill", 20, 1, "later"),          # a bill can wait to be said with others
    ("implicit", "normal", "bill", 20, 4, "together"),       # three hours since the last: say them together now
    ("explicit", "fewer", "bill", 20, 4, "later"),           # you asked for fewer: only what can't wait
    ("explicit", "fewer", "security", 5, 1, "now"),
    ("explicit", "more", "bill", 20, 1, "now"),              # you asked for more: each one at once
    ("explicit", "off", "security", 5, 1, "drop"),           # off is off
]

# ---- packages: which news is new (speakup.packages_news) -------------------------------------------------------------
PACKAGES = [  # (kind, the package's status, what Yolkee already said about it, hours since it changed, expect the stage said or "")
    ("implicit", "ready_for_pickup", "", 1, "pickup"),
    ("implicit", "ready_for_pickup", "pickup", 1, ""),       # said once
    ("dynamic", "out_for_delivery", "coming", 1, "today"),   # it moved on: new news
    ("implicit", "delivered", "today", 1, "here"),
    ("implicit", "delivered", "", 30, ""),                   # delivered long ago: nothing to say now
    ("dynamic", "delayed", "coming", 1, "late"),
]

# ---- dynamic: the ledger (intents.py) --------------------------------------------------------------------------------
H = 3600


def _ledger_cases():
    from . import intents
    T = NOON
    m = lambda key, when, others=True, where="Room 4-231": {"kind": "meeting", "key": key, "title": "Lab sync", "when": when,
                                                             "until": when + H, "where": where, "others": others}
    out = []
    intents.sync(T, {"meeting": [m("a", T + 2 * H)]})
    out.append(("dynamic", "moved by someone else: said", bool(intents.news(intents.sync(T + 60, {"meeting": [m("a", T + 4 * H)]}), T + 60))))
    intents.sync(T, {"meeting": [m("b", T + 2 * H, others=False)]})
    out.append(("dynamic", "moved by you (no one else in it): not said", not intents.news(intents.sync(T + 60, {"meeting": [m("b", T + 3 * H, others=False)]}), T + 60)))
    intents.sync(T, {"meeting": [m("c", T + 2 * H, where="Room 4-231")]})
    out.append(("dynamic", "new place: said", bool(intents.news(intents.sync(T + 60, {"meeting": [m("c", T + 2 * H, where="Room 2-110")]}), T + 60))))
    out.append(("dynamic", "ended: never shown as open", not intents.is_open("meeting", "a", T + 6 * H)))
    pk = {"kind": "package", "key": "p", "title": "Oral Care", "when": 0, "until": 0, "where": "Locker", "status": "ready_for_pickup"}
    intents.sync(T, {"package": [pk]})
    intents.sync(T + 60, {"package": []})
    out.append(("dynamic", "picked up: closed", not intents.is_open("package", "p", T + 60)))
    intents.sync(T, {"meeting": [m("d", T + 2 * H)]})
    intents.sync(T + 60, {})
    out.append(("dynamic", "calendar didn't answer: still open", intents.is_open("meeting", "d", T + 60)))
    out.append(("dynamic", "an AI asked about today gets what's open", "Lab sync" in intents.prompt_block("What's on today?", T + 60)))
    out.append(("dynamic", "an AI asked something else gets nothing extra", intents.prompt_block("Write a poem", T + 60) == ""))
    return out


def run() -> list[dict]:
    """Every case: [{"cat", "timing", "name", "ok", "got", "want"}]."""
    from . import moments, speakup, switches
    home = tempfile.mkdtemp(prefix="yolkee-eval-")
    keep = switches.home
    switches.home = lambda: __import__("pathlib").Path(home)
    try:
        res = []
        for cat, sender, subj, bulk, want in MAIL:
            got = moments.kind(sender, subj, bulk)
            res.append({"cat": cat, "timing": False, "name": f"mail: {subj}", "ok": got == want, "got": got, "want": want})
        for cat, how, k, mins, since, want in TIMING:
            row = {"id": "x", "kind": k, "line": "x", "ts": NOON - mins * 60}
            each, together, gone = speakup.moments_due([row], {"together_at": NOON - since * H}, how, NOON)
            got = "now" if each else "together" if together else "drop" if gone or how == "off" else "later"
            res.append({"cat": cat, "timing": True, "name": f"when ({how}): {k}, {mins} min old", "ok": got == want, "got": got, "want": want})
        for cat, status, said, hours, want in PACKAGES:
            i = {"id": "p", "status": status, "ts": time.time() - hours * H, "eta": (date.today() + timedelta(days=2)).isoformat()}
            got = dict(speakup.packages_news([i], {"pkg:p": said} if said else {})).get("p", "")
            res.append({"cat": cat, "timing": True, "name": f"package: {status} (said: {said or 'nothing'})", "ok": got == want, "got": got, "want": want})
        for cat, name, ok in _ledger_cases():
            res.append({"cat": cat, "timing": cat == "dynamic" and "said" in name, "name": f"ledger: {name}", "ok": ok, "got": ok, "want": True})
        return res
    finally:
        switches.home = keep


def report(res: list[dict]) -> str:
    rows = []
    for label, pick in (("explicit", lambda r: r["cat"] == "explicit"), ("implicit", lambda r: r["cat"] == "implicit"),
                        ("dynamic", lambda r: r["cat"] == "dynamic"), ("when to speak", lambda r: r["timing"]), ("all", lambda r: True)):
        xs = [r for r in res if pick(r)]
        ok = sum(r["ok"] for r in xs)
        rows.append(f"{label:<14} {ok:>3}/{len(xs):<3} {100 * ok / max(1, len(xs)):5.1f}%")
    bad = [f"  ✗ {r['name']}: got {r['got']!r}, want {r['want']!r}" for r in res if not r["ok"]]
    return "\n".join(rows + (["", "Misses:"] + bad if bad else []))


if __name__ == "__main__":
    r = run()
    print(report(r))
    sys.exit(0 if all(x["ok"] for x in r) else 1)
