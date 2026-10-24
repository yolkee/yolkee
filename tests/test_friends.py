"""Two Yolkees talking over iMessage: connect, find a time, invite, and nothing unsigned gets through."""
import time
from datetime import datetime, timedelta

import pytest

from yolkee import friends, messages, usage


class Idt:
    def __init__(self, name):
        self.n = name

    def facts(self):
        return [{"text": f"The user's name is {self.n}."}]


@pytest.fixture
def two(tmp_path, monkeypatch):
    homes = {"alice": tmp_path / "a", "bob": tmp_path / "b"}
    for h in homes.values():
        h.mkdir()
    wire = []
    who = {"me": "alice"}
    monkeypatch.setattr(messages, "send", lambda p: wire.append({"from_side": who["me"], "to": p["to"], "text": p["text"]}))
    numbers = {"alice": "+15555550001", "bob": "+15555550002"}
    monkeypatch.setattr(messages, "resolve", lambda to: {"to": numbers["bob" if "bob" in to.lower() else "alice"],
                                                         "name": "Bob" if "bob" in to.lower() else "Alice", "chat": ""})

    def be(side):
        who["me"] = side
        monkeypatch.setenv("YOLKEE_HOME", str(homes[side]))

    def deliver(side):           # what `side` receives: the last message sent by the other side
        m = [w for w in wire if w["from_side"] != side][-1]
        be(side)
        return friends.handle_incoming({"handle": numbers["alice" if m["from_side"] == "alice" else "bob"], "from": "", "text": m["text"]})
    return be, deliver, wire, numbers


def test_connect_plan_invite(two, monkeypatch):
    be, deliver, wire, nums = two
    be("alice")
    friends.invite(Idt("Alice"), "Bob")
    assert wire[-1]["text"].startswith("🥚 Yolkee · Alice wants to connect")
    req = deliver("bob")
    assert req["do"] == "pair_request" and req["name"] == "Alice"
    friends.accept(Idt("Bob"), req)
    got = deliver("alice")
    assert got["do"] == "connected" and got["friend"]["name"] == "Bob"
    assert got["friend"]["code"] == friends.state()["friends"][friends._key(nums["bob"])]["code"]
    # Alice asks when Bob is free; Bob hasn't allowed it, so Bob is asked first
    friends.ask_free(Idt("Alice"), nums["bob"], "2026-10-13", "2026-10-18", "evening", "Dinner")
    a = deliver("bob")
    assert a["do"] == "free_times_ask" and a["req"]["what"] == "Dinner"
    monkeypatch.setattr(friends, "free_slots", lambda *x, **k: [{"start": "2026-10-15T19:00", "end": "2026-10-15T20:30"}])
    friends.reply_free(Idt("Bob"), a["friend"], a["req"])
    b = deliver("alice")
    assert b["do"] == "pick_slot" and b["slots"][0]["start"] == "2026-10-15T19:00"
    friends.send_invite(Idt("Alice"), b["friend"], "Dinner", "2026-10-15T19:00", "2026-10-15T20:30")
    c = deliver("bob")
    assert c["do"] == "invite" and c["invite"]["title"] == "Dinner"
    friends.answer_invite(Idt("Bob"), c["friend"], c["invite"], True)
    d = deliver("alice")
    assert d["do"] == "invite_answer" and d["answer"] == "yes"
    # the same message twice is ignored
    assert deliver("alice") is None


def test_forged_and_unknown_messages_do_nothing(two):
    be, deliver, wire, nums = two
    be("alice")
    friends.invite(Idt("Alice"), "Bob")
    req = deliver("bob")
    friends.accept(Idt("Bob"), req)
    deliver("alice")
    tag = wire[-1]["text"]
    tampered = tag.replace("connected", "CONNECTED")[:-5] + "AAAA›"
    be("alice")
    assert friends.handle_incoming({"handle": nums["bob"], "text": tampered}) is None
    # a stranger's signed invite isn't acted on
    assert friends.handle_incoming({"handle": "+19999999999", "text": friends.seal("invite", {"title": "x", "start": "2026-10-15T19:00"})}) is None
    assert friends.handle_incoming({"handle": nums["bob"], "text": "just a normal text"}) is None


def test_free_slots_only_times():
    base = datetime.now() + timedelta(days=1)
    d = base.date().isoformat()
    busy = [(datetime.fromisoformat(f"{d}T18:00"), datetime.fromisoformat(f"{d}T19:30"))]
    slots = friends.free_slots(d, d, "evening", 90, busy)
    assert slots == [{"start": f"{d}T19:30", "end": f"{d}T21:00"}]
    with pytest.raises(friends.FriendsError):
        friends.free_slots("2026-10-01", "2026-12-01")


def test_usage_meter_learns_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    usage.capture("claude", tmp_path / "tasks" / "briefing", {"type": "result", "usage": {"input_tokens": 1000, "output_tokens": 500,
                  "cache_read_input_tokens": 10000}, "total_cost_usd": 0.02})
    usage.capture("claude", tmp_path / "chats" / "3", {"type": "result", "usage": {"input_tokens": 2000, "output_tokens": 1000}})
    s = usage.summary()["ais"]["claude"]
    assert s["window"] == 1000 + 500 + 1000 + 3000 and not s["limit_known"]
    assert [f["key"] for f in s["features"]] == ["chat", "briefing"]
    usage.hit_limit("claude", "5-hour limit reached ∙ resets 3pm")
    s = usage.summary()["ais"]["claude"]
    assert s["limit"] == 5500 and s["limit_known"] and s["resets_at"]


