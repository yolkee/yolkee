"""Routines (jobs.py): asked once, done again on a schedule; every run lands in the routine's own chat, where what
you teach it goes into its Memory and comes along on every run;
you're told by the Notify setting; never two runs of the same one at once; the AI only offers one (the person taps
Create), and never after a private read."""
import asyncio
import json
import time
from datetime import datetime
from types import SimpleNamespace

import pytest

from yolkee import jobs, toolbox
from yolkee.db import DB
from yolkee.identity import Identity


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    return tmp_path


def test_when_it_runs(home):
    mon9 = datetime(2026, 10, 26, 9, 0).timestamp()             # a Monday
    d = jobs.add("Morning prices", "Check them", "daily", 1, "08:30", now=mon9)
    assert datetime.fromtimestamp(d["next_at"]) == datetime(2026, 10, 27, 8, 30) and jobs.when(d) == "Every day at 8:30 AM"
    w = jobs.add("Weekly recap", "Write one", "weekly", 1, "10:00", "fri", now=mon9)
    assert datetime.fromtimestamp(w["next_at"]) == datetime(2026, 10, 30, 10, 0) and jobs.when(w) == "Fris at 10 AM"
    h = jobs.add("Cheap flights", "Watch fares", "hours", 1)
    assert jobs.next_run(h, mon9) == mon9 + 6 * 3600 and jobs.when(h) == "Every 6 hours"
    with pytest.raises(ValueError):
        jobs.add("x", "y", "monthly", 1)
    with pytest.raises(ValueError):
        jobs.add("", "y", "daily", 1)


class Core:
    def __init__(self, db):
        self.db, self.cfg, self.sent = db, SimpleNamespace(allowed_user_id=0), []

    async def submit(self, prompt, source, chat_id=0, thread_id=None, label=""):
        tid = self.db.create_task(chat_id, prompt, None, source, None, thread_id)
        self.sent.append((tid, thread_id, label))
        return tid, 0


def test_runs_in_its_own_chat_and_only_tells_you_whats_new(home, tmp_path):
    db = DB(tmp_path / "y.db")
    old = db.create_chat("Flights")                                        # the chat it was talked through in
    cid = db.create_chat()
    db.set_setting("main_chat", str(cid))
    core, told = Core(db), []

    async def notify(t, b, u, tag):
        told.append((t, b, u))
    j = jobs.add("Cheap flights", "Watch fares to Shanghai under $700", "hours", old)
    now = time.time() + 120
    asyncio.run(jobs.tick(core, notify, now))
    assert len(core.sent) == 1 and core.sent[0][1] == old and core.sent[0][2] == "Cheap flights"
    assert jobs.by_chat(old)["id"] == j["id"] and jobs.by_chat(cid) is None
    tid = core.sent[0][0]
    assert "Watch fares to Shanghai" in db.get_task(tid)["prompt"] and jobs.QUIET in db.get_task(tid)["prompt"]
    asyncio.run(jobs.tick(core, notify, now + 7 * 3600))                    # still on the last one: not again
    assert len(core.sent) == 1
    db.update_task(tid, status="done", result="Nothing new.")
    asyncio.run(jobs.tick(core, notify, now + 7 * 3600))
    assert told == [] and len(core.sent) == 2                              # nothing new: quiet; the next run starts
    db.update_task(core.sent[1][0], status="done", result="Found $642 on Dec 3, United.")
    asyncio.run(jobs.tick(core, notify, now + 8 * 3600))
    assert told == [("Cheap flights", "Found $642 on Dec 3, United.", f"/#/chat/{old}")]


def test_paused_and_stopped(home, tmp_path):
    db = DB(tmp_path / "y.db")
    core = Core(db)
    j = jobs.add("Post", "Write", "hours", db.create_chat())

    async def notify(*a):
        pass
    jobs.update(j["id"], on=False)
    asyncio.run(jobs.tick(core, notify, time.time() + 9999))
    assert core.sent == []
    assert jobs.stop(j["id"]) and jobs.items() == []


