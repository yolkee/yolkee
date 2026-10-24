"""People: everyone you text, right away (Messages + Contacts, no AI); the AI only when you ask, one person at a time."""
import asyncio
import time
from datetime import date, timedelta

from yolkee import people

NOW = time.time()
BOOK = {"people": [
    {"id": "c1", "name": "Mom", "company": "", "phones": ["+15551234567"], "emails": [], "birthday": "", "photo": True},
    {"id": "c2", "name": "Sam Lee", "company": "Acme", "phones": ["+15550001111"], "emails": ["sam@example.com"], "birthday": "04-02", "photo": False},
    {"id": "c3", "name": "Grandpa", "company": "", "phones": ["+15559998888"], "emails": [], "birthday": "", "photo": False},
    {"id": "c4", "name": "Old Coworker", "company": "", "phones": ["+15553334444"], "emails": [], "birthday": "", "photo": False}],
    "relations": {"mom": "family", "grandpa": "family"}}


def act(h, n, mine, ago_days):
    return {"handle": h, "n": n, "mine": mine, "ts": NOW - ago_days * 86400}


def test_roster_is_who_you_really_text():
    A = [act("+15551234567", 40, 20, 0.1),          # Mom: lots, both ways
         act("+15550001111", 6, 3, 3), act("sam@example.com", 5, 2, 1),     # Sam on two handles: one row
         act("+15553334444", 2, 1, 2),             # in Contacts, texted a little: here
         act("+15557770000", 9, 0, 1),             # they text, you never answer (a business)
         act("+15556660000", 8, 4, 1),             # not in Contacts and not much: skip
         act("+15552220000", 30, 14, 5),           # not in Contacts, no name anywhere: never a bare number
         act("urn:biz:12ab-34cd", 20, 10, 1),      # an ID: never
         act("+15558880000", 30, 14, 6)]           # not in Contacts, but Messages knows the name
    known = {"+15558880000": "Kai Wong", "urn:biz:12ab-34cd": "urn:biz:12ab-34cd"}
    R = people.roster(A, BOOK, lambda h: known.get(h, ""))
    names = [r["name"] for r in R]
    assert names == ["Mom", "Sam Lee", "Old Coworker", "Grandpa"]           # only Contacts (not Kai: not saved); family from your card too
    assert not any(n.startswith(("+", "urn")) or "@" in n for n in names)
    sam = next(r for r in R if r["name"] == "Sam Lee")
    assert sam["n"] == 11 and sam["handle"] == "sam@example.com" and sam["birthday"] == "04-02"   # Sam has a company: still a friend
    assert next(r for r in R if r["name"] == "Mom")["relation"] == "family"


def test_real_names_only():
    assert people.real_name("Mom") and people.real_name("王小明") and people.real_name("Zoë")
    for bad in ("", "  ", "+1 (555) 123-4567", "5551234567", "sam@example.com", "urn:biz:abc", "chat123456", "\u200e", "…", "☺"):
        assert not people.real_name(bad), bad


def test_address_book_a_to_z():
    book = {"people": BOOK["people"] + [{"id": "c9", "name": "+1 555", "phones": ["+15550009999"], "emails": [], "birthday": "", "photo": False},
                                         {"id": "c8", "name": "Zed", "phones": [], "emails": [], "birthday": "", "photo": False},
                                         {"id": "c7", "name": "amy", "phones": ["+15550007777"], "emails": [], "birthday": "", "photo": True}]}
    ab = people.address_book(book, {"c1"})
    assert [r["name"] for r in ab] == ["amy", "Grandpa", "Old Coworker", "Sam Lee"]     # A–Z; no number names, no way to reach

