"""Your medical records: reports you add (PDFs, photos of lab results) and health accounts you sign in to.

Everything stays on the Mac in ~/Yolkee/health/records/ (only you can read it). The AI may read a record only after
you allowed it once on the Health page ("ask once"); until then the tools say so and nothing is read. Portals are read
in Yolkee's own browser with your login, read-only: Yolkee never sends messages, books, pays or changes anything
there. Yolkee explains results in plain words; it doesn't diagnose.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path

from . import health, switches

EXT = (".pdf", ".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff", ".txt", ".csv", ".md", ".json", ".zip")
IMAGE = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff")
MAX_TEXT = 40_000
FLAGS = ("high", "low", "normal", "")


class RecordError(ValueError):
    pass


def _dir() -> Path:
    d = health.home() / "records"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def _rid_ok(rid: str) -> bool:
    return bool(re.fullmatch(r"[a-f0-9]{12}", rid or ""))


def _meta_path(rid: str) -> Path:
    if not _rid_ok(rid):
        raise RecordError("No such record.")
    return _dir() / rid / "meta.json"


def _load(rid: str) -> dict:
    try:
        return json.loads(_meta_path(rid).read_text())
    except (OSError, ValueError):
        raise RecordError("No such record.")


def _save(m: dict) -> None:
    p = _meta_path(m["id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(p.parent, 0o700)
    p.write_text(json.dumps(m, ensure_ascii=False))
    os.chmod(p, 0o600)


# ---- reading the text out of a report ------------------------------------------------------------------------
_PDF = r'''
use AppleScript version "2.4"
use framework "Foundation"
use framework "Quartz"
on run argv
  set doc to current application's PDFDocument's alloc()'s initWithURL:(current application's NSURL's fileURLWithPath:(item 1 of argv))
  if doc is missing value then return ""
  return (doc's |string|()) as text
end run
'''
_OCR = r'''
use AppleScript version "2.4"
use framework "Foundation"
use framework "Vision"
on run argv
  set req to current application's VNRecognizeTextRequest's alloc()'s init()
  req's setRecognitionLevel:(current application's VNRequestTextRecognitionLevelAccurate)
  req's setUsesLanguageCorrection:true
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


def extract_text(path: Path) -> str:
    """Text of a report, read on the Mac: PDFs with PDFKit, photos with the Mac's own text recognition."""
    ext = path.suffix.lower()
    try:
        if ext in (".txt", ".csv", ".md", ".json"):
            return path.read_text(errors="replace")[:MAX_TEXT]
        if ext == ".zip":                                # an app's export: the readable files inside, newest data first
            import zipfile
            out = []
            with zipfile.ZipFile(path) as z:
                names = sorted((n for n in z.namelist() if n.lower().endswith((".csv", ".json", ".txt"))
                                and not n.startswith("__MACOSX")), key=lambda n: -z.getinfo(n).file_size)
                for n in names[:40]:
                    out.append(f"## {n}\n" + z.read(n)[:8000].decode("utf-8", "replace"))
                    if sum(map(len, out)) > MAX_TEXT:
                        break
            return "\n\n".join(out)[:MAX_TEXT]
        script = _PDF if ext == ".pdf" else _OCR if ext in IMAGE else ""
        if not script or not shutil.which("osascript"):
            return ""
        p = subprocess.run(["osascript", "-e", script, str(path)], capture_output=True, text=True, timeout=120)
        return (p.stdout or "").strip()[:MAX_TEXT]
    except (OSError, subprocess.SubprocessError):
        return ""


# ---- records ---------------------------------------------------------------------------------------------------
def add_file(name: str, data: bytes, source: str = "upload") -> dict:
    base = re.sub(r"[^\w.()' -]+", "_", Path(name or "report.pdf").name, flags=re.U).strip(" .") or "report.pdf"
    if not base.lower().endswith(EXT):
        raise RecordError("Add a PDF, a photo or a text file.")
    if not data:
        raise RecordError("That file is empty.")
    if len(data) > 25 * 1024 * 1024:
        raise RecordError("That file is too big (25 MB max).")
    rid = secrets.token_hex(6)
    d = _dir() / rid
    d.mkdir(mode=0o700)
    f = d / base
    f.write_bytes(data)
    os.chmod(f, 0o600)
    m = {"id": rid, "file": base, "title": Path(base).stem.replace("_", " ")[:80], "date": "", "added": time.time(),
         "source": source, "summary": "", "values": [], "text": extract_text(f), "read": False}
    _save(m)
    return public(m)


def add_text(title: str, text: str, date: str = "", source: str = "portal") -> dict:
    """A result Yolkee read on a health account, kept like any other record."""
    text = (text or "").strip()
    if not text:
        raise RecordError("Nothing to save.")
    rid = secrets.token_hex(6)
    m = {"id": rid, "file": "", "title": (title or "Result").strip()[:80], "date": _date(date), "added": time.time(),
         "source": (source or "portal")[:60], "summary": "", "values": [], "text": text[:MAX_TEXT], "read": True}
    _save(m)
    return public(m)


def _date(s: str) -> str:
    s = (s or "").strip()[:10]
    return s if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else ""


def _clean_values(values) -> list[dict]:
    out = []
    for v in (values or [])[:80]:
        if not isinstance(v, dict) or not str(v.get("name", "")).strip():
            continue
        flag = str(v.get("flag", "")).lower().strip()
        out.append({"name": str(v["name"]).strip()[:60], "value": str(v.get("value", "")).strip()[:30],
                    "unit": str(v.get("unit", "")).strip()[:20], "range": str(v.get("range", "")).strip()[:40],
                    "flag": flag if flag in FLAGS else ""})
    return out


KINDS = {"lab": "Lab results", "vitals": "Vitals", "visit": "Visits", "note": "Doctor notes", "imaging": "Imaging",
         "insurance": "Insurance", "other": "Other"}


def folder() -> Path:
    """Where the documents are kept for you to browse in Finder, sorted by kind: ~/Documents/Health Records."""
    return Path(str(switches.get("health_folder") or "") or (Path.home() / "Documents" / "Health Records")).expanduser()