def _connect(two):
    be, deliver, wire, nums = two
    be("alice")
    friends.invite(Idt("Alice"), "Bob")
    req = deliver("bob")
    friends.accept(Idt("Bob"), req)
    deliver("alice")
    return be, deliver, wire, nums


def test_board_post_reply_close_and_interests(two):
    be, deliver, wire, nums = _connect(two)
    be("alice")
    with pytest.raises(friends.FriendsError):            # nobody can see her posts yet
        friends.make_post(Idt("Alice"), "offer", "IKEA desk")
    friends.set_perm(nums["bob"], "board", True)
    p = friends.make_post(Idt("Alice"), "offer", "IKEA desk", "Pick up this week")
    assert p["sent"] == 1 and "giving away IKEA desk" in wire[-1]["text"]
    got = deliver("bob")
    assert got["do"] == "post" and got["post"]["title"] == "IKEA desk" and got["post"]["name"] == "Alice"
    v = friends.board_view()
    assert v["board"][0]["title"] == "IKEA desk" and not v["board"][0]["mine"]
    friends.reply_post(Idt("Bob"), p["pid"], "I'd love it!")
    r = deliver("alice")
    assert r["do"] == "post_reply" and r["reply"]["text"] == "I'd love it!"
    assert friends.board_view()["board"][0]["replies"][0]["name"] == "Bob"
    friends.close_post(Idt("Alice"), p["pid"])
    deliver("bob")
    assert friends.board_view()["board"][0]["open"] is False
    # interests: shared only with friends allowed to see them; "in common" is the overlap
    be("bob")
    friends.set_interests(Idt("Bob"), ["Climbing", "sushi", "jazz"])
    be("alice")
    friends.set_interests(Idt("Alice"), ["climbing", "Sushi", "chess"])
    be("bob")
    friends.set_perm(nums["alice"], "interests", True)
    friends.send_interests(Idt("Bob"), friends.friend_by_handle(nums["alice"]))
    deliver("alice")
    bob = friends.board_view()["friends"][0]
    assert sorted(t.lower() for t in bob["common"]) == ["climbing", "sushi"]


def test_board_ignores_muted_strangers_and_fakes(two):
    be, deliver, wire, nums = _connect(two)
    be("alice")
    friends.set_perm(nums["bob"], "board", True)
    be("bob")
    friends.mute(nums["alice"], True)
    be("alice")
    friends.make_post(Idt("Alice"), "sell", "Bike", price="$80")
    assert deliver("bob") is None and not friends.board_view()["board"]
    # a reply to a post that isn't ours, or a forged tag, does nothing
    be("bob")
    fake = wire[-1]["text"].replace("Bike", "Car")
    assert friends.handle_incoming({"handle": nums["alice"], "from": "", "text": fake}) is None


def test_pick_a_place_and_gift_hints(two, monkeypatch):
    """Their Yolkee shares tastes (to pick a place) or gift hints, only with their OK (or Always); only what was asked."""
    from yolkee import lifestyle
    be, deliver, wire, nums = two
    be("alice")
    friends.invite(Idt("Alice"), "Bob")
    req = deliver("bob")
    friends.accept(Idt("Bob"), req)
    deliver("alice")
    prefs = {"food": {"cuisines": ["Thai", "Sushi"], "loves": ["spicy noodles"], "avoid": ["olives"], "allergies": ["peanuts"], "diet": ""},
             "shopping": {"interests": ["climbing", "film cameras"], "brands": ["Patagonia"]}}
    monkeypatch.setattr(lifestyle, "state", lambda: {"prefs": prefs})
    be("alice")
    friends.ask_share(Idt("Alice"), nums["bob"], "taste", "Dinner")
    assert "pick a place you'd both like for dinner" in wire[-1]["text"]
    a = deliver("bob")
    assert a["do"] == "share_ask" and a["what"] == "taste" and a["about"] == "Dinner"         # Bob is asked first
    friends.reply_share(Idt("Bob"), a["friend"], a["rid"], "taste")
    g = deliver("alice")
    assert g["do"] == "share_got" and g["data"]["allergies"] == ["peanuts"] and g["data"]["cuisines"] == ["Thai", "Sushi"]
    be("bob")
    friends.set_perm(nums["alice"], "gift_hints", True)                                    # Bob: Always for gift hints
    be("alice")
    friends.ask_share(Idt("Alice"), nums["bob"], "gift")
    a = deliver("bob")
    assert a["do"] == "share_auto" and a["what"] == "gift"
    friends.reply_share(Idt("Bob"), a["friend"], a["rid"], "gift")
    g = deliver("alice")
    assert g["do"] == "share_got" and "climbing" in g["data"]["hints"] and "Patagonia" in g["data"]["hints"]
    # an answer nobody asked for is dropped
    be("bob")
    friends._send(nums["alice"], "x", "gift_hint", {"rid": "nope", "hints": ["a"]})
    assert deliver("alice") is None
