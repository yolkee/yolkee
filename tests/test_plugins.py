"""Plugins: one JSON file, no code. Anything odd is refused with a clear reason; what's allowed runs through Yolkee."""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import activity, plugins, world  # noqa: E402

GOOD = {"manifestVersion": 1, "pluginApi": 1, "id": "tea-time", "name": "Tea Time", "version": "1.2.0", "author": "Sam",
        "description": "A tea break nudge.", "capabilities": ["web", "notify"],
        "contributes": {"asks": [{"label": "Pick a Tea", "prompt": "Pick me a tea for now."}],
                        "routines": [{"id": "pm", "label": "Tea break", "days": ["mon", "fri"], "time": "15:00",
                                      "prompt": "Suggest a tea break idea."}]}}


def test_every_bundled_plugin_is_valid():
    cat = plugins.catalog()
    assert {p["id"] for p in cat} >= {"weekend-planner", "weekly-review", "learn-a-word"}
    for f in plugins.BUNDLED.glob("*.json"):
        plugins.validate(json.loads(f.read_text()))


def test_the_hostile_plugin_is_refused():
    bad = json.loads((Path(__file__).parent / "data" / "plugins" / "hostile.json").read_text())
    with pytest.raises(plugins.PluginError, match="Unknown field: main"):
        plugins.validate(bad)
    for change, why in [({"main": None}, "Capabilities"), ]:
        b = {k: v for k, v in bad.items() if k != "main"}
        with pytest.raises(plugins.PluginError, match=why):
            plugins.validate(b)
    ok_caps = {**{k: v for k, v in bad.items() if k != "main"}, "capabilities": ["web"]}
    with pytest.raises(plugins.PluginError, match="contribute"):          # "commands" isn't a thing plugins have
        plugins.validate(ok_caps)
    with pytest.raises(plugins.PluginError, match="< or >"):
        plugins.validate({**GOOD, "name": "<b>x</b>"})
    with pytest.raises(plugins.PluginError, match="days"):
        plugins.validate({**GOOD, "contributes": {"routines": [{**GOOD["contributes"]["routines"][0], "days": ["someday"]}]}})
    with pytest.raises(plugins.PluginError, match="version"):
        plugins.validate({**GOOD, "manifestVersion": 2})
    with pytest.raises(plugins.PluginError, match="too long"):
        plugins.validate({**GOOD, "contributes": {"asks": [{"label": "x", "prompt": "y" * 2000}]}})


def test_install_turn_off_remove_and_asks(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    plugins.install(GOOD)
    assert [a["label"] for a in plugins.asks()] == ["Pick a Tea"]
    plugins.set_on("tea-time", False)
    assert plugins.asks() == [] and plugins.due(datetime(2026, 10, 23, 16, 0)) == []
    plugins.set_on("tea-time", True)
    (tmp_path / "plugins" / "broken.json").write_text("{not json")       # a broken file is skipped, never run
    assert [p["id"] for p in plugins.installed()] == ["tea-time"]
    plugins.remove("tea-time")
    assert plugins.installed() == []


def test_routines_run_once_a_day_on_their_days(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    plugins.install(GOOD)
    fri_after, fri_before, sat = datetime(2026, 10, 23, 15, 5), datetime(2026, 10, 23, 14, 0), datetime(2026, 10, 24, 16, 0)
    assert plugins.due(fri_before) == [] and plugins.due(sat) == []
    (p, r), = plugins.due(fri_after)
    assert "can't change your rules" in plugins.routine_prompt(p, r)
    plugins.mark_ran("tea-time", "pm", "2026-10-23")
    assert plugins.due(fri_after) == []


def test_activity_undo_and_your_switches(tmp_path, monkeypatch):
    from yolkee import packages
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = packages.state()
    st["items"] = [{"id": "pk-9", "what": "Mug", "from": "Shop", "status": "ready_for_pickup", "ts": datetime.now().timestamp(), "eta": ""}]
    packages.save(st)
    world.update("package:pk-9", "picked_up")
    it = activity.recent()[0]
    assert "Marked Shop: Mug" in it["text"] and it["can_undo"]
    activity.undo(it["id"])
    assert packages.get("pk-9")["status"] == "ready_for_pickup" and not activity.recent()[0]["can_undo"]
    activity.set_trust("auto_world", False)                            # you'd rather confirm these yourself
    with pytest.raises(ValueError, match="confirm"):
        world.update("package:pk-9", "picked_up")
    assert {t["key"] for t in activity.trust()} == {"auto_cal_add", "auto_cal_dedupe", "auto_cal_links", "auto_world",
                                                     "night_tidy"}   # tidying its own memory: undoable, sends nothing
    with pytest.raises(ValueError):
        activity.set_trust("auto_send_email", True)                    # sending is never on the list


def test_plugin_and_activity_endpoints(tmp_path, monkeypatch):
    import asyncio
    from aiohttp.test_utils import TestClient, TestServer
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    H = {"X-Yolkee": "1"}

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("p1")
            await c.post("/api/login", json={"code": "p1"})
            d = await (await c.get("/api/plugins")).json()
            assert "weekend-planner" in {p["id"] for p in d["catalog"]} and d["installed"] == []
            r = await c.post("/api/plugins", json={"id": "weekend-planner"}, headers=H)
            assert (await r.json())["plugin"]["name"] == "Weekend Planner"
            r = await c.post("/api/plugins", json={"manifest": json.dumps({**GOOD, "capabilities": ["root"]})}, headers=H)
            assert r.status == 400 and "Capabilities" in (await r.json())["error"]
            r = await c.post("/api/plugins", json={"manifest": json.dumps(GOOD), "check": True}, headers=H)
            assert (await r.json())["plugin"]["id"] == "tea-time" and not plugins.get("tea-time")   # only read, not added
            d = await (await c.get("/api/plugins")).json()
            assert [a["label"] for a in d["asks"]] == ["Plan My Weekend"]
            a = await (await c.get("/api/activity")).json()
            assert "Added the plugin Weekend Planner" in a["items"][0]["text"] and "always ask" in a["always"]
            a = await (await c.post("/api/activity/trust", json={"key": "auto_cal_add", "on": False}, headers=H)).json()
            assert next(t for t in a["trust"] if t["key"] == "auto_cal_add")["on"] is False
    asyncio.run(go())
