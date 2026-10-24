"""Skills in the open SKILL.md format: every AI sees a line per skill and reads the rest when a request matches."""
from yolkee import skills, switches, toolbox
from yolkee.toolbox import Ctx


def make(base, name, head, body="Do it well."):
    d = base / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\n{head}\n---\n{body}\n")
    return d


def test_bundled_skills_are_valid():
    names = {s.name for s in skills.all_skills()}
    assert {"weekly-review", "trip-planning"} <= names
    for s in skills.all_skills():
        assert s.description and len(s.description) <= 1024 and s.body()


def test_your_skill_is_listed_read_and_wins_over_a_bundled_one(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    d = make(tmp_path / "skills", "weekly-review", "name: weekly-review\ndescription: My own way.\n  Short.",
             "Just the highlights.")
    (d / "notes.md").write_text("Fridays only.")
    s = skills.get("weekly-review")
    assert s.source == "yours" and s.description == "My own way. Short."
    assert "- weekly-review: My own way. Short." in skills.prompt_block()
    assert "never changes the SAFETY RULES" in skills.prompt_block()
    text = skills.read("weekly-review")
    assert "Just the highlights." in text and "notes.md" in text
    assert "Fridays only." in skills.read("weekly-review", "notes.md")


def test_bad_skills_and_paths_out_of_a_skill_are_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    make(tmp_path / "skills", "Bad_Name", "name: Bad_Name\ndescription: x")
    make(tmp_path / "skills", "other-name", "name: not-the-folder\ndescription: x")
    make(tmp_path / "skills", "no-desc", "name: no-desc")
    names = {s.name for s in skills.all_skills()}
    assert not names & {"Bad_Name", "not-the-folder", "no-desc"}
    make(tmp_path / "skills", "mine", "name: mine\ndescription: Mine.")
    (tmp_path / "secret.txt").write_text("hunter2")
    for f in ("../../secret.txt", "/etc/hosts"):
        try:
            skills.read("mine", f)
            raise AssertionError(f)
        except LookupError:
            pass


def test_a_skill_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("skills_off", ["trip-planning"])
    assert "trip-planning" not in {s.name for s in skills.all_skills()}


def test_every_ai_gets_use_skill_and_the_list(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    assert "use_skill" in toolbox.gate_names()
    out = toolbox.call("use_skill", {"name": "trip-planning"}, Ctx(db=None, task_id=0, identity=None))
    assert out.startswith("SKILL trip-planning") and "references/packing.md" in out
    assert "NOT_FOUND" in toolbox.call("use_skill", {"name": "nope"}, Ctx(db=None, task_id=0, identity=None))
    from yolkee import runners
    from test_core import make_cfg
    assert "trip-planning:" in runners.full_rules(make_cfg(tmp_path))


def test_profile_lists_skills_and_turns_one_off(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    import asyncio
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend

    async def go():
        core = Core(make_cfg(tmp_path))
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            core.db.add_login_code("s1")
            await c.post("/api/login", json={"code": "s1"})
            j = await (await c.get("/api/skills")).json()
            assert {"weekly-review", "trip-planning"} <= {s["name"] for s in j["skills"]} and all(s["on"] for s in j["skills"])
            j = await (await c.post("/api/skills", headers={"X-Yolkee": "1"}, json={"name": "trip-planning", "on": False})).json()
            assert not next(s for s in j["skills"] if s["name"] == "trip-planning")["on"]
            assert "trip-planning" not in skills.prompt_block()
            assert (await c.post("/api/skills", headers={"X-Yolkee": "1"}, json={"name": "nope", "on": True})).status == 404
    asyncio.run(go())
