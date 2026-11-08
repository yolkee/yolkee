import json
import time
from datetime import datetime

from yolkee import brief


def test_greeting_by_time():
    assert brief.greeting(1, "Alex") == "Still up, Alex?"
    assert brief.greeting(8) == "Good morning"
    assert brief.greeting(15) == "Good afternoon"
    assert brief.greeting(20, "C") == "Good evening, C"


def test_late_night_says_rest_and_mentions_tomorrow():
    now = datetime(2026, 10, 11, 23, 40)
    ctx = {"hour": 23, "events": [{"title": "Lab meeting", "start": "2026-10-12T09:00", "time": "9 AM", "tomorrow": True}]}
    line = brief.nudge(ctx, now)
    assert "rest" in line and "Lab meeting at 9 AM" in line


def test_meeting_soon_wins():
    now = datetime(2026, 10, 11, 13, 40)
    ctx = {"hour": 13, "events": [{"title": "1:1 with Sam", "start": "2026-10-11T14:00", "time": "2 PM", "tomorrow": False}]}
    assert brief.nudge(ctx, now) == "1:1 with Sam starts in 20 min."


def test_parse_ai_reply():
    out = brief.parse('Sure: {"line": "Big day tomorrow, sleep well.", "items": [{"id": "Amex Bill", "text": "Amex bill due Tuesday", "ask": "Show my Amex bill"}]}')
    assert out["line"].startswith("Big day") and out["items"][0]["id"] == "amex-bill"
    assert brief.parse("no json") is None


