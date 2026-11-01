"""An ID, read from a photo on the Mac. Three kinds, each read by code, never guessed by an AI:

- a passport: the two lines of letters at the bottom of the photo page (TD3, 2 x 44, ICAO 9303);
- an ID card (many national IDs, the US Passport Card): the same kind of lines on the back, three of 30 (TD1) or
  two of 36 (TD2);
- a US or Canadian driver's license: the PDF417 barcode on the back (AAMVA).

The lines give the name, number, nationality, date of birth, sex and expiry, each held by its check digit; the
barcode gives the same from its fields. Text and barcode recognition are the Mac's own (Vision), spelling correction
off (these aren't words) and the photo turned until the lines are found; nothing is sent anywhere and the photo is
deleted once it's read. What it finds goes to the Keychain vault, under the person it belongs to.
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
# an ID card's (TD1) middle line: birth + check, sex, expiry + check, nationality
TD1_L2 = re.compile(rf"({D}{{6}})({D})([MFX<])({D}{{6}})({D})([A-Z0<]{{3}})")
# its first line: type, issuer, number + check (or "<" when the number runs on into the optional data)
TD1_L1 = re.compile(rf"([IAC][A-Z0-9<])([A-Z0<]{{3}})([A-Z0-9<]{{9}})({D}|<)([A-Z0-9<]{{0,15}})")
DOCS = {"P": "Passport", "I": "ID card", "A": "ID card", "C": "ID card"}   # the first letter of the lines

_BARCODE = r'''
use AppleScript version "2.4"
use framework "Foundation"
use framework "Vision"
on run argv
  set req to current application's VNDetectBarcodesRequest's alloc()'s init()
  req's setSymbologies:{current application's VNBarcodeSymbologyPDF417}
  set h to current application's VNImageRequestHandler's alloc()'s initWithURL:(current application's NSURL's fileURLWithPath:(item 1 of argv)) options:(current application's NSDictionary's dictionary())
  h's performRequests:{req} |error|:(missing value)
  set out to {}
  repeat with r in (req's results() as list)
    set s to r's payloadStringValue()
    if s is not missing value then set end of out to (s as text)
  end repeat
  set AppleScript's text item delimiters to (character id 29)
  return out as text
end run
'''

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


def _field(raw: str, chk: str, numeric: bool) -> str:
    """A field held by its check digit: a date is all digits; a document number can hold letters, so the gentlest
    fix that checks out wins. Nothing checks out: "" (left out rather than guessed)."""
    c = chk.translate(DIGIT_FIX)
    for v in ((raw.translate(DIGIT_FIX),) if numeric else (raw, raw.replace("O", "0"), raw.translate(DIGIT_FIX))):
        if check(v) == c:
            return v
    return ""


def _names(raw: str) -> tuple[str, str]:
    """ "ERIKSSON<<ANNA<MARIA<<<" -> ("Eriksson", "Anna Maria")."""
    parts = raw.translate(LETTER_FIX).split("<<", 1)
    surname = parts[0].replace("<", " ").strip().title()
    given = re.sub(r"\s+", " ", (parts[1] if len(parts) > 1 else "").replace("<", " ")).strip().title()
    return surname, given


def _out(doc: str, names: tuple[str, str], issuer: str, nat: str, sex: str, number: str, birth: str,
         expiry: str) -> dict:
    surname, given = names
    out = {"doc": doc, "surname": surname, "given": given, "name": f"{given} {surname}".strip(),
           "issuer": issuer.translate(LETTER_FIX).replace("<", ""),
           "nationality": nat.translate(LETTER_FIX).replace("<", ""), "sex": {"M": "Male", "F": "Female"}.get(sex, ""),
           "number": number.replace("<", ""), "birth": _date(birth, False) if birth else "",
           "expiry": _date(expiry, True) if expiry else ""}
    out["complete"] = bool(out["number"] and out["birth"] and out["expiry"] and out["name"])
    return out


def _line1(head: str, rows: list[str]) -> str:
    """Where the first line starts: a row that begins like one ("P<UTO", "I<UTO") and has the "<<" between the
    names, the nearest to the second line; else the last such start anywhere before it."""
    starts, at = [], 0
    for r in rows:
        starts.append(at)
        at += len(r)
    for a in reversed([a for a in starts if a < len(head)]):
        if re.match(r"[PIACV][A-Z<][A-Z0<]{3}", head[a:]) and "<<" in head[a:]:
            return head[a:]
    p = len(head)
    while p > 0:
        p = max(head.rfind(c, 0, p) for c in "PIAC")
        if p < 0 or re.match(r"[PIAC][A-Z<][A-Z0<]{3}", head[p:]):
            break
    return head[p:] if p >= 0 else ""


def _td3(blob: str, rows: list[str]) -> dict | None:
    """A passport (TD3, 2 x 44) or an ID card with two lines of 36 (TD2): their second lines are alike."""
    m = LINE2.search(blob)
    if not m:
        return None
    num_raw, num_chk, nat, birth_raw, birth_chk, sex, exp_raw, exp_chk = m.groups()
    l1 = _line1(blob[:m.start()], rows)
    if l1[:1] == "V":                                    # a visa isn't an ID
        return None
    return _out(DOCS.get(l1[:1], "Passport"), _names(l1[5:]) if len(l1) > 5 else ("", ""),
                l1[2:5] if len(l1) >= 5 else "", nat, sex, _field(num_raw, num_chk, False),
                _field(birth_raw, birth_chk, True), _field(exp_raw, exp_chk, True))


def _td1(blob: str) -> dict | None:
    """An ID card with three lines of 30 (TD1): the number on the first, dates on the second, the name on the third."""
    found = [TD1_L2.match(blob, i) for i in range(len(blob))]
    found = [m for m in found if m]
    if not found:
        return None
    # the middle line whose dates check out (digits in the first line's optional data could look like one)
    m = next((m for m in found if _field(m[1], m[2], True) and _field(m[4], m[5], True)), found[0])
    birth_raw, birth_chk, sex, exp_raw, exp_chk, nat = m.groups()
    head, number, issuer = blob[:m.start()], "", ""

    def num(l1: re.Match) -> str:
        _, _, raw, chk, extra = l1.groups()
        if chk == "<":                                   # a long number: the rest and its check digit run on
            more = extra.split("<", 1)[0]
            return _field(raw + more[:-1], more[-1], False) if len(more) >= 2 else ""
        return _field(raw, chk, False)
    starts = [x for x in (TD1_L1.match(head, i) for i in range(len(head) - 1, -1, -1)) if x]
    l1 = next((x for x in starts if num(x)), starts[0] if starts else None)   # nearest whose number checks out
    if l1:
        issuer, number = l1[2], num(l1)
    # the third line: past the optional data and the overall check digit (12 at most), letters and fillers only
    rest = blob[m.end():]
    tail = re.sub(r"^[A-Z0-9<]{0,11}?\d", "", rest[:12]) + rest[12:]
    name = re.match(r"[A-Z<]*", tail.lstrip("<")).group(0)[:30]
    return _out("ID card", _names(name) if "<<" in name else ("", ""), issuer, nat, sex, number,
                _field(birth_raw, birth_chk, True), _field(exp_raw, exp_chk, True))


def _score(p: dict | None) -> int:
    return -1 if not p else sum(bool(p[k]) for k in ("number", "birth", "expiry", "name"))


def read_mrz(text: str) -> dict | None:
    """The details from recognised text: a passport's two lines, or an ID card's three (or two); None when no such
    lines are there. Lines split into pieces, stray spaces, a filler read as « or K, a 0 read as O are all fine; a
    field whose check digit doesn't add up is left out rather than guessed. Both layouts are tried; the one whose
    check digits add up wins (a passport on a tie)."""
    rows = [r for r in _clean(text).split("\n") if r]
    blob = "".join(rows)
    a, b = _td3(blob, rows), _td1(blob)
    if a is not None and _score(a) >= _score(b):
        return a
    return b if _score(b) > 0 else None


# a driver's license barcode (AAMVA DL/ID card design standard): each field is three letters, then its value
AAMVA_FIELDS = ("DAQ", "DCS", "DAC", "DCT", "DAD", "DAA", "DBB", "DBA", "DBC", "DAJ", "DCG", "DCF")


def _aamva_date(v: str, canada: bool) -> str:
    """US cards write MMDDCCYY, Canadian ones CCYYMMDD; a month is never 19 or 20, so the two can't be confused."""
    v = re.sub(r"\D", "", v)[:8]
    if len(v) != 8:
        return ""
    y, m, d = (v[:4], v[4:6], v[6:]) if canada or v[:2] in ("19", "20") else (v[4:], v[:2], v[2:4])
    try:
        return date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return ""


