"""Postal addresses as proper fields (street, apt, city, state, ZIP, country), so they go into delivery and
booking forms correctly. Whatever comes in (Apple Contacts, typing, an old one-line address) is tidied here."""
from __future__ import annotations

import re

FIELDS = ("street", "line2", "city", "state", "zip", "country")
US_STATES = {"alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
             "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
             "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
             "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
             "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
             "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
             "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
             "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
             "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
             "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC", "puerto rico": "PR"}
ABBR = set(US_STATES.values())
US_NAMES = {"us", "usa", "u.s.", "u.s.a.", "united states", "united states of america", "america"}
LINE2 = re.compile(r"^(apt|apartment|suite|ste|unit|#|fl|floor|room|rm|bldg|building)\b\.?\s*", re.I)


def _c(v) -> str:
    return " ".join(str(v or "").replace("\r", " ").split()).strip(" ,")


def is_us(d: dict) -> bool:
    c = _c(d.get("country")).lower()
    return c in US_NAMES or (not c and (_c(d.get("state")).upper() in ABBR or re.fullmatch(r"\d{5}(-\d{4})?", _c(d.get("zip"))) is not None))


def normalize(d: dict) -> dict:
    out = {k: _c(d.get(k)) for k in FIELDS}
    if is_us(out):
        out["state"] = US_STATES.get(out["state"].lower(), out["state"].upper() if len(out["state"]) == 2 else out["state"])
        out["country"] = "United States"
        m = re.fullmatch(r"(\d{5})(\d{4})", out["zip"])
        if m:
            out["zip"] = f"{m.group(1)}-{m.group(2)}"
    if out["line2"] and LINE2.match(out["line2"]) is None and re.fullmatch(r"\w{1,6}", out["line2"]):
        out["line2"] = "Apt " + out["line2"]
    return out


def one_line(d: dict) -> str:
    d = normalize(d)
    us = d["country"] == "United States"
    tail = " ".join(x for x in (d["state"], d["zip"]) if x)
    parts = [d["street"], d["line2"], d["city"], tail] + ([] if us else [d["country"]])
    return ", ".join(p for p in parts if p)


def parse(text: str) -> dict:
    """Best effort for a one-line or multi-line address: '1 Main St, Apt 4, Springfield, IL 62701, USA'."""
    parts = [_c(p) for p in re.split(r"[\n,]+", text or "") if _c(p)]
    d = {k: "" for k in FIELDS}
    if not parts:
        return d
    if parts[-1].lower() in US_NAMES or (len(parts) > 2 and not re.search(r"\d", parts[-1]) and parts[-1].lower() not in US_STATES):
        d["country"] = parts.pop()
    if parts:                                   # "IL 62701" / "Illinois 62701" / "62701"
        m = re.match(r"^([A-Za-z .]+?)\s+(\d{5}(?:-\d{4})?)$", parts[-1]) or re.match(r"^()(\d{5}(?:-\d{4})?)$", parts[-1])
        if m:
            d["state"], d["zip"] = m.group(1).strip(), m.group(2)
            parts.pop()
        elif parts[-1].upper() in ABBR or parts[-1].lower() in US_STATES:
            d["state"] = parts.pop()
    if len(parts) >= 2:
        d["city"] = parts.pop()
    if parts:
        d["street"] = parts.pop(0)
        if parts:
            d["line2"] = ", ".join(parts)
    elif d["city"] and not d["street"]:
        d["street"], d["city"] = d["city"], ""
    return normalize(d)


def from_contact(raw: dict) -> dict:
    """Apple Contacts sometimes puts the whole address into 'street'. Split it properly."""
    street_lines = [_c(x) for x in str(raw.get("street") or "").replace("\r", "\n").split("\n") if _c(x)]
    if not raw.get("city") and (len(street_lines) > 1 or "," in (raw.get("street") or "")):
        d = parse("\n".join(street_lines + [_c(raw.get(k)) for k in ("state", "zip", "country") if raw.get(k)]))
        return d
    d = {"street": street_lines[0] if street_lines else "", "line2": ", ".join(street_lines[1:]),
         "city": raw.get("city", ""), "state": raw.get("state", ""), "zip": raw.get("zip", ""),
         "country": raw.get("country", "") or ("United States" if (raw.get("code") or "").lower() == "us" else "")}
    if not d["line2"] and d["street"] and re.search(r"\b(apt|unit|suite|ste|#)\b", d["street"], re.I):
        m = re.search(r",?\s*\b((?:apt|unit|suite|ste|#)\.?\s*\S+)$", d["street"], re.I)
        if m:
            d["line2"], d["street"] = m.group(1), d["street"][:m.start()].strip(" ,")
    return normalize(d)