def test_the_ai_sets_one_up_in_this_chat_and_after_a_private_read_asks_to_check(home, tmp_path):
    db = DB(tmp_path / "y.db")
    cid = db.create_chat()
    tid = db.create_task(0, "watch fares for me", None, "web", None, cid)
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path))
    out = toolbox.call("keep_doing", {"title": "Cheap flights", "prompt": "Watch fares to Shanghai", "every": "hours"}, c)
    card = json.loads(out[out.index("{"):])                                # a confirm card, nothing saved yet
    assert card["type"] == "routine" and card["when"] == "Every 6 hours" and card["notify"] == "important"
    assert card["act"] == "ask" and jobs.items() == []
    jobs.add(card["title"], card["prompt"], card["every"], cid)            # the person tapped Create
    assert "Cheap flights" in toolbox.call("kept_tasks", {}, c)
    assert "BAD_ARGS" in toolbox.call("keep_doing", {"title": "x", "prompt": "y", "every": "monthly"}, c)
    c.flag["on"] = True
    out = toolbox.call("keep_doing", {"title": "x", "prompt": "y", "every": "daily"}, c)   # after a private read: the
    assert json.loads(out[out.index("{"):])["check"] is True and jobs.items()[-1]["title"] == "Cheap flights"   # card, flagged; nothing saved


def test_run_now_while_paused_and_no_second_card(home, tmp_path):
    db = DB(tmp_path / "y.db")
    core, told = Core(db), []

    async def notify(t, b, u, tag):
        told.append(tag)
    j = jobs.add("Price", "Check the price", "hours", db.create_chat())
    jobs.update(j["id"], on=False, next_at=0)                              # paused, then Run Now
    asyncio.run(jobs.tick(core, notify, time.time() + 1))
    assert len(core.sent) == 1 and not jobs.items()[0]["on"]               # it ran, and stays paused
    jobs.update(j["id"], on=True, next_at=time.time() - 1)
    db.update_task(core.sent[0][0], status="awaiting_approval")
    asyncio.run(jobs.tick(core, notify, time.time() + 1))
    assert len(core.sent) == 1                                             # still waiting for your OK: no second run
    assert told == [f"job-{j['id']}"]                                      # told once, as a task that keeps going


def test_change_a_task_in_place(home):
    j = jobs.add("Plan my week", "Plan it", "weekly", 4, "08:00", "mon")
    e = jobs.edit(j["id"], "Plan my week", "Plan it, with the weather", "weekly", "07:30", "fri")
    assert e["chat_id"] == 4 and e["day"] == "fri" and e["at"] == "07:30" and "weather" in e["prompt"]
    assert datetime.fromtimestamp(e["next_at"]).weekday() == 4 and len(jobs.items()) == 1
    assert jobs.edit("nope", "a", "b", "daily") is None
    with pytest.raises(ValueError):
        jobs.edit(j["id"], "", "b", "daily")


def test_weekdays_and_older_routines_read_with_defaults(home):
    fri9 = datetime(2026, 10, 30, 9, 0).timestamp()             # a Friday, after 8:00
    w = jobs.add("Events near me", "Find events", "weekdays", 1, "08:00", now=fri9)
    assert datetime.fromtimestamp(w["next_at"]) == datetime(2026, 11, 2, 8, 0)   # skips the weekend: Monday
    assert jobs.when(w) == "Every weekday at 8 AM"
    rows = jobs.items()
    for k in ("notify", "act", "hist"):                         # a routine saved before these fields existed
        rows[0].pop(k)
    jobs._save(rows)
    v = jobs.view()[0]
    assert v["notify"] == "important" and v["act"] == "ask" and v["hist"] == [] and v["ok"] is True


def test_notify_setting_and_history(home, tmp_path):
    db = DB(tmp_path / "y.db")
    core, told = Core(db), []

    async def notify(t, b, u, tag):
        told.append(t)

    def run(j, status, result):
        jobs.update(j["id"], next_at=0)
        asyncio.run(jobs.tick(core, notify, time.time() + 1))
        db.update_task(core.sent[-1][0], status=status, result=result)
        asyncio.run(jobs.tick(core, notify, time.time() + 2))
    a = jobs.add("Always", "Check", "daily", 0, notify="always")
    n = jobs.add("Never", "Check", "daily", 0, notify="never")
    i = jobs.add("Important", "Check", "daily", 0)
    run(a, "done", "Nothing new.")
    run(n, "done", "Found a $40 drop.")
    run(i, "done", "Nothing new.")
    run(i, "failed", "The page didn't load.")
    assert told == ["Always"]                                   # never: quiet; important: only when it found something
    run(i, "done", "Found a $40 drop.")
    assert told == ["Always", "Important"]
    h = next(j for j in jobs.view() if j["id"] == i["id"])["hist"]
    assert [x["ok"] for x in h] == [True, False, True] and h[0]["line"] == "Nothing new" and "didn't load" in h[1]["line"]
    assert "What you told me the last times: Nothing new | Found a $40 drop." in jobs.wrap(jobs.items()[2])


