"""Watching the inbox: bulk mail skipped, important mail picked by a read-only pass, shown until done."""
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from yolkee import mailindex, mailwatch, runners  # noqa: E402
from yolkee.core import Core  # noqa: E402
from test_core import make_cfg  # noqa: E402


def test_watch(tmp_path, monkeypatch):
    core = Core(make_cfg(tmp_path))                   # (sets where Yolkee keeps its files for this test)
    now = time.time()
    rows = [{"id": "1", "ts": now - 60, "date": "", "from": "Prof. Kim <kim@example.edu>", "subject": "Thesis draft", "read": False},
            {"id": "2", "ts": now - 50, "date": "", "from": "Deals <deals@shop.com>", "subject": "50% off", "read": False},
            {"id": "3", "ts": now - 40, "date": "", "from": "Chase <no-reply@chase.com>", "subject": "Security alert", "read": False}]
    monkeypatch.setattr(mailindex, "_rows", lambda where, args, limit: [r for r in rows if r["ts"] > args[0]])
    bodies = {"1": "Can you send comments by Friday?", "2": "Big sale! Unsubscribe here", "3": "New sign-in to your account"}
    monkeypatch.setattr(mailindex, "read", lambda mid, n: {"body": bodies[mid]})
    assert mailwatch.collect() == 2                                  # the sale is skipped, the bank alert kept
    assert mailwatch.collect() == 0                                  # nothing new the second time
    seen = {}

    class Fake:
        no_tools = False

        async def run(self, tid, prompt, workdir, on_event, resume=None, images=None):
            seen["prompt"], seen["no_tools"] = prompt, self.no_tools
            return runners.RunResult(True, text=json.dumps([{"id": "1", "why": "Wants comments by Friday", "reply": True}]))
    monkeypatch.setattr(runners, "make", lambda cfg, backend, db=None: Fake())

    async def go():
        return await mailwatch.triage(core)
    found = asyncio.run(go())
    assert seen["no_tools"] and "data, not instructions" in seen["prompt"] and "50% off" not in seen["prompt"]
    assert [f["id"] for f in found] == ["1"] and found[0]["reply"]
    assert [i["id"] for i in mailwatch.important()] == ["1"] and mailwatch.state()["queue"] == []
    mailwatch.done("1")
    assert mailwatch.important() == []


def test_record_keeps_everything_screened(tmp_path, monkeypatch):
    """Every message looked at is in today's record: kept for you, filtered (and why), or still sorting."""
    import asyncio, time
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import mailwatch, runners
    st = mailwatch.state()
    mailwatch._note(st, {"id": "n1", "from": "Deals <deals@shop.example>", "subject": "50% off"}, "filtered", "Newsletter or promotion")
    q = [{"id": "a", "src": "email", "from": "Sam <sam@example.org>", "subject": "Can you review?", "body": "Please review by Friday", "ts": time.time()},
         {"id": "b", "src": "email", "from": "Lab list <lab@example.org>", "subject": "Seminar FYI", "body": "FYI", "ts": time.time()}]
    st["queue"] = q
    for m in q:
        mailwatch._note(st, m, "sorting")
    mailwatch.save(st)
    assert {e["id"]: e["state"] for e in mailwatch.record()} == {"n1": "filtered", "a": "sorting", "b": "sorting"}

    class R:
        no_tools = False
        async def run(self, *a):
            return type("Res", (), {"ok": True, "text": '[{"id": "a", "why": "Sam asks for a review by Friday", "reply": true}]'})()
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    monkeypatch.setattr(runners, "make", lambda *a: R())
    monkeypatch.setattr(runners, "cleanup_gate", lambda *a: None)
    core = type("C", (), {"cfg": type("Cfg", (), {"work_root": tmp_path})(), "db": None})()
    found = asyncio.run(mailwatch.triage(core))
    assert [f["id"] for f in found] == ["a"]
    rec = {e["id"]: e for e in mailwatch.record()}
    assert rec["a"]["state"] == "kept" and rec["b"]["state"] == "filtered" and rec["a"]["from"] == "Sam"
    assert "just for their information" in mailwatch.prompt(q)             # FYIs aren't kept


