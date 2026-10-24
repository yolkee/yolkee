"""A photo from last night, logged this morning: it's yesterday's dinner (that day, that time), not today's breakfast."""
from datetime import date, datetime, timedelta


def test_meal_from_yesterday(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import meals
    y = date.today() - timedelta(days=1)
    m = meals.add("", "Dinner", b"jpg", "meal.jpg", f"{y.isoformat()}T19:40")
    assert m["day"] == y.isoformat() and m["kind"] == "Dinner"
    assert datetime.fromtimestamp(m["at"]).strftime("%H:%M") == "19:40"
    assert "7:40 PM yesterday" in meals.prompt(m)
    n = meals.add("", "Lunch", b"jpg", "meal.jpg", "")                # no date: today, now
    assert n["day"] == date.today().isoformat()
    f = meals.add("", "Snack", b"jpg", "meal.jpg", "2999-01-01T10:00")   # never in the future
    assert f["at"] <= datetime.now().timestamp() + 1 and f["day"] == date.today().isoformat()


def test_calories_fix_a_meal_set_a_goal_and_see_every_day(tmp_path, monkeypatch):
    """Calories: fix what Yolkee guessed, add a meal you forgot to a past day, a daily goal, and the history for a chart."""
    import pytest
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import meals
    t = date.today()
    d3 = (t - timedelta(days=3)).isoformat()
    a = meals.add("oatmeal", "Breakfast", when=f"{d3}T08:00")
    meals.estimate(a["id"], kcal=300, protein=10, carbs=50, fat=5)
    b = meals.add("pasta", "Dinner")
    meals.estimate(b["id"], kcal=900)
    fixed = meals.update(b["id"], kcal="650", text="Pasta, half a plate", kind="Lunch")
    assert fixed["kcal"] == 650 and fixed["kind"] == "Lunch" and fixed["edited"]
    meals.estimate(b["id"], kcal=1200)                           # a late guess never overwrites your fix
    assert meals.day(t.isoformat())["totals"]["kcal"] == 650
    assert [m["text"] for m in meals.day(d3)["meals"]] == ["oatmeal"]
    with pytest.raises(ValueError):
        meals.set_goal(100)
    assert meals.set_goal("2000") == 2000 and meals.view()["goal"] == 2000 and meals.day(d3)["goal"] == 2000
    h = meals.history(90)
    assert h[0]["day"] == d3 and h[-1]["day"] == t.isoformat() and len(h) == 4      # starts at your first logged day
    assert [x["kcal"] for x in h] == [300, None, None, 650]
    assert meals.set_goal("") is None