def test_can_act_never_skips_approvals(home):
    j = jobs.add("Inbox", "Sort my inbox", "daily", 0, act="do")
    p = jobs.wrap(j)
    assert "without asking me first" in p and "always comes to me as an approval card" in p
    assert "ask me with a choices card" in jobs.wrap(jobs.add("Ask", "Sort", "daily", 0))
    assert jobs.add("Bad", "x", "daily", 0, notify="loud", act="buy")["act"] == "ask"


def test_before_each_meeting(home, tmp_path, monkeypatch):
    db = DB(tmp_path / "y.db")
    core = Core(db)
    evs = [{"id": "e1", "title": "1:1 with Sam", "start": "2026-11-02T10:00", "attendees": ["Sam Lee <sam@example.org>"]}]
    monkeypatch.setattr(jobs, "_meetings", lambda now, before: list(evs))

    async def notify(*a):
        pass
    j = jobs.add("Meeting brief", "Catch me up on the people coming", "meeting", 0, before=30)
    assert jobs.when(j) == "30 min before each meeting"
    asyncio.run(jobs.tick(core, notify, time.time() + 61))
    assert len(core.sent) == 1 and "Sam Lee" in db.get_task(core.sent[0][0])["prompt"]
    db.update_task(core.sent[0][0], status="done", result="Sam asked about the budget.")
    asyncio.run(jobs.tick(core, notify, time.time() + 200))
    assert len(core.sent) == 1                                  # the same meeting: once
    evs.clear()
    asyncio.run(jobs.tick(core, notify, time.time() + 400))
    assert len(core.sent) == 1                                  # no meeting coming: nothing runs


class Req:
    def __init__(self, body, jid="", method="POST"):
        self.body, self.match_info, self.method = body, {"jid": jid}, method

    async def json(self):
        return self.body


def _web(db):
    from yolkee import web
    w = web.WebFrontend.__new__(web.WebFrontend)
    w.core = SimpleNamespace(db=db)

    async def notify(*a):
        pass
    w._notify = notify
    return w


def test_created_from_the_card_gets_its_own_chat_and_settings_stick(home, tmp_path):
    db = DB(tmp_path / "y.db")
    main = db.create_chat()
    db.set_setting("main_chat", str(main))
    w = _web(db)
    r = asyncio.run(w.jobs_add(Req({"title": "Weekly review", "prompt": "Review my week", "every": "weekly", "day": "fri",
                                    "at": "16:00", "notify": "always", "act": "do", "now": False})))
    j = json.loads(r.body)["job"]
    assert j["chat_id"] != main and j["own"] and j["notify"] == "always" and j["act"] == "do" and len(db.list_chats()) == 2
    assert db.get_chat(j["chat_id"])["title"] == "Weekly review"
    asyncio.run(w.jobs_op(Req({"op": "set", "notify": "never"}, j["id"])))
    assert jobs.items()[0]["notify"] == "never" and jobs.items()[0]["act"] == "do"
    r = asyncio.run(w.jobs_op(Req({"op": "set", "act": "buy"}, j["id"])))
    assert r.status == 400 and jobs.items()[0]["act"] == "do"


def test_morning_letter_is_the_first_routine_and_pauses_in_place(home, tmp_path):
    from yolkee import switches
    w = _web(DB(tmp_path / "y.db"))
    switches.put("brief_morning", "07:30")
    assert w._letter()["on"] and w._letter()["at"] == "07:30"
    asyncio.run(w.jobs_op(Req({"op": "pause"}, "letter")))
    assert switches.get("brief_morning") == "" and w._letter() == {"on": False, "at": "07:30", "last": "", "last_date": ""}
    asyncio.run(w.jobs_op(Req({"op": "resume"}, "letter")))
    assert switches.get("brief_morning") == "07:30"


def test_a_routine_offer_says_what_it_uses():
    from yolkee import jobs
    c = jobs.proposal("GitHub trending", "Each morning, the hottest repos on GitHub and what each one does.", "daily",
                      "08:00", uses=["GitHub's trending page", " ", "x" * 99])
    assert c["uses"][0] == "GitHub's trending page" and len(c["uses"]) == 2 and len(c["uses"][1]) == 60
    assert "uses" not in jobs.proposal("Plain", "Do it", "daily", "08:00")


