"""Log a meal: a few words and/or a photo. Yolkee estimates calories, protein, carbs and fat; you see each day's
total and how the week went. Kept on this Mac in ~/Yolkee/health/meals/ (readable only by you).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from . import health

KINDS = ("Breakfast", "Lunch", "Dinner", "Snack")
PHOTO = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp")


def _dir() -> Path:
    d = health.home() / "meals"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def _all() -> list[dict]:
    try:
        return json.loads((_dir() / "meals.json").read_text())
    except (OSError, ValueError):
        return []


def _write(lst: list[dict]) -> None:
    p = _dir() / "meals.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(lst[-3000:], ensure_ascii=False))
    os.chmod(tmp, 0o600)
    tmp.replace(p)


def guess_kind(t: datetime | None = None) -> str:
    h = (t or datetime.now()).hour
    return "Breakfast" if 4 <= h < 11 else "Lunch" if h < 15 else "Snack" if h < 17 else "Dinner" if h < 22 else "Snack"


def add(text: str = "", kind: str = "", photo: bytes | None = None, photo_name: str = "", when: str = "") -> dict:
    text = re.sub(r"\s+", " ", text or "").strip()[:300]
    if not text and not photo:
        raise ValueError("Say what you ate or add a photo.")
    m = {"id": secrets.token_hex(5), "text": text, "kind": kind if kind in KINDS else guess_kind(),
         "at": time.time(), "day": (when[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", (when or "")[:10]) else date.today().isoformat()),
         "photo": "", "items": [], "kcal": None, "protein": None, "carbs": None, "fat": None, "estimated": False}
    if m["day"] > date.today().isoformat():
        m["day"] = date.today().isoformat()
    try:                            # a photo from earlier (yesterday's dinner): the meal is on that day, at that time
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", when or ""):
            t = datetime.fromisoformat(when).timestamp()
            if t <= time.time() + 60:
                m["at"] = t
    except ValueError:
        pass
    if photo:                       # never kept here: Yolkee reads it once, keeps only the words (what, how much)
        m["from_photo"] = True
    lst = _all()
    lst.append(m)
    _write(lst)
    return m


def photo_path(mid: str) -> Path | None:
    m = next((x for x in _all() if x["id"] == mid), None)
    if not m or not m.get("photo"):
        return None
    p = _dir() / m["photo"]
    return p if p.exists() else None


def remove(mid: str) -> None:
    lst = _all()
    m = next((x for x in lst if x["id"] == mid), None)
    if m and m.get("photo"):
        try:
            (_dir() / m["photo"]).unlink()
        except OSError:
            pass
    _write([x for x in lst if x["id"] != mid])


def _num(v, hi):
    try:
        x = float(v)
        return round(x) if 0 <= x <= hi else None
    except (TypeError, ValueError):
        return None


def estimate(mid: str, kcal=None, protein=None, carbs=None, fat=None, items=None, name: str = "") -> dict:
    """Yolkee's estimate for one meal. name "NOT FOOD": the photo had no food in it, so nothing is logged."""
    if re.sub(r"[^a-z]", "", str(name or "").lower()) in ("notfood", "nofood"):
        remove(mid)
        return {"id": mid, "removed": True, "note": "Not food: nothing logged."}
    lst = _all()
    m = next((x for x in lst if x["id"] == mid), None)
    if not m:
        raise ValueError("No such meal")
    if not m.get("edited"):                 # you already fixed it by hand: your numbers stay
        m.update({"kcal": _num(kcal, 5000), "protein": _num(protein, 400), "carbs": _num(carbs, 800), "fat": _num(fat, 400),
                  "estimated": True})
    if isinstance(items, list):
        m["items"] = [re.sub(r"\s+", " ", str(i)).strip()[:80] for i in items[:12] if str(i).strip()]
    if name and not m["text"]:
        m["text"] = re.sub(r"\s+", " ", name).strip()[:120]
    _write(lst)
    return m


def update(mid: str, **f) -> dict:
    """You fix a meal by hand (Yolkee guessed wrong, or you know the label): name, which meal, the numbers."""
    lst = _all()
    m = next((x for x in lst if x["id"] == mid), None)
    if not m:
        raise ValueError("That meal is gone.")
    if "text" in f:
        m["text"] = re.sub(r"\s+", " ", str(f["text"] or "")).strip()[:120]
    if f.get("kind") in KINDS:
        m["kind"] = f["kind"]
    for k, hi in (("kcal", 5000), ("protein", 400), ("carbs", 800), ("fat", 400)):
        if k in f:
            m[k] = None if f[k] in (None, "") else _num(f[k], hi)
    m["estimated"], m["edited"] = True, True
    _write(lst)
    return m


def _settings() -> dict:
    try:
        return json.loads((_dir() / "settings.json").read_text())
    except (OSError, ValueError):
        return {}


def goal() -> int | None:
    g = _settings().get("goal_kcal")
    return g if isinstance(g, int) and 800 <= g <= 6000 else None


def set_goal(kcal) -> int | None:
    """Your daily calorie goal (empty: none)."""
    s = _settings()
    if kcal in (None, "", 0):
        s.pop("goal_kcal", None)
    else:
        g = _num(kcal, 6000)
        if not g or g < 800:
            raise ValueError("Pick a goal between 800 and 6,000 kcal.")
        s["goal_kcal"] = g
    p = _dir() / "settings.json"
    p.write_text(json.dumps(s))
    os.chmod(p, 0o600)
    return goal()


