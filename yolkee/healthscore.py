"""Simple scores for Activity, Heart, Sleep, Breathing and Body, so anyone can see what's fine and what needs a look.

Each number gets 0-100 from two things:
  * where it sits against common guidelines for your age and sex (e.g. 7-9 h of sleep, 8,000 steps a day, resting
    heart rate, heart rate variability and cardio fitness by age), and
  * how your last 7 days compare with your own usual (the 90 days before that), in the direction that's better.
An area's score is the weighted average of its numbers; the lowest one explains it. These are guides, not a
diagnosis. Everything is worked out on the Mac from the numbers already there.
"""
from __future__ import annotations

import json
import statistics
from datetime import date, timedelta

from . import health

AREAS = [  # key, label, color, [(metric, weight)]
    ("activity", "Activity", "#ff9f0a", [("steps", 3), ("exercise", 3), ("energy", 2), ("distance", 1), ("flights", 1), ("stand", 1)]),
    ("heart", "Heart", "#ff375f", [("resting", 3), ("hrv", 3), ("vo2", 2), ("walkhr", 1), ("bp_sys", 2), ("bp_dia", 1)]),
    ("sleep", "Sleep", "#5e5ce6", [("sleep", 1)]),
    ("breathing", "Breathing", "#0a84ff", [("oxygen", 2), ("respiratory", 2)]),
    ("body", "Body", "#bf5af2", [("bmi", 2), ("weight", 1), ("bodyfat", 1), ("glucose", 2)]),
]
BETTER = {"steps": 1, "exercise": 1, "energy": 1, "distance": 1, "flights": 1, "stand": 1, "hrv": 1, "vo2": 1,
          "sleep": 1, "oxygen": 1, "resting": -1, "walkhr": -1, "bp_sys": -1, "bp_dia": -1, "glucose": -1}