def read_aamva(payload: str) -> dict | None:
    """A US or Canadian driver's license (or state ID) from its barcode's text; None when it isn't one."""
    t = payload or ""
    head = re.search(r"(?:ANSI |AAMVA)\s?\d{6}", t)
    if not head:
        return None
    body = t[head.end():]
    # the header lists the subfiles; the first field starts right after the subfile's own "DL" (or "ID")
    sub = re.search(r"(?:DL|ID)(?=[A-Z]{3})", re.split(r"[\n\r]", body, maxsplit=1)[0])
    if sub:
        body = body[sub.end():]
    f: dict[str, str] = {}
    for line in re.split(r"[\n\r\x1e]+", body):
        line = line.strip()
        if line[:3] in AAMVA_FIELDS and line[:3] not in f:
            f[line[:3]] = line[3:].strip()
    if not (f.get("DAQ") and (f.get("DCS") or f.get("DAA"))):
        return None
    if f.get("DCS"):
        surname, given = f["DCS"], f.get("DAC") or f.get("DCT", "").replace(",", " ")
    else:        # an older card: "LAST,FIRST,MIDDLE" in one field
        parts = [x.strip() for x in f.get("DAA", "").split(",")]
        surname, given = parts[0], " ".join(parts[1:2])
    tidy = lambda x: re.sub(r"\s+", " ", (x or "").replace("<", " ")).strip().title()
    surname, given = tidy(surname), tidy(given)
    canada = f.get("DCG", "").upper().startswith("CAN")
    state = re.sub(r"[^A-Z]", "", f.get("DAJ", "").upper())[:2]
    out = {"doc": "Driver's license", "surname": surname, "given": given, "name": f"{given} {surname}".strip(),
           "issuer": state, "state": state, "nationality": "",
           "sex": {"1": "Male", "2": "Female", "M": "Male", "F": "Female"}.get(f.get("DBC", "")[:1], ""),
           "number": re.sub(r"\s+", "", f["DAQ"]), "birth": _aamva_date(f.get("DBB", ""), canada),
           "expiry": _aamva_date(f.get("DBA", ""), canada)}
    out["complete"] = bool(out["number"] and out["birth"] and out["expiry"] and out["name"])
    return out