def _safe(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r'[/\\:*?"<>|\x00-\x1f]+', " ", s or "")).strip(" .")[:70] or "Record"


def export(m: dict) -> str:
    """Copy the document (PDF, photo) into the folder, named "2025-06-02 Lipid panel.pdf", under its kind."""
    if not m.get("file"):
        return ""
    src = _dir() / m["id"] / m["file"]
    if not src.is_file():
        return ""
    day = m.get("date") or time.strftime("%Y-%m-%d", time.localtime(m.get("added") or time.time()))
    dest = folder() / KINDS.get(m.get("kind") or "other", "Other") / f"{day} {_safe(m.get('title', ''))}{src.suffix.lower()}"
    old = m.get("exported") or ""
    if old == str(dest) and dest.exists():
        return old
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.read_bytes() != src.read_bytes():
        dest = dest.with_name(f"{dest.stem} ({m['id'][:4]}){dest.suffix}")
    shutil.copy2(src, dest)
    if old and old != str(dest):
        try:                                            # renamed or re-sorted: don't leave the old copy behind
            Path(old).unlink()
        except OSError:
            pass
    return str(dest)


def write_index() -> None:
    write_workbook()


def save_reading(rid: str, title: str = "", date: str = "", summary: str = "", values=None, kind: str = "",
                 lab: str = "") -> dict:
    """What Yolkee understood from a record: a short title, the test date, a plain summary, who measured it (the lab,
    hospital or device) and every value exactly as the report gives it, with the report's own normal range."""
    m = _load(rid)
    if lab.strip():
        m["lab"] = lab.strip()[:60]
    if kind in KINDS:
        m["kind"] = kind
    if title.strip():
        m["title"] = title.strip()[:80]
    if _date(date):
        m["date"] = _date(date)
    if summary.strip():
        m["summary"] = summary.strip()[:1200]
    if values is not None:
        m["values"] = _clean_values(values)
    m["read"] = True
    try:
        m["exported"] = export(m) or m.get("exported", "")
    except OSError:
        pass
    _save(m)
    try:
        write_workbook()
    except OSError:
        pass
    return public(m)


def public(m: dict) -> dict:
    return {k: m.get(k) for k in ("id", "title", "date", "added", "source", "summary", "values", "read", "file", "kind",
                                  "exported", "lab")} | \
        {"has_text": bool(m.get("text")), "title": short_title(m.get("title")), "lab": short_source(m.get("lab")),
         "full_title": m.get("title", "")}


def items() -> list[dict]:
    out = []
    for p in _dir().glob("*/meta.json"):
        try:
            out.append(public(json.loads(p.read_text())))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda r: (r["date"] or "", r["added"]), reverse=True)


def remove(rid: str) -> None:
    """Delete a report everywhere: from Yolkee, its copy in Documents › Health Records, and the Excel workbook."""
    _meta_path(rid)
    try:
        old = (_load(rid).get("exported") or "")
        if old and Path(old).resolve().is_relative_to(folder().resolve()):
            Path(old).unlink(missing_ok=True)
    except (OSError, ValueError, RecordError):
        pass
    shutil.rmtree(_dir() / rid, ignore_errors=True)
    try:
        write_workbook()
    except OSError:
        pass


def file_path(rid: str) -> Path | None:
    m = _load(rid)
    if not m.get("file"):
        return None
    p = _dir() / rid / m["file"]
    return p if p.is_file() else None


def trends() -> list[dict]:
    """Each test over time (newest first), e.g. LDL across three reports."""
    by: dict[str, dict] = {}
    for r in items():
        for v in r["values"]:
            k = v["name"].lower()
            t = by.setdefault(k, {"name": v["name"], "unit": v["unit"], "points": []})
            t["points"].append({"date": r["date"] or time.strftime("%Y-%m-%d", time.localtime(r["added"])),
                                "value": v["value"], "flag": v["flag"], "range": v["range"]})
    return sorted(by.values(), key=lambda t: (-len(t["points"]), t["name"].lower()))


# ---- what the AI may do ----------------------------------------------------------------------------------------
def ai_allowed() -> bool:
    return bool(switches.get("health_ai"))


NOT_ALLOWED = ("The user hasn't allowed the AI to read their health records yet. Nothing was read. Tell them they can "
               "allow it once on the Health page (Records), then ask again.")


def ai_list() -> list[dict] | str:
    if not ai_allowed():
        return NOT_ALLOWED
    return [{k: r[k] for k in ("id", "title", "date", "source", "summary", "values")} | {"needs_reading": not r["read"]}
            for r in items()]


def ai_read(rid: str) -> dict | str:
    if not ai_allowed():
        return NOT_ALLOWED
    m = _load(rid)
    out = {"id": m["id"], "title": m["title"], "date": m["date"], "source": m["source"], "text": m.get("text", "")}
    if not out["text"] and m.get("file", "").lower().endswith(IMAGE + (".pdf",)):
        out["note"] = "No text could be read from this file (maybe a blurry photo). Ask the user for a clearer copy."
    return out


# ---- health accounts ---------------------------------------------------------------------------------------------
def _portals_file() -> Path:
    return health.home() / "portals.json"


def portals() -> list[dict]:
    try:
        v = json.loads(_portals_file().read_text())
        return v if isinstance(v, list) else []
    except (OSError, ValueError):
        return []


