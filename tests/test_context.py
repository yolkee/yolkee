"""Yolkee files things away on this Mac when idle, hands each AI what bears on a request (less to a cloud AI),
suggests what to ask, and gives a cloud AI the town, not the street. Made-up people and data only."""
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from yolkee import context, masks, suggest, switches  # noqa: E402
from yolkee.core import city_of  # noqa: E402

NOW = time.time()


def _world(monkeypatch, tmp_path):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(context, "SOURCES", {
        "mail": lambda: [{"src": "mail", "ref": "mail:1", "ts": NOW - 86400, "title": "Lease renewal", "body": "",
                          "people": "Dana Reyes", "private": 0},
                         {"src": "mail", "ref": "mail:2", "ts": NOW - 3600, "title": "Your flight to Lisbon", "body": "",
                          "people": "Example Air", "private": 0}],
        "texts": lambda: [{"src": "text", "ref": "text:9", "ts": NOW - 7200, "title": "Texts with Dana Reyes",
                           "body": "Can you sign the lease by Friday?", "people": "Dana Reyes", "private": 1}],
        "calendar": lambda: [{"src": "event", "ref": "event:5", "ts": NOW + 2 * 86400, "title": "Lease signing with Dana",
                              "body": "12 Elm St", "people": "Dana Reyes", "private": 0}],
        "notes": lambda: [],
        "people": lambda: [{"src": "person", "ref": "person:d", "ts": 0, "title": "Dana Reyes",
                            "body": "Landlord's agent; prefers texts", "people": "Dana Reyes", "private": 0,
                            "relation": "friend"}]})
    from yolkee import people
    monkeypatch.setattr(people, "state", lambda: {"people": [{"name": "Dana Reyes", "key": "d"}]})


def test_one_index_connects_mail_texts_and_calendar(tmp_path, monkeypatch):
    _world(monkeypatch, tmp_path)
    counts = context.rebuild()
    assert counts["mail"] == 2 and counts["calendar"] == 1
    assert oct(context._file().stat().st_mode)[-3:] == "600"                 # only you can read it
    local = context.pack("Did Dana say when to sign the lease?", "local")
    assert "Lease renewal" in local and "Lease signing with Dana" in local and "sign the lease by Friday" in local
    assert "Dana Reyes (friend): last in touch" in local and "prefers texts" in local     # a picture of the person
    assert "Lisbon" not in local                                             # only what bears on this request
    cloud = context.pack("Did Dana say when to sign the lease?", "cloud")
    assert "Lease renewal" in cloud and "sign the lease by Friday" not in cloud and "prefers texts" not in cloud
    assert context.pack("hi", "cloud") == ""                                 # nothing useful: nothing added


def test_a_cloud_ai_gets_the_pack_through_stand_ins(tmp_path, monkeypatch):
    _world(monkeypatch, tmp_path)
    context.rebuild()
    from yolkee.db import DB
    db = DB(tmp_path / "t.db")
    tid = db.create_task(0, "When do I sign with Dana?", thread_id=db.create_chat())
    monkeypatch.setattr(masks, "_PEOPLE_CACHE", lambda: [("Dana", "Reyes")])
    out = masks.mask(db, tid, context.pack("When do I sign with Dana?", "cloud"))
    assert "Reyes" not in out and "Dana «name-1»" in out and "12 Elm St" not in out and "«address-1»" in out


def test_turning_it_off_deletes_it(tmp_path, monkeypatch):
    _world(monkeypatch, tmp_path)
    context.rebuild()
    assert context.status()["count"] >= 5
    switches.put("context", False)
    assert context.rebuild() == {} and not context._file().exists() and context.pack("Dana lease", "local") == ""


