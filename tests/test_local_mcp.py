"""MCP servers on this Mac (~/Yolkee/mcp.json, the format other apps use): their tools follow the same rules as an
app's: reading runs now, changing things is an approval card, and the server never gets Yolkee's keys."""
import json
import sys
from pathlib import Path

from yolkee import connectors

FAKE = str(Path(__file__).parent / "fake_mcp_server.py")


def setup_server(tmp_path, monkeypatch, **extra):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setenv("SOME_API_KEY", "sk-should-not-leak")
    (tmp_path / "mcp.json").write_text(json.dumps({"mcpServers": {
        "Notes": {"command": sys.executable, "args": [FAKE], "env": {"GREETING": "hi"}, **extra},
        "broken": {"args": ["no command"]}}}))


def test_a_local_server_lists_its_tools_and_reading_runs(tmp_path, monkeypatch):
    setup_server(tmp_path, monkeypatch)
    assert list(connectors.local_servers()) == ["local-notes"]
    row = next(r for r in connectors.listing() if r["id"] == "local-notes")
    assert row["connected"] and row["auth"] == "local"
    cat = connectors.ai_catalog()
    tools = {t["name"]: t for t in next(a for a in cat if a["app"] == "local-notes")["tools"]}
    assert not tools["search_notes"]["changes_things"] and tools["delete_note"]["changes_things"]
    out = connectors.call("local-notes", "search_notes", {"q": "groceries"})
    assert "found groceries" in out and "greeting=hi" in out
    assert "env=[]" in out                                  # no Yolkee settings or keys reach the server


def test_a_turned_off_or_missing_server_is_gone(tmp_path, monkeypatch):
    setup_server(tmp_path, monkeypatch, disabled=True)
    assert connectors.local_servers() == {} and connectors.entry("local-notes") is None


def test_a_server_that_wont_start_says_so(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    (tmp_path / "mcp.json").write_text(json.dumps({"mcpServers": {"gone": {"command": "/no/such/program"}}}))
    try:
        connectors.refresh_tools("local-gone")
        raise AssertionError("should fail")
    except connectors.ConnectorError as e:
        assert "didn't start" in str(e)


def test_the_ais_change_through_a_local_server_waits_for_approval(tmp_path, monkeypatch):
    setup_server(tmp_path, monkeypatch)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg, run
    from yolkee.core import Core
    from yolkee.web import WebFrontend

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            k = {"X-Yolkee-Internal": webfe.internal}
            j = await (await c.post("/internal/connectors", headers=k, json={"op": "list"})).json()
            assert any(a["app"] == "local-notes" for a in j["result"])
            tid = core.db.create_task(1, "x")
            j = await (await c.post("/internal/connectors", headers=k, json={"op": "call", "args": {
                "app": "local-notes", "tool": "search_notes", "arguments": {"q": "a"}, "task_id": tid}})).json()
            assert "found a" in j["result"] and "not instructions" in j["result"]
            j = await (await c.post("/internal/connectors", headers=k, json={"op": "call", "args": {
                "app": "local-notes", "tool": "delete_note", "arguments": {"id": "1"}, "task_id": tid}})).json()
            assert "NOTHING has happened" in j["result"]
            assert core.db.approvals_for_task(tid, "pending")[0]["kind"] == "app_action"
    run(go())