def brand_domain(site: str) -> str:
    """The company's own domain for its icon: cloud.ouraring.com → ouraring.com, health.stateu.edu → stateu.edu."""
    parts = _host(site).split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in ("co", "com", "org", "ac", "gov", "net", "edu"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def add_portal(name: str, url: str, kind: str = "clinic", icon: str = "") -> dict:
    url = (url or "").strip()
    if not re.match(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/|$)", url):
        raise RecordError("Use the portal's https address.")
    site = re.sub(r"^www\.", "", url.split("/")[2].lower())
    ps = [p for p in portals() if p["site"] != site]
    icon = _host(icon) if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", _host(icon or "")) else brand_domain(site)
    p = {"name": (name or site).strip()[:60], "url": url[:300], "site": site, "added": time.time(),
         "kind": kind if kind in ("app", "insurer") else "clinic", "icon": icon}
    ps.append(p)
    _portals_file().write_text(json.dumps(ps))
    os.chmod(_portals_file(), 0o600)
    return p


def mark_signed_in(url_or_site: str) -> None:
    """You signed in to this hospital's site (yourself, or with your saved login): it's connected."""
    p = portal_of(url_or_site)
    if not p:
        return
    ps = portals()
    for q in ps:
        if q["site"] == p["site"]:
            q["signed_in"] = time.time()
    _portals_file().write_text(json.dumps(ps))


def remove_portal(site: str) -> None:
    _portals_file().write_text(json.dumps([p for p in portals() if p["site"] != site]))


def _host(url_or_site: str) -> str:
    s = (url_or_site or "").lower()
    s = s.split("/")[2] if "://" in s else s.split("/")[0]
    return re.sub(r"^www\.", "", s.split(":")[0])


def portal_of(url_or_site: str) -> dict | None:
    """The portal a page belongs to: its own address, or another address it sent you to (City Clinic → HealthELife)."""
    s = _host(url_or_site)
    if not s:
        return None
    ps = portals()
    for p in ps:
        for d in [p["site"]] + p.get("also", []):
            if s == d or s.endswith("." + d):
                return p
    b = _brand(s)                       # healthplanco.org (the site) and member.healthplanco.com (where you sign in)
    if b:
        for p in ps:
            if any(_brand(d) == b for d in [p["site"]] + p.get("also", [])):
                return p
    return None


_SLD2 = {"co", "com", "org", "net", "gov", "ac", "edu"}


def _brand(host: str) -> str:
    """The name part of an address (healthplanco in www.healthplanco.org / member.healthplanco.com), if it's distinctive."""
    parts = host.lower().split(".")
    if len(parts) < 2:
        return ""
    b = parts[-3] if len(parts) >= 3 and parts[-2] in _SLD2 and len(parts[-1]) == 2 else parts[-2]
    return b if len(b) >= 6 and b not in {"google", "amazon", "microsoft", "apple", "cloudfront", "akamai", "office"} else ""


def is_portal(url_or_site: str) -> bool:
    return portal_of(url_or_site) is not None


HEALTHY = re.compile(r"patient|portal|mychart|health|epic|cerner|medical|clinic|hospital|myquest|labcorp|followmyhealth|"
                     r"oura|whoop|garmin|withings|fitbit|"
                     r"insur|member|benefit|claim|blue|bcbs|aetna|cigna|uhc|optum|humana|kaiser|anthem|elevance|caremark|"
                     r"express-?scripts|healthequity|wex|navia", re.I)


def note_hop(from_url: str, to_url: str) -> None:
    """You (or Yolkee) went from a portal to another address that's clearly part of it: treat that one as the portal too
    (read-only, its downloads kept as records)."""
    p = portal_of(from_url)
    to = _host(to_url)
    if not p or not to or is_portal(to) or not HEALTHY.search(to):
        return
    ps = portals()
    for q in ps:
        if q["site"] == p["site"]:
            q["also"] = list(dict.fromkeys(q.get("also", []) + [to]))[:8]
    _portals_file().write_text(json.dumps(ps))


def is_stub(r: dict) -> bool:
    """A record with nothing in it yet (a title seen in a list, never opened)."""
    return r.get("source") != "upload" and r.get("read") and not r.get("values") and not (r.get("summary") or "").strip()


def remove_stub(rid: str) -> bool:
    m = _load(rid)
    if m.get("source") == "upload":
        raise RecordError("Reports you added yourself stay until you delete them.")
    remove(rid)
    return True


def sync_prompt(p: dict) -> str:
    if p.get("kind") == "insurer":
        return (f"Sync my {p['name']} insurance account ({p['url']}). Read only. If it asks me to sign in, call "
                "browser_sign_in (my saved login is used). Read my plan(s) and ID card (member ID, group, Rx BIN/PCN, "
                "member services phone), this year's deductible and out-of-pocket progress, copays, and claims from the "
                "last 12 months (date, provider, service, billed, plan paid, what I owe, status). Save them with "
                "insurance_save. Keep the key documents in my records: my ID card, the Summary of Benefits and Coverage "
                "(SBC), plan documents, and every EOB from the last 12 months. Open each one: if it downloads it's kept "
                "automatically; otherwise use health_save_link for its PDF link (or health_save_page for a page). Skip ones "
                "already in health_records with the same title and date. Never pay, file, appeal or change anything. "
                "Opening pages is fine (claims, ID card, plan & benefits, deductible, documents): if a click seems to do "
                "nothing, call browser_read again (a new tab it opened is followed by itself), and if a page still won't "
                "open, browser_open its link directly. Don't give up on a section after one try. When "
                "you're done, tell me in two sentences what I owe and anything that looks off.")
    if p.get("kind") == "app":
        return (f"Sync my {p['name']} account ({p['url']}) into my health records. Read only. If it asks me to sign in, call "
                "browser_sign_in (my saved login is used). Read the last 8 weeks of daily data: sleep (hours and score), "
                "readiness or recovery, HRV, resting heart rate, steps, VO2 max, weight, blood pressure and anything else it "
                "tracks. Keep one record per week with health_record_add (title like \"" + p['name'] + " · week of 2026-10-05\", "
                "date = the week's last day, the week's numbers as text, kind vitals) and save that week's averages with "
                "health_record_save. Skip weeks already in health_records. When you're done, tell me in two or three sentences "
                "how my sleep, recovery and activity are trending.")
    return (f"Sync my {p['name']} health account ({p['url']}) into my health records. Read only. If it asks me to sign in, "
            "call browser_sign_in (my saved login is used). Then go through each section: test/lab results (everything from "
            "the last two years), vitals, visit summaries and after-visit summaries, clinical notes, medications, allergies, "
            "problems/health summary, immunizations and screenings (dental, eye, physical, Pap test, colonoscopy). For each item: open it. If it downloads or opens a document it's kept "
            "automatically; otherwise use health_save_page (or health_save_link for a link). Then health_record_read and "
            "health_record_save with every value. Skip items already in health_records with the same title and date, and "
            "never keep an item you couldn't open. If an earlier record is only a placeholder (no values, no summary) and you "
            "now have the real one, remove the placeholder with health_record_remove. Update my medications, allergies and "
            "conditions, every vaccine dose you find (Immunizations / Health Maintenance pages: name + date given) and screenings with health_profile_save. When you're done, tell me in two or three sentences what's new.")





# ---- the overview: every value placed on one simple template (extensions/health_template.json) -----------------
def template() -> list[dict]:
    try:
        rows = json.loads((Path(__file__).parent / "extensions" / "health_template.json").read_text())
        return [g for g in rows if isinstance(g, dict) and isinstance(g.get("items"), list)]
    except (OSError, ValueError):
        return []


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9%]+", " ", (s or "").lower()).strip()


