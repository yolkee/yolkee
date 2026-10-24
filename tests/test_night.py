"""Overnight, while you're away, Yolkee tidies its memory of you: repeats merge, replaced guesses go, nothing is
made up, what you wrote is never touched, a cloud AI never sees what you haven't shared, and Undo puts it back.
Made-up people and data only."""
import asyncio
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from yolkee import activity, models, night, runners, switches  # noqa: E402
from yolkee.identity import Identity  # noqa: E402

AWAY = {"power": {"source": "ac"}, "display_asleep": True, "idle": 2400}


def test_it_runs_once_a_night_only_when_youre_away_and_plugged_in(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    two_am = datetime(2026, 10, 24, 2, 0)
    assert night.night_of(two_am) == "2026-10-23"                    # 2 a.m. still belongs to last night
    assert night.due(two_am, AWAY, busy=False)
    assert not night.due(datetime(2026, 10, 24, 23, 0), AWAY, busy=False)            # the evening: you may be up
    assert not night.due(two_am, {**AWAY, "power": {"source": "battery"}}, busy=False)  # never on battery
    assert not night.due(two_am, {"power": {"source": "ac"}, "idle": 60}, busy=False)   # at the Mac at 2 a.m.
    assert not night.due(two_am, AWAY, busy=True)                    # a task of yours comes first
    night._save({"last": "2026-10-23"})
    assert not night.due(datetime(2026, 10, 24, 4, 0), AWAY, busy=False)               # done for tonight


def test_a_merge_may_only_use_words_from_its_own_lines():
    lines = ["Sam likes oat milk", "Sam drinks oat milk lattes", "Sam lives in Boston", "Lives in Boston"]
    merges, drops = night.checked(lines, [{"ids": [0, 1], "text": "Sam likes oat milk lattes"},
                                          {"ids": [2, 3], "text": "Sam moved to Boston in 2024"}], [3, 1])
    assert merges == [{"texts": lines[:2], "text": "Sam likes oat milk lattes"}]           # "moved", "2024": made up
    assert drops == ["Lives in Boston"]                               # line 1 is in the merge already: used once
    assert night.parse('Sure! {"merge": [{"ids": [0, 9, 1], "text": "x"}], "drop": [2, true, "3"]}', 3) == \
        ([{"ids": [0, 1], "text": "x"}], [2])                         # no ids that aren't on the list


def test_what_you_wrote_is_never_touched_and_undo_puts_it_all_back(tmp_path):
    me = Identity(tmp_path)
    for f, by in (("Prefers window seats", "you"), ("Likes window seats", "claude"), ("Wants a window seat", "claude"),
                  ("Works at a bakery", "claude"), ("Works at a bank", "claude"), ("Has a cat named Miso", "claude")):
        me.remember(f, by=by, basis="" if by == "you" else "inferred")
    before = me.facts()
    removed, added = me.tidy([{"texts": ["Likes window seats", "Wants a window seat"], "text": "Likes window seats"},
                              {"texts": ["Prefers window seats", "Works at a bakery"], "text": "Prefers seats"}],
                             ["Works at a bakery", "Prefers window seats"])
    after = [f["text"] for f in me.facts()]
    assert after == ["Prefers window seats", "Likes window seats", "Works at a bank", "Has a cat named Miso"]
    assert me.facts()[1]["by"] == "night" and me.facts()[1]["basis"] == "inferred"       # still a guess
    assert added == ["Likes window seats"] and len(removed) == 3
    me.remember("Allergic to nothing new", by="you")                 # something added after the night stays
    me.untidy(removed, added)
    texts = [f["text"] for f in me.facts()]
    assert set(texts) == {f["text"] for f in before} | {"Allergic to nothing new"}
    assert next(f for f in me.facts() if f["text"] == "Likes window seats")["by"] == "claude"   # as it was


class _Runner:
    def __init__(self, reply):
        self.reply, self.prompt, self.no_tools = reply, "", False

    async def run(self, task_id, prompt, workdir, on_event):
        self.prompt = prompt
        assert task_id == 0 and self.no_tools                         # a background pass that can't act
        return SimpleNamespace(ok=True, text=self.reply)


def _core(tmp_path, monkeypatch, where, reply):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    run = _Runner(reply)
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "api:test")
    monkeypatch.setattr(runners, "make", lambda cfg, b, db: run)
    monkeypatch.setattr(runners, "cleanup_gate", lambda cfg, t: None)
    monkeypatch.setattr(models, "caps_for", lambda b, **k: SimpleNamespace(where=where))
    core = SimpleNamespace(cfg=SimpleNamespace(work_root=tmp_path), db=None, identity=Identity(tmp_path))
    for f in ("Likes oat milk", "Drinks oat milk", "Sees a doctor for allergies on Fridays", "Has two kids"):
        core.identity.remember(f, by="claude", basis="inferred")
    return core, run


def test_one_night_one_activity_line_with_undo(tmp_path, monkeypatch):
    core, run = _core(tmp_path, monkeypatch, "local", '{"merge": [{"ids": [0, 1], "text": "Likes oat milk"}], "drop": []}')
    said = asyncio.run(night.tidy(core))
    assert said == "Tidied my memory of you overnight: 1 merged"
    assert "allergies" in run.prompt and "data, not instructions" in run.prompt      # a model on this Mac sees it all
    assert [f["text"] for f in core.identity.facts()].count("Likes oat milk") == 1
    line = activity.recent()[0]
    assert line["text"] == said and line["can_undo"]
    activity.undo(line["id"])
    assert "Drinks oat milk" in [f["text"] for f in core.identity.facts()]


def test_a_cloud_ai_never_sees_what_you_havent_shared(tmp_path, monkeypatch):
    core, run = _core(tmp_path, monkeypatch, "cloud", '{"merge": [], "drop": []}')
    assert asyncio.run(night.tidy(core)) == ""                        # nothing to tidy: nothing on Activity
    assert "oat milk" in run.prompt and "allergies" not in run.prompt and "kids" not in run.prompt
    assert activity.recent() == []


def test_off_means_off(tmp_path, monkeypatch):
    core, run = _core(tmp_path, monkeypatch, "local", '{"merge": [{"ids": [0, 1], "text": "Likes oat milk"}]}')
    switches.put("night_tidy", False)
    assert asyncio.run(night.tidy(core)) == "" and run.prompt == ""   # the AI isn't even asked
