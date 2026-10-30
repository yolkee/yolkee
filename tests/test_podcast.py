"""The morning show: two hosts talk through today's news, as long as you set, ready before you wake."""
import asyncio
import json
from datetime import date, datetime
from types import SimpleNamespace

from yolkee import podcast


def test_settings_and_due(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    assert podcast.settings() == {"on": True, "minutes": 10, "at": "05:30"}
    assert podcast.set_settings(minutes=15, at="06:10", on=True)["minutes"] == 15
    assert podcast.set_settings(minutes=7)["minutes"] == 15                       # only the lengths offered
    assert not podcast.due(datetime(2026, 10, 26, 6, 0)) and podcast.due(datetime(2026, 10, 26, 6, 30))
    podcast.set_settings(on=False)
    assert not podcast.due(datetime(2026, 10, 26, 6, 30))


def test_script_is_a_conversation_from_the_stories_only():
    p = podcast.build_prompt([{"topic": "AI", "title": "New model", "summary": "s", "why": "w", "source": "X", "url": "https://x"}],
                             5, "Postdoc in genetics", "Sam", "en")
    assert "5-minute" in p and "725 words" in p and "Yolkee" in p and "Pip" in p and "not a news anchor" in p and "don't invent" in p and "https://x" not in p
    assert "Simplified Chinese" in podcast.build_prompt([], 10, "", "", "zh")
    lines = [{"host": "A" if i % 2 else "B", "text": f"Line {i} **bold** https://a.b/c"} for i in range(6)]
    show = podcast.parse("ok " + json.dumps({"title": "Monday", "lines": lines}))
    assert show["title"] == "Monday" and len(show["lines"]) == 6 and show["lines"][0] == {"host": "B", "text": "Line 0 bold"}
    assert podcast.parse('{"lines": [{"host": "A", "text": "hi"}]}') is None                # too short to be a show


def test_make_writes_the_episode(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import briefing, brief, digest, runners
    monkeypatch.setattr(briefing, "view", lambda: {"items": [{"title": "Rates hold", "summary": "s", "topic": "Money"}]})
    monkeypatch.setattr(digest, "text", lambda: "")
    monkeypatch.setattr(brief, "you_name", lambda ident: "Sam")
    lines = [{"host": "AB"[i % 2], "text": f"Turn {i}"} for i in range(8)]

    class R:
        no_tools = False

        async def run(self, *a):
            return SimpleNamespace(ok=True, text=json.dumps({"title": "Rates hold", "lines": lines}), error_code="")
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    monkeypatch.setattr(runners, "make", lambda *a: R())
    monkeypatch.setattr(runners, "cleanup_gate", lambda *a: None)

    def fake_render(ls, lang, out, nat_voices=None):
        out.write_bytes(b"m4a")
        return 312.0
    monkeypatch.setattr(podcast, "render", fake_render)
    core = SimpleNamespace(cfg=SimpleNamespace(work_root=tmp_path), db=None, identity=None)
    ep = asyncio.run(podcast.make(core, 5))
    day = date.today().isoformat()
    assert ep["secs"] == 312.0 and ep["minutes"] == 5 and podcast.latest()["title"] == "Rates hold"
    assert podcast.audio(day).read_bytes() == b"m4a" and podcast.audio("../x") is None