def test_right_now_suggests_what_to_ask(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import apple, mailwatch, money, world
    monkeypatch.setattr(mailwatch, "important", lambda h=48: [
        {"id": "m1", "src": "email", "from": "Dana Reyes <dana@example.org>", "subject": "Lease renewal",
         "why": "Asks you to sign by Friday", "reply": True, "ts": NOW}])
    soon = (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
    switches.put("perm_calendar", True)
    monkeypatch.setattr(apple, "list_events", lambda a, b, q="": [
        {"id": "e1", "title": "Lab sync", "start": soon, "all_day": False, "attendees": ["Sam Lee"]}])
    monkeypatch.setattr(money, "ready", lambda: False)
    monkeypatch.setattr(world, "snapshot", lambda: [])
    got = suggest.now_items()
    assert [g["label"] for g in got] == ["Reply to Dana", "Get Ready for Lab sync"]
    assert "draft a short reply for me to OK" in got[0]["prompt"] and "Asks you to sign" in got[0]["why"]
    suggest.hide("reply:m1")
    assert "Reply to Dana" not in [g["label"] for g in suggest.now_items()]     # tapped or dismissed: gone for a day
    monkeypatch.setattr(mailwatch, "important", lambda h=48: [])
    monkeypatch.setattr(apple, "list_events", lambda a, b, q="": [])
    assert suggest.now_items() == []                       # a quiet day: nothing; the Ask tiles are there for that


def test_a_cloud_ai_gets_the_town_not_the_street():
    assert city_of("Pine Street, Lincoln Library, Springfield, Sangamon County, Illinois, 62701, United States") == \
        "Springfield, Illinois, United States"
    from yolkee.core import NEEDS_LOC
    assert NEEDS_LOC.search("coffee near me") and not NEEDS_LOC.search("reply to Dana")


def test_the_home_screen_shows_right_now():
    import shutil
    import subprocess
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "rightnow.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=90, cwd=here).stdout
    assert "all good" in out, out


def _wei(monkeypatch, tmp_path):
    """One person, four ways in: an email, a number from China, a US number, and texts shown under a nickname."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import people
    book = {"people": [{"id": "B2", "name": "Wei Zhang", "phones": ["+86 198 0000 1234"], "emails": ["wei@example.org"]},
                       {"id": "A1", "name": "Wei Zhang", "phones": ["+1 (617) 555-0100"], "emails": []},
                       {"id": "C3", "name": "Sam Lee", "phones": [], "emails": ["sam@example.org"]}]}
    monkeypatch.setattr(people, "_graph", {"at": time.time(), "v": people.graph(book)})
    monkeypatch.setattr(people, "state", lambda: {"people": []})
    monkeypatch.setattr(context, "SOURCES", {
        "mail": lambda: [{"src": "mail", "ref": "mail:1", "ts": NOW - 86400, "title": "Flights for the reunion", "body": "",
                          "people": "W <wei@example.org>", "private": 0, "handles": ["W <wei@example.org>"]}],
        "texts": lambda: [{"src": "text", "ref": "text:2", "ts": NOW - 7200, "title": "Texts with Little Wei",
                           "body": "Landing at 6", "people": "Little Wei", "private": 1, "handles": ["+8619800001234"]}],
        "calls": lambda: [{"src": "call", "ref": "call:3", "ts": NOW - 600, "title": "Missed call from +16175550100",
                           "body": "", "people": "", "private": 1, "handles": ["+16175550100"]}],
        "calendar": lambda: [{"src": "event", "ref": "event:4", "ts": NOW + 86400, "title": "Reunion dinner", "body": "",
                              "people": "W <wei@example.org>", "private": 0, "handles": ["W <wei@example.org>"]}],
        "notes": lambda: [], "people": lambda: []})


def test_one_person_is_every_email_and_number_on_their_card(tmp_path, monkeypatch):
    _wei(monkeypatch, tmp_path)
    assert context.rebuild()["calls"] == 1
    local = context.person("Wei Zhang", private_ok=True)
    assert local[0].startswith("Wei Zhang: last in touch") and "a call" in local[0]     # the newest: the missed call
    assert any("Reunion dinner" in x for x in local) and any("Flights for the reunion" in x for x in local)
    assert any("Missed call" in x for x in local)                    # a number from another country counts too
    cloud = context.person("Wei Zhang", private_ok=False)
    assert not any("call" in x.lower() and "Missed" in x for x in cloud) and "email" in cloud[0]   # no calls or texts
    assert context.person("Sam Lee") == []                           # nothing with Sam: no picture at all


def test_someone_in_contacts_is_recognized_by_full_name(tmp_path, monkeypatch):
    _wei(monkeypatch, tmp_path)
    context.rebuild()
    local = context.pack("When does Wei Zhang land?", "local")
    assert "Wei Zhang: last in touch" in local and "Landing at 6" in local
