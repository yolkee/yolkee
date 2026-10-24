"""Small guards: paid logins stop, private reads narrow links, chat boxes never get Enter, risky apps ask first."""
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from yolkee import browser, connectors, devmode, runners  # noqa: E402
from test_core import make_cfg  # noqa: E402


def test_claude_with_an_api_key_stops_before_it_costs_anything(tmp_path):
    r = runners.ClaudeRunner(make_cfg(tmp_path))
    res = runners.RunResult(True)

    async def on_event(*a):
        pass

    async def go():
        return await r.handle({"type": "system", "subtype": "init", "apiKeySource": "ANTHROPIC_API_KEY"}, res, on_event)
    assert asyncio.run(go()) is True and res.ok is False and res.error_code == "API_KEY_LOGIN"
    ok = runners.RunResult(True)

    async def go2():
        return await r.handle({"type": "system", "subtype": "init", "apiKeySource": "none", "model": "x"}, ok, on_event)
    assert asyncio.run(go2()) is False and ok.error_code is None


def test_the_ais_own_file_tools_narrow_links_too(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path)
    r = runners.ClaudeRunner(cfg)
    r.task_id = 12
    env = runners.gate_env(cfg, 12)
    flag = Path(env["YOLKEE_TAINT_FILE"])
    assert not flag.exists()

    async def on_event(*a):
        pass
    ev = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "WebSearch", "input": {}}]}}
    asyncio.run(r.handle(ev, runners.RunResult(True), on_event))
    assert not flag.exists()                                        # a web search reads nothing of yours
    ev["message"]["content"][0]["name"] = "Read"
    asyncio.run(r.handle(ev, runners.RunResult(True), on_event))
    assert flag.exists()
    from yolkee import gate_mcp
    monkeypatch.setenv("YOLKEE_TAINT_FILE", str(flag))
    monkeypatch.setitem(gate_mcp.TAINT, "on", False)
    assert gate_mcp._tainted()
    runners.cleanup_gate(cfg, 12)
    assert flag.exists()                                            # kept, so a follow-up in the chat stays careful


def test_claude_never_loads_settings_from_the_folder_it_works_in(tmp_path):
    r = runners.ClaudeRunner(make_cfg(tmp_path))
    deny = r.disallowed_tools()
    assert "Write(./.claude/**)" in deny and "Edit(./.claude/**)" in deny


def test_photo_edits_stay_in_the_task_folder(tmp_path):
    cfg = make_cfg(tmp_path)
    tool = runners.photo_tool(cfg)
    text = Path(tool).read_text()
    assert "/*|~*|*..*" in text and "exec /usr/bin/sips" in text and os.access(tool, os.X_OK)
    allowed = runners.ClaudeRunner(cfg).allowed_tools()
    assert f"Bash({tool}:*)" in allowed and "Bash(sips:*)" not in allowed


def test_apps_ask_first_unless_the_name_only_reads():
    r = connectors._is_read
    assert r({"name": "search"}) and r({"name": "list_pages"}) and r({"name": "getPage"})
    assert not r({"name": "get_and_delete"}) and not r({"name": "getOrCreateUser"}) and not r({"name": "listing"})
    assert not r({"name": "delete_page", "annotations": {"readOnlyHint": True}})      # the app's hint can't loosen it
    assert not r({"name": "get_page", "annotations": {"readOnlyHint": False}})


def test_more_send_delete_and_money_buttons_are_caught():
    for b in ("Remove", "Move to Trash", "Unsubscribe", "Yes, delete", "Cancel subscription", "Press enter to send"):
        assert browser.SENDS.search(b), b
    assert browser.CART_OK.search("Remove from cart")
    for b in ("Request UberX", "Place bid", "Rent", "Upgrade now"):
        assert browser.PURCHASE.search(b), b
    assert "isContentEditable" in browser.CHATBOX and "aria-modal" in browser.CONFIRM_DIALOG


