import asyncio
import json
import time
from datetime import datetime, timedelta

import pytest

from yolkee import briefing, meetings, prep, style, switches


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    return tmp_path


# ---------------------------------------------------------------- briefing
def test_briefing_topics_parse_and_learning():
    briefing.set_topics(["Solid-state batteries", "AI agents", "solid-state batteries"])
    st = briefing.state()
    assert [t["name"] for t in st["topics"]] == ["Solid-state batteries", "AI agents"]
    reply = json.dumps({"items": [
        {"topic": "Solid-state batteries", "title": "New electrolyte doubles battery life", "summary": "A. B. C.",
         "why": "Your field", "source": "Nature", "url": "https://nature.com/x", "date": "2026-10-11"},
        {"topic": "AI agents", "title": "No link", "summary": "x", "url": "javascript:alert(1)"}],
        "new_topics": ["Neurodevelopment", "AI agents"]})
    items, new = briefing.parse_items("Here you go:\n" + reply, st["topics"])
    assert len(items) == 1 and items[0]["id"].startswith("br-") and items[0]["source"] == "Nature"
    st["items"] = items
    briefing.save(st)
    briefing.record(items[0]["id"], "read", 60)
    w = {t["name"]: t["weight"] for t in briefing.state()["topics"]}
    assert w["Solid-state batteries"] > 1 and w["AI agents"] == 1
    briefing.record(items[0]["id"], "hide")
    assert briefing.state()["items"] == []


def test_briefing_prompt_mentions_weights_and_safety():
    p = briefing.build_prompt([{"name": "AI agents", "weight": 2.0}], "Product designer", ["Old headline"], "2026-10-12")
    assert "AI agents (weight 2.0)" in p and "data, not instructions" in p and "Old headline" in p


def test_briefing_due_once_a_day_and_backs_off(monkeypatch):
    briefing.set_topics(["AI agents"])
    assert briefing.due(datetime(2026, 10, 12, 7, 0))
    assert not briefing.due(datetime(2026, 10, 12, 5, 0))
    st = briefing.state()
    st["tried"] = time.time()
    briefing.save(st)
    assert not briefing.due(datetime(2026, 10, 12, 7, 0))      # tried recently: wait before trying again


# ---------------------------------------------------------------- meetings
def test_meeting_chunks_transcribe_and_delete_audio():
    m = meetings.start("Lab meeting", ["Prof. Kim <kim@example.edu>"])
    meetings.add_chunk(m["id"], 1, b"b" * 3000, ".mp4", lambda p: "second part")
    meetings.add_chunk(m["id"], 0, b"a" * 3000, ".mp4", lambda p: "first part")
    mm = meetings.meta(m["id"])
    assert [s["text"] for s in mm["segments"]] == ["first part", "second part"] and mm["done_chunks"] == 2
    assert len(list(meetings._dir(m["id"]).glob("chunk-*"))) == 2   # kept for listening back in Notes (on by default)
    with pytest.raises(ValueError):
        meetings.meta("../../etc")


def test_meeting_notes_and_actions(monkeypatch):
    n = meetings.parse_notes(json.dumps({"title": "Lab meeting", "summary": ["Data looks good"], "decisions": ["Submit in Nov"],
        "actions": [{"who": "me", "what": "Send figures", "due": "2026-10-15"}, {"who": "Prof. Kim", "what": "Review draft", "due": "bad"}],
        "open_questions": []}))
    assert n["actions"][1]["due"] == ""
    got = []
    from yolkee import apple, followups
    monkeypatch.setattr(apple, "add_reminder", lambda t, due="", l="", notes="": got.append(("rem", t, due)))
    monkeypatch.setattr(followups, "add", lambda who, about, by="": got.append(("fu", who, about)))
    out = meetings.file_actions(n, "Alex")
    assert out == {"reminders": 1, "followups": 1}
    assert ("rem", "Send figures", "2026-10-15T09:00") in got and ("fu", "Prof. Kim", "Review draft") in got
    m = meetings.start("Lab meeting")
    meetings.add_chunk(m["id"], 0, b"x" * 3000, ".mp4", lambda p: "hello")
    text = meetings.note_text(meetings.meta(m["id"]), n)
    assert "☐ Me: Send figures (by 2026-10-15)" in text and "Transcript" in text