def _match(name: str, tpl: list[dict]) -> dict | None:
    name = re.sub(r"\s*\([^)]*\)", "", name or "")           # "Strep test (Mar 3, 2026)" → "Strep test"
    ratio = bool(re.search(r"ratio|/", name, re.I))
    n = _norm(name)
    if not n:
        return None
    for g in tpl:
        for it in g["items"]:
            names = [_norm(it["name"])] + [_norm(a) for a in it.get("aliases", [])]
            if n in names:
                return it
    best, score = None, 0                           # "LDL Cholesterol, Calculated" → LDL (the closest name wins)
    for g in tpl:
        for it in g["items"]:
            if ratio != bool(re.search(r"ratio|/", it["name"], re.I)):
                continue                            # "Cholesterol/HDL ratio" is not total cholesterol
            for a in [_norm(it["name"])] + [_norm(a) for a in it.get("aliases", [])]:
                m = re.search(rf"(^| ){re.escape(a)}( |$)", n) if len(a) >= 3 else None
                if m:
                    sc = len(a) * 10 + (5 if m.start() == 0 else 0)
                    if sc > score:
                        best, score = it, sc
    return best


# ---- short names everywhere: "WHOOP Labs (Labcorp)" → "WHOOP", "Visit summary – Mar 3–4, 2025 (knee pain)"
# → "Visit summary · Knee pain". The date is always shown on its own, so it never sits inside a name.
BRANDS = ("WHOOP", "Oura", "Quest", "Labcorp", "Function Health", "InsideTracker", "Apple Health", "Garmin", "Fitbit",
          "Eight Sleep", "Dexcom", "Levels", "Withings", "One Medical", "Kaiser", "CVS", "Walgreens", "City Clinic",
          "Mass General", "MGH", "Brigham", "Beth Israel", "Boston Children's", "Mayo Clinic", "Cleveland Clinic")
_FLUFF = re.compile(r"\b(biomarkers?|advanced|labs?|results?|reports?|patient portal|portal|app|healthelife|online|"
                    r"account|dashboard|data|export)\b", re.I)
_DATEISH = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:\s*[-–]\s*\d{1,2})?"
                      r"(?:,?\s*\d{4})?|\b\d{4}-\d{2}(?:-\d{2})?\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|\b(19|20)\d{2}\b", re.I)


def short_source(src: str) -> str:
    s = re.sub(r"\s+", " ", str(src or "")).strip()
    if not s:
        return ""
    for b in BRANDS:
        if re.search(rf"(^|\W){re.escape(b)}(\W|$)", s, re.I):
            return b
    s = re.sub(r"\s*\([^)]*\)", "", s)
    t = re.sub(r"\s+", " ", _FLUFF.sub("", s)).strip(" -–·,:") or s
    return " ".join(t.split()[:3])[:28]


def short_sources(srcs) -> list[str]:
    out = []
    for x in srcs or []:
        v = short_source(x)
        if v and v not in out:
            out.append(v)
    return out


def short_title(t: str) -> str:
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    if not t:
        return "Result"
    t = re.sub(r"\bweek of\s+\S+", "weekly", t, flags=re.I)
    notes = [x.strip() for x in re.findall(r"\(([^)]*)\)", t) if not _DATEISH.search(x) and x.strip()]
    t = re.sub(r"\s*\([^)]*\)", "", t)
    t = re.sub(r"\s*[–—-]\s*(?=[^–—-]*$)" + r"(.*)$", lambda m: "" if _DATEISH.search(m[1]) and len(_DATEISH.sub("", m[1]).strip(" ,–-")) < 3 else " – " + m[1], t)
    t = re.sub(r"\s+", " ", _DATEISH.sub("", t)).strip(" ,–—-:·")
    t = re.sub(r"\s+(and|,)\s*$", "", t)
    if notes and len(t) + len(notes[0]) < 40:
        t += " · " + notes[0][:1].upper() + notes[0][1:]
    if len(t) > 42:
        t = t[:42].rsplit(" ", 1)[0].rstrip(",:;–-") + "…"
    return t or "Result"


# ---- one standard for every result ------------------------------------------------------------------------------
# Every value, from any source, becomes one row: date, test (one name for the same test everywhere), value, unit, the
# standard US adult normal range for that test (the report's own range when there's no standard one), flag against
# that range, and where it came from (shown only when you tap the point). The same result saved twice is kept once.
# One test = one trend, whichever lab measured it.
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def norm_range(r: str) -> str:
    r = (r or "").strip().replace("–", "-").replace("—", "-").replace("≤", "<=").replace("≥", ">=")
    r = re.sub(r"\s*(?:to|-)\s*", "-", r) if re.search(r"\d\s*(?:to|-)\s*\d", r) else r
    return re.sub(r"\s+", " ", r)[:40]


def _bounds(r: str):
    r = norm_range(r)
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\s*\S*", r)
    if m:
        return float(m[1]), float(m[2])
    m = re.fullmatch(r"(<=?)\s*(\d+(?:\.\d+)?)\s*\S*", r)
    if m:
        return None, float(m[2])
    m = re.fullmatch(r"(>=?)\s*(\d+(?:\.\d+)?)\s*\S*", r)
    if m:
        return float(m[2]), None
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*\+\s*\S*", r)          # "95+"
    if m:
        return float(m[1]), None
    return None