# ---------------------------------------------------------------------------------------------------- about you
def me() -> dict:
    try:
        d = json.loads((health.home() / "me.json").read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


CONTEXT = ("heart_med", "pregnant", "wheelchair")      # things that change what the numbers mean


def save_me(born: str = "", sex: str = "", height_cm=None, context=None, show_age=None) -> dict:
    d = me()
    if context is not None:
        d["context"] = [c for c in context if c in CONTEXT]
    if show_age is not None:
        d["show_age"] = bool(show_age)
    if born:
        try:
            b = date.fromisoformat(born[:10]) if len(born) >= 10 else date(int(born[:4]), 7, 1)
            if 1900 < b.year <= date.today().year:
                d["born"] = b.isoformat()
        except ValueError:
            pass
    if sex in ("Female", "Male", "Other", ""):
        d["sex"] = sex
    try:
        h = float(height_cm) if height_cm not in (None, "") else None
        if h and 80 < h < 250:
            d["height_cm"] = round(h, 1)
    except (TypeError, ValueError):
        pass
    p = health.home() / "me.json"
    p.write_text(json.dumps(d))
    p.chmod(0o600)
    return public_me()


def age() -> int | None:
    b = me().get("born")
    if not b:
        return None
    try:
        b = date.fromisoformat(b)
    except ValueError:
        return None
    t = date.today()
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def public_me() -> dict:
    m = me()
    return {"born": m.get("born", ""), "age": age(), "sex": m.get("sex", ""), "height_cm": m.get("height_cm"),
            "context": m.get("context", []), "auto": auto_context(), "show_age": m.get("show_age", True)}


BETA = ("metoprolol", "atenolol", "propranolol", "carvedilol", "bisoprolol", "nebivolol", "labetalol", "nadolol",
        "sotalol", "toprol", "lopressor", "coreg", "bystolic", "tenormin", "inderal")


def auto_context() -> list[str]:
    """What the health records already say: a heart-rate-lowering medicine, or a pregnancy."""
    try:
        from . import healthrecords
        p = healthrecords.profile()
    except Exception:
        return []
    meds = " ".join(p.get("medications", [])).lower()
    conds = " ".join(p.get("conditions", [])).lower()
    out = []
    if any(b in meds for b in BETA):
        out.append("heart_med")
    if "pregnan" in conds:
        out.append("pregnant")
    return out


def context() -> set[str]:
    return set(me().get("context", [])) | set(auto_context())


# ---------------------------------------------------------------------------------------------------- the maths
def _ramp(x: float, pts: list[tuple[float, float]]) -> float:
    """Piecewise-linear: pts sorted by x, each (x, score)."""
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, s0), (x1, s1) in zip(pts, pts[1:]):
        if x <= x1:
            return s0 + (s1 - s0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def _ratio_score(r: float) -> float:          # value ÷ "good for your age": 1.0 → 80
    return _ramp(r, [(0.4, 15), (0.6, 40), (0.8, 62), (1.0, 80), (1.2, 92), (1.4, 100)])


def reference(key: str, v: float, a: int | None, sex: str) -> tuple[float | None, str]:
    """(score, note) against common guidelines; (None, "") when there isn't one."""
    a = a or 40
    female = sex == "Female"
    if key == "sleep":
        lo = 7.0
        hi = 8.0 if a >= 65 else 9.0
        s = _ramp(v, [(4, 10), (5, 35), (6, 62), (lo, 100), (hi, 100), (hi + 1, 80), (hi + 2.5, 55)])
        return s, (f"under the {lo:g} h most adults need" if v < lo - .25 else "longer than usual for adults" if v > hi + .5 else "in the healthy range")
    if key == "steps":
        good = 7000 if a >= 65 else 8000
        return _ratio_score(v / good), (f"under {good:,} a day" if v < good * .9 else "a healthy amount")
    if key == "exercise":
        return _ratio_score(v / 21.4), ("under 150 min a week" if v < 19 else "meets 150 min a week")
    if key == "resting":
        s = _ramp(v, [(45, 100), (60, 100), (70, 82), (80, 60), (90, 35), (100, 15)])
        return s, ("higher than ideal" if v > 72 else "in a good range")
    if key == "hrv":                           # SDNN typically falls with age
        good = max(22.0, 72 - 0.8 * a) * (0.95 if female else 1)
        return _ratio_score(v / good), ("low for your age" if v < good * .8 else "good for your age")
    if key == "vo2":
        good = vo2_norm(a, sex)
        return _ratio_score(v / good), ("below average for your age" if v < good * .95 else "about average for your age" if v < good * 1.05 else "above average for your age")
    if key == "oxygen":
        return _ramp(v, [(88, 15), (92, 45), (94, 70), (95, 85), (96, 100)]), ("lower than usual range" if v < 95 else "normal")
    if key == "respiratory":
        return _ramp(v, [(8, 50), (12, 100), (18, 100), (20, 80), (24, 45)]), ("outside 12-20 breaths a minute" if v < 12 or v > 20 else "normal")
    if key == "bp_sys":
        return _ramp(v, [(90, 85), (100, 100), (120, 100), (130, 75), (140, 50), (160, 20)]), ("raised" if v >= 130 else "normal")
    if key == "bp_dia":
        return _ramp(v, [(60, 95), (80, 100), (85, 75), (90, 50), (100, 20)]), ("raised" if v >= 85 else "normal")
    if key == "bmi":
        return _ramp(v, [(16, 35), (18.5, 75), (20, 100), (25, 100), (30, 60), (35, 35)]), ("outside 18.5-25" if v < 18.5 or v > 25 else "in the healthy range")
    if key == "glucose":
        return _ramp(v, [(60, 60), (70, 100), (99, 100), (125, 60), (180, 25)]), ("above the fasting range" if v > 100 else "normal")
    return None, ""


def _series(key: str, days: int = 1200) -> list[tuple[str, float]]:
    con = health.db()
    try:
        return con.execute("SELECT day, value FROM daily WHERE metric=? AND day>=? AND day<? ORDER BY day",
                           (key, (date.today() - timedelta(days=days)).isoformat(), date.today().isoformat())).fetchall()
    finally:
        con.close()


def _clean(key, pts):
    return [(d, v) for d, v in pts if v >= 3] if key == "sleep" else pts   # shorter: watch off part of the night


def long_trend(key: str, pts) -> dict:
    """Which way a number has been heading over the last few years: the yearly slope of monthly averages (up to 3
    years), in % a year, signed so + is better. With less than a year of data: the last 90 days vs the 90 before."""
    months: dict[str, list[float]] = {}
    for d, v in pts:
        months.setdefault(d[:7], []).append(v)
    need = 1 if key in ("vo2", "weight", "bmi", "bodyfat") else 5
    mm = [(k, statistics.mean(v)) for k, v in sorted(months.items()) if len(v) >= need][-36:]
    better = BETTER.get(key, 0)
    out = {"pct_year": None, "span": 0}
    if len(mm) >= 12:
        xs = [int(k[:4]) * 12 + int(k[5:7]) for k, _v in mm]
        ys = [v for _k, v in mm]
        mx, my = statistics.mean(xs), statistics.mean(ys)
        den = sum((x - mx) ** 2 for x in xs) or 1
        slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den * 12     # per year
        out = {"pct_year": slope / abs(my) * 100 if my else 0, "span": round(len(mm) / 12, 1)}
    else:
        t = date.today()
        a_ = [v for d, v in pts if d >= (t - timedelta(days=90)).isoformat()]
        b_ = [v for d, v in pts if (t - timedelta(days=180)).isoformat() <= d < (t - timedelta(days=90)).isoformat()]
        if len(a_) >= 10 and len(b_) >= 10 and statistics.mean(b_):
            out = {"pct_year": (statistics.mean(a_) / statistics.mean(b_) - 1) * 100 * 2, "span": 0.5}
    if out["pct_year"] is not None and better:
        g = out["pct_year"] * better
        out["good_pct"] = g
        out["dir"] = "up" if g > 3 else "down" if g < -3 else "flat"
    years: dict[str, list[float]] = {}
    for d, v in _clean(key, _series(key, 100000)):          # every year there's data for, from the very first
        years.setdefault(d[:4], []).append(v)
    out["years"] = [{"label": y, "value": round(statistics.mean(v), 1), "days": len(v)}
                    for y, v in sorted(years.items()) if len(v) >= (3 if key in ("vo2", "weight") else 30)]
    return out


SPARSE = ("vo2", "weight", "bmi", "bodyfat")


def recent_vs_usual(key: str, pts) -> tuple:
    """(lately, your usual, what usual means): lately = the last 3 months; your usual = 1 to 3 years ago (all seasons,
    long enough that one odd week doesn't count). With less history, the 3 months before. Whole days only."""
    t = date.today()
    r_from = (t - timedelta(days=90)).isoformat()
    sparse = key in SPARSE
    rec = [v for d, v in pts if d >= r_from]
    usual = [v for d, v in pts if (t - timedelta(days=1095)).isoformat() <= d < (t - timedelta(days=365)).isoformat()]
    prev = [v for d, v in pts if (t - timedelta(days=180)).isoformat() <= d < r_from]
    if len(rec) < (2 if sparse else 10):
        return None, None, ""
    if len(usual) >= (3 if sparse else 30):
        return statistics.mean(rec), statistics.mean(usual), "usual"
    if len(prev) >= (2 if sparse else 10):
        return statistics.mean(rec), statistics.mean(prev), "before"
    return statistics.mean(rec), None, ""


def metric_score(key: str, a: int | None, sex: str) -> dict | None:
    """Score = half how you're doing lately compared with your own usual (steady = 78, better adds, worse takes away;
    some people simply sleep or walk less, which is fine if it's normal for them) and half where you are lately
    against general guidelines for your age. Needs data in the last 30 days."""
    pts = _clean(key, _series(key))
    t = date.today()
    if not pts or pts[-1][0] < (t - timedelta(days=30)).isoformat():
        return None
    rec, usual, base = recent_vs_usual(key, pts)
    if rec is None:
        return None
    ref, note = reference(key, rec, a, sex)
    better = BETTER.get(key, 0)
    g = None
    if usual and better:
        g = max(-25.0, min(25.0, (rec - usual) / abs(usual) * 100 * better))
    if ref is None and g is None:
        return None
    tscore = None if g is None else max(30.0, min(100.0, 78 + 2 * g))
    score = tscore if ref is None else ref if tscore is None else 0.5 * ref + 0.5 * tscore
    d = "" if g is None else "up" if g > 3 else "down" if g < -3 else "flat"
    if usual is not None and d in ("up", "down"):
        more = rec > usual
        note2 = f"{_fmt(key, rec)} lately, {'up' if more else 'down'} from your usual {_fmt(key, usual)}"
        note = note2 if d == "down" or (ref is None or ref >= 70) else note
    tr = long_trend(key, pts)
    return {"key": key, "label": health.METRICS[key][0], "score": round(score), "value": round(rec, 1), "asof": pts[-1][0],
            "note": note, "dir": d, "recent": round(rec, 2), "usual": round(usual, 2) if usual is not None else None,
            "change": round(g, 1) if g is not None else None, "base": base, "ref": round(ref) if ref is not None else None,
            "pct_year": round(tr["pct_year"], 1) if tr["pct_year"] is not None else None,
            "span": tr["span"], "years": tr["years"]}


def status(s: int) -> str:
    return "Great" if s >= 85 else "Good" if s >= 70 else "Fair" if s >= 55 else "Needs attention"


def _fmt(key: str, v: float) -> str:
    if key == "sleep":
        return f"{int(v)}h {round((v - int(v)) * 60)}m"
    if key in ("steps", "energy", "flights"):
        return f"{v:,.0f}"
    if key in ("resting", "heart", "walkhr", "hrv", "bp_sys", "bp_dia", "exercise", "glucose", "oxygen"):
        v = round(v)
    else:
        v = round(v, 1)
    unit = health.METRICS[key][1]
    return f"{v:g}{' ' + unit if unit and unit != '%' else '%' if unit == '%' else ''}"


def scores() -> dict:
    a, sex = age(), me().get("sex", "")
    out = []
    for key, label, color, ms in AREAS:
        got = [(metric_score(k, a, sex), w) for k, w in ms]
        got = [(m, w) for m, w in got if m]
        if not got:
            continue
        s = round(sum(m["score"] * w for m, w in got) / sum(w for _m, w in got))
        key_ones = [mw for mw in got if mw[1] >= 2] or got           # explain with the numbers that matter most
        low = min(key_ones, key=lambda mw: mw[0]["score"])[0]
        if low["score"] >= 80:
            reason = "Everything looks good"
        elif not low["note"]:
            reason = f"{low['label']} could be better"
        elif "lately" in low["note"]:
            reason = f"{low['label']}: {low['note']}"
        else:
            reason = f"{low['label']} {_fmt(low['key'], low['value'])}, {low['note']}"
        dirs = [(1 if m["dir"] == "up" else -1 if m["dir"] == "down" else 0) * w for m, w in got if m["dir"]]
        dsum = sum(dirs) / max(1, sum(w for m, w in got if m["dir"]))
        lead = next((m for m, _w in got if len(m["years"]) >= 2), None)
        out.append({"key": key, "label": label, "color": color, "score": s, "status": status(s), "reason": reason,
                    "dir": "up" if dsum > .25 else "down" if dsum < -.25 else "flat",
                    "years": lead["years"] if lead else [], "years_of": lead["label"] if lead else "",
                    "asof": max(m["asof"] for m, _w in got),
                    "metrics": [m for m, _w in sorted(got, key=lambda mw: mw[0]["score"])]})
    overall = None
    if out:      # every area counts; heart and sleep a little more
        wt = {"heart": 1.3, "sleep": 1.2, "activity": 1.0, "breathing": 0.8, "body": 0.8}
        o = round(sum(a_["score"] * wt.get(a_["key"], 1) for a_ in out) / sum(wt.get(a_["key"], 1) for a_ in out))
        weakest = min(out, key=lambda a_: a_["score"])
        overall = {"score": o, "status": status(o), "asof": max(a_["asof"] for a_ in out),
                   "focus": weakest["label"] if weakest["score"] < 70 else ""}
    # Health Age isn't shown: a single "body age" number felt discouraging. health_age() stays for later, off.
    return {"overall": overall, "areas": out, "me": public_me(), "health_age": ({"alert": al} if (al := alerts()) else None),
            "highlights": highlights()}


# ---------------------------------------------------------------------------------------------------- health age
def _avg(key: str, days: int = 90, min_n: int = 10) -> float | None:
    pts = [(d, v) for d, v in _series(key) if d >= (date.today() - timedelta(days=days)).isoformat()]
    if key == "sleep":
        pts = [(d, v) for d, v in pts if v >= 3]
    return statistics.mean(v for _d, v in pts) if len(pts) >= min_n else None


VO2_MED = {"Male": [(25, 42.5), (35, 41.0), (45, 38.1), (55, 35.2), (65, 31.8), (75, 28.5)],
           "Female": [(25, 37.6), (35, 35.2), (45, 33.3), (55, 30.9), (65, 28.2), (75, 25.5)]}


def vo2_norm(a: float, sex: str) -> float:
    """Median cardio fitness (VO2 max) for an age (Cooper Institute norms, rounded)."""
    t = VO2_MED["Female" if sex == "Female" else "Male"]
    return _ramp(a, t)


def fitness_age(v: float, sex: str) -> float:
    """The age whose median VO2 max equals yours."""
    t = VO2_MED["Female" if sex == "Female" else "Male"]
    if v >= t[0][1]:
        return 25 - (v - t[0][1]) / ((t[0][1] - t[1][1]) / 10)
    for (a0, v0), (a1, v1) in zip(t, t[1:]):
        if v1 <= v <= v0:
            return a0 + (v0 - v) / (v0 - v1) * (a1 - a0)
    return 75 + (t[-1][1] - v) / ((t[-2][1] - t[-1][1]) / 10)


def _lab(names: tuple[str, ...]) -> tuple[float, float | None, str] | None:
    """Latest lab value (from health records) within two years: (value, second value for BP, date)."""
    try:
        from . import healthrecords
        groups = healthrecords.summary()["groups"]
    except Exception:
        return None
    cutoff = (date.today() - timedelta(days=730)).isoformat()
    for g in groups:
        for r in g["rows"]:
            if r["key"] in names:
                p = r["latest"]
                if (p.get("date") or "") < cutoff:
                    return None
                import re
                nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(p.get("value", "")))]
                if nums:
                    return nums[0], (nums[1] if len(nums) > 1 else None), p.get("date", "")
    return None


