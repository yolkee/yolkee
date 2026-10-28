"""The daily report: built from your own data, worded by your AI, kept for 30 days."""
import asyncio
import json
import sqlite3
import time
from datetime import date, datetime

from yolkee import report, switches


class DB:
    def __init__(self, path):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""CREATE TABLE approvals(kind TEXT, payload TEXT, status TEXT, decided_at REAL);
            CREATE TABLE tasks(id INTEGER PRIMARY KEY, prompt TEXT, status TEXT, source TEXT, created_at REAL);""")

    def _x(self, q, a=()):
        return self.conn.execute(q, a)

    def waiting(self):
        return [{"n": 2}]


class Core:
    def __init__(self, tmp):
        self.db = DB(str(tmp / "t.db"))
        self.cfg = object()
        self.identity = type("I", (), {"fields": lambda s: {"name": "Yolkee"}, "facts": lambda s: []})()


def test_evening_report(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import apple, daily, mailwatch, money, runners
    switches.put("perm_calendar", True)
    switches.put("perm_reminders", True)
    now = datetime.now().replace(hour=21, minute=0)
    today = now.date().isoformat()
    tomorrow = date.fromordinal(now.date().toordinal() + 1).isoformat()
    monkeypatch.setattr(apple, "list_events", lambda a, b: [
        {"title": "Lab meeting", "start": today + "T10:00", "end": today + "T11:00", "all_day": False, "location": "Room 2"},
        {"title": "Team sync", "start": tomorrow + "T09:30", "end": tomorrow + "T10:00", "all_day": False, "location": ""}])
    monkeypatch.setattr(apple, "list_reminders", lambda end, include_undated=True: [{"title": "Send slides", "due": today, "list": "", "notes": ""}])
    monkeypatch.setattr(daily, "here_weather", lambda ident: None)
    monkeypatch.setattr(mailwatch, "important", lambda h=48: [1, 2, 3])
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: None)

    # a bank with two purchases today
    db = tmp_path / "m.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE tx(id TEXT, account TEXT, item TEXT, date TEXT, name TEXT, merchant TEXT, amount REAL, currency TEXT, category TEXT, pending INT)")
    con.executemany("INSERT INTO tx VALUES (?,?,?,?,?,?,?,?,?,?)", [
        ("1", "a", "i", today, "CAFE", "Corner Cafe", 4.5, "USD", "Food And Drink", 0),
        ("2", "a", "i", today, "BOOKS", "Bookshop", 20.0, "USD", "Shopping", 1),
        ("3", "a", "i", today, "PAY", "ACME", -3000, "USD", "Income", 0)])
    con.commit(); con.close()
    monkeypatch.setattr(money, "ready", lambda: True)
    monkeypatch.setattr(money, "db", lambda: sqlite3.connect(db))
    monkeypatch.setattr(money, "due_soon", lambda d=3: [])
    monkeypatch.setattr(money, "sync", lambda: None)

    core = Core(tmp_path)
    core.db._x("INSERT INTO approvals VALUES (?,?,?,?)", ("send_email", json.dumps({"to": ["Jess <j@example.org>"], "subject": "Re: plans"}), "done", time.time()))
    core.db._x("INSERT INTO tasks(prompt,status,source,created_at) VALUES (?,?,?,?)", ("Find my passport photo", "done", "web", time.time()))
    monkeypatch.setattr(report, "datetime", type("D", (datetime,), {"now": staticmethod(lambda: now)}))

    rep = asyncio.run(report.make(core, "evening"))
    assert rep["money"]["total"] == 24.5 and rep["money"]["count"] == 2           # income isn't spending
    assert [e["title"] for e in rep["done_events"]] == ["Lab meeting"]
    assert [e["title"] for e in rep["next_events"]] == ["Team sync"]
    assert "Emailed Jess: Re: plans" in rep["did"] and any("passport photo" in d for d in rep["did"])
    assert rep["todo"][0]["title"] == "Send slides" and rep["needs_you"] == 3 and rep["waiting_ok"] == 2
    assert "Spent $24" in rep["summary"] and "Team sync" in rep["summary"]
    assert report.get(rep["id"])["id"] == rep["id"] and report.recent()[0]["id"] == rep["id"]
    assert report.latest()["id"] == rep["id"]
    assert report.get("../../etc/passwd") is None


def test_what_you_did_is_in_english(tmp_path, monkeypatch):
    """A chat asked in Chinese isn't copied into the evening note: the AI says it in English, or a plain line does."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import daily, mailwatch, runners
    monkeypatch.setattr(daily, "here_weather", lambda ident: None)
    monkeypatch.setattr(mailwatch, "important", lambda h=48: [])
    core = Core(tmp_path)
    core.db._x("INSERT INTO tasks(prompt,status,source,created_at) VALUES (?,?,?,?)", ("帮我找一下那封邮件", "done", "web", time.time()))
    core.db._x("INSERT INTO tasks(prompt,status,source,created_at) VALUES (?,?,?,?)", ("Find my passport photo", "done", "web", time.time()))

    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: None)
    rep = asyncio.run(report.make(core, "evening"))
    assert rep["did"] == ["Talked something through with Yolkee", "Asked Yolkee: Find my passport photo"]
    assert not any("帮" in x for x in report.latest()["did"])

    class R:
        no_tools = False

        async def run(self, *a):
            return type("Res", (), {"ok": True, "text": json.dumps({"summary": "A calm day.", "letter": "Good night.",
                        "parts": {"hello": "Hi", "did": ["Found the email you asked about", "Found your passport photo"]}})})()
    core.cfg = type("C", (), {"work_root": tmp_path})()
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    monkeypatch.setattr(runners, "make", lambda *a: R())
    monkeypatch.setattr(runners, "cleanup_gate", lambda *a: None)
    rep = asyncio.run(report.make(core, "evening"))
    assert rep["did"] == ["Found the email you asked about", "Found your passport photo"]
    assert "did" not in rep["parts"]