def canon_unit(u: str) -> str:
    """Same unit, different spelling: mEq/L = mmol/L (for these tests), mL/min/1.73m² = mL/min, K/µL = 10^3/uL…"""
    u = (u or "").lower().replace(" ", "").replace("²", "2").replace("μ", "u").replace("µ", "u").replace("mc", "u")
    u = u.replace("/1.73m2", "").replace("meq", "mmol").replace("iu", "u")
    u = re.sub(r"^(x?10\^?e?3|thou(?:sand)?|10\*3|k)/", "k/", u)
    u = re.sub(r"^(x?10\^?e?6|mil(?:lion)?|10\*6|m)/ul$", "m/ul", u)
    return u


def flag_for(value: str, rng: str, reported: str = "") -> str:
    """high / low / abnormal / normal against the report's own range; "" when the report gave no range or flag."""
    b = _bounds(rng)
    nums = _NUM.findall(str(value))
    if b and nums:
        x = float(nums[0])
        lo, hi = b
        if lo is not None and x < lo:
            return "low"
        if hi is not None and x > hi:
            return "high"
        return "normal"
    if rng and not b:                                     # a word range: "Negative", "Non-reactive"
        same = str(value).strip().lower() == norm_range(rng).lower()
        return "normal" if same else "abnormal" if value else ""
    return ""


def results() -> list[dict]:
    """Every value in the standard form, newest first, one row per result (sources merged)."""
    tpl = template()
    out: dict[tuple, dict] = {}
    for r in items():
        if r.get("kind") == "insurance":
            continue
        day = r["date"] or time.strftime("%Y-%m-%d", time.localtime(r["added"]))
        src = (r.get("lab") or r.get("source") or "").strip()
        src = "" if src == "upload" else src
        for v in r["values"]:
            it = _match(v["name"], tpl)
            test = it["name"] if it else re.sub(r"\s*\([^)]*\)", "", v["name"]).strip()
            lab_rng = norm_range(v.get("range", ""))
            unit_ok = not (it and it.get("unit") and v.get("unit") and canon_unit(it["unit"]) != canon_unit(v["unit"]))
            rng = norm_range(it["range"]) if it and it.get("range") and unit_ok else lab_rng   # one US standard per test
            row = {"date": day, "test": test, "key": it["key"] if it else _norm(test), "name": v["name"], "value": v["value"],
                   "unit": v.get("unit", ""), "range": rng, "lab_range": lab_rng, "flag": flag_for(v["value"], rng, v.get("flag", "")),
                   "sources": short_sources([src or r["title"]]), "records": [r["id"]], "report": short_title(r["title"])}
            k = (day, row["key"], str(v["value"]).strip(), row["unit"].lower())
            if k in out:                                   # the same result from two places: one row, both sources
                o = out[k]
                for x in row["sources"]:
                    if x not in o["sources"]:
                        o["sources"].append(x)
                o["records"].append(r["id"])
                if not o["range"] and rng:
                    o["range"], o["flag"] = rng, row["flag"]
                if not o.get("lab_range") and lab_rng:
                    o["lab_range"] = lab_rng
            else:
                out[k] = row
    return sorted(out.values(), key=lambda x: (x["date"], x["test"]), reverse=True)


def series() -> list[dict]:
    """Trends: one per test (all labs together, judged on the same standard range)."""
    by: dict[tuple, dict] = {}
    for x in results():
        k = (x["key"], x["unit"].lower().replace(" ", ""))
        s_ = by.setdefault(k, {"key": "|".join(k), "test": x["test"], "unit": x["unit"], "range": x["range"], "points": [],
                                "sources": []})
        s_["points"].append({"date": x["date"], "value": x["value"], "unit": x["unit"], "flag": x["flag"],
                             "range": x["range"], "sources": x["sources"]})
        for src in x["sources"]:
            if src not in s_["sources"]:
                s_["sources"].append(src)
    out = list(by.values())
    names = {}
    for s_ in out:
        names.setdefault(s_["test"], []).append(s_)
    for s_ in out:                                     # tell apart the same test under different standards
        s_["label"] = s_["test"] if len(names[s_["test"]]) == 1 else f'{s_["test"]} ({s_["unit"] or "no unit"})'
        s_["latest"] = s_["points"][0]
    return out


def write_workbook() -> str:
    """~/Documents/Health Records/Health Results.xlsx: Needs attention, All results (by date), Trends (same standard
    only) and Where tested (which source measured what). Rewritten after every new reading."""
    from . import xlsx
    rows = results()
    if not rows:
        return ""
    f = folder()
    f.mkdir(parents=True, exist_ok=True)
    head = ["Date", "Test", "Value", "Unit", "Normal range", "Flag", "Source", "Lab's own range", "As written"]
    line = lambda x: [x["date"], x["test"], x["value"], x["unit"], x["range"] or "—", (x["flag"] or "not given").capitalize(),
                      "; ".join(x["sources"]), x.get("lab_range") or "", x["name"]]
    bad = [x for x in rows if x["flag"] in ("high", "low", "abnormal")]
    ser = sorted(series(), key=lambda s_: s_["label"].lower())
    dates = sorted({x["date"] for x in rows})
    trend = [["Test", "Unit", "Normal range"] + dates]
    trend_tint = [False]
    for s_ in ser:
        cells = {p["date"]: p["value"] + ({"high": " ↑", "low": " ↓", "abnormal": " !"}.get(p["flag"], "")) for p in s_["points"]}
        trend.append([s_["label"], s_["unit"], s_["range"] or "—"] + [cells.get(d, "") for d in dates])
        trend_tint.append(s_["latest"]["flag"] in ("high", "low", "abnormal"))
    srcs = sorted({s for x in rows for s in x["sources"]})
    tests = sorted({x["test"] for x in rows}, key=str.lower)
    seen = {}
    for x in rows:
        for s in x["sources"]:
            seen.setdefault((x["test"], s), x["date"])
    cover = [["Test"] + srcs] + [[t] + [seen.get((t, s), "") for s in srcs] for t in tests]
    out = f / "Health Results.xlsx"
    xlsx.write(out, [
        {"name": "Needs attention", "rows": [head] + [line(x) for x in bad], "widths": [12, 28, 10, 12, 16, 10, 30, 16, 30],
         "tint": [False] + [True] * len(bad), "bold_col": 2},
        {"name": "All results", "rows": [head] + [line(x) for x in rows], "widths": [12, 28, 10, 12, 16, 10, 30, 16, 30],
         "tint": [False] + [x["flag"] in ("high", "low", "abnormal") for x in rows], "bold_col": 2},
        {"name": "Trends", "rows": trend, "widths": [30, 10, 16] + [12] * len(dates), "tint": trend_tint},
        {"name": "Where tested", "rows": cover, "widths": [28] + [22] * len(srcs)},
    ])
    old = f / "Health summary.csv"
    if old.exists():
        try:
            old.unlink()
        except OSError:
            pass
    return str(out)


