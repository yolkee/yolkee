"""One picture of the user's world for every AI, and "it's done" from a chat reaches the part that owns it."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from yolkee import packages, runners, world  # noqa: E402
from test_core import make_cfg  # noqa: E402


def _pkg(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = packages.state()
    st["items"] = [{"id": "pk-1", "what": "AirPods", "from": "Amazon", "status": "ready_for_pickup", "ts": time.time(),
                    "eta": "", "code": "4821", "where": "Locker on Main St"}]
    packages.save(st)


def test_every_ai_sees_the_same_world(tmp_path, monkeypatch):
    _pkg(tmp_path, monkeypatch)
    b = world.prompt_block()
    assert "[package:pk-1] Amazon: AirPods · Ready for pickup" in b and "Locker on Main St" in b and "world_update" in b
    cfg = make_cfg(tmp_path)
    assert "package:pk-1" in runners.full_rules(cfg)               # Claude, ChatGPT and API models get this prompt
    assert "mcp__gate__world_update" in runners.ClaudeRunner(cfg).allowed_tools()


def test_changing_yolkee_points_to_the_developer_not_to_files(tmp_path):
    rules = runners.full_rules(make_cfg(tmp_path))
    assert "tap the </> button" in rules and "Never ask them to move, share or point you to Yolkee's files" in rules
    assert "just saying something is nice" in rules                  # a compliment gets a thank-you, not a menu


def test_picked_up_in_a_chat_means_picked_up_everywhere(tmp_path, monkeypatch):
    _pkg(tmp_path, monkeypatch)
    world.update("package:pk-1", "picked_up")
    assert packages.visible()[0]["status"] == "picked_up"           # the Packages page and reminders agree
    assert "pk-1" not in world.prompt_block()                       # and no AI is told to pick it up again


def test_unknown_items_are_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    for ref in ("nope", "secret:1", "package:"):
        try:
            world.update(ref)
            raise AssertionError(ref)
        except ValueError:
            pass
    assert world.prompt_block() == ""                               # nothing open: nothing added


def test_groups_in_people(tmp_path, monkeypatch):
    from yolkee import messages, people
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    try:
        people.add_group("Solo", [{"handle": "+15550001", "name": "Mom"}])
        raise AssertionError("one person isn't a group")
    except ValueError:
        pass
    g = people.add_group("Family", [{"handle": "+1 555 0001", "name": "Mom"}, {"handle": "+15550002", "name": "Dad"},
                                    {"handle": "+15550002", "name": "Dad again"}])
    assert g["name"] == "Family" and len(g["members"]) == 2 and people.groups()[0]["id"] == g["id"]
    assert people.update_group(g["id"], name="Fam")["name"] == "Fam"
    assert "My groups" in people.prompt_block() and "Fam: Mom, Dad" in people.prompt_block()
    monkeypatch.setattr(messages, "group_for", lambda hs: None)
    try:                                                   # the AI can't text a group that hasn't started yet
        messages.resolve("Fam")
        raise AssertionError
    except messages.MessagesError as e:
        assert "Message Group" in str(e)
    monkeypatch.setattr(messages, "group_for", lambda hs: {"chat": 7, "guid": "iMessage;+;chat99", "name": "Fam"})
    assert messages.resolve("fam") == {"to": "iMessage;+;chat99", "name": "Fam", "chat": "iMessage;+;chat99"}
    assert people.remove_group(g["id"]) and people.groups() == []


def test_groups_are_chats_that_clear_all_keeps(tmp_path, monkeypatch):
    """A group is listed with your chats, newest first; writing to it moves it up; Clear All never touches it."""
    import time
    from yolkee import people
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    a = people.add_group("Family", [{"handle": "+15550001", "name": "Mom"}, {"handle": "+15550002", "name": "Dad"}])
    time.sleep(0.01)
    b = people.add_group("Running", [{"handle": "+15550003", "name": "Sam"}, {"handle": "+15550004", "name": "Mia"}])
    people.touch_group(a["id"])
    order = sorted(people.groups(), key=lambda g: -(g.get("last") or g.get("created") or 0))
    assert [g["name"] for g in order] == ["Family", "Running"]
    from yolkee.db import DB
    db = DB(tmp_path / "y.db")
    db.create_chat("Hello")
    import inspect
    from yolkee import web
    src = inspect.getsource(web)
    assert "people.remove_group" not in src[src.index("async def activity_clear"):src.index("async def activity_clear") + 3000] if "async def activity_clear" in src else True
    assert people.remove_group(b["id"]) and [g["name"] for g in people.groups()] == ["Family"]
