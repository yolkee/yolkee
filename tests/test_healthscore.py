import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from yolkee import health, healthscore  # noqa: E402


def _put(metric, values):
    con = health.db()
    for i, v in enumerate(values):        # newest last, ending yesterday
        d = (date.today() - timedelta(days=len(values) - i)).isoformat()
        con.execute("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", (d, metric, v, ""))
    con.execute("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", (date.today().isoformat(), metric, 1, ""))  # today: partial
    con.commit()
    con.close()


def test_scores_explain_the_weak_area_and_ignore_today():
    healthscore.save_me("1990-06-01", "Female")
    _put("sleep", [7.5] * 600 + [5.5] * 100)         # two good years, then a worse few months
    _put("steps", [9000] * 700)
    _put("resting", [60] * 700)
    sc = healthscore.scores()
    by = {a["key"]: a for a in sc["areas"]}
    assert by["sleep"]["dir"] == "down" and by["sleep"]["score"] < by["activity"]["score"] - 10
    assert by["sleep"]["reason"] == "Sleep: 5h 30m lately, down from your usual 7h 30m"
    assert [y["label"] for y in by["sleep"]["years"]][-1] == str(date.today().year)
    assert by["activity"]["score"] >= 80 and by["activity"]["dir"] == "flat" and by["heart"]["status"] in ("Great", "Good")
    assert sc["overall"]["focus"] == "Sleep" and sc["overall"]["asof"] == (date.today() - timedelta(days=1)).isoformat()
    assert sc["me"]["age"] >= 35 and "Overall" in healthscore.ai_text() and sc["health_age"] is None


def test_health_age_is_kind_and_says_what_to_do():
    healthscore.save_me("1990-06-01", "Male")
    _put("sleep", [5.5] * 90)
    _put("steps", [5000] * 90)
    _put("vo2", [46] * 30)
    ha = healthscore.health_age()
    assert ha["low"] < ha["health_age"] < ha["high"] and ha["room"] > 0
    st = {f["key"]: f for f in ha["factors"]}
    assert st["fitness"]["status"] == "good" and st["sleep"]["status"] == "work" and "more minutes" in st["sleep"]["tip"]
    assert "steps a day" in st["movement"]["tip"]
    # a month later things improved: it says so
    hist = json.loads((health.home() / "age_history.json").read_text())
    month = date.today().strftime("%Y-%m")
    hist["2000-01"] = {**hist[month], "health_age": ha["health_age"] + 2}
    (health.home() / "age_history.json").write_text(json.dumps(hist))
    assert healthscore.health_age()["previous"]["change"] == -2


def test_medicine_pregnancy_and_danger_readings():
    healthscore.save_me("1990-06-01", "Female", context=["heart_med"])
    _put("resting", [55] * 90)
    _put("sleep", [7.5] * 90)
    _put("steps", [9000] * 90)
    ha = healthscore.health_age()
    assert next(f for f in ha["factors"] if f["key"] == "fitness")["status"] == "skip"
    healthscore.save_me(context=["pregnant"])
    assert "paused" in healthscore.health_age()
    healthscore.save_me(context=[])
    _put("resting", [55] * 83 + [110] * 7)
    assert healthscore.health_age()["alert"]
    healthscore.save_me(show_age=False)
    assert healthscore.health_age() == {"hidden": True}


def test_sleep_before_midnight_counts_for_the_next_morning():
    d = date(2026, 10, 13).toordinal() * 1440
    assert health._night(d + 23 * 60 + 30) == "2026-10-14" and health._night(d + 7 * 60) == "2026-10-13"