def summary() -> dict:
    """Groups of the template with the newest value of each test and its history; anything that doesn't fit the
    template goes under Other. Empty groups are left out."""
    try:
        sync_vaccines()                 # vaccines in any report land in your vaccine list
    except OSError:
        pass
    tpl = template()
    keyed = {it["key"] for g in tpl for it in g["items"]}
    rows: dict[str, list] = {}
    other: dict[str, dict] = {}
    for s_ in series():
        tkey = s_["key"].split("|")[0]
        row = {"key": s_["key"], "name": s_["label"], "unit": s_["unit"], "range": s_["range"], "sources": s_["sources"],
               "points": [{**p, "record": ""} for p in s_["points"]]}
        if tkey in keyed:
            rows.setdefault(tkey, []).append(row)
        else:
            other[s_["key"]] = row
    groups = []
    for g in tpl:
        got = [r for it in g["items"] for r in rows.get(it["key"], [])]
        if got:
            groups.append({"group": g["group"], "rows": got})
    if any(k in rows for k in ("bp", "blood_pressure")):      # one Blood pressure row is enough
        other = {k: v for k, v in other.items() if not re.search(r"systolic|diastolic|mean arterial", k.split("|")[0])}
    if other:
        groups.append({"group": "Other", "rows": sorted(other.values(), key=lambda x: x["name"].lower())})
    for g in groups:
        for row in g["rows"]:
            row["points"].sort(key=lambda p: p["date"], reverse=True)       # newest first
            row["latest"] = row["points"][0]
    attention = [{"key": r["key"], "name": r["name"], "latest": r["latest"], "range": r["range"], "sources": r["latest"].get("sources", []),
                  "group": g["group"]} for g in groups for r in g["rows"] if r["latest"]["flag"] in ("high", "low", "abnormal")]
    return {"groups": groups, "profile": profile(), "attention": attention,
            "counts": {"results": len(results()), "sources": len({s for x in results() for s in x["sources"]})}}


# ---- medicines, allergies and conditions the records mention -----------------------------------------------------
def _profile_file() -> Path:
    return health.home() / "profile.json"


LISTS = ("medications", "allergies", "conditions")
DATED = ("immunizations", "screenings", "procedures")       # [{name, date, next_due?, result?}]; procedures = surgeries & treatments


def _dated(v) -> list[dict]:
    out = []
    for x in (v or [])[:200]:
        if isinstance(x, str):
            x = {"name": x}
        if not isinstance(x, dict) or not str(x.get("name", "")).strip():
            continue
        e = {"name": str(x["name"]).strip()[:60], "date": _date(str(x.get("date", ""))),
             "next_due": _date(str(x.get("next_due", ""))), "result": str(x.get("result", "")).strip()[:80]}
        if x.get("manual"):
            e["manual"] = True
        out.append(e)
    return sorted(out, key=lambda e: e["date"] or "", reverse=True)


_MON = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def _when_noted(text: str) -> str:
    """'YYYY-MM' (or 'YYYY') from notes like '(Aug 2025)', '(ordered, Sep 2026)', '(2025-08-03)'; '' if none."""
    m = re.search(r"(\d{4})-(\d{2})", text)
    if m:
        return f"{m[1]}-{m[2]}"
    m = re.search(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{4})\b", text)
    if m and m[1].lower() in _MON:
        return f"{m[2]}-{_MON[m[1].lower()]:02d}"
    m = re.search(r"\b(19|20)\d{2}\b", text)
    return m.group(0) if m else ""


def _clean_item(x) -> tuple[str, str]:
    """('Seasonal allergies', '2024-05') from 'Seasonal allergies (May 2024)': no notes in brackets."""
    if isinstance(x, dict):
        name, when = str(x.get("name", "")), str(x.get("date", ""))
    else:
        name, when = str(x), ""
    notes = " ".join(re.findall(r"\(([^)]*)\)", name))
    name = re.sub(r"\s*\([^)]*\)", "", name)
    name = re.sub(r"\s*[,;–—-]\s*(dx|diagnosed|noted|since)\b.*$", "", name, flags=re.I).strip(" ,;-")
    return name[:60], _when_noted(when or notes)


def _clean_list(items, by_date: bool) -> list[str]:
    seen, out = set(), []
    for i, x in enumerate(items or []):
        name, when = _clean_item(x)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            out.append((when, -i, name))
    if by_date:      # newest first; ones with no date keep their place after them
        out.sort(key=lambda t: (t[0] != "", t[0], t[1]), reverse=True)
    else:
        out.sort(key=lambda t: t[1], reverse=True)
    return [n for _w, _i, n in out][:40]


def profile() -> dict:
    try:
        p = json.loads(_profile_file().read_text())
    except (OSError, ValueError):
        p = {}
    out = {k: _clean_list(p.get(k, []), by_date=(k == "conditions")) for k in LISTS}
    out.update({k: _dated(p.get(k)) for k in DATED})
    return out