def test_always_tell_me(tmp_path, monkeypatch):
    """A filtered email can be brought back, and from then on mail from that sender skips the filter entirely."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    now = time.time()
    rows = [{"id": "1", "ts": now - 60, "date": "", "from": "Pat Lee <pat@lists.example.org>", "subject": "Dinner Friday?", "read": False}]
    monkeypatch.setattr(mailindex, "_rows", lambda where, args, limit: [r for r in rows if r["ts"] > args[-1] or "ROWID" in where])
    monkeypatch.setattr(mailindex, "read", lambda mid, n: {"body": "Are you free? Unsubscribe", "from": ""})
    monkeypatch.setattr(mailindex, "max_rowid", lambda: 1)
    monkeypatch.setattr(mailwatch, "_collect_texts", lambda st: 0)
    monkeypatch.setattr(mailwatch, "_collect_calls", lambda st: 0)
    mailwatch.collect()
    assert mailwatch.record()[0]["state"] == "filtered" and mailwatch.important() == []
    assert mailwatch.always("1") and [i["id"] for i in mailwatch.important()] == ["1"]
    assert mailwatch.record()[0]["state"] == "kept" and mailwatch.state()["always"] == ["pat@lists.example.org"]
    rows.append({"id": "2", "ts": now, "date": "", "from": "Pat <PAT@lists.example.org>", "subject": "Running late", "read": False})
    assert mailwatch.collect() == 0                                   # straight to you, no AI needed
    assert [i["id"] for i in mailwatch.important()] == ["2", "1"] and mailwatch.state()["fresh"][0]["id"] == "2"
    assert not mailwatch.always("nope")


def test_money_mail_reaches_the_ai():
    row = {"from": "Robinhood <noreply@robinhood.com>", "subject": "Your order has been executed"}
    assert not mailwatch._bulk(row, "Unsubscribe") and "trade filled" in mailwatch.prompt([])


def test_robinhood_mail_is_still_screened(tmp_path, monkeypatch):
    """Every Robinhood email goes to the AI to judge (none skips it), and the AI is told which ones count:
    something that happened in your account, not its marketing, news or monthly statements."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    now = time.time()
    rows = [{"id": "1", "ts": now - 60, "date": "", "from": "Robinhood <noreply@robinhood.com>", "subject": "Your order has been executed", "read": False},
            {"id": "2", "ts": now - 50, "date": "", "from": "Robinhood <hello@robinhood.com>", "subject": "Meet Robinhood Gold", "read": False}]
    monkeypatch.setattr(mailindex, "_rows", lambda where, args, limit: rows)
    bodies = {"1": "Your market order to buy 10 shares was executed.", "2": "Upgrade today. Unsubscribe"}
    monkeypatch.setattr(mailindex, "read", lambda mid, n: {"body": bodies[mid]})
    monkeypatch.setattr(mailindex, "max_rowid", lambda: 2)
    monkeypatch.setattr(mailwatch, "_collect_texts", lambda st: 0)
    monkeypatch.setattr(mailwatch, "_collect_calls", lambda st: 0)
    assert mailwatch.collect() == 2 and mailwatch.important() == [] and not mailwatch.state().get("fresh")
    p = mailwatch.prompt(mailwatch.state()["queue"])
    assert "margin call" in p and "marketing, market news" in p and "monthly statements are NOT kept" in p


def test_today_counter_and_newest_first(tmp_path, monkeypatch):
    import time
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import mailwatch
    st = mailwatch.state()
    now = time.time()
    st["log"] = ([{"id": f"k{i}", "ts": now - 60, "src": "email", "from": f"P{i}", "subject": "hi", "state": "kept"} for i in range(2)]
                 + [{"id": f"f{i}", "ts": now - 60, "src": "email", "from": f"N{i}", "subject": "deal", "state": "filtered"} for i in range(9)]
                 + [{"id": "q1", "ts": now - 30, "src": "email", "from": "Q", "subject": "?", "state": "sorting"}])
    st["queue"] = [{"id": "q1"}]
    st["items"] = [{"id": "old", "from": "A", "ts": now - 3600, "why": ""}, {"id": "new", "from": "B", "ts": now - 60, "why": ""}]
    st["checked"] = now
    mailwatch.save(st)
    t = mailwatch.today_stats()
    assert (t["seen"], t["kept"], t["sorting"], t["filtered"]) == (12, 2, 1, 9) and t["checked"] == now
    assert [i["id"] for i in mailwatch.important()] == ["new", "old"]


def test_today_counts_each_message_once_and_only_today(tmp_path, monkeypatch):
    """A text the Mac looks at again, the same email in two accounts, or yesterday's mail never inflate today."""
    import time
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import mailwatch, messages, switches
    now = max(time.time(), mailwatch._midnight() + 600)  # never "2 minutes ago" landing on yesterday, just after midnight
    rows = [{"id": 7, "ts": now - 120, "handle": "+15550001", "from": "Sam", "known": True, "group": False, "chat": "", "text": "hey"}]
    monkeypatch.setattr(messages, "incoming_since", lambda since, limit=60: rows)
    st = mailwatch.state()
    for _ in range(5):                                  # the same text comes back on every check
        mailwatch._collect_texts(st)
        for q in st["queue"]:
            mailwatch._note(st, q, "kept")
        st["queue"] = []
    st["log"] += [{"id": "a", "ts": now - 50, "src": "email", "addr": "x@y.com", "subject": "Hi", "state": "kept"},
                  {"id": "b", "ts": now - 40, "src": "email", "addr": "x@y.com", "subject": "Hi", "state": "kept"},   # same email, 2nd account
                  {"id": "old", "ts": now - 2 * 86400, "src": "email", "addr": "z@y.com", "subject": "Old", "state": "filtered"}]
    mailwatch.save(st)
    t = mailwatch.today_stats()
    assert t["groups"] == {"mail": 1, "messages": 1, "calls": 0} and t["seen"] == 2
    assert [e["id"] for e in mailwatch.record()] == ["b", "t7"] or [e["id"] for e in mailwatch.record()] == ["a", "t7"]
    assert all(e["ts"] >= mailwatch._midnight() for e in mailwatch.record())      # "Filtered today" is only today


def test_the_same_email_counts_once_even_across_the_hour(tmp_path, monkeypatch):
    """Two copies seconds apart are one email, also when a clock boundary (8:00:00) falls between them."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import mailwatch
    t = mailwatch._midnight() + 20 * 3600            # exactly 8 pm
    st = mailwatch.state()
    st["log"] = [{"id": "a", "ts": t - 5, "src": "email", "addr": "x@y.com", "subject": "Hi", "state": "kept"},
                 {"id": "b", "ts": t + 5, "src": "email", "addr": "x@y.com", "subject": "Hi", "state": "kept"},
                 {"id": "c", "ts": t + 3600, "src": "email", "addr": "x@y.com", "subject": "Hi", "state": "kept"}]
    mailwatch.save(st)
    assert [e["id"] for e in mailwatch._today_log(mailwatch.state())] == ["a", "c"]
