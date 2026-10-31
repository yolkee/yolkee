"""Your daily health numbers from Apple Health, sent by a Shortcut on your iPhone (Health data never leaves iPhone
any other way: Apple doesn't let web apps read it).

Each run the Shortcut posts recent steps, sleep, resting heart rate and weight to Yolkee on your Mac, using a
private link that only works for this. Everything is kept on the Mac in ~/Yolkee/health/ (readable only by you),
never shared, and never written into Yolkee's notes about you.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import statistics
import time
from datetime import date, timedelta
from pathlib import Path

from . import switches

METRICS = {   # name: (label, unit, how to combine a day's samples); shown only when there is data
    "readiness": ("Readiness", "", "last"),
    "sleepscore": ("Sleep score", "", "last"),
    "strain": ("Strain", "", "last"),
    "steps": ("Steps", "", "sum"),
    "distance": ("Walking + running", "km", "sum"),
    "flights": ("Flights climbed", "", "sum"),
    "energy": ("Active energy", "kcal", "sum"),
    "exercise": ("Exercise", "min", "sum"),
    "sleep": ("Sleep", "h", "sum_hours"),
    "mindful": ("Mindful minutes", "min", "sum"),
    "resting": ("Resting heart rate", "bpm", "avg"),
    "heart": ("Heart rate", "bpm", "avg"),
    "walkhr": ("Walking heart rate", "bpm", "avg"),
    "hrv": ("Heart rate variability", "ms", "avg"),
    "oxygen": ("Blood oxygen", "%", "avg"),
    "respiratory": ("Respiratory rate", "/min", "avg"),
    "vo2": ("Cardio fitness", "mL/kg·min", "avg"),
    "bp_sys": ("Blood pressure, top", "mmHg", "avg"),
    "bp_dia": ("Blood pressure, bottom", "mmHg", "avg"),
    "glucose": ("Blood glucose", "mg/dL", "avg"),
    "weight": ("Weight", "", "last"),
    "bodyfat": ("Body fat", "%", "last"),
    "bmi": ("BMI", "", "last"),
    "walkspeed": ("Walking speed", "km/h", "avg"),
    "stand": ("Stand", "min", "sum"),
}


def home() -> Path:
    d = switches.home() / "health"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def db() -> sqlite3.Connection:
    p = home() / "health.db"
    con = sqlite3.connect(p, timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS daily(day TEXT, metric TEXT, value REAL, unit TEXT, PRIMARY KEY(day, metric))")
    con.execute("DELETE FROM daily WHERE metric='weight' AND COALESCE(unit,'')=''")   # old Shortcut sent bare numbers
    # a ring or band (Oura, WHOOP, Withings: wearables.py), day by day, kept apart from Apple's numbers
    con.execute("CREATE TABLE IF NOT EXISTS wdaily(day TEXT, metric TEXT, value REAL, unit TEXT, source TEXT, "
                "PRIMARY KEY(day, metric, source))")
    os.chmod(p, 0o600)
    return con


def token() -> str:
    """The private part of the link the Shortcut posts to. Making a new one turns the old link off."""
    p = home() / "token"
    try:
        t = p.read_text().strip()
        if len(t) >= 32:
            return t
    except OSError:
        pass
    return new_token()


def new_token() -> str:
    p = home() / "token"
    t = secrets.token_urlsafe(32)
    p.write_text(t)
    os.chmod(p, 0o600)
    return t


# ------------------------------------------------------------------------------------------------ reading what Shortcuts sends
_NUM = re.compile(r"-?\d+(?:[.,]\d+)?")


def _numbers(v) -> list[float]:
    """Shortcuts may send a number, a list, or text like '8,123', '72 count/min' or '68.2 kg'."""
    if v is None or isinstance(v, bool) or v == "":
        return []
    if isinstance(v, (int, float)):
        return [float(v)]
    if isinstance(v, (list, tuple)):
        return [n for x in v for n in _numbers(x)]
    out = []
    for line in re.split(r"[\n;]+", str(v)):
        line = re.sub(r"(?<=\d),(?=\d{3}(\D|$))", "", line.strip())      # 8,123 → 8123
        m = _NUM.search(line)
        if m:
            out.append(float(m.group(0).replace(",", ".")))
    return out


def _hours(v) -> float | None:
    """Sleep durations: '7 hours 12 minutes', '7h 12m', '7:12', seconds or minutes as numbers."""
    items = v if isinstance(v, (list, tuple)) else [v] if v not in (None, "") else []
    total = 0.0
    found = False
    for it in items:
        if isinstance(it, (int, float)) and not isinstance(it, bool):
            x = float(it)
            total += x / 3600 if x > 1000 else x / 60 if x > 24 else x
            found = True
            continue
        for line in re.split(r"[\n;]+", str(it)):
            s = line.strip().lower()
            if not s:
                continue
            m = re.fullmatch(r"(\d+):(\d{2})(?::(\d{2}))?", s)
            if m:
                total += int(m.group(1)) + int(m.group(2)) / 60
                found = True
                continue
            h = re.search(r"(\d+(?:\.\d+)?)\s*(h|hr|hrs|hour|hours|\u5c0f\u65f6)", s)
            mi = re.search(r"(\d+(?:\.\d+)?)\s*(m|min|mins|minute|minutes|\u5206\u949f)\b", s)
            if h or mi:
                total += (float(h.group(1)) if h else 0) + (float(mi.group(1)) / 60 if mi else 0)
                found = True
                continue
            n = _numbers(s)
            if n:
                x = n[0]
                total += x / 3600 if x > 1000 else x / 60 if x > 24 else x
                found = True
    return round(total, 2) if found else None


def _unit(v) -> str:
    s = " ".join(str(x) for x in v) if isinstance(v, (list, tuple)) else str(v or "")
    m = re.search(r"\b(kg|lb|lbs)\b", s.lower())
    return {"lbs": "lb"}.get(m.group(1), m.group(1)) if m else ""


_FUZZY = [("resting", "resting"), ("\u9759\u606f", "resting"), ("variab", "hrv"), ("\u53d8\u5f02", "hrv"), ("sleep", "sleep"), ("\u7761\u7720", "sleep"),
          ("flight", "flights"), ("\u697c", "flights"), ("distance", "distance"), ("\u8ddd\u79bb", "distance"), ("step", "steps"),
          ("\u6b65\u6570", "steps"), ("weight", "weight"), ("body mass", "weight"), ("\u4f53\u91cd", "weight"), ("heart rate", "heart"),
          ("\u5fc3\u7387", "heart"), ("active energy", "energy"), ("\u6d3b\u52a8\u80fd\u91cf", "energy"), ("exercise", "exercise"),
          ("oxygen", "oxygen"), ("\u8840\u6c27", "oxygen"), ("respiratory", "respiratory"), ("\u547c\u5438", "respiratory")]


def _kind(t: str) -> str | None:
    t = (t or "").strip().lower()
    if t in KIND:
        return KIND[t]
    return next((k for w, k in _FUZZY if w in t), None)


def _night(end_minute: float) -> str:
    """Which night a piece of sleep belongs to: the morning you woke up. Sleep that ends after 6 pm (falling asleep
    before midnight) counts for the next morning, so one night isn't split across two days."""
    d, m = divmod(int(end_minute), 1440)
    return date.fromordinal(d + (1 if m >= 18 * 60 else 0)).isoformat()