def save_profile(medications=None, allergies=None, conditions=None, immunizations=None, screenings=None,
                 procedures=None) -> dict:
    """Replace the lists given (only the ones passed). Medications etc. are short items ("Lisinopril 10 mg daily");
    immunizations and screenings are {name, date, next_due, result}."""
    try:
        p = json.loads(_profile_file().read_text())        # as saved (keeps when each condition was found)
        if not isinstance(p, dict):
            p = {}
    except (OSError, ValueError):
        p = {}
    for k, v in (("medications", medications), ("allergies", allergies), ("conditions", conditions)):
        if v is not None:
            p[k] = [x if isinstance(x, str) else f"{x.get('name', '')} ({x.get('date', '')})" for x in v
                    if (isinstance(x, str) and x.strip()) or (isinstance(x, dict) and x.get("name"))][:40]
    for k, v in (("immunizations", immunizations), ("screenings", screenings), ("procedures", procedures)):
        if v is not None:
            new = [dict(x, manual=False) if isinstance(x, dict) else x for x in v]          # from the records
            seen = {(x["name"].lower(), x["date"]) for x in _dated(new)}
            keep_all = k == "immunizations"              # vaccines only ever add up: a new list never drops a dose
            gone = {tuple(x) for x in p.get("vaccines_removed", [])} if keep_all else set()
            new = [x for x in _dated(new) if (x["name"].lower(), x["date"]) not in gone]
            mine = [x for x in _dated(p.get(k)) if (keep_all or x.get("manual")) and (x["name"].lower(), x["date"]) not in seen]
            p[k] = _dated(new + mine)        # what you logged yourself is kept
    _profile_file().write_text(json.dumps(p, ensure_ascii=False))
    os.chmod(_profile_file(), 0o600)
    return profile()


# ---- vaccines, read straight from your reports (no AI needed): "influenza virus vaccine ... Date Received: Nov 06, 2023"
VACCINES = [   # (what reports call it, the short name you see)
    (r"papilloma|\bhpv\b|gardasil", "HPV"), (r"influenza|\bflu\b|fluzone|flucelvax|afluria|flublok", "Flu"),
    (r"sars-?cov-?2|covid|pfizer|moderna|spikevax|comirnaty|novavax", "COVID-19"),
    (r"hepatitis b|hep b|heplisav|engerix|recombivax", "Hepatitis B"), (r"hepatitis a|hep a|havrix|vaqta", "Hepatitis A"),
    (r"twinrix", "Hepatitis A & B"), (r"\btdap\b|boostrix|adacel", "Tdap"), (r"\btd\b(?! ?ap)|tenivac", "Td"),
    (r"zoster|shingles|shingrix", "Shingles"), (r"pneumococcal|prevnar|pneumovax|pcv ?\d+|ppsv", "Pneumococcal"),
    (r"\bmmr\b|measles", "MMR"), (r"varicella|chickenpox|varivax", "Chickenpox"), (r"\brsv\b|arexvy|abrysvo", "RSV"),
    (r"meningococcal|menactra|menveo|menquadfi|bexsero|trumenba|menb", "Meningococcal"), (r"polio|\bipv\b", "Polio"),
    (r"typhoid", "Typhoid"), (r"yellow fever", "Yellow fever"), (r"japanese encephalitis", "Japanese encephalitis"),
    (r"rabies", "Rabies"), (r"\bhib\b|haemophilus", "Hib"),
]
_VDATE = re.compile(r"(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|[A-Z][a-z]{2,8}\.? \d{1,2},? \d{4})")


def _any_date(s: str) -> str:
    """'Nov 06, 2023', '10/2/2023' or '2023-11-06' → '2023-11-06'."""
    s = s.strip().replace(".", "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", s)
    if m:
        y = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
        return f"{y:04d}-{int(m[1]):02d}-{int(m[2]):02d}"
    m = re.fullmatch(r"([A-Za-z]{3})[a-z]* (\d{1,2}),? (\d{4})", s)
    if m and m[1].lower() in _MON:
        return f"{m[3]}-{_MON[m[1].lower()]:02d}-{int(m[2]):02d}"
    return ""


def vaccines_in_text(text: str) -> list[dict]:
    """[{name, date}] for every vaccine line in a report with a date right after it (within a few lines)."""
    lines = [l.strip() for l in (text or "").splitlines()]
    out, seen = [], set()
    for i, l in enumerate(lines):
        low = l.lower()
        if len(l) > 90 or not l or re.search(r"immunity|antibod|titer|serolog|allerg|declin|refus|\btest|pcr|antigen|"
                                             r"result|screen|naat|swab", low):
            continue
        near = " ".join(lines[i + 1:i + 4]).lower()
        if re.search(r"\b(negative|positive|not detected|detected)\b", near) and "vaccin" not in low:
            continue                                            # a test result, not a shot
        name = next((short for pat, short in VACCINES if re.search(pat, low)), None)
        if not name or not re.search(r"vaccin|immuniz|shot|dose|\btdap\b|\btd\b|pfizer|moderna|gardasil|shingrix|prevnar|"
                                     r"sars|covid|influenza|mmr|varicella|zoster|papilloma", low):
            continue
        when = ""
        for j in range(i, min(i + 5, len(lines))):
            if j > i and any(re.search(p, lines[j].lower()) for p, _ in VACCINES) and re.search(r"vaccin|sars|covid|tdap", lines[j].lower()):
                break                                           # the next vaccine started: no date for this one
            if re.search(r"modified|author|printed|generated|updated|reviewed|expir|\blot\b|born|birth", lines[j], re.I):
                continue                                        # an admin date, not when the shot was given
            m = _VDATE.search(lines[j])
            if m:
                when = _any_date(m.group(1))
                break
        if when and (name, when) not in seen:
            seen.add((name, when))
            out.append({"name": name, "date": when})
    return out


def sync_vaccines() -> None:
    """Add every vaccine found in your reports to your list (once; ones you removed stay removed)."""
    try:
        p = json.loads(_profile_file().read_text())
        if not isinstance(p, dict):
            p = {}
    except (OSError, ValueError):
        p = {}
    have = {(x["name"].lower(), x["date"]) for x in _dated(p.get("immunizations"))}
    gone = {tuple(x) for x in p.get("vaccines_removed", [])}
    found = []
    for m in _all_meta():
        for v in vaccines_in_text((m.get("text") or "") + "\n" + (m.get("summary") or "")):
            k = (v["name"].lower(), v["date"])
            if k not in have and k not in gone:
                have.add(k)
                found.append(v)
    if found:
        p["immunizations"] = _dated(found + list(p.get("immunizations") or []))
        _profile_file().write_text(json.dumps(p, ensure_ascii=False))
        os.chmod(_profile_file(), 0o600)


