"""A passport, read from a photo on the Mac: the two lines of letters at the bottom of the photo page (the
machine-readable zone, the same on every passport since ICAO 9303) give the name, number, nationality, date of
birth, sex and expiry, each checked by its check digit. Text recognition is the Mac's own (Vision), with spelling
correction off (these aren't words) and the photo turned until the lines are found; nothing is sent anywhere and the
photo is deleted once it's read. What it finds goes to the Keychain vault, under the person it belongs to.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

DIGIT_FIX = str.maketrans({"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6"})
LETTER_FIX = str.maketrans({"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B", "6": "G"})   # country codes, names
FILLER = re.compile(r"[<«‹(\[{|]")                     # what text recognition makes of the filler sign "<"
D = r"[0-9OQDILZSBG]"                                   # a digit, or a letter recognition gives for one
# the second line's core: number + check, nationality, birth + check, sex, expiry + check
LINE2 = re.compile(rf"([A-Z0-9<]{{9}})({D})([A-Z0-9<]{{3}})({D}{{6}})({D})([MFX<])({D}{{6}})({D})")

_OCR = r'''
use AppleScript version "2.4"
use framework "Foundation"
use framework "Vision"
on run argv
  set req to current application's VNRecognizeTextRequest's alloc()'s init()
  req's setRecognitionLevel:(current application's VNRequestTextRecognitionLevelAccurate)
  req's setUsesLanguageCorrection:false
  set h to current application's VNImageRequestHandler's alloc()'s initWithURL:(current application's NSURL's fileURLWithPath:(item 1 of argv)) options:(current application's NSDictionary's dictionary())
  h's performRequests:{req} |error|:(missing value)
  set out to {}
  repeat with r in (req's results() as list)
    set end of out to ((r's topCandidates:1)'s firstObject()'s |string|()) as text
  end repeat
  set AppleScript's text item delimiters to linefeed
  return out as text
end run
'''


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


def _clean(text: str) -> str:
    """Upper case, the filler sign back to "<", nothing but A-Z, 0-9 and "<"; runs of K (a filler read as K) too."""
    t = FILLER.sub("<", (text or "").upper())
    t = re.sub(r"K{3,}", lambda m: "<" * len(m.group(0)), t)
    return re.sub(r"[^A-Z0-9<\n]", "", t)


def read_mrz(text: str) -> dict | None:
    """The passport's details from recognised text, or None when the lines aren't there. Lines split into pieces,
    stray spaces, a filler read as « or K, a 0 read as O are all fine; a field whose check digit doesn't add up is
    left out rather than guessed."""
    rows = [r for r in _clean(text).split("\n") if r]
    blob = "".join(rows)
    m = LINE2.search(blob)
    if not m:
        return None
    num_raw, num_chk, nat, birth_raw, birth_chk, sex, exp_raw, exp_chk = m.groups()
    head = blob[:m.start()]
    p = head.rfind("P")
    while p > 0 and not re.match(r"P[A-Z<][A-Z0-9<]{3}", head[p:]):
        p = head.rfind("P", 0, p)
    l1 = head[p:] if p >= 0 else ""

    def field(raw: str, chk: str, numeric: bool) -> str:
        c = chk.translate(DIGIT_FIX)
        # a date is all digits; a passport number can hold letters, so the gentlest fix that checks out wins
        for v in ((raw.translate(DIGIT_FIX),) if numeric else (raw, raw.replace("O", "0"), raw.translate(DIGIT_FIX))):
            if check(v) == c:
                return v
        return ""
    number = field(num_raw, num_chk, False).replace("<", "")
    birth = field(birth_raw, birth_chk, True)
    expiry = field(exp_raw, exp_chk, True)
    names = l1[5:].translate(LETTER_FIX).split("<<", 1) if len(l1) > 5 else [""]
    surname = names[0].replace("<", " ").strip().title()
    given = re.sub(r"\s+", " ", (names[1] if len(names) > 1 else "").replace("<", " ")).strip().title()
    out = {"surname": surname, "given": given, "name": f"{given} {surname}".strip(),
           "issuer": l1[2:5].translate(LETTER_FIX).replace("<", "") if len(l1) >= 5 else "",
           "nationality": nat.translate(LETTER_FIX).replace("<", ""), "sex": {"M": "Male", "F": "Female"}.get(sex, ""),
           "number": number, "birth": _date(birth, False) if birth else "", "expiry": _date(expiry, True) if expiry else ""}
    out["complete"] = bool(out["number"] and out["birth"] and out["expiry"] and out["name"])
    return out


def _ocr(path: Path) -> str:
    if not shutil.which("osascript"):
        return ""
    try:
        p = subprocess.run(["osascript", "-e", _OCR, str(path)], capture_output=True, text=True, timeout=90)
        return p.stdout or ""
    except (OSError, subprocess.SubprocessError):
        return ""


def read_image(data: bytes, suffix: str = ".jpg") -> dict | None:
    """Read a passport photo on the Mac, turning it until the lines are found; the photo is gone once it's read."""
    suffix = suffix.lower() if suffix.lower() in (".jpg", ".jpeg", ".png", ".heic", ".webp") else ".jpg"
    best = None
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / f"page{suffix}"
        src.write_bytes(data)
        for turn in (0, 90, 270, 180):
            img = src
            if turn:
                img = Path(d) / f"turned{turn}.jpg"
                r = subprocess.run(["sips", "-r", str(turn), str(src), "-s", "format", "jpeg", "--out", str(img)],
                                   capture_output=True, timeout=60)
                if r.returncode:
                    continue
            got = read_mrz(_ocr(img))
            if got and got["complete"]:
                return got
            best = best or got
    return best


FIELDS = (("number", "Passport number"), ("expiry", "Passport expiry"), ("birth", "Date of birth"),
          ("name", "Name on passport"), ("nationality", "Nationality"))


def save(p: dict, person: str = "", known: str = "") -> list[str]:
    """Into the vault: yours (person "") or one of your people's ("Mia Kim · Passport number"). Returns what was saved.
    The name on the passport is kept only when it isn't the name Yolkee already has (`known`): a middle name, say."""
    from . import circle, vault
    saved = []
    for k, what in FIELDS:
        v = str(p.get(k) or "").strip()
        if k == "name" and circle.same_name(v, known or person):
            continue
        if v:
            vault.put(circle.label(person, what) if person else what, v)
            saved.append(what)
    return saved