def test_view_uses_fresh_ai_line_and_hides_done(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(brief, "context", lambda now=None: {"hour": 15})
    import time
    brief.save({"ts": time.time(), "hash": "x", "line": "Quiet afternoon. Coffee?",
                "items": [{"id": "a", "text": "A", "ask": "a"}, {"id": "b", "text": "B", "ask": "b"}], "done": []})
    brief.done("a")

    class Ident:
        def facts(self): return [{"text": "The user's name is Alex."}]
    v = brief.view(Ident(), datetime(2026, 10, 11, 15, 0))
    assert v["greeting"] == "Good afternoon, Alex" and v["line"] == "Quiet afternoon. Coffee?"
    assert [i["id"] for i in v["items"]] == ["b"]


def test_same_plan_shown_once_and_no_housekeeping_talk():
    evs = [{"title": "1:1 with Jordan", "start": "2026-10-12T15:00", "time": "3 PM", "calendar": "Google", "with": ["Jordan Lee"]},
           {"title": "Coffee with Jordan", "start": "2026-10-12T15:00", "time": "3 PM", "calendar": "iCloud", "with": []},
           {"title": "Lab meeting", "start": "2026-10-12T16:00", "time": "4 PM", "calendar": "Google", "with": []}]
    m = brief.merge_same(evs)
    assert [e["title"] for e in m] == ["1:1 with Jordan", "Lab meeting"]
    out = brief.parse('{"line": "Your 3 PM with Jordan is saved twice.", "items": [{"id": "m", "text": "Check which Jordan meeting is real"}, {"id": "n", "text": "Lab meeting at 4"}]}')
    assert out["line"] == "" and [i["id"] for i in out["items"]] == ["n"]
    assert brief.parse('{"line": "Coffee with Jordan at 3. Enjoy it."}')["line"] == "Coffee with Jordan at 3. Enjoy it."


def test_line_about_dismissed_item_is_dropped(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(brief, "context", lambda now=None: {"hour": 15})
    import time
    brief.save({"ts": time.time(), "hash": "x", "line": "Your 3 PM with Jordan is saved twice.", "about": "jordan",
                "items": [{"id": "jordan", "text": "Duplicate 3 PM with Jordan", "ask": "Remove it"}], "done": []})
    brief.done("jordan")
    assert brief.state()["handled"] == ["Duplicate 3 PM with Jordan"] and brief.state()["hash"] == ""

    class Ident:
        def facts(self): return []
    v = brief.view(Ident(), datetime(2026, 10, 11, 15, 0))
    assert "Jordan" not in v["line"] and v["items"] == []


def test_pinned_ai_item_stays_until_done(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(brief, "context", lambda now=None: {"hour": 15})
    import time
    brief.save({"ts": time.time(), "hash": "x", "line": "Hi.", "items": [{"id": "rent", "text": "Rent due Friday", "ask": "Pay rent"}], "done": []})
    brief.pin("rent", True)
    st = brief.state(); st["items"] = []; st["ts"] = 0; brief.save(st)          # a new pass without it, even stale

    class Ident:
        def facts(self): return []
    v = brief.view(Ident(), datetime(2026, 10, 11, 15, 0))
    assert [i["id"] for i in v["items"]] == ["rent"] and v["items"][0]["pinned"]
    brief.done("rent")
    assert brief.view(Ident(), datetime(2026, 10, 11, 15, 0))["items"] == []


def test_pinned_mail_survives_age(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import mailwatch
    old = time.time() - 10 * 86400
    st = mailwatch.state(); st["items"] = [{"id": "m1", "src": "email", "from": "A", "ts": old, "why": "x"},
                                          {"id": "m2", "src": "email", "from": "B", "ts": old, "why": "y"}]
    mailwatch.save(st)
    assert mailwatch.important() == []
    assert mailwatch.pin("m1", True)
    assert [i["id"] for i in mailwatch.important()] == ["m1"]
    mailwatch.done("m1")
    assert mailwatch.important() == []


def test_opener_is_a_question_from_what_yolkee_knows():
    from yolkee import brief
    d = brief.parse('{"line": "Easy day.", "items": [], "opener": "How did the climbing session go on Saturday?"}')
    assert d["opener"] == "How did the climbing session go on Saturday?"
    assert brief.parse('{"line": "Hi.", "items": [], "opener": "What\'s on your mind today?"}')["opener"] == ""
    assert "who_they_are" in brief.prompt({"now": "x"}, "Sam", "Yolkee") and "opener" in brief.prompt({}, "Sam", "Yolkee")


def test_the_line_doesnt_greet_again():
    from yolkee import brief
    assert brief.unhello("Good morning, Chenjie! Easy Sunday ahead.", "Chenjie") == "Easy Sunday ahead."
    assert brief.unhello("Hi Sam, lunch with Ana at 1.", "Sam") == "Lunch with Ana at 1."
    assert brief.unhello("早上好，Chenjie！今天很轻松。", "Chenjie") == "今天很轻松。"
    assert brief.unhello("Easy Sunday ahead.", "Chenjie") == "Easy Sunday ahead."
    assert brief.unhello("Good morning!", "Sam") == "Good morning!"          # nothing else to say: keep it
    assert "don't greet them" in brief.prompt({}, "Sam", "Yolkee")


def test_no_question_from_the_ai_still_asks_about_them(tmp_path, monkeypatch):
    from datetime import datetime
    from yolkee import goals
    monkeypatch.setattr(goals, "items", lambda include_done=False: [{"title": "Run a half marathon"}])
    assert brief.fallback_opener(datetime(2026, 10, 25)) == "How's “Run a half marathon” going?"
    monkeypatch.setattr(goals, "items", lambda include_done=False: [])
    assert brief.fallback_opener() == ""


def test_no_sleep_last_night_means_no_sleep_in_the_brief(tmp_path, monkeypatch):
    from datetime import date, timedelta
    from yolkee import health, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(switches, "get", lambda k, *a: False)
    old = (date.today() - timedelta(days=2)).isoformat()
    health.save_wearable("Oura", {old: {"sleep": 5.0}}, {"sleep": "h"})
    morning = datetime.now().replace(hour=8)
    ctx = brief.context(morning)
    assert "sleep" not in (ctx.get("health") or {})            # two nights ago is never told as last night
    assert "sleep" not in brief.nudge(ctx, morning).lower()
    health.save_wearable("Oura", {date.today().isoformat(): {"sleep": 5.5}}, {"sleep": "h"})
    assert brief.context(morning)["health"]["sleep"]["latest"] == 5.5