def test_report_is_a_gentle_letter():
    from yolkee import report
    f = {"kind": "morning", "date": "2026-10-15", "next_events": [{"time": "9 AM", "title": "Team sync", "where": ""},
         {"time": "1 PM", "title": "Lunch", "where": ""}], "todo": [{"title": "Call mom", "late": False}]}
    note = report.letter(f)
    assert "Lunch at 1 PM" in note and "Call mom" in note and note.endswith("Have a good day.")
    assert report.parse('ok {"summary": "Easy day.", "letter": "Hi.\\n\\nBye."}') == ("Easy day.", "Hi.\n\nBye.")
    assert "Write in English" in report.prompt(f, "Sam", "Yolkee")   # the language they write in (lang.py)


def test_brief_in_chat_is_the_whole_letter(tmp_path):
    from yolkee import daily
    from yolkee.db import DB
    core = type("C", (), {"db": DB(tmp_path / "b.db")})()
    rep = {"id": "2026-10-22-morning", "summary": "Easy day.", "letter": "Good morning.\n\nLunch at 1 PM.\n\nHave a good day."}
    cid = daily.post_brief(core, "morning", rep)
    row = core.db._x("SELECT result FROM tasks WHERE thread_id=?", (cid,)).fetchone()
    assert row["result"] == rep["letter"]                 # all of it, right there: no "See the details" to tap


def test_an_old_reminder_for_a_past_day_isnt_today(tmp_path, monkeypatch):
    """'Book club today at 12 PM' left open from last week isn't in this morning's letter; a real late to-do is, as late."""
    from types import SimpleNamespace
    from yolkee import apple, report, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("perm_reminders", True)
    monkeypatch.setattr(apple, "list_reminders", lambda end, include_undated=False: [
        {"title": "Book club today at 12 PM, Room 2-110", "due": "2026-10-23T12:00"},
        {"title": "Renew passport", "due": "2026-10-20"}, {"title": "Call the bank", "due": "2099-01-01"}])
    f = report.facts(SimpleNamespace(identity=None, db=None), "morning")
    titles = {t["title"]: t["late"] for t in f["todo"]}
    assert "Book club today at 12 PM, Room 2-110" not in titles and titles["Renew passport"] is True


def test_the_morning_letter_catches_up_on_sleep(tmp_path, monkeypatch):
    """The ring sent half the night before the letter was written: when the rest comes, the letter says the new
    numbers, and keeps them."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import health
    today = date.today().isoformat()
    rid = f"{today}-morning"
    (report._dir() / f"{rid}.json").write_text(json.dumps({"id": rid, "kind": "morning", "date": today, "made": time.time(),
        "sleep": {"from": "Oura", "numbers": {"sleep": 3.98}}, "parts": {"sleep": "A short night, just under four hours."}}))
    card = {"wear": {"source": "Oura", "values": {"sleep": 7.13, "hrv": 57}, "days": {"sleep": today}, "usual": {"sleep": 6.2}, "advice": []}}
    monkeypatch.setattr(health, "today_card", lambda: card)
    got = report.latest()
    assert got["sleep"]["numbers"]["sleep"] == 7.13 and got["parts"]["sleep"].startswith("7h 8m of sleep last night, more than usual")
    assert report.get(rid)["sleep"]["numbers"]["sleep"] == 7.13                   # kept
    card["wear"]["values"]["sleep"] = 7.2                                         # a few minutes more: left as it is
    assert report.latest()["parts"]["sleep"].startswith("7h 8m")


def test_a_meeting_that_ended_leaves_the_letter():
    """Whichever AI wrote the letter: a meeting that's over is never shown as coming up."""
    now = datetime(2026, 10, 28, 12, 15)
    assert report._over({"time": "10:30 AM", "end": "2026-10-28T11:30"}, "2026-10-28", now)
    assert not report._over({"time": "12 PM", "end": "2026-10-28T13:00"}, "2026-10-28", now)
    assert report._over({"time": "10:30 AM"}, "2026-10-28", now)                  # an older letter: an hour after it began
    assert not report._over({"time": "12 PM"}, "2026-10-28", now) and not report._over({"time": "All day"}, "2026-10-28", now)
