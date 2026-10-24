"""Goals: you set them (or agree to Yolkee's suggestions); Yolkee keeps them in mind in every chat."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import goals, switches  # noqa: E402


def test_goals(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    a = goals.add("Run a half marathon", "You run most weekends")
    assert goals.add("run a half marathon")["id"] == a["id"]                 # no duplicates
    b = goals.add("Save $500 a month", by="Yolkee")
    assert [g["title"] for g in goals.items()] == ["Run a half marathon", "Save $500 a month"]
    assert "Run a half marathon · score 0%: You run most weekends" in goals.prompt_block()
    assert goals.set_done(a["id"]) and [g["id"] for g in goals.items()] == [b["id"]]
    assert len(goals.items(include_done=True)) == 2
    assert goals.remove(b["id"]) and goals.prompt_block() == ""
    try:
        goals.add("   ")
        raise AssertionError
    except ValueError:
        pass


def test_goal_reminders_checkins_and_score(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, date
    from yolkee import goals, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    g = goals.add("Sleep by 11pm", remind="23:00")
    at = datetime.now().replace(hour=23, minute=5, second=0, microsecond=0)
    assert [x["id"] for x in goals.due_nudges(at)] == [g["id"]]
    assert goals.due_nudges(at.replace(hour=22)) == []                      # not yet
    goals.mark_nudged(g["id"])
    assert goals.due_nudges(at) == [] if at.date() == date.today() else True   # once a day
    r = goals.checkin(g["id"], "done")
    assert r["today"] == "done" and r["streak"] == 1 and r["score"] == 100
    v = goals.view()
    assert v["goals"][0]["remind"] == "23:00" and v["score"] == 100 and "checks" not in v["goals"][0]
    assert "reminder 23:00" in goals.prompt_block() and "1-day streak" in goals.prompt_block()
    goals.checkin(g["id"], "")
    assert goals.view()["goals"][0]["today"] == ""


def test_nudge_answer_counts_and_asks_for_a_warm_reply(tmp_path, monkeypatch):
    import json
    from yolkee import goals, switches, web
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    g = goals.add("Run 3k", remind="07:00")
    t = web.WebFrontend.nudge_text(g)
    assert "Shoes on?" in t and "\"Start\"" in t and "\"Skip\"" in t

    class DB:
        s = {}
        def get_setting(self, k): return self.s.get(k)
    class Core: db = DB()
    w = web.WebFrontend.__new__(web.WebFrontend)
    w.core = Core()
    w._fresh = lambda *a: None
    from datetime import datetime
    Core.db.s["goal_nudge"] = json.dumps({"chat": 5, "gid": g["id"], "task": 1, "day": datetime.now().date().isoformat()})
    p = w._goal_answer(5, "Start")                                    # written ahead: no AI to wait for
    assert p and "[Goal" not in p and goals.view()["goals"][0]["today"] == "done"
    assert "5 minutes" in web.WebFrontend.goal_reply("Run 3k", "skip")
    assert w._goal_answer(6, "Start") == "" and w._goal_answer(5, "hello") == ""


def test_several_reminders_a_day(tmp_path, monkeypatch):
    from datetime import datetime
    from yolkee import goals, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    g = goals.add("Drink water", times_=["10:00", "15:00", "bad"])
    assert goals.view()["goals"][0]["times"] == ["10:00", "15:00"]
    t10 = datetime.now().replace(hour=10, minute=5, second=0, microsecond=0)
    d = goals.due_nudges(t10)
    assert d and d[0]["at"] == "10:00"
    goals.mark_nudged(g["id"], "10:00")
    assert goals.due_nudges(t10) == []
    assert goals.due_nudges(t10.replace(hour=15))[0]["at"] == "15:00"      # the next one still comes
    goals.update(g["id"], times=["21:00"])
    assert goals.view()["goals"][0]["times"] == ["21:00"] and "reminder 21:00" in goals.prompt_block()
    goals.checkin(g["id"], "done")
    assert goals.due_nudges(t10.replace(hour=21)) == []                    # done today: no more nudges


def test_ai_goal_suggestions_parse(tmp_path, monkeypatch):
    from yolkee import goals, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    goals.add("Drink water")
    out = goals.parse_suggestions('Sure! [{"title":"Sleep by 10:45","why":"You averaged 6.8 h","emoji":"😴","times":["22:45","bad"],"days":"every day"},'
                                  '{"title":"Drink water","why":"x","times":["10:00"]},{"title":"Walk after lunch","why":"Steps dip at noon","times":["13:00"],"days":"weekdays"}]')
    assert [o["title"] for o in out] == ["Sleep by 10:45", "Walk after lunch"]      # nothing you already have
    assert out[0]["times"] == ["22:45"] and out[1]["days"] == [0, 1, 2, 3, 4]
    assert "JSON" in goals.suggest_prompt("Sleep 6.1 h")


def test_find_goals_never_shows_a_duplicate(tmp_path, monkeypatch):
    """HARD RULE: a suggested goal that's the same habit as one you have (active or achieved), or as another
    suggestion, is never shown — even in other words."""
    from yolkee import switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    have = ["Sleep by 11", "Walk 8,000 steps", "Read 20 minutes"]
    reply = json.dumps([
        {"title": "Go to bed earlier", "why": "6.1 h a night"},          # = Sleep by 11
        {"title": "Get 8 hours of sleep", "why": "x"},                  # = Sleep by 11
        {"title": "Take a 20 min walk", "why": "x"},                    # = Walk 8,000 steps
        {"title": "Read before bed", "why": "x"},                       # = Read 20 minutes (and sleep)
        {"title": "Drink 8 glasses of water", "why": "x"},
        {"title": "Stay hydrated", "why": "x"},                         # = the water one just above
        {"title": "Meditate 5 minutes", "why": "x"},
        {"title": "Call Mom on Sundays", "why": "x"}])
    got = [g["title"] for g in goals.parse_suggestions(reply, have)]
    assert got == ["Drink 8 glasses of water", "Meditate 5 minutes", "Call Mom on Sundays"]
    p = goals.suggest_prompt("ctx", have)
    assert "HARD RULE" in p and "Sleep by 11" in p and "Read 20 minutes" in p


def test_same_goal_keeps_different_habits_apart():
    assert goals.same_goal("Sleep by 10:45", "Lights out by 11")
    assert goals.same_goal("早睡", "Sleep earlier")
    assert not goals.same_goal("Walk after lunch", "Read 20 minutes")
    assert not goals.same_goal("Drink more water", "Save $50 a week")


def test_one_gold_a_day_counting_every_goal_planned_that_day(tmp_path, monkeypatch):
    """Today counts every goal planned today: on a weekend that includes the weekend goals. One gold medal a day."""
    import time as _t
    from datetime import date, timedelta
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import goals
    sun = date(2026, 10, 18)                                      # a Sunday
    mon = sun + timedelta(days=1)
    w = goals.add("Drink water")
    h = goals.add("Long hike", days=[5, 6])
    rows = goals.items(True)
    for x in rows:
        x["added"] = int(_t.mktime((sun - timedelta(days=10)).timetuple()))
    goals._save(rows)
    goals.checkin(w["id"], "done", sun.isoformat())
    m = goals.medals(sun)
    assert m["today"] == {"total": 2, "done": 1, "gold": False}      # Sunday: the hike counts too
    goals.checkin(h["id"], "done", sun.isoformat())
    assert goals.medals(sun)["today"]["gold"]
    goals.checkin(w["id"], "done", mon.isoformat())
    m = goals.medals(mon)
    assert m["today"] == {"total": 1, "done": 1, "gold": True}       # Monday: only water is planned
    assert [x["day"] for x in m["won"]] == [mon.isoformat(), sun.isoformat()] and m["count"] == 2


def test_start_on_a_goal_nudge_answers_at_once(tmp_path, monkeypatch):
    """Tap Start on a goal reminder: counted and answered in the same moment, never a wait for the AI."""
    import asyncio
    import json
    from datetime import datetime
    from aiohttp.test_utils import TestClient, TestServer
    from yolkee import goals
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    from test_core import make_cfg
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)
        sent = []

        async def no_submit(*a, **k):
            sent.append(a)
            return 0, 0
        core.submit = no_submit
        g = goals.add("Run 3k", remind="07:00")
        cid = core.db.create_chat("Goals")
        core.db.set_setting("goal_nudge", json.dumps({"chat": cid, "gid": g["id"], "task": 1,
                                                       "day": datetime.now().date().isoformat()}))
        async with TestClient(TestServer(fe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            r = await c.post("/api/tasks", json={"prompt": "Start", "chat_id": cid}, headers={"X-Yolkee": "1"})
            j = await r.json()
            assert j.get("instant") and not sent                        # the AI was never asked
            t = core.db.get_task(j["id"])
            assert t["status"] == "done" and t["result"] and goals.view()["goals"][0]["today"] == "done"
    asyncio.run(go())