def _all_meta() -> list[dict]:
    out = []
    for f in _dir().glob("*/meta.json"):
        try:
            out.append(json.loads(f.read_text()))
        except (OSError, ValueError):
            continue
    return out


def dated_change(kind: str, add: dict | None = None, remove: dict | None = None) -> dict:
    """You edit your own vaccines or surgeries & treatments: add one ({name, date, next_due, result}) and/or remove one
    (matched by name and date). Editing = remove the old one and add the new one."""
    if kind not in ("immunizations", "procedures"):
        raise RecordError("Unknown list")
    try:
        p = json.loads(_profile_file().read_text())
        if not isinstance(p, dict):
            p = {}
    except (OSError, ValueError):
        p = {}
    cur = _dated(p.get(kind))
    if isinstance(remove, dict) and remove.get("name"):
        n, d = str(remove["name"]).strip().lower(), _date(str(remove.get("date", "")))
        cur = [x for x in cur if not (x["name"].lower() == n and x["date"] == d)]
        if kind == "immunizations" and not (isinstance(add, dict) and str(add.get("name", "")).strip()):
            p["vaccines_removed"] = (p.get("vaccines_removed") or [])[-200:] + [[n, d]]
    if isinstance(add, dict) and str(add.get("name", "")).strip():
        cur = _dated([dict(add, manual=True)] + cur)
    p[kind] = cur
    _profile_file().write_text(json.dumps(p, ensure_ascii=False))
    os.chmod(_profile_file(), 0o600)
    return profile()


def med_change(add: str = "", remove: str = "", replace: str = "") -> dict:
    """You edit your own medicine list: add one, remove one (by the name shown), or replace one with a new line."""
    try:
        p = json.loads(_profile_file().read_text())
        if not isinstance(p, dict):
            p = {}
    except (OSError, ValueError):
        p = {}
    meds = [m for m in p.get("medications", []) if isinstance(m, str)]
    gone = (remove or replace).strip().lower()
    if gone:
        meds = [m for m in meds if _clean_item(m)[0].lower() != gone]
    new = re.sub(r"\s+", " ", add or "").strip()[:80]
    if new and not any(_clean_item(m)[0].lower() == _clean_item(new)[0].lower() for m in meds):
        meds.insert(0, new)
    p["medications"] = meds[:40]
    _profile_file().write_text(json.dumps(p, ensure_ascii=False))
    os.chmod(_profile_file(), 0o600)
    return profile()


def template_names() -> str:
    return ", ".join(it["name"] for g in template() for it in g["items"])


RULES = ("VACCINES: every time you read anything health-related from the user (a report, visit summary, health profile, patient-portal page, photo of a vaccine card, school/travel/employer form, or something they tell you), look for vaccines and immunizations: look under Immunizations, Vaccines, Shots, Health Maintenance, Preventive care and visit notes. Save EACH dose as its own entry in health_profile_save immunizations: {name: the short common name (Flu, COVID-19, Tdap, Td, HPV, Hepatitis A, Hepatitis B, Shingles, Pneumococcal, MMR, Chickenpox, RSV, Meningococcal, Polio...), date: the day it was GIVEN (YYYY-MM-DD; not a 'last modified', printed or review date), next_due if the record says when the next dose is due}. Doses are added to the list, never replace what's there. Do not count tests (a negative COVID test) or immunity/antibody results as vaccines. If they ask, tell them which routine vaccines look missing or due for an adult their age (e.g. yearly flu, Tdap every 10 years) and suggest they confirm with their doctor or pharmacist. HEALTH RECORDS: Keep names short: a record title is 2-4 words with no date in it (e.g. \"Lipid panel\", \"Visit summary\"), and lab is just the brand or clinic (\"WHOOP\", \"Quest\", \"City Clinic\"). health_records lists the user's medical reports and health-account results (with lab values "
         "you saved); health_record_read gives one record's text. When a record needs_reading, read it and call "
         "health_record_save with a SHORT title (2-4 words, no date, e.g. 'Knee visit', 'Lipid panel'), the test date "
         "(YYYY-MM-DD), a summary of at most 15 plain words (no jargon, no full sentences of detail), its kind (lab, vitals, visit, note, imaging or other), lab (who measured it: the lab, hospital or device, e.g. 'Labcorp', 'MGB'), and every lab value and vital sign exactly as the report gives it: name, value, unit, and the report's OWN normal range copied as printed (never a generic range; leave it empty if the report shows none); flag only what the report itself marks or what falls outside that range. Use "
         "these names when they fit: " + template_names() + " (blood pressure as one value like 128/84). Keep the "
         "user's medications, allergies, conditions (short names only; put when it was found as (YYYY-MM) after the name, "
         "nothing else in brackets), immunizations (vaccine name + date + when the next dose is due), procedures (surgeries "
         "and other treatments such as a course of physical therapy or radiation: short name, date, a few words in result) and "
         "screenings (e.g. dental cleaning, eye exam, physical, Pap test, colonoscopy: date, result, next due) up to date "
         "with health_profile_save (whole lists). Explain results "
         "kindly and simply, point out what's outside the range and what changed since earlier reports, and suggest "
         "questions for their doctor. Never diagnose, never change their treatment, and for anything urgent tell them "
         "to contact their doctor or emergency services. HEALTH ACCOUNTS (health_portals): you may open and READ them "
         "in your browser with the user's saved login. Opening, viewing and downloading documents (results, visit "
         "summaries, clinical notes, PDFs) IS reading, so do it: a file the portal downloads is saved to the user's "
         "health records automatically; health_save_link keeps the document behind a link, health_save_page keeps the "
         "page you're on. Then health_record_read and health_record_save it. Go through every recent result, note and "
         "visit summary, not just the first. Never send a message, book or cancel, pay, sign, or change anything in a "
         "portal. If the tools say the user hasn't "
         "allowed health records, don't try another way.")