def test_safety_code_never_installs_by_itself():
    for f in ("yolkee/devmode.py", "yolkee/runners.py", "yolkee/gate_mcp.py", "yolkee/browser.py", "yolkee/web.py",
              "yolkee/chrome_ext/background.js", "tests/test_x.py", "requirements.txt"):
        assert devmode.AUTO_NO.search(f), f
    assert not devmode.AUTO_NO.search("yolkee/goals.py") and not devmode.AUTO_NO.search("yolkee/static/index.html")
    for f in ("yolkee/db.py", "yolkee/messages.py", "yolkee/files_ops.py", "yolkee/screen.py", "yolkee/static/sw.js",
              "yolkee/api/accounts.py", "yolkee/api/common.py", "yolkee/titles.py", "yolkee/static/page/chat.js"):
        assert not devmode.AUTO_OK.search(f), f                           # only looks and docs install by themselves
    assert devmode.AUTO_OK.search("yolkee/static/page/style.css") and devmode.AUTO_OK.search("docs/DESIGN.md")
    assert devmode.UI_RISKY.search("api('/api/vault/item')") and devmode.UI_RISKY.search("x = eval(s)")
    assert not devmode.UI_RISKY.search("api('/api/goals')")                # the page's ordinary parts aren't


def test_deep_gitattributes_are_found(tmp_path):
    d = tmp_path / "a" / "b" / "c"
    d.mkdir(parents=True)
    assert not devmode._odd_attributes(tmp_path)
    (d / ".gitattributes").write_text("*.py filter=evil\n")
    assert devmode._odd_attributes(tmp_path)


def test_a_locked_siri_ask_never_runs_on_codex(tmp_path):
    r = runners.CodexRunner(make_cfg(tmp_path))
    r.web_only = r.locked = True

    async def on_event(*a):
        pass
    res = asyncio.run(r.run(5, "what's in my mail", tmp_path / "w", on_event))
    assert res.ok is False and res.error_code == "SIRI_LOCKED"


def test_a_paid_key_run_never_counts_as_done(tmp_path):
    r = runners.ClaudeRunner(make_cfg(tmp_path))
    res = runners.RunResult(True)

    async def on_event(*a):
        pass

    async def go():
        await r.handle({"type": "system", "subtype": "init", "apiKeySource": "apiKeyHelper"}, res, on_event)
        await r.handle({"type": "result", "subtype": "success", "result": "hi"}, res, on_event)
    asyncio.run(go())
    assert res.ok is False and res.error_code == "API_KEY_LOGIN" and not res.text


def test_cart_buttons_work_but_deletes_elsewhere_dont():
    s = browser.sends_button
    assert not s("Delete", "", "https://www.amazon.com/gp/cart/view.html")
    assert s("Delete", "", "https://mail.example.com/inbox")
    assert not s("Remove coupon", "") and not s("Send me a link", "") and not s("Continue", "")
    assert s("Archive", ["", "delete-message"]) and s("Send", "")
    assert not browser.PURCHASE.search("Pay with card") and not browser.PURCHASE.search("Unsubscribe")


def test_a_followup_after_private_data_stays_careful(tmp_path):
    cfg = make_cfg(tmp_path)
    runners.mark_tainted(cfg, 41)
    runners.cleanup_gate(cfg, 41)
    assert runners.was_tainted(cfg, 41) and not runners.was_tainted(cfg, 42)


def test_enter_never_submits_a_form_that_deletes_or_sends():
    r = browser.form_risky
    assert not r({"labels": [["Search", "", ""]], "dialog": False})
    assert r({"labels": [["Delete this repository", "", ""]], "dialog": False})
    assert r({"labels": [], "dialog": True}) and r(None)


def test_sends_button_isnt_fooled_by_nice_words():
    s = browser.sends_button
    assert s("Delete item", "", "https://x.com/settings") and s("Remove passcode", "") and s("Send money", ["Verify", ""])
    assert s("Delete account", "", "https://x.com/checkout/account") and s("Remove", "", "https://x.com/a#basket")
    assert not s("Delete AirPods Pro", "", "https://www.amazon.com/gp/cart/view.html") and not s("Send code", "")


def test_whats_new_turns_commit_lines_into_short_points(tmp_path, monkeypatch):
    pts = devmode._points(["Fourth audit fixes: a locked Siri ask never runs on Codex; a paid-key run never counts as done",
                           "Clean up the keyboard"])
    assert pts == ["A locked Siri ask never runs on Codex", "A paid-key run never counts as done", "Clean up the keyboard"]
    assert devmode._points(["x: " + "; ".join(f"point {i}" for i in range(9))])[-1] == "And 3 more"
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(devmode, "build_id", lambda: "dev-abc-1")
    monkeypatch.setattr(devmode, "history", lambda: [{"build": "dev-abc-1", "at": 5, "changes": ["Make it nicer"], "by": "auto"}])
    assert devmode.whats_new() == {"build": "dev-abc-1", "at": 5, "items": ["Make it nicer"]}


