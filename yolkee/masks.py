"""Stand-ins for identifiers, so a cloud model can work with them without ever reading them.

Before a tool's result goes to a cloud model, email addresses, phone numbers and long account-like numbers in it
become stand-ins like «email-1» or «phone-2». The table that maps them back lives only in Yolkee's database on this
Mac, one per conversation. When the model uses a stand-in (to text «phone-2», to reply to «email-1»), Yolkee puts
the real value back before the tool runs, and before the user reads the answer. The model can still do the job; it
just never learns the number.

People's family names become stand-ins too ("Dana «name-1»"): the first name stays, so a cloud model still writes
"Hi Dana", but it can't tell who Dana is. Street addresses become «address-1». The cloud model plans; this Mac fills
in the real details.

Yolkee's own background passes (screening mail, briefs, prep) have no conversation, so they never reach the tool
path above; runners.shield() hides their prompt with hide() and puts the values back with reveal().
"""
from __future__ import annotations

import re

PATTERNS = [
    ("email", re.compile(r"(?<![\w.«-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w»])")),
    ("card", re.compile(r"(?<![\d«])(?:\d{4}[ -]){3}\d{1,4}(?!\d)|(?<![\d«])\d{4}[ -]\d{6}[ -]\d{5}(?!\d)"
                        r"|\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,3})?\b")),       # cards, Amex, IBAN
    ("phone", re.compile(r"(?<![\w«])\+\d{1,3}(?:[\s.-]?\(?\d{1,4}\)?){2,5}(?![\w»])"                # +86 138 1234 5678
                         r"|(?<![\w«])(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?![\w»])")),
    ("number", re.compile(r"(?<![\w«-])\d{9,}(?![\w»])")),
    ("address", re.compile(r"(?<![\w«])\d{1,5}\s+(?!(?:AM|PM|am|pm)\b)(?:[A-Z][\w'.-]*\s+){1,4}(?:St|Street|Ave|"
                           r"Avenue|Rd|Road|Blvd|Boulevard|Dr|Drive|Ln|Lane|Way|Ct|Court|Pl|Place|Ter|Terrace|Pkwy|"
                           r"Parkway|Sq|Square|Hwy|Highway|Cir|Circle)\b\.?(?:,?\s*(?:Apt|Unit|Suite|Ste|#)\.?\s*[\w-]+)?")),
]
TOKEN = re.compile(r"«(email|card|phone|number|address|name)-(\d+)»")
OWN = re.compile(r"«my-(?:phone|email|home-address|work-address|other-address)»")   # the user's own (identity.own_values)
_UP, _LOW = r"[^\W\d_a-z]", r"[^\W\d_A-Z]"           # any letter, upper / lower case (José Núñez too)
_SHOWN = re.compile(rf"(?<!\w)({_UP}{_LOW}{{1,20}})\s+((?:(?:van|de|der|von|la|le|di|da)\s+)?{_UP}[\w'-]{{1,30}})"
                    r"(?=\s*(?:<|«email-))")
_TITLE = r"(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof)\.?\s+"


def _people() -> list[tuple[str, str]]:
    """(first name, family name) of the people Yolkee knows, from People."""
    try:
        from . import people
        out = []
        for p in people.state().get("people", []):
            parts = str(p.get("name") or "").split()
            if len(parts) >= 2 and parts[0][:1].isupper() and len(parts[-1]) >= 2 and parts[-1][:1].isupper():
                out.append((parts[0], " ".join(parts[1:])))
        return out
    except Exception:
        return []


def _names(text: str) -> list[tuple[str, str]]:
    """Full names in this text: people you know, and the name shown before an email address ("Dana Reyes <…>")."""
    got = {(f, l) for f, l in _PEOPLE_CACHE() if f"{f} {l}" in text}
    got |= set(_SHOWN.findall(text))
    return sorted(got, key=lambda x: -len(x[0] + x[1]))


_cache: dict = {"at": 0.0, "v": []}


def _PEOPLE_CACHE() -> list[tuple[str, str]]:
    import time
    if time.time() - _cache["at"] > 300:
        _cache.update(at=time.time(), v=_people())
    return _cache["v"]