def day(d: str) -> dict:
    """One day: every meal on it, in order, and its totals."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or ""):
        raise ValueError("Which day?")
    ms = sorted([m for m in _all() if m["day"] == d], key=lambda m: m["at"])
    tot = {k: sum(m.get(k) or 0 for m in ms) for k in ("kcal", "protein", "carbs", "fat")}
    return {"day": d, "meals": ms, "totals": tot, "goal": goal()}


def history(days: int = 90) -> list[dict]:
    """kcal per day, oldest first, starting the first day you logged anything (never a long empty run before that)."""
    lst = _all()
    t = date.today()
    by: dict[str, int] = {}
    for m in lst:
        by[m["day"]] = by.get(m["day"], 0) + (m.get("kcal") or 0)
    first = min(by) if by else t.isoformat()
    start = max(date.fromisoformat(first), t - timedelta(days=days - 1))
    out, d = [], start
    while d <= t:
        k = d.isoformat()
        out.append({"day": k, "kcal": by.get(k) if k in by else None})
        d += timedelta(days=1)
    return out


def view(days: int = 7) -> dict:
    lst = _all()
    t = date.today()
    since = (t - timedelta(days=days - 1)).isoformat()
    week = [m for m in lst if m["day"] >= since]
    by: dict[str, int] = {}
    for m in week:
        if m.get("kcal"):
            by[m["day"]] = by.get(m["day"], 0) + m["kcal"]
    daily = [{"day": (t - timedelta(days=i)).isoformat(), "kcal": by.get((t - timedelta(days=i)).isoformat())}
             for i in range(days - 1, -1, -1)]
    today = sorted([m for m in lst if m["day"] == t.isoformat()], key=lambda m: m["at"])
    tot = {k: sum(m.get(k) or 0 for m in today) for k in ("kcal", "protein", "carbs", "fat")}
    recent = sorted([m for m in lst if m["day"] < t.isoformat()], key=lambda m: -m["at"])[:10]
    return {"today": today, "totals": tot, "daily": daily, "recent": recent, "kinds": list(KINDS), "patterns": patterns(),
            "goal": goal()}


def patterns() -> dict:
    """What sticking with it shows: how many days you've logged, your streak, when you usually eat each meal, and
    your average day. Needs a week of logging before it says anything."""
    lst = _all()
    days = sorted({m["day"] for m in lst})
    t = date.today()
    streak, d = 0, t
    if days and days[-1] < t.isoformat():
        d = t - timedelta(days=1)
    while d.isoformat() in days:
        streak += 1
        d -= timedelta(days=1)
    times: dict[str, list[float]] = {}
    for m in lst[-300:]:
        h = datetime.fromtimestamp(m["at"])
        times.setdefault(m["kind"], []).append(h.hour + h.minute / 60)
    usual = {}
    for k in KINDS:
        if len(times.get(k, [])) >= 3:
            v = sorted(times[k])[len(times[k]) // 2]
            usual[k] = f"{int(v) % 12 or 12}:{int((v % 1) * 60):02d} {'AM' if v < 12 else 'PM'}"
    by: dict[str, int] = {}
    for m in lst:
        if m.get("kcal"):
            by[m["day"]] = by.get(m["day"], 0) + m["kcal"]
    full = [v for d_, v in by.items() if d_ < t.isoformat()][-30:]
    return {"days": len(days), "streak": streak, "usual": usual,
            "avg_kcal": round(sum(full) / len(full)) if full else None, "ready": len(days) >= 7}


def plan_prompt() -> str:
    p = patterns()
    recent = sorted(_all(), key=lambda m: -m["at"])[:40]
    lines = "; ".join(f'{m["day"]} {m["kind"]}: {m["text"] or ", ".join(m.get("items", []))} ({m.get("kcal") or "?"} kcal)' for m in recent)
    return ("Make me a simple meal plan for the next week from how I actually eat. My logged meals (newest first): "
            f"{lines}. Usual meal times: {p['usual']}. Average day: {p['avg_kcal']} kcal. Keep the foods I clearly like, "
            "suggest easy swaps where it helps, keep my usual times, and show it as a short day-by-day list. No dieting lectures.")


PHOTO_NOTE = (" First check the photo really shows food or a drink. If it doesn't (a screen, a person, a room, a "
              "document…), log nothing: call meal_estimate with id, kcal 0 and name 'NOT FOOD', then tell the user kindly in "
              "one line that you didn't see any food, so nothing was logged. Otherwise:"
              " The photo is attached for this one look only (it is deleted afterwards, so write down what matters): "
              "name each food you can see with its portion (e.g. 'grilled salmon ~150 g'), and if there is a nutrition "
              "label or menu, copy just its key numbers into items.")


def prompt(m: dict) -> str:
    what = f'"{m["text"]}"' if m["text"] else "the meal in the photo"
    when = datetime.fromtimestamp(m["at"]).strftime("%-I:%M %p")
    if m.get("day") and m["day"] != date.today().isoformat():
        d = date.fromisoformat(m["day"])
        when += " " + ("yesterday" if (date.today() - d).days == 1 else d.strftime("on %a, %b %-d"))
    note = PHOTO_NOTE if m.get("photo") or m.get("from_photo") else ""
    return (f'Log my {m["kind"].lower()} at {when} (meal id {m["id"]}): {what}.{note} Estimate a typical portion: '
            "calories, protein, carbs and fat in grams, and list the foods. Call meal_estimate with id, kcal, protein, "
            "carbs, fat, items (and name if there was no text). Then reply in one short line with the calories and one "
            "friendly tip if useful. No lectures about dieting.")


def ai_text() -> str:
    v = view(7)
    if not any(d["kcal"] for d in v["daily"]):
        return ""
    return "Meals logged (kcal per day, last 7 days): " + ", ".join(f"{d['day']} {d['kcal']}" for d in v["daily"] if d["kcal"])