def test_view_overlays_what_you_added(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    soon = (date.today() + timedelta(days=2)).strftime("%m-%d")
    R = people.roster([act("+15551234567", 40, 20, 0.1), act("sam@example.com", 9, 4, 1)], BOOK, lambda h: "")
    monkeypatch.setattr(people, "_roster", lambda fresh=False: R)
    v0 = people.view()
    assert [p["name"] for p in v0["people"]] == ["Mom", "Sam Lee", "Grandpa"]
    people.update(people.key("sam@example.com"), note="Allergic to nuts", birthday=soon)
    people.update(people.key("+15559998888"), hidden=True)
    v = {p["name"]: p for p in people.view()["people"]}
    assert "Grandpa" not in v and v["Sam Lee"]["notes"][0]["text"] == "Allergic to nuts" and v["Sam Lee"]["bday_in"] == 2
    assert v["Mom"]["days"] == 0 and v["Mom"]["contact"] == "c1"
    assert people.update("nobody@x.org", note="x") is None


def test_birthday_reminders(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    today = date.today()
    R = people.roster([act("+15551234567", 40, 20, 0.1), act("sam@example.com", 9, 4, 1)], BOOK, lambda h: "")
    monkeypatch.setattr(people, "_roster", lambda fresh=False: R)
    assert people.view()["remind"] == 7                                    # a week before, to start
    people.update(people.key("sam@example.com"), birthday=(today + timedelta(days=3)).strftime("%m-%d"))
    people.update(people.key("+15551234567"), birthday=today.strftime("%m-%d"))
    assert people.set_remind("nope") == 7 and people.set_remind(3) == 3 and people.view()["remind"] == 3
    got = {x["key"]: x["body"] for x in people.new_birthday_nudges(today)}
    assert got == {people.key("sam@example.com"): "Sam's birthday is in 3 days. Send a text, or find a gift?",
                   people.key("+15551234567"): "It's Mom's birthday today. Send a happy-birthday text?"}
    assert people.new_birthday_nudges(today) == []                         # once each
    people.set_remind(-1)
    st = people.state()
    st["bday_told"] = []
    people.save(st)
    assert people.new_birthday_nudges(today) == []                         # Off: no reminders


def test_catch_up_only_when_asked(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    R = people.roster([act("sam@example.com", 9, 4, 1)], BOOK, lambda h: "")
    monkeypatch.setattr(people, "_roster", lambda fresh=False: R)
    assert people.view()["people"][0]["about"] == []                     # nothing guessed up front
    from yolkee import messages, runners

    class Res:
        ok, text = True, 'Sure! {"about": ["Starting a new job"], "likes": ["sushi", "climbing"], "birthday": "", "gifts": ["Climbing chalk bag"]}'

    class Run:
        no_tools = False

        async def run(self, *a):
            assert "Want sushi Friday?" in a[1]
            return Res()
    monkeypatch.setattr(messages, "read", lambda h, n: {"messages": [{"when": "Mon", "from": "them", "text": "Want sushi Friday?"},
                                                                    {"when": "Mon", "from": "me", "text": "Yes!"}]})
    monkeypatch.setattr(runners, "pick_background", lambda cfg: "claude")
    monkeypatch.setattr(runners, "make", lambda *a: Run())
    monkeypatch.setattr(runners, "cleanup_gate", lambda *a: None)

    class Core:
        db = None

        class cfg:
            work_root = tmp_path
    assert asyncio.run(people.catch_up(Core, people.key("sam@example.com"))) == {"ok": True}
    p = people.view()["people"][0]
    assert p["about"] == ["Starting a new job"] and p["likes"] == ["sushi", "climbing"] and p["caught"]
    assert people.parse_catch("no json") == {}


def test_invite_text_is_plain_and_friendly():
    t = people.invite_text("Jordan", "Sam Lee", "https://github.com/yolkee/yolkee")
    assert t.startswith("Hey Sam!") and t.endswith("https://github.com/yolkee/yolkee") and "‹yk1" not in t
    assert people.invite_text("", "+15550001111", "L").startswith("Hey! ")


def test_invite_by_imessage_only_when_you_tap_send(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee import messages
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    R = people.roster([act("sam@example.com", 9, 4, 1)], BOOK, lambda h: "")
    monkeypatch.setattr(people, "_roster", lambda fresh=False: R)
    sent = []
    monkeypatch.setattr(messages, "send", lambda p: sent.append(p) or "ok")
    H = {"X-Yolkee": "1"}

    async def go():
        core = Core(make_cfg(tmp_path))
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            core.db.add_login_code("pp1")
            await c.post("/api/login", json={"code": "pp1"})
            k = people.key("sam@example.com")
            j = await (await c.post("/api/people/invite", headers=H, json={"key": k})).json()
            assert j["text"].startswith("Hey Sam!") and not sent                          # a preview: nothing sent
            j = await (await c.post("/api/people/invite", headers=H, json={"key": k, "send": True, "text": "Try Yolkee! link"})).json()
            assert j["ok"] and sent == [{"to": "sam@example.com", "name": "Sam Lee", "chat": "", "text": "Try Yolkee! link"}]
            assert (await c.post("/api/people/invite", headers=H, json={"key": "nobody"})).status == 404
            j = await (await c.post("/api/people/invite", headers=H, json={})).json()
            assert j["text"].startswith("Hey! ") and len(sent) == 1                       # just the text, for Messages
            v = await (await c.get("/api/people")).json()
            assert v["people"][0]["name"] == "Sam Lee"
    asyncio.run(go())


def test_same_name_is_one_person_closest_first():
    book = {"people": [
        {"id": "a1", "name": "Mom", "phones": ["+15551234567"], "emails": [], "birthday": "", "photo": False},
        {"id": "a2", "name": "mom ", "phones": ["+15551110000"], "emails": ["mom@x.org"], "birthday": "05-01", "photo": True},
        {"id": "b1", "name": "Sam Lee", "phones": ["+15550001111"], "emails": [], "birthday": "", "photo": False},
        {"id": "c1", "name": "Ann", "phones": ["+15550002222"], "emails": [], "birthday": "", "photo": False},
        {"id": "d1", "name": "Zoe", "phones": ["+15550003333"], "emails": [], "birthday": "", "photo": False}],
        "relations": {"mom": "family"}}
    A = [act("+15551234567", 30, 15, 2), act("+15551110000", 40, 20, 1),        # Mom on both cards' numbers
         act("+15550001111", 200, 100, 200),                                     # lots, but long ago
         act("+15550002222", 50, 25, 3)]
    R = people.roster(A, book, None)
    assert [r["name"] for r in R] == ["Mom", "Sam Lee", "Ann"]                   # by how close, lately counting more
    mom = R[0]
    assert mom["n"] == 70 and mom["phones"] == ["+15551234567", "+15551110000"] and mom["emails"] == ["mom@x.org"]
    assert mom["birthday"] == "05-01" and mom["contact"] == "a2" and mom["relation"] == "family" and set(mom["ids"]) == {"a1", "a2"}
    assert [r["close"] for r in R] == [3, 3, 3]
    ab = people.address_book(book, {i for r in R for i in r["ids"]})
    assert [r["name"] for r in ab] == ["Zoe"]                                     # merged Mom isn't listed twice


def test_found_by_name_and_keep_at_top(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    book = {"people": [{"id": "s1", "name": "Sam Park", "phones": ["+15550004444"], "emails": [], "birthday": "", "photo": False},
                       {"id": "z1", "name": "Jamie Lee", "phones": ["+15550005555"], "emails": [], "birthday": "", "photo": False},
                       {"id": "m1", "name": "Mom", "phones": ["+15551234567"], "emails": [], "birthday": "", "photo": False}],
            "relations": {}}
    A = [act("sam.park@example.com", 300, 150, 1),       # his Apple ID email isn't on his card: Messages knows his name
         act("+15551234567", 20, 10, 1)]
    R = people.roster(A, book, lambda h: {"sam.park@example.com": "Sam Park"}.get(h, ""))
    assert [r["name"] for r in R] == ["Sam Park", "Mom"] and R[0]["n"] == 300
    ab = people.address_book(book, {i for r in R for i in r["ids"]})
    monkeypatch.setattr(people, "_roster", lambda fresh=False: R)
    people._cache["book"] = ab
    people.update(people.key("+15550005555"), pinned=True)          # Jamie: you chat on WeChat, keep her on top anyway
    v = people.view()
    assert [p["name"] for p in v["people"]] == ["Jamie Lee", "Sam Park", "Mom"] and v["people"][0]["pinned"]
    assert "Jamie Lee" not in [p["name"] for p in v["book"]]
    people.update(people.key("+15550005555"), pinned=False)
    assert [p["name"] for p in people.view()["people"]] == ["Sam Park", "Mom"]
    people._cache["book"] = None


def test_us_numbers_only():
    assert people.us_phone("(617) 555-0123") == "+16175550123" == people.us_phone("+1 617 555 0123") == people.us_phone("16175550123")
    for bad in ("+86 138 1234 5678", "+44 20 7946 0958", "0123456789", "12345", "sam@example.com", ""):
        assert people.us_phone(bad) == "", bad
    book = {"people": [{"id": "x1", "name": "Li Wei", "phones": ["+86 138 1234 5678"], "emails": ["li@x.cn"], "birthday": "", "photo": False},
                       {"id": "x2", "name": "Jo Park", "phones": ["+86 139 0000 1111", "617-555-0199"], "emails": [], "birthday": "", "photo": False}],
            "relations": {}}
    ab = people.address_book(book, set())
    assert [(r["name"], r["phones"], r["handle"]) for r in ab] == [("Jo Park", ["+16175550199"], "+16175550199")]   # US numbers only


def test_who_uses_yolkee(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import messages
    R = people.roster([act("+15551234567", 40, 20, 0.1), act("sam@example.com", 9, 4, 1)], BOOK, None)
    monkeypatch.setattr(people, "_roster", lambda fresh=False: R)
    monkeypatch.setattr(messages, "yolkee_handles", lambda: {"+1 (555) 000-1111"})   # Sam's other number sent a Yolkee message
    people._cache["yk_at"] = 0
    v = {p["name"]: p["yolkee"] for p in people.view()["people"]}
    assert v == {"Sam Lee": True, "Mom": False, "Grandpa": False}


def test_one_id_joins_every_email_and_number_from_any_country():
    from yolkee import people
    book = {"people": [{"id": "B2", "name": "Wei Zhang", "phones": ["+86 198 0000 1234"], "emails": ["Wei@Example.org"]},
                       {"id": "A1", "name": "Wei  Zhang", "phones": ["+1 (617) 555-0100"], "emails": []},
                       {"id": "C3", "name": "Sam Lee", "phones": [], "emails": ["sam@example.org"]},
                       {"id": "D4", "name": "+15555550199", "phones": ["+15555550199"], "emails": []}]}
    g = people.graph(book)
    assert g["name"] == {"c:A1": "Wei Zhang", "c:C3": "Sam Lee"}           # same name: one person; a bare number: nobody
    old = dict(people._graph)
    people._graph.update(at=time.time(), v=g)
    try:
        assert people.who("W <wei@example.org>") == people.who("+86 198-0000-1234") == people.who("6175550100") == "c:A1"
        assert people.who("sam@example.org") == "c:C3" and people.who("nobody@example.org") == ""
        assert people.ids_named("wei zhang") == ["c:A1"]
    finally:
        people._graph.clear(); people._graph.update(old)
    cards = {"people": [{**c, "birthday": ""} for c in book["people"]]}
    assert people.merge_book(cards)["people"][0]["phones"] == ["+16175550100"]   # texting and invites: still US numbers only