def test_developer_test_runs_never_touch_the_real_keychain(tmp_path, monkeypatch):
    from yolkee import keychain
    monkeypatch.undo()                                  # the real functions (conftest swaps them for a fake)
    monkeypatch.setenv("YOLKEE_DEV_INSIDE", "1")
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(keychain, "_run_sec", lambda *a, **k: (_ for _ in ()).throw(AssertionError("real keychain")))
    keychain.set("yolkee-x", "a", "secret")
    assert keychain.get("yolkee-x", "a") == "secret"
    keychain.delete("yolkee-x", "a")
    assert keychain.get("yolkee-x", "a") == ""
    assert (tmp_path / "test-keychain.json").exists()


def test_calendar_quietly_keeps_itself_and_can_undo(tmp_path, monkeypatch):
    from yolkee import apple, cal_tidy
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    text = ('[{"title":"Flight to SFO","start":"2099-03-02T08:00","sure":true,"email":1},'
            '{"title":"Coffee?","start":"2099-03-03T09:00","sure":false,"email":1}]')
    ev = cal_tidy.parse_events(text, [{"subject": "Your booking", "from": "air@x.org"}])
    assert [e["sure"] for e in ev] == [True, False]                 # confirmed bookings go on; questions are asked
    removed, added = [], []
    monkeypatch.setattr(apple, "remove_event", lambda eid: removed.append(eid) or True)
    monkeypatch.setattr(apple, "add_event", lambda *a, **k: added.append(a) or {"id": "x"})
    cal_tidy.did("added", "Flight to SFO", "2099-03-02T08:00", {"id": "ev1"})
    cal_tidy.did("removed", "Team sync", "2099-03-01T09:00", {"title": "Team sync", "start": "2099-03-01T09:00"})
    items = cal_tidy.done_list()
    assert [x["kind"] for x in items] == ["removed", "added"]
    cal_tidy.undo(items[1]["i"])
    cal_tidy.undo(items[0]["i"])
    assert removed == ["ev1"] and added and added[0][0] == "Team sync"   # undo takes it out / puts it back
    assert cal_tidy.done_list() == []


def test_phone_settings_survive_updates_and_new_sign_ins(tmp_path, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    H = {"X-Yolkee": "1"}

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("a1")
            await c.post("/api/login", json={"code": "a1", "device": "Test iPhone"})
            r = await c.post("/api/device/prefs", json={"prefs": {"yolkee.loc": "1", "yolkee.theme": "dark", "evil": "x"}}, headers=H)
            assert (await r.json())["prefs"] == {"yolkee.loc": "1", "yolkee.theme": "dark"}
            core.db._x("UPDATE web_sessions SET passkey='pk' WHERE name='Test iPhone'")     # Face ID Lock on
        async with TestClient(TestServer(webfe.app)) as c2:     # the same phone signs in again (a new session)
            r = await c2.get("/api/state")
            assert r.status == 401 and "Clear-Site-Data" not in r.headers    # never wipes this phone's settings
            core.db.add_login_code("a2")
            await c2.post("/api/login", json={"code": "a2", "device": "Test iPhone"})
            assert (await (await c2.get("/api/device/prefs")).json())["prefs"]["yolkee.loc"] == "1"
            assert sum(1 for r in core.db.list_sessions() if r["name"] == "Test iPhone" and r["passkey"] == "pk") == 2   # lock stays on
    asyncio.run(go())


def test_update_progress_comes_from_the_tests_as_they_run(tmp_path):
    got = []
    assert devmode.PCT.search("........................ [ 42%]\n").group(1) == "42"
    devmode.ON_PROGRESS.append(got.append)
    try:
        devmode._progress(42, str(tmp_path / "p"))
    finally:
        devmode.ON_PROGRESS.remove(got.append)
    assert got == [42] and (tmp_path / "p").read_text() == "42"