def on() -> bool:
    from . import switches
    return bool(switches.get("mask_ids"))


def _job(db, task_id: int) -> str:
    from . import taskstate
    return taskstate.job_of(db, task_id)


def scrub(text: str) -> str:
    """Identifiers out of text that has no conversation to keep a table in (the user's own notes in the rules)."""
    for kind, rx in PATTERNS:
        text = rx.sub(f"«{kind} kept on this Mac»", text)
    return text


def _own() -> dict:
    try:
        from . import identity, switches
        return identity.Identity(switches.home()).own_values()
    except Exception:
        return {}


def mask(db, task_id: int, text: str) -> str:
    if not text or not task_id:
        return text
    job = _job(db, task_id)
    known = {r["value"]: r["token"] for r in db._x("SELECT token, value FROM masks WHERE job=?", (job,)).fetchall()}

    def token(kind: str, v: str) -> str:
        if v in known:
            return known[v]
        for _ in range(8):                                 # another process may be numbering this job too
            row = db._x("SELECT token FROM masks WHERE job=? AND value=? AND kind=?", (job, v, kind)).fetchone()
            if row:
                break
            n = db._x("SELECT COUNT(*) AS n FROM masks WHERE job=? AND kind=?", (job, kind)).fetchone()["n"] + 1
            tok = f"«{kind}-{n}»"
            db._x("INSERT OR IGNORE INTO masks(job, token, value, kind) VALUES(?,?,?,?)", (job, tok, v, kind))
            got = db._x("SELECT value FROM masks WHERE job=? AND token=?", (job, tok)).fetchone()
            if got and got["value"] == v:                  # ours: the stand-in points at this value, never another
                row = {"token": tok}
                break
        else:
            raise RuntimeError("couldn't make a stand-in")
        known[v] = row["token"]
        return known[v]
    return _apply(text, token, known)


def _apply(text: str, token, known: dict) -> str:
    """Every identifier in text → token(kind, value). known (value → stand-in) is what this table holds so far."""
    for kind, rx in PATTERNS:
        text = rx.sub(lambda m, k=kind: token(k, m.group(0)), text)
    surnames = {v for v, t in known.items() if t.startswith("«name-")}
    for first, last in _names(text):                       # "Dana Reyes" → "Dana «name-1»"
        tok = token("name", last)
        surnames.add(last)
        text = re.sub(rf"(?<!\w){re.escape(first)}\s+{re.escape(last)}(?!\w)", f"{first} {tok}", text)
    for last in surnames:                                  # "Ms. Reyes" here or in a later result of this job
        text = re.sub(rf"(?<!\w)({_TITLE}){re.escape(last)}(?!\w)", lambda m, t=known[last]: m.group(1) + t, text)
    return text


def hide(text: str) -> tuple[str, dict]:
    """Stand-ins for one background pass (screening mail, a brief): it has no conversation, so its table lives only
    in this call. Returns what the cloud model reads and the table (stand-in → real value) for reveal()."""
    known: dict = {}
    counts: dict = {}

    def token(kind: str, v: str) -> str:
        if v not in known:
            counts[kind] = counts.get(kind, 0) + 1
            known[v] = f"«{kind}-{counts[kind]}»"
        return known[v]
    return _apply(text or "", token, known), {t: v for v, t in known.items()}


def reveal(value, table: dict):
    """hide()'s real values back, in a string or anywhere inside a list or dict."""
    return _fill(value, lambda: table)


def unmask(db, task_id: int, value):
    """The real values back, in a string or anywhere inside a list or dict."""
    if not task_id:
        return value

    def real() -> dict:
        job = _job(db, task_id)
        return {r["token"]: r["value"] for r in db._x("SELECT token, value FROM masks WHERE job=?", (job,)).fetchall()}
    return _fill(value, real)


def _fill(value, real):
    if isinstance(value, dict):
        return {k: _fill(v, real) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, real) for v in value]
    if not isinstance(value, str) or "«" not in value:
        return value
    if OWN.search(value):
        own = _own()
        value = OWN.sub(lambda m: own.get(m.group(0), m.group(0)), value)
    table = real()
    return TOKEN.sub(lambda m: table.get(m.group(0), m.group(0)), value)
