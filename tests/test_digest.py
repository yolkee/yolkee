"""About you (digest.py): one summary rewritten nightly, not a growing list."""
import asyncio
from types import SimpleNamespace

from yolkee import digest, learn


def test_clean_keeps_only_known_sections_short_and_safe():
    md = digest.clean("## Who you are\n- A grad student in Boston\n- Call me at 617 555 1234\n## Random\n- nope\n"
                      "## People\n" + "".join(f"- p{i}\n" for i in range(10)))
    assert "## Who you are" in md and "grad student" in md and "617" not in md and "Random" not in md
    assert md.count("- p") == digest.PER_SECTION


class Ident:
    def __init__(self, facts):
        self._f = facts

    def facts(self):
        return self._f

    def profile_block(self, where="cloud"):
        return "Name: Sam\n"

    def _export_quietly(self):
        pass


def test_private_and_unchecked_notes_stay_out(monkeypatch):
    monkeypatch.setattr(learn, "notes", lambda: "## Interests\n- Seems to like climbing\n")
    core = SimpleNamespace(identity=Ident([
        {"text": "Prefers aisle seats", "date": "2026-10-01", "basis": "user_said", "cat": "", "confirmed": True},
        {"text": "Takes blood pressure pills", "date": "", "basis": "user_said", "cat": "health", "confirmed": True},
        {"text": "Works at a page that said so", "date": "", "basis": "pending", "cat": "", "confirmed": False}]))
    data = digest.inputs(core)
    assert "aisle" in data and "climbing" in data and "blood pressure" not in data and "page that said" not in data


def test_written_nightly_and_handed_to_the_ai(monkeypatch, tmp_path):
    monkeypatch.setattr(learn, "home", lambda: tmp_path)
    monkeypatch.setattr(learn, "notes", lambda: "")
    from yolkee import runners

    class R:
        no_tools = False

        async def run(self, tid, prompt, work, cb):
            assert "Simplified Chinese" not in prompt and "newer one wins" in prompt
            return SimpleNamespace(ok=True, text="## Who you are\n- A grad student\n## Preferences\n- Aisle seats\n")
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    monkeypatch.setattr(runners, "make", lambda cfg, b, db: R())
    monkeypatch.setattr(runners, "cleanup_gate", lambda cfg, t: None)
    core = SimpleNamespace(identity=Ident([{"text": "Aisle seats", "date": "", "basis": "user_said", "cat": ""}]),
                           cfg=SimpleNamespace(work_root=tmp_path), db=None)
    assert asyncio.run(digest.run(core))
    v = digest.view()
    assert [s["title"] for s in v["sections"]] == ["Who you are", "Preferences"] and v["updated"]
    assert digest.prompt_block().startswith("WHO THEY ARE") and "Aisle seats" in digest.prompt_block()


def test_headings_in_another_shape_still_count():
    md = "### **Work & Study**\n- Runs a lab\n\n**Notes**\n# Overview\n- dropped\n## People:\n- Has a sister"
    out = digest.clean(md)
    assert "## Work & study\n- Runs a lab" in out and "## People\n- Has a sister" in out and "dropped" not in out