def _osascript(script: str, path: Path) -> str:
    if not shutil.which("osascript"):
        return ""
    try:
        return subprocess.run(["osascript", "-e", script, str(path)], capture_output=True, text=True,
                              timeout=90).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _ocr(path: Path) -> str:
    return _osascript(_OCR, path)


def _barcodes(path: Path) -> list[str]:
    """What the PDF417 barcodes in a photo say (Vision finds them at any angle, so no turning)."""
    return [x for x in _osascript(_BARCODE, path).split("\x1d") if x.strip()]


def read_image(data: bytes, suffix: str = ".jpg") -> dict | None:
    """Read an ID photo on the Mac: a license's barcode first, then the lines, turning the photo until they're
    found. None when it holds neither. The photo is gone once it's read."""
    suffix = suffix.lower() if suffix.lower() in (".jpg", ".jpeg", ".png", ".heic", ".webp") else ".jpg"
    best = None
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / f"page{suffix}"
        src.write_bytes(data)
        for code in _barcodes(src):
            got = read_aamva(code)
            if got:
                return got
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


# what each kind of ID saves, under the names the vault and the People page use
FIELDS = {
    "Passport": (("number", "Passport number"), ("expiry", "Passport expiry"), ("birth", "Date of birth"),
                 ("name", "Name on passport"), ("nationality", "Nationality")),
    "ID card": (("number", "ID number"), ("expiry", "ID expiry"), ("birth", "Date of birth"),
                ("name", "Name on ID"), ("nationality", "Nationality")),
    "Driver's license": (("number", "Driver's license number"), ("expiry", "Driver's license expiry"),
                         ("birth", "Date of birth"), ("name", "Name on driver's license"),
                         ("state", "Driver's license state")),
}


def save(p: dict, person: str = "", known: str = "") -> list[str]:
    """Into the vault: yours (person "") or one of your people's ("Mia Kim · Passport number"). Returns what was saved.
    The name on the ID is kept only when it isn't the name Yolkee already has (`known`): a middle name, say."""
    from . import circle, vault
    saved = []
    for k, what in FIELDS.get(str(p.get("doc") or ""), FIELDS["Passport"]):
        v = str(p.get(k) or "").strip()
        if k == "name" and circle.same_name(v, known or person):
            continue
        if v:
            vault.put(circle.label(person, what) if person else what, v)
            saved.append(what)
    return saved
