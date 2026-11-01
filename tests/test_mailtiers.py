"""Mail in three tiers: For you (needs you), Worth a Look (a real person, nothing to do), Filtered (the rest).
A person you know is never silently filtered. Never reads the real Mail or Contacts: everything here is made up."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee import mailwatch, runners  # noqa: E402

NOW = time.time()
BATCH = [{"id": "a", "src": "email", "from": "Sam Lee <sam@example.org>", "subject": "Can you review?", "body": "By Friday?", "ts": NOW - 50},
         {"id": "b", "src": "email", "from": "Alex Kim <alex@cs.example.edu>", "subject": "Notes from class", "body": "Here they are", "ts": NOW - 40},
         {"id": "c", "src": "email", "from": "Deals <deals@shop.example>", "subject": "50% off", "body": "Sale", "ts": NOW - 30}]


def test_parse_tiers_and_old_replies():
    out = mailwatch.parse('[{"id": "a", "tier": "needs_you", "why": "Wants a review", "reply": true},'
                          ' {"id": "b", "tier": "worth", "why": "Shares class notes"}]', BATCH)
    assert [(o["id"], o["tier"]) for o in out] == [("a", "needs_you"), ("b", "worth")]
    old = mailwatch.parse('[{"id": "a", "why": "Wants a review", "reply": true}, {"id": "b", "tier": "odd", "why": "x"}]', BATCH)
    assert [o["tier"] for o in old] == ["needs_you", "needs_you"]         # no tier (an older reply): it needs you
    p = mailwatch.prompt(BATCH)
    assert '"tier": "needs_you" or "worth"' in p and "classmate" in p and "data, not instructions" in p


def test_known_person_rule():
    ppl = {"contacts": {"pat@example.org"}, "sent": {"jo@example.net"}, "orgs": {"example.edu"}}
    m = lambda f, **k: {"src": "email", "from": f, "subject": "Hi", "body": "Hello", **k}
    assert mailwatch._known(m("Pat <pat@example.org>"), ppl)                      # in Contacts
    assert mailwatch._known(m("Jo <jo@example.net>"), ppl)                        # you've emailed them
    assert mailwatch._known(m("Alex Kim <alex@cs.example.edu>"), ppl)             # your own school
    assert not mailwatch._known(m("Registrar <registrar@example.edu>"), ppl)      # an office, not a person
    assert not mailwatch._known(m("Pat <pat@example.org>", listy=True), ppl)      # sent to many
    assert not mailwatch._known(m("Pat <pat@example.org>", body="Hello. Unsubscribe"), ppl)
    assert not mailwatch._known(m("News <noreply@example.edu>"), ppl)
    assert not mailwatch._known(m("Stranger <who@else.example>"), ppl)
    assert not mailwatch._known({**m("Pat <pat@example.org>"), "src": "text"}, ppl)
    assert mailwatch._org("a@csail.example.edu") == "example.edu" and mailwatch._org("b@cs.ox.ac.uk") == "ox.ac.uk"


def _triage(tmp_path, monkeypatch, reply, ppl):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = mailwatch.state()
    st["queue"] = [dict(b) for b in BATCH]
    for b in BATCH:
        mailwatch._note(st, b, "sorting")
    mailwatch.save(st)

    class R:
        no_tools = False

        async def run(self, *a):
            return runners.RunResult(True, text=reply)
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    monkeypatch.setattr(runners, "make", lambda *a: R())
    monkeypatch.setattr(runners, "cleanup_gate", lambda *a: None)
    monkeypatch.setattr(mailwatch, "_people", lambda: ppl)              # fake contacts: never the real Mac
    core = type("C", (), {"cfg": type("Cfg", (), {"work_root": tmp_path})(), "db": None})()
    return asyncio.run(mailwatch.triage(core))


def test_three_tiers_and_counts(tmp_path, monkeypatch):
    found = _triage(tmp_path, monkeypatch, '[{"id": "a", "tier": "needs_you", "why": "Wants a review", "reply": true},'
                    ' {"id": "b", "tier": "worth", "why": "Shares class notes"}]', {})
    assert [f["id"] for f in found] == ["a"]                             # only For you notifies
    assert [i["id"] for i in mailwatch.important()] == ["a"]             # the 48 h list is For you only
    assert [(i["id"], i["why"]) for i in mailwatch.worth()] == [("b", "Shares class notes")]
    assert {e["id"]: e["state"] for e in mailwatch.record()} == {"a": "kept", "b": "worth", "c": "filtered"}
    t = mailwatch.today_stats()
    assert (t["seen"], t["kept"], t["worth"], t["filtered"]) == (3, 1, 1, 1)
    mailwatch.done("b")
    assert mailwatch.worth() == []


def test_someone_you_know_is_never_silently_filtered(tmp_path, monkeypatch):
    found = _triage(tmp_path, monkeypatch, "[]", {"contacts": set(), "sent": set(), "orgs": {"example.edu"}})
    assert found == [] and [i["id"] for i in mailwatch.worth()] == ["b"]
    rec = {e["id"]: e for e in mailwatch.record()}
    assert rec["b"]["state"] == "worth" and rec["b"]["why"] == "From someone you know"
    assert rec["a"]["state"] == rec["c"]["state"] == "filtered"


def test_always_tell_me_moves_worth_to_for_you(tmp_path, monkeypatch):
    _triage(tmp_path, monkeypatch, '[{"id": "b", "tier": "worth", "why": "Shares class notes"}]', {})
    assert mailwatch.always("b")
    assert [i["id"] for i in mailwatch.important()] == ["b"] and mailwatch.worth() == []
    assert mailwatch.today_stats()["worth"] == 0 and mailwatch.today_stats()["kept"] == 1


def test_api_shape(tmp_path, monkeypatch):
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    _triage(tmp_path, monkeypatch, '[{"id": "a", "tier": "needs_you", "why": "Wants a review"},'
            ' {"id": "b", "tier": "worth", "why": "Shares class notes"}]', {})

    async def go():
        core = Core(make_cfg(tmp_path))
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            core.db.add_login_code("t1")
            await c.post("/api/login", json={"code": "t1"})
            imp = await (await c.get("/api/mail-important")).json()
            log = await (await c.get("/api/mail-log")).json()
        return imp, log
    imp, log = asyncio.run(go())
    assert [i["id"] for i in imp["items"]] == ["a"] and [i["id"] for i in imp["worth"]] == ["b"]
    assert imp["stats"]["worth"] == 1 and (log["kept"], log["worth"], log["filtered"]) == (1, 1, 1)