def _unit_any(kind: str, text: str) -> str:
    t = (text or "").lower()
    if kind == "weight":
        return _unit(t)
    if kind == "distance":
        return "mi" if re.search(r"\bmi\b|mile", t) else "km" if re.search(r"\bkm\b", t) else ""
    return ""


def record(payload: dict) -> dict:
    if "type" in payload and "start" in payload:
        return record_samples(payload)
    day = str(payload.get("date") or date.today().isoformat())[:10]
    try:
        date.fromisoformat(day)
    except ValueError:
        day = date.today().isoformat()
    saved = {}
    con = db()
    try:
        for key, (_label, unit, how) in METRICS.items():
            if key not in payload:
                continue
            raw = payload[key]
            if how == "sum_hours":
                val = _hours(raw)
            else:
                nums = _numbers(raw)
                if not nums:
                    continue
                val = sum(nums) if how == "sum" else statistics.mean(nums) if how == "avg" else nums[-1]
            if val is None or val < 0 or (key == "sleep" and val > 20):
                continue
            u = _unit(raw) if key == "weight" else unit
            if key == "weight" and not u:
                continue                                  # a bare number could be anything: don't guess
            con.execute("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", (day, key, round(val, 2), u))
            saved[key] = round(val, 2)
        con.commit()
    finally:
        con.close()
    return {"day": day, "saved": saved}


_MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def _when(s: str):
    """(day 'YYYY-MM-DD', minutes since that midnight) from ISO 8601, or the phone's own date text as a fallback
    ('Oct 17, 2026 at 7:12 AM', '17 Oct 2026 07:12', '2026\u5e7410\u670817\u65e5 \u4e0a\u53487:12', '10/17/26, 7:12 AM')."""
    s = (s or "").strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{1,2}):(\d{2}))?", s)
    y = mo = d = None
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    elif (m := re.search(r"(\d{4})\s*\u5e74\s*(\d{1,2})\s*\u6708\s*(\d{1,2})", s)):
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    elif (m := re.search(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", s)):
        y, mo, d = int(m[3]), _MONTHS.get(m[1].lower()), int(m[2])
    elif (m := re.search(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{4})", s)):
        y, mo, d = int(m[3]), _MONTHS.get(m[2].lower()), int(m[1])
    elif (m := re.search(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", s)):
        y, mo, d = int(m[3]) + (2000 if len(m[3]) == 2 else 0), int(m[1]), int(m[2])
    if not (y and mo and d):
        return None
    try:
        day = date(y, mo, d).isoformat()
    except ValueError:
        return None
    if m.re.pattern.startswith("(\\d{4})-"):
        return day, (int(m[4]) * 60 + int(m[5])) if m[4] else 0          # ISO: the time is the phone's own clock
    rest = s[m.end():]
    t = re.search(r"(\d{1,2}):(\d{2})", rest)
    mins = 0
    if t:
        h = int(t[1]) % 24
        if re.search(r"pm|\u4e0b\u5348|\u665a\u4e0a", rest, re.I) and h < 12:
            h += 12
        if re.search(r"am|\u4e0a\u5348|\u51cc\u6668", rest, re.I) and h == 12:
            h = 0
        mins = h * 60 + int(t[2])
    return day, mins


def _lines(v) -> list[str]:
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v]
    return [x.strip() for x in str(v or "").split("\n")] if str(v or "").strip() else []


def record_samples(payload: dict) -> dict:
    """The Shortcut's batch: parallel lists of type / value / unit / start / end / source, newest first."""
    types, vals, units = _lines(payload.get("type")), _lines(payload.get("value")), _lines(payload.get("unit"))
    starts, ends, srcs = _lines(payload.get("start")), _lines(payload.get("end")), _lines(payload.get("source"))
    n = len(types)
    pad = lambda xs: xs + [""] * (n - len(xs))
    vals, units, starts, ends, srcs = pad(vals), pad(units), pad(starts), pad(ends), pad(srcs)
    sums: dict[tuple[str, str], dict[str, float]] = {}    # (day, metric) -> device -> total (Watch + iPhone both count)
    avgs: dict[tuple[str, str], list[float]] = {}
    lastv: dict[tuple[str, str], tuple[int, float, str]] = {}
    unit_of: dict[str, str] = {}
    asleep: dict[str, list[tuple[float, float]]] = {}
    inbed: dict[str, list[tuple[float, float]]] = {}
    oldest = {}
    seen: dict[str, int] = {}
    for i in range(n):
        seen[types[i][:40]] = seen.get(types[i][:40], 0) + 1
        kind = _kind(types[i])
        w = _when(starts[i])
        if not kind or not w:
            continue
        day, mins = w
        oldest[kind] = min(oldest.get(kind, day), day)
        if kind == "sleep":
            e = _when(ends[i]) or w
            a = date.fromisoformat(day).toordinal() * 1440 + mins
            b = date.fromisoformat(e[0]).toordinal() * 1440 + e[1]
            if b <= a or b - a > 24 * 60:
                continue
            v = vals[i].lower()
            if "awake" in v or "\u6e05\u9192" in v:
                continue
            (inbed if ("in bed" in v or "\u5367\u5e8a" in v) else asleep).setdefault(_night(b), []).append((a, b))
            continue
        nums = _numbers(vals[i])
        if not nums:
            continue
        x, how = nums[0], METRICS[kind][2]
        u = _unit_any(kind, units[i] + " " + vals[i])
        if u:
            unit_of[kind] = u
        if how == "sum":
            d = sums.setdefault((day, kind), {})
            d[srcs[i] or "?"] = d.get(srcs[i] or "?", 0) + x
        elif how == "last":
            if (day, kind) not in lastv or mins > lastv[(day, kind)][0]:
                lastv[(day, kind)] = (mins, x, u)
        else:
            avgs.setdefault((day, kind), []).append(x)

    def merged(spans):
        total, cur = 0.0, None
        for a, b in sorted(spans):
            if cur and a <= cur[1]:
                cur[1] = max(cur[1], b)
            else:
                if cur:
                    total += cur[1] - cur[0]
                cur = [a, b]
        return total + (cur[1] - cur[0] if cur else 0)

    full = n < LIMIT                                   # hit the limit: the oldest day is only partly there
    rows = []
    for (day, k), by in sums.items():
        if full or day != oldest.get(k):
            rows.append((day, k, max(by.values()), unit_of.get(k, METRICS[k][1])))   # the busiest device ≈ Health
    for (day, k), xs in avgs.items():
        rows.append((day, k, statistics.mean(xs), unit_of.get(k, METRICS[k][1])))
    for (day, k), (_m, x, u) in lastv.items():
        if u:                                          # weight with no unit could be anything: leave it out
            rows.append((day, k, x, u))
    for day in set(asleep) | set(inbed):
        if not full and day == oldest.get("sleep"):
            continue
        h = merged(asleep.get(day) or inbed.get(day, [])) / 60
        if 0 < h <= 20:
            rows.append((day, "sleep", h, "h"))
    con = db()
    saved: dict[str, float] = {}
    try:
        for day, key, val, u in rows:
            con.execute("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", (day, key, round(val, 2), u))
        con.commit()
    finally:
        con.close()
    try:   # which kinds of samples came (names and counts only, no values): helps when something seems missing
        (home() / "last_sync.json").write_text(__import__("json").dumps({"at": date.today().isoformat(), "samples": n, "types": seen}))
    except OSError:
        pass
    latest = max((r[0] for r in rows), default=date.today().isoformat())
    for day, key, val, _u in rows:
        if day == latest:
            saved[key] = round(val, 2)
    return {"day": latest, "saved": saved, "days": len({r[0] for r in rows}), "samples": n, "types": seen}


# ------------------------------------------------------------------------------------------------ showing it
# ------------------------------------------------------------------------------------------------ a ring or band
WEAR_FIRST = {"sleep", "hrv", "resting", "readiness", "sleepscore", "strain", "oxygen", "respiratory"}   # the ring knows these best


def save_wearable(source: str, days: dict, units: dict) -> int:
    """{day: {metric: value}} from Oura / WHOOP / Withings, replacing what that source said before for those days."""
    con = db()
    n = 0
    try:
        for d, vals in days.items():
            try:
                date.fromisoformat(d)
            except ValueError:
                continue
            for k, v in vals.items():
                if k in METRICS and v is not None and v >= 0:
                    con.execute("INSERT OR REPLACE INTO wdaily VALUES (?,?,?,?,?)", (d, k, round(float(v), 2), units.get(k, ""), source))
                    n += 1
        con.commit()
    finally:
        con.close()
    _now_file().parent.mkdir(parents=True, exist_ok=True)
    st = _now_state()
    st.setdefault(source, {})["synced"] = time.time()
    _now_file().write_text(json.dumps(st))
    return n


def _now_file() -> Path:
    return home() / "wear_now.json"


def _now_state() -> dict:
    try:
        return json.loads(_now_file().read_text())
    except (OSError, ValueError):
        return {}


def save_now(source: str, now: dict) -> None:
    st = _now_state()
    st.setdefault(source, {}).update(now or {})
    _now_file().write_text(json.dumps(st))


def _merged(con, since: str) -> list[tuple]:
    """Apple's days (today left out: it comes in batches) with the ring's (today in: last night is done) on top."""
    today = date.today().isoformat()
    apple = con.execute("SELECT day, metric, value, unit FROM daily WHERE day >= ? AND day < ?", (since, today)).fetchall()
    wear = con.execute("SELECT day, metric, value, unit, source FROM wdaily WHERE day >= ? AND day <= ?", (since, today)).fetchall()
    have = {(d, m) for d, m, *_ in wear if m in WEAR_FIRST or d == today}
    rows = [(d, m, v, u, "Apple Health") for d, m, v, u in apple if (d, m) not in have]
    seen = set()
    for d, m, v, u, s in sorted(wear, key=lambda r: r[4]):
        if (d, m) in seen or ((d, m) not in have and any(a[0] == d and a[1] == m for a in apple)):
            continue
        seen.add((d, m))
        rows.append((d, m, v, u, s))
    return sorted(rows)


def today_card() -> dict:
    """What your ring says about today: last night, readiness, heart now, and one line on what to do with it."""
    con = db()
    try:
        rows = con.execute("SELECT day, metric, value, unit, source FROM wdaily WHERE day >= ? ORDER BY day",
                           ((date.today() - timedelta(days=14)).isoformat(),)).fetchall()
    finally:
        con.close()
    if not rows:
        return {"wear": None}
    source = max(rows, key=lambda r: r[0])[4]
    mine = [r for r in rows if r[4] == source]
    day = max(r[0] for r in mine)
    today_s = date.today().isoformat()
    vals, days = {}, {}
    for d, m, v, u, s in sorted(mine):                 # today's numbers only: an older day is never shown as today
        if d == today_s:                               # (last night is dated today; the days before are in Past 2 Weeks)
            vals[m], days[m] = v, d
    base = {}
    for m in ("hrv", "resting", "readiness", "sleep"):
        xs = [v for d, mm, v, u, s in mine if mm == m and d < days.get(m, day)]
        if xs:
            base[m] = round(statistics.mean(xs), 1)
    now = _now_state().get(source, {})
    today = now.get("hr_day") == date.today().isoformat()
    return {"wear": {"source": source, "day": day, "values": vals, "days": days, "usual": base, "synced": now.get("synced", 0),
                     "waiting": "sleep" not in vals,           # last night hasn't reached Yolkee yet
                     "hr": now.get("hr"), "hr_at": now.get("hr_at", ""), "hr_series": now.get("hr_series", []) if today else [],
                     "advice": advice(vals, base)}}


def home_ring() -> dict | None:
    """The ring on Home: last night's sleep (with your usual), readiness, and steps so far today. None: nothing yet."""
    w = today_card().get("wear") or {}
    v, u = w.get("values") or {}, w.get("usual") or {}
    today = date.today().isoformat()
    con = db()
    try:
        steps = con.execute("SELECT value FROM wdaily WHERE day=? AND metric='steps' ORDER BY value DESC LIMIT 1", (today,)).fetchone() or \
            con.execute("SELECT value FROM daily WHERE day=? AND metric='steps'", (today,)).fetchone()
    finally:
        con.close()
    if v.get("sleep") is None and not steps:
        return None
    return {"sleep": v.get("sleep"), "usual": u.get("sleep"), "readiness": v.get("readiness"), "steps": steps[0] if steps else None}


def advice(v: dict, usual: dict) -> list[dict]:
    """A few short points from the numbers (no AI needed): how to take today. Each: an icon, a short title, one line."""
    out = []
    r = v.get("readiness")
    if r is not None:
        out.append({"icon": "bolt", "tone": "good", "title": "Push a bit today", "text": "You recovered well."} if r >= 85 else
                   {"icon": "bolt", "tone": "ok", "title": "A normal day", "text": "Ready enough; keep effort moderate."} if r >= 70 else
                   {"icon": "bolt", "tone": "low", "title": "Go easy today", "text": "Your body is still recovering; an early night helps most."})
    s = v.get("sleep")
    if s is not None and s < 6.5:
        out.append({"icon": "moon", "tone": "low", "title": f"Short night, {int(s)}h {round((s % 1) * 60)}m",
                    "text": "A 20-minute nap, or coffee before 2 PM, not after."})
    if v.get("hrv") and usual.get("hrv") and v["hrv"] < usual["hrv"] * 0.8:
        out.append({"icon": "heart", "tone": "low", "title": f"HRV low ({round(v['hrv'])} vs {round(usual['hrv'])})",
                    "text": "Stress, alcohol or a cold coming on can do that. Hydrate and slow down."})
    if v.get("resting") and usual.get("resting") and v["resting"] > usual["resting"] + 5:
        out.append({"icon": "heart", "tone": "low", "title": "Resting heart rate up", "text": "Up from your usual; worth an easier day."})
    return out[:3]


def overview(days: int = 30) -> dict:
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    con = db()
    try:
        rows5 = _merged(con, since)
        last = con.execute("SELECT MAX(day) FROM daily").fetchone()[0]
        wl = con.execute("SELECT MAX(day) FROM wdaily").fetchone()[0]
    finally:
        con.close()
    rows = [(d, m, v, u) for d, m, v, u, s in rows5]
    src = {}
    for d, m, v, u, s in rows5:
        src[m] = s
    last = max(filter(None, [last, wl]), default=None)
    out = {}
    for key, (label, unit, _how) in METRICS.items():
        series = [(d, v) for d, m, v, u in rows if m == key]
        if not series:
            continue
        u = next((u for d, m, v, u in reversed(rows) if m == key and u), unit)
        vals = [v for _d, v in series]
        week = [v for d, v in series if d >= (date.today() - timedelta(days=7)).isoformat()]
        out[key] = {"label": label, "unit": u, "latest": series[-1][1], "latest_day": series[-1][0], "source": src.get(key, ""),
                    "avg7": round(statistics.mean(week), 1) if week else None, "avg30": round(statistics.mean(vals), 1),
                    "series": [{"day": d, "value": v} for d, v in series]}
    res = {"metrics": out, "last_sync": last or "", "connected": bool(last), **today_card()}
    try:
        from . import healthscore
        res["scores"] = healthscore.scores()
    except Exception:
        res["scores"] = {"areas": [], "me": {}}
    return res


# ------------------------------------------------------------------------------------------------ full history
# The Health app's own "Export All Health Data" (export.zip) has every day you've ever recorded. Reading it once
# fills the charts back to the start; the Shortcut keeps the last few days fresh after that.
_Q = "HKQuantityTypeIdentifier"
_HK = {_Q + "StepCount": "steps", _Q + "DistanceWalkingRunning": "distance", _Q + "FlightsClimbed": "flights",
       _Q + "ActiveEnergyBurned": "energy", _Q + "AppleExerciseTime": "exercise", _Q + "RestingHeartRate": "resting",
       _Q + "HeartRate": "heart", _Q + "WalkingHeartRateAverage": "walkhr", _Q + "HeartRateVariabilitySDNN": "hrv",
       _Q + "OxygenSaturation": "oxygen", _Q + "RespiratoryRate": "respiratory", _Q + "VO2Max": "vo2",
       _Q + "BloodPressureSystolic": "bp_sys", _Q + "BloodPressureDiastolic": "bp_dia", _Q + "BloodGlucose": "glucose",
       _Q + "BodyMass": "weight", "HKCategoryTypeIdentifierSleepAnalysis": "sleep", _Q + "BodyFatPercentage": "bodyfat",
       _Q + "BodyMassIndex": "bmi", _Q + "WalkingSpeed": "walkspeed", _Q + "AppleStandTime": "stand",
       "HKCategoryTypeIdentifierMindfulSession": "mindful"}
_EXPORT_UNIT = {"kcal": "kcal", "Cal": "kcal", "kJ": "kJ", "km": "km", "mi": "mi", "kg": "kg", "lb": "lb",
                "mg/dL": "mg/dL", "mmol<180.1558800000541>/L": "mmol/L", "km/hr": "km/h", "mi/hr": "mph", "count": ""}


class _Counting:
    """Wraps the export so we can tell how far through it we are."""
    def __init__(self, fh, total: int, progress):
        self.fh, self.total, self.done, self.progress, self.last = fh, max(total, 1), 0, progress, 0.0

    def read(self, n=-1):
        b = self.fh.read(n)
        self.done += len(b)
        f = self.done / self.total
        if self.progress and f - self.last >= 0.005:
            self.last = f
            self.progress(min(f, 0.99))
        return b

    def close(self):
        self.fh.close()


def import_apple_export(path: str | Path, progress=None) -> dict:
    """export.zip (or export.xml) from Health → your picture → Export All Health Data. Streams; any size is fine."""
    import xml.etree.ElementTree as ET
    import zipfile
    path = Path(path)
    z = None
    me: dict = {}
    workouts: dict[str, dict] = {}       # "Running|2025" -> {count, minutes, km}
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        name = next((n for n in z.namelist() if n.endswith("/export.xml") or n == "export.xml"), None)
        if not name:
            raise ValueError("That zip isn't an Apple Health export.")
        fh = _Counting(z.open(name), z.getinfo(name).file_size, progress)       # z stays open for the hospital records (clinical-records/*.json) read afterwards
    else:
        fh = _Counting(open(path, "rb"), path.stat().st_size, progress)
    sums: dict[tuple[str, str], dict[str, float]] = {}          # (day, metric) -> source -> total
    avgs: dict[tuple[str, str], list[float]] = {}
    last: dict[tuple[str, str], tuple[str, float, str]] = {}      # weight: (day, metric) -> (time, value, unit)
    units_seen: dict[str, str] = {}
    asleep: dict[str, list[tuple[float, float]]] = {}
    inbed: dict[str, list[tuple[float, float]]] = {}
    n = 0

    def mins(s: str) -> float:
        d = date.fromisoformat(s[:10])
        return d.toordinal() * 1440 + int(s[11:13]) * 60 + int(s[14:16])

    try:
        for _ev, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "Record":
                if el.tag == "Me":
                    sex = el.get("HKCharacteristicTypeIdentifierBiologicalSex", "").replace("HKBiologicalSex", "")
                    blood = el.get("HKCharacteristicTypeIdentifierBloodType", "").replace("HKBloodType", "")
                    me = {"born": el.get("HKCharacteristicTypeIdentifierDateOfBirth", "")[:10],
                          "sex": "" if sex == "NotSet" else sex, "blood": "" if blood == "NotSet" else blood}
                elif el.tag == "Workout":
                    kind = re.sub(r"(?<!^)(?=[A-Z])", " ", el.get("workoutActivityType", "").replace("HKWorkoutActivityType", ""))
                    yr = el.get("startDate", "")[:4]
                    try:
                        dur = float(el.get("duration") or 0) * (60 if el.get("durationUnit") == "hr" else 1 / 60 if el.get("durationUnit") == "s" else 1)
                    except ValueError:
                        dur = 0
                    w = workouts.setdefault(f"{kind}|{yr}", {"count": 0, "minutes": 0.0})
                    w["count"] += 1
                    w["minutes"] += dur
                if el.tag in ("Workout", "ActivitySummary", "ClinicalRecord", "Correlation", "Me"):
                    el.clear()
                continue
            key = _HK.get(el.get("type", ""))
            if key:
                n += 1
                st, en, src = el.get("startDate", ""), el.get("endDate", ""), el.get("sourceName", "")
                day = st[:10]
                try:
                    if key == "sleep":
                        v = el.get("value", "")
                        if "Awake" not in v and len(en) >= 16:
                            a, b = mins(st), mins(en)
                            if 0 < b - a <= 24 * 60:
                                (inbed if "InBed" in v else asleep).setdefault(_night(b), []).append((a, b))
                    elif key == "mindful":
                        a, b = mins(st), mins(en)
                        if 0 < b - a <= 600:
                            d = sums.setdefault((day, key), {})
                            d[src] = d.get(src, 0) + (b - a)
                    else:
                        x = float(el.get("value", ""))
                        eu = el.get("unit", "")
                        if key in ("oxygen", "bodyfat") and x <= 1:
                            x *= 100                           # stored as 0.97
                        if eu in _EXPORT_UNIT:
                            units_seen[key] = _EXPORT_UNIT[eu]
                        how = METRICS[key][2]
                        if how == "sum":
                            d = sums.setdefault((day, key), {})
                            d[src] = d.get(src, 0) + x
                        elif how == "last":
                            if (day, key) not in last or st > last[(day, key)][0]:
                                last[(day, key)] = (st, x, _EXPORT_UNIT.get(eu, "") or METRICS[key][1] or "-")
                        else:
                            avgs.setdefault((day, key), []).append(x)
                except (ValueError, IndexError):
                    pass
            el.clear()
    finally:
        fh.close()

    def merged(spans):
        total, cur = 0.0, None
        for a, b in sorted(spans):
            if cur and a <= cur[1]:
                cur[1] = max(cur[1], b)
            else:
                if cur:
                    total += cur[1] - cur[0]
                cur = [a, b]
        return total + (cur[1] - cur[0] if cur else 0)

    U = lambda k: units_seen.get(k, METRICS[k][1])
    rows = [(d, k, max(by.values()), U(k)) for (d, k), by in sums.items()]
    rows += [(d, k, statistics.mean(xs), U(k)) for (d, k), xs in avgs.items()]
    rows += [(d, k, x, "" if u == "-" else u) for (d, k), (_t, x, u) in last.items() if u]
    for d in set(asleep) | set(inbed):
        h = merged(asleep.get(d) or inbed.get(d, [])) / 60
        if 0 < h <= 20:
            rows.append((d, "sleep", h, "h"))
    try:
        (home() / "me.json").write_text(json.dumps(me))
        (home() / "workouts.json").write_text(json.dumps(workouts))
        os.chmod(home() / "me.json", 0o600)
        os.chmod(home() / "workouts.json", 0o600)
    except OSError:
        pass
    clinical = _clinical(z) if z else 0
    con = db()
    try:
        con.executemany("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", [(d, k, round(v, 2), u) for d, k, v, u in rows])
        con.commit()
    finally:
        con.close()
    days = sorted({r[0] for r in rows})
    return {"samples": n, "days": len(days), "from": days[0] if days else "", "to": days[-1] if days else "",
            "metrics": sorted({r[1] for r in rows}), "workouts": sum(w["count"] for w in workouts.values()),
            "clinical": clinical}


def _clinical(z) -> int:
    """Hospital records the Health app downloaded (FHIR files in clinical-records/): one short text record per kind,
    added to Health records so Yolkee reads them and fills the overview. Returns how many items were found."""
    from . import healthrecords
    groups: dict[str, list[str]] = {}
    for name in z.namelist():
        if "clinical-records/" not in name or not name.endswith(".json"):
            continue
        try:
            r = json.loads(z.read(name))
        except (ValueError, KeyError, OSError):
            continue
        t = r.get("resourceType", "")
        code = (r.get("code") or r.get("vaccineCode") or r.get("medicationCodeableConcept") or {})
        what = code.get("text") or next((c.get("display") for c in code.get("coding", []) if c.get("display")), "")
        when = str(r.get("effectiveDateTime") or r.get("onsetDateTime") or r.get("occurrenceDateTime") or
                   r.get("recordedDate") or r.get("issued") or "")[:10]
        if not what:
            continue
        line = f"{when} {what}".strip()
        q = r.get("valueQuantity")
        if q:
            line += f": {q.get('value')} {q.get('unit', '')}".rstrip()
        elif r.get("valueString"):
            line += f": {str(r['valueString'])[:60]}"
        rr = (r.get("referenceRange") or [{}])[0]
        if rr.get("low") or rr.get("high"):
            line += f" (range {rr.get('low', {}).get('value', '')}-{rr.get('high', {}).get('value', '')})"
        groups.setdefault(t, []).append(line)
    title = {"Observation": "Lab results from Apple Health", "Condition": "Conditions from Apple Health",
             "MedicationStatement": "Medicines from Apple Health", "MedicationRequest": "Medicines from Apple Health",
             "Immunization": "Vaccines from Apple Health", "AllergyIntolerance": "Allergies from Apple Health",
             "Procedure": "Procedures from Apple Health"}
    total = 0
    for t, lines in groups.items():
        if t not in title:
            continue
        lines = sorted(set(lines), reverse=True)[:800]
        total += len(lines)
        try:
            healthrecords.add_text(title[t], "\n".join(lines), lines[0][:10] if lines else "", "Apple Health")
        except Exception:
            pass
    return total


def history(key: str) -> dict:
    """Every day we have for one number (for the Week / Month / 6 Months / Year charts)."""
    if key not in METRICS:
        return {"error": "unknown"}
    con = db()
    try:
        rows = con.execute("SELECT day, value, unit FROM daily WHERE metric=? AND day < ? ORDER BY day",
                           (key, date.today().isoformat())).fetchall()
    finally:
        con.close()
    label, unit, how = METRICS[key]
    u = next((r[2] for r in reversed(rows) if r[2]), unit)
    return {"key": key, "label": label, "unit": u, "kind": "bar" if how in ("sum", "sum_hours") else "line",
            "points": [{"day": d, "value": v} for d, v, _u in rows]}


def ai_summary() -> str:
    """Everything from Apple Health, broken down: each number's range of dates, yearly averages, last 30 days and
    latest; workouts per year; age and sex (so results can be read in context)."""
    con = db()
    try:
        rows = con.execute("SELECT day, metric, value, unit FROM daily ORDER BY day").fetchall()
    finally:
        con.close()
    if not rows:
        return "No Apple Health data yet. The user can sync from the Health tab, or add the Health app's export.zip."
    out = []
    try:
        me = json.loads((home() / "me.json").read_text())
        bits = []
        if me.get("born"):
            b = date.fromisoformat(me["born"])
            t = date.today()
            bits.append(f"age {t.year - b.year - ((t.month, t.day) < (b.month, b.day))}")
        bits += [x for x in (me.get("sex", ""), f"blood type {me['blood']}" if me.get("blood") else "") if x]
        if bits:
            out.append("About: " + ", ".join(bits))
    except (OSError, ValueError):
        pass
    since30 = (date.today() - timedelta(days=29)).isoformat()
    for key, (label, unit, how) in METRICS.items():
        pts = [(d, v, u) for d, m, v, u in rows if m == key]
        if not pts:
            continue
        u = next((x for _d, _v, x in reversed(pts) if x), unit)
        per = "/day" if how in ("sum", "sum_hours") else ""
        years: dict[str, list[float]] = {}
        for d, v, _u in pts:
            years.setdefault(d[:4], []).append(v)
        yearly = ", ".join(f"{y} {statistics.mean(v):.1f}{per} ({len(v)}d)" for y, v in sorted(years.items()))
        last30 = [v for d, v, _u in pts if d >= since30]
        fmt = lambda v: f"{v:g}" if abs(v) < 1e6 else f"{v:.0f}"
        out.append(f"- {label}{f' [{u}]' if u else ''}: {pts[0][0]} → {pts[-1][0]}, {len(pts)} days. Latest {fmt(pts[-1][1])} ({pts[-1][0]})"
                   + (f"; last 30 days avg {statistics.mean(last30):.1f}{per}" if last30 else "")
                   + f". By year: {yearly}")
    try:
        w = json.loads((home() / "workouts.json").read_text())
        if w:
            by: dict[str, list[str]] = {}
            for k, v in sorted(w.items(), key=lambda kv: kv[0].split("|")[1]):
                kind, yr = k.split("|")
                by.setdefault(yr, []).append(f"{kind} ×{v['count']} ({v['minutes'] / 60:.0f} h)")
            out.append("Workouts: " + "; ".join(f"{y}: " + ", ".join(v) for y, v in by.items()))
    except (OSError, ValueError):
        pass
    try:
        from . import healthscore
        t = healthscore.ai_text()
        if t:
            out.append(t)
        from . import meals
        t = meals.ai_text()
        if t:
            out.append(t)
        from . import healthrecords, mental
        if healthrecords.ai_allowed():          # mood/anxiety check-ins: only once you've allowed health records
            t = mental.ai_text()
            if t:
                out.append(t)
    except Exception:
        pass
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------ the one-tap Shortcut
def _uuid() -> str:
    import uuid
    return str(uuid.uuid4()).upper()


# One "Find Health Samples" step that matches ANY of these types. Shortcuts stops with "No samples found" when a
# step finds nothing (no Watch, never logged sleep or weight, or that type not allowed), so asking for them all at
# once means it only stops if there is nothing at all. The Mac sorts the samples into days.
TYPES = ["Steps", "Walking + Running Distance", "Flights Climbed", "Resting Heart Rate", "Heart Rate Variability",
         "Sleep Analysis", "Weight"]     # the busy ones (heart rate, energy) come from the full export instead
KIND = {"steps": "steps", "walking + running distance": "distance", "flights climbed": "flights",
        "resting heart rate": "resting", "heart rate variability": "hrv", "sleep analysis": "sleep", "weight": "weight",
        "\u6b65\u6570": "steps", "\u6b65\u884c+\u8dd1\u6b65\u8ddd\u79bb": "distance", "\u6b65\u884c + \u8dd1\u6b65\u8ddd\u79bb": "distance", "\u5df2\u722c\u697c\u5c42": "flights",
        "\u9759\u606f\u5fc3\u7387": "resting", "\u5fc3\u7387\u53d8\u5f02\u6027": "hrv", "\u7761\u7720\u5206\u6790": "sleep", "\u4f53\u91cd": "weight"}
LIMIT = 3000
FIELDS = [("type", "Type", False), ("value", "Value", False), ("unit", "Unit", False),
          ("start", "Start Date", True), ("end", "End Date", True), ("source", "Source", False)]


def _find(uid: str) -> dict:
    templates = [{"Bounded": True, "Operator": 4, "Property": "Type", "Removable": True,
                  "Values": {"Enumeration": {"Value": t, "WFSerializationType": "WFStringSubstitutableState"}}}
                 for t in TYPES]
    params = {"UUID": uid, "WFContentItemFilter": {"Value": {"WFActionParameterFilterPrefix": 0,      # 0 = any
                                                             "WFContentPredicateBoundedDate": False,
                                                             "WFActionParameterFilterTemplates": templates},
                                                   "WFSerializationType": "WFContentPredicateTableTemplate"},
              "WFContentItemSortProperty": "Start Date", "WFContentItemSortOrder": "Latest First",
              "WFContentItemLimitEnabled": True, "WFContentItemLimitNumber": LIMIT}
    return {"WFWorkflowActionIdentifier": "is.workflow.actions.filter.health.quantity", "WFWorkflowActionParameters": params}


def _token(text: str = "") -> dict:
    return {"Value": {"string": text, "attachmentsByRange": {}}, "WFSerializationType": "WFTextTokenString"}


def _var(uid: str, prop: str = "", iso: bool = False) -> dict:
    att = {"OutputUUID": uid, "OutputName": "Health Samples", "Type": "ActionOutput"}
    ag = []
    if prop:
        ag.append({"Type": "WFPropertyVariableAggrandizement", "PropertyName": prop})
    if iso:
        ag.append({"Type": "WFDateFormatVariableAggrandizement", "WFDateFormatStyle": "ISO 8601", "WFISO8601IncludeTime": True})
    if ag:
        att["Aggrandizements"] = ag
    return {"Value": {"string": "\ufffc", "attachmentsByRange": {"{0, 1}": att}}, "WFSerializationType": "WFTextTokenString"}


def shortcut_plist(url: str) -> bytes:
    """The 'Yolkee Health' Shortcut: one Find step (any of TYPES, newest first), then post every sample's details."""
    import plistlib
    uid = _uuid()
    fields = [{"WFItemType": 0, "WFKey": _token(k), "WFValue": _var(uid, prop, iso)} for k, prop, iso in FIELDS]
    fields.append({"WFItemType": 0, "WFKey": _token("v"), "WFValue": _token("2")})
    actions = [_find(uid), {"WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl", "WFWorkflowActionParameters": {
        "UUID": _uuid(), "WFURL": url, "WFHTTPMethod": "POST", "WFHTTPBodyType": "JSON", "ShowHeaders": False,
        "WFJSONValues": {"Value": {"WFDictionaryFieldValueItems": fields}, "WFSerializationType": "WFDictionaryFieldValue"}}}]
    wf = {"WFWorkflowActions": actions, "WFWorkflowClientVersion": "2302.0.4", "WFWorkflowMinimumClientVersion": 900,
          "WFWorkflowMinimumClientVersionString": "900", "WFWorkflowName": "Yolkee Health",
          "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4282601983, "WFWorkflowIconGlyphNumber": 59511},
          "WFWorkflowImportQuestions": [], "WFWorkflowInputContentItemClasses": [], "WFWorkflowTypes": [],
          "WFWorkflowOutputContentItemClasses": [], "WFWorkflowHasShortcutInputVariables": False}
    return plistlib.dumps(wf, fmt=plistlib.FMT_BINARY)


def signed_shortcut(url: str) -> bytes:
    """Signed by macOS (`shortcuts sign`), so the iPhone accepts it with one tap (kept, retried)."""
    from . import shortcut_sign
    return shortcut_sign.sign("Yolkee Health", shortcut_plist(url), key=url)
