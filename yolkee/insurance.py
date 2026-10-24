"""Your health insurance in one place: plan cards (member ID, group, Rx numbers, phone), this year's deductible and
out-of-pocket progress, and claims from your Explanation of Benefits.

Kept on this Mac only, in ~/Yolkee/health/insurance.json (readable only by you). Filled in by Yolkee from the card
photos, EOBs and plan documents you add (or that it reads on your insurer's site, read only), after you've allowed it
to read health records. Yolkee never pays, files, appeals or changes anything with your insurer.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import time
from pathlib import Path

from . import healthrecords

TYPES = ("medical", "dental", "vision", "pharmacy")
STATUS = ("paid", "processing", "denied", "")

# Big US insurers: name, sign-in page, logo domain (their real icon is looked up from it)
KNOWN = [
    ("UnitedHealthcare", "https://www.myuhc.com/", "uhc.com"),
    ("Aetna", "https://www.aetna.com/", "aetna.com"),
    ("Cigna", "https://my.cigna.com/", "cigna.com"),
    ("Blue Cross Blue Shield", "https://www.bcbs.com/", "bcbs.com"),
    ("Anthem", "https://www.anthem.com/", "anthem.com"),
    ("Humana", "https://www.humana.com/", "humana.com"),
    ("Kaiser Permanente", "https://healthy.kaiserpermanente.org/", "kaiserpermanente.org"),
    ("Oscar", "https://www.hioscar.com/", "hioscar.com"),
    ("Harvard Pilgrim", "https://www.harvardpilgrim.org/", "harvardpilgrim.org"),
    ("Tufts Health Plan", "https://tuftshealthplan.com/", "tuftshealthplan.com"),
    ("Mass General Brigham Health Plan", "https://www.massgeneralbrighamhealthplan.org/", "massgeneralbrighamhealthplan.org"),
    ("Ambetter", "https://www.ambetterhealth.com/", "ambetterhealth.com"),
    ("Medicare", "https://www.medicare.gov/account/login", "medicare.gov"),
    ("Delta Dental", "https://www.deltadental.com/", "deltadental.com"),
    ("VSP Vision", "https://www.vsp.com/", "vsp.com"),
]


def _file() -> Path:
    return _home() / "insurance.json"


def _home() -> Path:
    from . import health
    return health.home()


def load() -> dict:
    try:
        d = json.loads(_file().read_text())
        if isinstance(d, dict):
            d.setdefault("plans", [])
            d.setdefault("claims", [])
            return d
    except (OSError, ValueError):
        pass
    return {"plans": [], "claims": []}


def _write(d: dict) -> None:
    p = _file()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    os.chmod(tmp, 0o600)
    tmp.replace(p)


def _s(v, n: int = 80) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _money(v) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 2)
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(v))
    return round(float(m.group(0).replace(",", "")), 2) if m else None


def _date(v) -> str:
    return healthrecords._date(str(v or ""))


def _domain(name: str, site: str = "") -> str:
    site = _s(site, 120).lower()
    site = re.sub(r"^https?://", "", site).split("/")[0].removeprefix("www.")
    if site:
        return site
    n = name.lower()
    for k, _url, dom in KNOWN:
        if k.lower() in n or n and n in k.lower():
            return dom
    return ""


def _plan(p: dict, old: dict | None = None) -> dict:
    o = dict(old or {})
    for k, n in (("insurer", 60), ("plan", 80), ("member_id", 40), ("group", 40), ("rx_bin", 12), ("rx_pcn", 20),
                 ("rx_group", 20), ("phone", 30), ("network", 40), ("member", 60)):
        if p.get(k):
            o[k] = _s(p[k], n)
    t = _s(p.get("type"), 20).lower()
    o["type"] = t if t in TYPES else o.get("type", "medical")
    if p.get("site") or not o.get("site"):
        o["site"] = _domain(o.get("insurer", ""), p.get("site", ""))
    for k in ("effective", "ends"):
        if _date(p.get(k)):
            o[k] = _date(p[k])
    for k in ("deductible", "deductible_met", "oop_max", "oop_met", "premium"):
        v = _money(p.get(k))
        if v is not None:
            o[k] = v
    cp = p.get("copays")
    if isinstance(cp, dict):
        o["copays"] = {_s(k, 30): _s(v, 30) for k, v in list(cp.items())[:8] if _s(v, 30)}
    if _s(p.get("year"), 4).isdigit():
        o["year"] = _s(p["year"], 4)
    o.setdefault("id", secrets.token_hex(6))
    o["updated"] = time.time()
    return o


def _same_plan(a: dict, b: dict) -> bool:
    if a.get("member_id") and b.get("member_id"):
        return a["member_id"] == b["member_id"] and a.get("type", "medical") == b.get("type", "medical")
    return _s(a.get("insurer")).lower() == _s(b.get("insurer")).lower() and \
        a.get("type", "medical") == (_s(b.get("type")).lower() or "medical")


def _claim(c: dict, old: dict | None = None) -> dict:
    o = dict(old or {})
    for k, n in (("provider", 80), ("service", 80), ("patient", 40), ("claim_no", 40), ("insurer", 60)):
        if c.get(k) and _s(c[k], n).lower() != str(o.get(k, "")).lower():
            o[k] = _s(c[k], n)
    if _date(c.get("date")):
        o["date"] = _date(c["date"])
    for k in ("billed", "allowed", "plan_paid", "you_owe"):
        v = _money(c.get(k))
        if v is not None:
            o[k] = v
    st = _s(c.get("status"), 20).lower()
    o["status"] = st if st in STATUS else ("paid" if "paid" in st else "denied" if "den" in st else
                                            "processing" if st else o.get("status", ""))
    o.setdefault("id", secrets.token_hex(6))
    return o


def _same_claim(a: dict, b: dict) -> bool:
    if a.get("claim_no") and b.get("claim_no"):
        return a["claim_no"] == _s(b["claim_no"], 40)
    return a.get("date") == _date(b.get("date")) and _s(a.get("provider")).lower() == _s(b.get("provider")).lower() \
        and a.get("billed") == _money(b.get("billed"))


def save(plans=None, claims=None) -> dict:
    """What Yolkee read from a card, EOB or plan page. Plans and claims are matched and updated, never duplicated."""
    d = load()
    for p in (plans or [])[:12]:
        if not isinstance(p, dict) or not (p.get("insurer") or p.get("member_id")):
            continue
        i = next((i for i, x in enumerate(d["plans"]) if _same_plan(x, p)), None)
        if i is None:
            d["plans"].append(_plan(p))
        else:
            d["plans"][i] = _plan(p, d["plans"][i])
    for c in (claims or [])[:200]:
        if not isinstance(c, dict) or not (c.get("provider") or c.get("claim_no")):
            continue
        i = next((i for i, x in enumerate(d["claims"]) if _same_claim(x, c)), None)
        if i is None:
            d["claims"].append(_claim(c))
        else:
            d["claims"][i] = _claim(c, d["claims"][i])
    d["claims"].sort(key=lambda c: c.get("date", ""), reverse=True)
    d["claims"] = d["claims"][:500]
    _write(d)
    return view()


def remove(kind: str, iid: str) -> dict:
    d = load()
    key = "plans" if kind == "plan" else "claims"
    d[key] = [x for x in d[key] if x.get("id") != iid]
    _write(d)
    return view()


def view() -> dict:
    d = load()
    order = {t: i for i, t in enumerate(TYPES)}
    plans = sorted(d["plans"], key=lambda p: order.get(p.get("type", "medical"), 9))
    year = time.strftime("%Y")
    owe = sum(c.get("you_owe") or 0 for c in d["claims"] if c.get("date", "").startswith(year))
    return {"plans": plans, "claims": d["claims"], "year": year, "you_owe_year": round(owe, 2),
            "known": [{"name": n, "url": u, "icon": dom} for n, u, dom in KNOWN],
            "insurers": [p for p in healthrecords.portals() if p.get("kind") == "insurer"]}


def ai_view() -> dict | str:
    if not healthrecords.ai_allowed():
        return healthrecords.NOT_ALLOWED
    v = view()
    v.pop("known", None)
    return v


RULES = ("INSURANCE: insurance_view shows the user's health insurance plans and claims. When they add an insurance card, "
         "EOB (Explanation of Benefits), summary of benefits or a page from their insurer's site, read it and call "
         "insurance_save: plans [{insurer, type medical/dental/vision/pharmacy, plan, member, member_id, group, rx_bin, "
         "rx_pcn, rx_group, phone (member services), network, effective, deductible, deductible_met, oop_max, oop_met, "
         "copays {primary, specialist, urgent care, ER, generic Rx...}}] and claims [{date, provider, service (2-4 words), "
         "claim_no, billed, allowed, plan_paid, you_owe, status paid/processing/denied}]. Only include what's actually "
         "there. Explain coverage, bills and denials simply. You may READ the insurer's site; never pay, file, appeal, "
         "change a plan, or send a message there: the user does those.")