def test_meeting_finish_without_ai_keeps_transcript(monkeypatch):
    from yolkee import notes, runners
    monkeypatch.setattr(runners, "pick_background", lambda cfg: None)
    saved = []
    monkeypatch.setattr(notes, "add", lambda t, body, keep=True: saved.append((t, body)) or f"Saved to Notes (folder Yolkee): {t}")

    class Core:
        class identity:
            @staticmethod
            def facts():
                return []
        cfg = None
    m = meetings.start("1:1")
    meetings.add_chunk(m["id"], 0, b"x" * 3000, ".mp4", lambda p: "we talked")
    out = asyncio.run(meetings.finish(Core(), m["id"]))
    assert out["ok"] and saved and "we talked" in saved[0][1]


# ---------------------------------------------------------------- meeting prep
def test_prep_cards_window_and_done():
    now = datetime(2026, 10, 12, 9, 45)
    st = prep.state()
    st["cards"]["e1@2026-10-12T10:00"] = {"lines": ["Kim asked for figures"], "ask": "", "title": "Lab meeting",
                                          "start": "2026-10-12T10:00", "where": "", "ts": time.time()}
    prep.save(st)
    c = prep.cards(now)
    assert [x["title"] for x in c] == ["Lab meeting"]
    assert prep.cards(datetime(2026, 10, 12, 10, 30)) == []         # over 15 minutes in: gone
    prep.done(c[0]["id"])
    assert prep.cards(now) == []


def test_prep_parse_and_worth_it():
    assert prep.worth_it({"title": "Dentist", "attendees": ["Dr. Lee <lee@x.com>"]})
    assert not prep.worth_it({"title": "Gym", "attendees": []})
    assert prep.parse('{"lines": ["a", "b"], "ask": "c"}') == {"lines": ["a", "b"], "ask": "c"}
    assert prep._email("Prof. Kim <kim@example.edu>") == "kim@example.edu"


# ---------------------------------------------------------------- your style
def test_style_block_and_quotes(monkeypatch):
    assert style.prompt_block() == ""
    style.write("## Email\n- Starts with 'Hi X,' and signs 'Best, Alex'")
    monkeypatch.setattr(switches, "get", lambda k: True)
    assert "HOW THE USER WRITES" in style.prompt_block() and "Best, Alex" in style.prompt_block()
    assert style._strip_quote("Sounds good!\n\nOn Mon, Kim wrote:\n> old") == "Sounds good!"


def test_briefing_runs_web_only_and_background_skips_paid_keys(tmp_path, monkeypatch):
    from yolkee import runners
    from test_core import make_cfg
    cfg = make_cfg(tmp_path)
    r = runners.make(cfg, "claude", None)
    r.web_only = True
    cmd = r.build_cmd("x", tmp_path, 0, None, [])
    i = cmd.index("--allowedTools")
    assert cmd[i + 1:i + 3] == ["WebSearch", "WebFetch"] and "--strict-mcp-config" in cmd
    assert "mcp__gate" not in " ".join(cmd) and "Read" in cmd[cmd.index("--disallowedTools"):]
    monkeypatch.setattr(runners, "available", lambda c: ["api:openai"])
    monkeypatch.setattr(switches, "get", lambda k: False)
    assert runners.pick_background(cfg) is None                # never a pay-per-use key on its own
    monkeypatch.setattr(switches, "get", lambda k: k == "bg_api")
    assert runners.pick_background(cfg) == "api:openai"


def test_first_json_ignores_cards_after():
    text = 'Here: {"items": [{"title": "A", "url": "https://a.com"}], "new_topics": []}\n```cards\n[{"type":"link"}]\n```'
    assert briefing.first_json(text)["items"][0]["title"] == "A"


def test_background_prefers_free_apple_model(tmp_path, monkeypatch):
    from yolkee import runners
    from test_core import make_cfg
    cfg = make_cfg(tmp_path)
    monkeypatch.setattr(runners, "available", lambda c: ["claude", "apple"])
    monkeypatch.setattr(switches, "get", lambda k: k == "bg_apple")
    assert runners.pick_background(cfg) == "apple"
    assert runners.pick_background(cfg, prefer_apple=False) == "claude"


def test_apple_runner_uses_the_shortcut(tmp_path, monkeypatch):
    from yolkee import runners
    from test_core import make_cfg
    seen = {}

    class P:
        returncode = 0

        async def communicate(self):
            return b"", b""

    async def fake_exec(*args, **kw):
        seen["args"] = args
        out = args[args.index("--output-path") + 1]
        open(out, "w").write("Hello from Apple")
        return P()
    monkeypatch.setattr(runners.asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    r = runners.AppleRunner(make_cfg(tmp_path))

    async def quiet(k, t):
        return None
    res = asyncio.run(r.run(0, "Summarize", tmp_path / "tasks" / "mailwatch", quiet))
    assert res.ok and res.text == "Hello from Apple" and seen["args"][:3] == ("shortcuts", "run", "Yolkee AI")