def alerts() -> list[str]:
    """Readings that need a doctor, not a score."""
    out = []
    r7 = _avg("resting", 7, 4)
    if r7 and r7 > 100:
        out.append(f"Your resting heart rate has averaged {r7:.0f} bpm this week.")
    o7 = _avg("oxygen", 7, 4)
    if o7 and o7 < 92:
        out.append(f"Your blood oxygen has averaged {o7:.0f}% this week.")
    bp = _lab(("bp",))
    if bp and (bp[0] >= 180 or (bp[1] or 0) >= 120) and bp[2] >= (date.today() - timedelta(days=60)).isoformat():
        out.append(f"Your last blood pressure was {bp[0]:.0f}/{(bp[1] or 0):.0f}.")
    return out


def _history_file():
    return health.home() / "age_history.json"


def _remember(res: dict) -> dict | None:
    """Keep one result a month; return the latest one from an earlier month, to show what changed."""
    try:
        h = json.loads(_history_file().read_text())
    except (OSError, ValueError):
        h = {}
    month = date.today().strftime("%Y-%m")
    h[month] = {"health_age": res["health_age"], "factors": {f["key"]: f["years"] for f in res["factors"] if f["counted"]},
                "asof": res["asof"]}
    try:
        _history_file().write_text(json.dumps(dict(sorted(h.items())[-36:])))
        _history_file().chmod(0o600)
    except OSError:
        pass
    earlier = [m for m in sorted(h) if m < month]
    return {"month": earlier[-1], **h[earlier[-1]]} if earlier else None


