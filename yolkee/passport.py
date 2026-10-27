"""A passport, read from a photo on the Mac: the two lines of letters at the bottom of the photo page (the
machine-readable zone, the same on every passport since ICAO 9303) give the name, number, nationality, date of
birth, sex and expiry, each checked by its check digit. Text recognition is the Mac's own (Vision, healthrecords.py);
nothing is sent anywhere and the photo is deleted once it's read. What it finds goes to the Keychain vault, under
the person it belongs to, ready for a booking form.
"""
from __future__ import annotations

import re
import tempfile
from datetime import date
from pathlib import Path

DIGIT_FIX = str.maketrans({"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6"})
LETTER_FIX = str.maketrans({"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B", "6": "G"})   # country codes, names


def _value(c: str) -> int:
    return int(c) if c.isdigit() else ord(c) - 55 if "A" <= c <= "Z" else 0


def check(s: str) -> str:
    return str(sum(_value(c) * (7, 3, 1)[i % 3] for i, c in enumerate(s)) % 10)


def _date(yymmdd: str, future: bool) -> str:
    try:
        yy, mm, dd = int(yymmdd[:2]), int(yymmdd[2:4]), int(yymmdd[4:6])
        now = date.today().year % 100
        year = 2000 + yy if future or yy <= now else 1900 + yy
        return date(year, mm, dd).isoformat()
    except ValueError:
        return ""


def _lines(text: str) -> tuple[str, str] | None:
    """The two machine-readable lines, cleaned of what text recognition adds (spaces, « for <)."""
    rows = [re.sub(r"\s+", "", ln.upper().replace("«", "<").replace("‹", "<")) for ln in (text or "").splitlines()]
    rows = [re.sub(r"[^A-Z0-9<]", "", r) for r in rows if r]
    for i, r in enumerate(rows):
        if r.startswith("P") and len(r) >= 30 and "<<" in r and i + 1 < len(rows) and len(rows[i + 1]) >= 30:
            return (r + "<" * 44)[:44], (rows[i + 1] + "<" * 44)[:44]
    return None


def read_mrz(text: str) -> dict | None:
    """The passport's details, or None when the two lines aren't there. Fields whose check digit doesn't add up
    (after fixing the usual letter-for-digit mix-ups) are left out rather than guessed."""
    got = _lines(text)
    if not got:
        return None
    l1, l2 = got
    names = l1[5:].translate(LETTER_FIX).split("<<", 1)
    surname = names[0].replace("<", " ").strip().title()
    given = (names[1] if len(names) > 1 else "").replace("<", " ").strip().title()

    def field(raw: str, chk: str, numeric: bool) -> str:
        v = raw.translate(DIGIT_FIX) if numeric else raw
        c = chk.translate(DIGIT_FIX)
        if check(v) == c:
            return v
        alt = raw.translate(DIGIT_FIX)                  # a passport number can hold letters, or OCR misread one
        return alt if check(alt) == c else ""
    number = field(l2[0:9], l2[9], False).replace("<", "")
    birth = field(l2[13:19], l2[19], True)
    expiry = field(l2[21:27], l2[27], True)
    out = {"surname": surname, "given": given, "name": f"{given} {surname}".strip(),
           "issuer": l1[2:5].translate(LETTER_FIX).replace("<", ""), "nationality": l2[10:13].translate(LETTER_FIX).replace("<", ""), "sex": {"M": "Male", "F": "Female"}.get(l2[20], ""),
           "number": number, "birth": _date(birth, False) if birth else "", "expiry": _date(expiry, True) if expiry else ""}
    out["complete"] = bool(out["number"] and out["birth"] and out["expiry"] and out["name"])
    return out


def read_image(data: bytes, suffix: str = ".jpg") -> dict | None:
    """Read a passport photo on the Mac; the photo itself is gone as soon as it's read."""
    from . import healthrecords
    suffix = suffix if suffix.lower() in (".jpg", ".jpeg", ".png", ".heic", ".webp") else ".jpg"
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / f"page{suffix}"
        p.write_bytes(data)
        text = healthrecords.extract_text(p)
    return read_mrz(text)


FIELDS = (("number", "Passport number"), ("expiry", "Passport expiry"), ("birth", "Date of birth"),
          ("name", "Name on passport"), ("nationality", "Nationality"))


def save(p: dict, person: str = "") -> list[str]:
    """Into the vault: yours (person "") or one of your people's ("Mia Kim · Passport number"). Returns what was saved."""
    from . import circle, vault
    saved = []
    for k, what in FIELDS:
        v = str(p.get(k) or "").strip()
        if v:
            vault.put(circle.label(person, what) if person else what, v)
            saved.append(what)
    return saved