def test_after_a_private_read_the_routine_card_still_comes_but_asks_to_check():
    """Nothing runs until Create, so a chat that read private info still offers the card, flagged to check What."""
    import json
    from yolkee import toolbox

    class Ctx:
        task_id = 1

        def __init__(self, t):
            self.t = t

        def tainted(self):
            return self.t
    fn = getattr(toolbox.keep_doing, "__wrapped__", toolbox.keep_doing)
    card = lambda out: json.loads(out[out.index("{"):])
    plain = card(fn(Ctx(False), "GitHub trending", "The hottest repos on GitHub, explained.", "daily", "07:30"))
    flagged = card(fn(Ctx(True), "GitHub trending", "The hottest repos on GitHub, explained.", "daily", "07:30"))
    assert "check" not in plain and flagged["check"] is True and flagged["prompt"] == plain["prompt"]


def test_a_file_from_the_chat_it_was_made_in_outlives_that_chat(home, tmp_path):
    import shutil
    work = tmp_path / "work"
    made = work / "chats" / "chat-0027"
    made.mkdir(parents=True)
    (made / "poster-template.html").write_text("<h1>layout</h1>")
    (made / "notes.txt").write_text("not named")
    j = jobs.add("Daily poster", "Use poster-template.html from the chat folder as the layout", "daily", 16, "06:00",
                 from_chat=27)
    assert jobs.keep_files(work, j) == ["poster-template.html"]                 # kept when the routine is made
    shutil.rmtree(made)                                                         # then you clear that chat
    assert jobs.bring_files(work, j, 16) == ["poster-template.html"]
    assert (work / "chats" / "chat-0016" / "poster-template.html").read_text() == "<h1>layout</h1>"
    assert not (work / "chats" / "chat-0016" / "notes.txt").exists()          # only what its words name
    assert jobs.bring_files(work, j, 16) == []                                  # already there
    run = work / "chats" / "chat-0016"
    (run / "poster-2026-11-02.html").write_text("<h1>today</h1>")
    assert jobs.keep_made(j, {"workdir": str(run), "files": '["poster-2026-11-02.html"]'}) == ["poster-2026-11-02.html"]
    shutil.rmtree(run)                                                          # the one Chat is cleared too
    assert (jobs.folder(j["id"]) / "made" / "poster-2026-11-02.html").read_text() == "<h1>today</h1>"
    assert jobs.bring_files(work, j, 30) == ["poster-template.html"]           # a new Chat still gets the template


def test_what_you_teach_it_comes_along_on_every_run(home, tmp_path):
    db = DB(tmp_path / "y.db")
    main = db.create_chat()
    db.set_setting("main_chat", str(main))
    j = jobs.add("Biotech brief", "Write the daily biotech brief", "daily", main, "06:00")
    cid = jobs.own_chat(db, j)
    assert cid != main and jobs.own_chat(db, jobs.find("biotech")) == cid      # found by name; same chat each time
    tid = db.create_task(0, "make it shorter", None, "web", None, cid)
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path))
    assert "Remembered" in toolbox.call("routine_remember", {"id": "Biotech brief", "note": "只写 3 条，图表放最前"}, c)
    assert "NOT_FOUND" in toolbox.call("routine_remember", {"id": "nope", "note": "x"}, c)
    jobs.remember(j["id"], "No crypto news")
    jobs.remember(j["id"], "Read this email's advice", check=True)          # after a private read: waits for you
    p = jobs.wrap(jobs.find(j["id"]))
    assert "只写 3 条，图表放最前" in p and "No crypto news" in p and "this email's advice" not in p
    m = jobs.find(j["id"])["memory"]
    jobs.forget(j["id"], m[-1]["id"], keep=True)
    assert "this email's advice" in jobs.wrap(jobs.find(j["id"]))
    jobs.forget(j["id"], m[0]["id"])
    assert "只写 3 条" not in jobs.wrap(jobs.find(j["id"]))
    from yolkee.api.tasks import TaskRoutes
    hint = TaskRoutes._app_hint(SimpleNamespace(core=SimpleNamespace(db=db)), cid, "")
    assert "Biotech brief" in hint and f'routine_remember(id="{j["id"]}"' in hint and "No crypto news" in hint