def health_age() -> dict | None:
    """An estimate of how your body is aging, from your past-year averages. Starts from your real age and adds or takes
    away years for a few things research ties to healthy aging, each capped and grouped so related numbers don't
    count twice:
      Heart & fitness  cardio fitness (VO2 max → "fitness age", HUNT study); resting heart rate and HRV only when
                       there's no VO2 max (they measure much the same thing)        ±6
      Movement         daily steps and weekly exercise together                     ±3
      Sleep            hours a night                                                +2
      Lab results      blood pressure, A1c, LDL from your records (last 2 years)    +5
    Left out on purpose: weight and BMI (often misleading and upsetting), readings a medicine or pregnancy changes,
    steps for wheelchair users, anyone under 18. Danger-range readings show "talk to a doctor" instead.
    Each factor comes with what to keep doing or one small change, and how many years it could be worth."""
    a = age()
    if a is None:
        return None
    m_ = me()
    if not m_.get("show_age", True):
        return {"hidden": True}
    if a < 18:
        return {"paused": "Health Age is for adults."}
    ctx = context()
    if "pregnant" in ctx:
        return {"paused": "Paused during pregnancy. Heart rate and sleep change a lot, and that's expected."}
    al = alerts()
    if al:
        return {"alert": al}
    sex = m_.get("sex", "")
    f: list[dict] = []

    def add(key, label, years, detail, tip, counted=True, why=""):
        yy = round(years, 1) if counted else 0
        f.append({"key": key, "label": label, "years": yy, "detail": detail, "tip": tip, "counted": counted, "why": why,
                  "status": "skip" if not counted else "good" if yy < 0 or (yy == 0 and tip.startswith("Keep")) else
                  "ok" if yy == 0 else "work"})

    # Heart & fitness: cardio fitness, resting heart rate and HRV together (they overlap), over the past year
    vo2 = _avg("vo2", 365, 2)
    rest = _avg("resting", 365, 30)
    hrv = _avg("hrv", 365, 30)
    med = "heart_med" in ctx
    eff, parts = [], []
    if vo2:
        fa = fitness_age(vo2, sex)
        eff += [max(-6, min(6, (fa - a) * 0.35))] * 2
        parts.append(f"Cardio fitness {vo2:.1f} (like an average {max(18, round(fa))}-year-old)")
    if rest and not med:
        eff.append(max(-1.5, min(4, (rest - 60) / 10 * 1.5 if rest > 60 else (rest - 60) / 10)))
        parts.append(f"resting {rest:.0f} bpm")
    if hrv and not med:
        good = max(22.0, 72 - 0.8 * a) * (0.95 if sex == "Female" else 1)
        eff.append(1.5 if hrv < good * .7 else .5 if hrv < good * .9 else -.5 if hrv > good * 1.2 else 0)
        parts.append(f"HRV {hrv:.0f} ms")
    if eff:
        y = max(-5, min(5, sum(eff) / len(eff)))
        add("fitness", "Heart & fitness", y, ", ".join(parts),
            "Keep up your cardio" if y <= 0 else "2–3 brisk walks, runs or rides a week lift cardio fitness and lower resting heart rate")
    elif med:
        add("fitness", "Heart & fitness", 0, "Your heart medicine lowers heart rate", "", counted=False, why="Medicine")
    else:
        add("fitness", "Heart & fitness", 0, "Wear your watch for a few more days", "", counted=False, why="Not enough data")

    # Movement
    steps = None if "wheelchair" in ctx else _avg("steps", 365, 30)
    ex = _avg("exercise", 365, 30)
    if steps is not None or ex is not None:
        y, parts, tips = 0.0, [], []
        if steps is not None:
            y += -1.5 if steps >= 10000 else -1 if steps >= 8000 else 0 if steps >= 6000 else 1.5 if steps >= 4000 else 2.5
            parts.append(f"{steps:,.0f} steps a day")
            if steps < 8000:
                add_n = int(-(-(8000 - steps) // 500) * 500)
                tips.append(f"add about {add_n:,} steps a day")
        if ex is not None:
            wk = ex * 7
            y += -1 if wk >= 150 else 0 if wk >= 75 else 1
            parts.append(f"{wk:.0f} min exercise a week")
            if wk < 150:
                tips.append(f"{150 - wk:.0f} more minutes of exercise a week")
        y = max(-3, min(3, y))
        add("movement", "Movement", y, " · ".join(parts), "Keep moving like this" if not tips else tips[0][0].upper() + tips[0][1:] +
            (f", or {tips[1]}" if len(tips) > 1 else ""))
    else:
        add("movement", "Movement", 0, "Carry your iPhone or wear your watch for a few more weeks", "", counted=False, why="Not enough data")

    # Sleep
    sl = _avg("sleep", 365, 14)
    if sl:
        y = 2 if sl < 6 else 1 if sl < 7 else 0 if sl <= 9 else 0.5
        more = round((7 - sl) * 60 / 5) * 5
        add("sleep", "Sleep", y, f"{int(sl)}h {round((sl - int(sl)) * 60)}m a night",
            "Keep your sleep routine" if y == 0 else f"About {more} more minutes a night: a fixed bedtime helps most" if sl < 7 else "Very long sleep can be a sign to mention to your doctor")
    else:
        add("sleep", "Sleep", 0, "Wear your watch to bed for two weeks", "", counted=False, why="Not enough data")

    # Lab results (from health records)
    labs_y, ldet, ltip = 0.0, [], []
    bp = _lab(("bp",))
    if bp:
        s_, d_ = bp[0], bp[1] or 0
        labs_y += 2.5 if s_ >= 140 or d_ >= 90 else 1 if s_ >= 130 or d_ >= 80 else 0
        ldet.append(f"BP {s_:.0f}/{d_:.0f}")
        if s_ >= 130 or d_ >= 80:
            ltip.append("ask your doctor about blood pressure")
    a1c = _lab(("a1c",))
    if a1c:
        labs_y += 2.5 if a1c[0] >= 6.5 else 1 if a1c[0] >= 5.7 else 0
        ldet.append(f"A1c {a1c[0]:g}%")
        if a1c[0] >= 5.7:
            ltip.append("less sugar and refined carbs, more walking after meals")
    ldl = _lab(("ldl",))
    if ldl:
        labs_y += 1.5 if ldl[0] >= 190 else 1 if ldl[0] >= 160 else .5 if ldl[0] >= 130 else 0
        ldet.append(f"LDL {ldl[0]:.0f}")
        if ldl[0] >= 130:
            ltip.append("more fiber and less saturated fat for LDL")
    if ldet:
        labs_y = min(5, labs_y)
        add("labs", "Lab results", labs_y, " · ".join(ldet), "Keep up your checkups" if not ltip else ltip[0][0].upper() + ltip[0][1:] +
            ("; " + "; ".join(ltip[1:]) if len(ltip) > 1 else ""))

    counted = [x for x in f if x["counted"]]
    if len(counted) < 2:
        return {"need_data": True, "factors": f}
    total = sum(x["years"] for x in counted)
    room = sum(max(0.0, x["years"]) for x in counted)
    missing = sum(1 for x in f if not x["counted"]) + (0 if vo2 else 1)
    unc = round(1 + 0.5 * missing)
    asof = (date.today() - timedelta(days=1)).isoformat()
    ha = round(a + total)
    good = sorted([x for x in counted if x["years"] <= 0], key=lambda x: x["years"])
    work = sorted([x for x in counted if x["years"] > 0], key=lambda x: -x["years"])
    res = {"age": a, "health_age": ha, "low": ha - unc, "high": ha + unc, "delta": round(total, 1), "room": round(room, 1),
           "factors": good + work + [x for x in f if not x["counted"]], "asof": asof}
    prev = _remember(res)
    if prev:
        res["previous"] = {"month": prev["month"], "health_age": prev["health_age"], "change": ha - prev["health_age"],
                           "improved": [k for k, v in prev["factors"].items()
                                        if any(x["key"] == k and x["counted"] and x["years"] < v - .4 for x in f)]}
    return res


# ---------------------------------------------------------------------------------------------------- highlights
HL_KEYS = ["sleep", "resting", "steps", "hrv", "vo2", "exercise", "walkhr", "oxygen", "energy", "respiratory", "weight"]


def highlights(n: int = 2) -> list[dict]:
    """Like Apple Health's Highlights: the clearest changes lately (last 3 months) against your usual, for the numbers
    that matter most, in one plain sentence. Same comparison the scores use."""
    out = []
    for key in HL_KEYS:
        if key not in health.METRICS:
            continue
        label, unit, how = health.METRICS[key]
        pts = _clean(key, _series(key))
        c, p_, base = recent_vs_usual(key, pts)
        if c is None or not p_:
            continue
        pct = (c - p_) / abs(p_) * 100
        if abs(pct) < 3:
            continue
        up = c > p_
        better = BETTER.get(key, 0) * (1 if up else -1)
        text = {"sleep": f"You've been sleeping {'more' if up else 'less'} than usual lately.",
                "steps": f"You've been walking {'more' if up else 'less'} than usual lately.",
                "exercise": f"You've been exercising {'more' if up else 'less'} than usual lately.",
                "energy": f"You've been burning {'more' if up else 'less'} active energy than usual lately.",
                "resting": f"Your resting heart rate has been {'higher' if up else 'lower'} than usual lately."}.get(
            key, f"Your {label.lower()} has been {'higher' if up else 'lower'} than usual lately.")
        prev = [v for d, v in pts if d < (date.today() - timedelta(days=90)).isoformat()]
        sd = (statistics.pstdev(prev) if len(prev) > 1 else 0) or abs(p_) * .05
        out.append({"key": key, "label": label, "text": text, "now": round(c, 1), "before": round(p_, 1), "unit": unit,
                    "good": better, "z": abs(c - p_) / sd + (0.3 if HL_KEYS.index(key) < 4 else 0), "kind": how,
                    "before_label": "Your usual" if base == "usual" else "3 months before"})
    out.sort(key=lambda h: -h["z"])
    return out[:n]


def ai_text() -> str:
    sc = scores()
    if not sc["areas"]:
        return ""
    o = sc["overall"]
    lines = [f"Scores as of {o['asof']} (0-100, vs guidelines for their age/sex and their own usual; a guide, not a diagnosis). "
             f"Overall {o['score']} {o['status']}."]
    ha = sc.get("health_age")
    if ha and ha.get("health_age"):
        lines.append(f"Health age estimate {ha['health_age']} (actual {ha['age']}): " +
                     ", ".join(f"{x['label']} {x['years']:+g} y ({x['detail']}; tip: {x['tip']})" for x in ha["factors"] if x["counted"]) +
                     ". Talk about it encouragingly: lead with what's going well, then one or two small changes.")
    for ar in sc["areas"]:
        lines.append(f"- {ar['label']}: {ar['score']} {ar['status']} ({ar['reason']}). " +
                     "; ".join(f"{m['label']} {m['score']}" + (f" {m['note']}" if m['note'] else "") for m in ar["metrics"]))
    return "\n".join(lines)
