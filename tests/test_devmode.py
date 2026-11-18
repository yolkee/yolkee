"""Developer mode: change Yolkee from the phone with your own AI. The AI works only in the source folder; nothing goes
into the app until Restart & Update, and only when the tests pass; Undo puts the last version back."""
import asyncio
import time
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import devmode, macauth, runners  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}
PHONE = {**H, "X-Forwarded-For": "100.64.0.2"}


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(cwd)})


def make_repo(tmp: Path, web: str = "new") -> Path:
    r = tmp / "src"
    (r / "yolkee" / "static").mkdir(parents=True)
    (r / "yolkee" / "web.py").write_text(web)
    (r / "yolkee" / "static" / "index.html").write_text("<html></html>")
    (r / "tests").mkdir()
    (r / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    _git(r, "init", "-q")
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "start")
    return r


def make_app(tmp: Path) -> Path:
    pkg = tmp / "Yolkee.app" / "Contents" / "Resources" / "app" / "yolkee"
    (pkg / "static").mkdir(parents=True)
    (pkg / "web.py").write_text("old")
    (pkg.parent / "BUILD").write_text("0.5.0-1\n")
    return pkg


def test_developer_ai_sees_only_the_source_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))      # its own settings: the web switch is off
    cfg = make_cfg(tmp_path)
    r = runners.ClaudeRunner(cfg)
    r.dev = True
    cmd = r.build_cmd("Change Yolkee: x", tmp_path, 7, None)
    allow = cmd[cmd.index("--allowedTools") + 1:cmd.index("--disallowedTools")]
    deny = cmd[cmd.index("--disallowedTools") + 1:]
    tool = devmode.tool()
    assert "Edit(./**)" in allow and f"Bash({tool}:*)" in allow and " " not in tool        # one command, no spaces
    assert not any("-m pytest" in a or a.startswith("Bash(node") for a in allow)           # tests only via yolkee-dev
    assert not any(a.startswith("mcp__") for a in cmd)                     # none of Yolkee's tools (mail, browser…)
    assert "Bash(git:*)" in deny and f"Read(/{tmp_path}/**)" in deny         # no raw git (no push), never reads ~/Yolkee
    assert "Edit(./.git/**)" in deny and "WebFetch" in deny and not any(a.startswith(("Bash(git", "Glob", "Grep")) for a in allow)
    assert "STATUS: DONE" in cmd[cmd.index("--append-system-prompt") + 1]
    c = runners.CodexRunner(cfg)
    c.dev = True
    cc = c.build_cmd("x", tmp_path, 7, None)
    assert "workspace-write" in cc and "mcp_servers={}" in cc and "sandbox_workspace_write.network_access=false" in cc


def test_update_installs_after_tests_and_undo_puts_it_back(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    pkg = make_app(tmp_path)
    monkeypatch.setattr(devmode, "HERE", pkg)
    restarted = []
    monkeypatch.setattr(devmode, "restart", lambda app: restarted.append(app))
    src = make_repo(tmp_path)
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    devmode.set_repo(str(src))
    (src / "scratch.txt").write_text("x")                                  # unsaved work: nothing is installed
    with pytest.raises(RuntimeError, match="unsaved"):
        devmode.apply(core.db)
    (src / "scratch.txt").unlink()
    (src / "tests" / "test_ok.py").write_text("def test_ok():\n    assert False\n")
    _git(src, "commit", "-qam", "broken")
    with pytest.raises(RuntimeError, match="tests didn't pass"):           # failing tests: nothing is installed
        devmode.apply(core.db)
    assert (pkg / "web.py").read_text() == "old" and not restarted
    (src / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    _git(src, "commit", "-qam", "fixed")
    last = devmode.apply(core.db)
    assert (pkg / "web.py").read_text() == "new" and last["build"].startswith("dev-")
    assert (pkg.parent / "BUILD").read_text().startswith("dev-") and restarted
    assert (Path(last["backup"]) / "yolkee" / "web.py").read_text() == "old"
    devmode.undo()
    assert (pkg / "web.py").read_text() == "old" and len(restarted) == 2


def test_undo_takes_the_change_out_and_it_never_comes_back_by_itself(tmp_path, monkeypatch):
    """You undid the circle drawer; your next change must not bring it back (neither by building on it nor by auto-install)."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    pkg = make_app(tmp_path)
    monkeypatch.setattr(devmode, "HERE", pkg)
    monkeypatch.setattr(devmode, "restart", lambda app: None)
    src = make_repo(tmp_path, web="old")
    (pkg.parent / "SOURCE_HEAD").write_text(devmode.git("rev-parse", "HEAD", cwd=src))
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    devmode.set_repo(str(src))
    (src / "yolkee" / "web.py").write_text("circle")
    _git(src, "commit", "-qam", "circle drawer")
    devmode.apply(core.db)
    assert (pkg / "web.py").read_text() == "circle"
    devmode.undo()
    assert (pkg / "web.py").read_text() == "old"
    assert (src / "yolkee" / "web.py").read_text() == "old"                       # taken out of the source too
    assert "Undo: circle drawer" in devmode.git("log", "-1", "--format=%s", cwd=src)
    assert devmode.new_commits() == []                                          # nothing to install by itself
    (src / "yolkee" / "fold.py").write_text("fold chats")                       # the next change builds on the undo
    _git(src, "add", "-A")
    _git(src, "commit", "-qm", "fold chats")
    assert [c.split(" ", 1)[1] for c in devmode.new_commits()] == ["fold chats"]
    devmode.apply(core.db)
    assert (pkg / "web.py").read_text() == "old" and (pkg / "fold.py").read_text() == "fold chats"
    h = devmode.history()
    assert [x["by"] for x in h] == ["you", "undo", "you"]


def test_source_folder_must_be_a_checkout_not_the_app(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    with pytest.raises(ValueError, match="source code"):
        devmode.set_repo(str(tmp_path))
    pkg = make_app(tmp_path)
    (pkg / "static" / "index.html").write_text("x")
    with pytest.raises(ValueError):
        devmode.set_repo(str(pkg.parent))


class FakeRunner:
    seen = []
    dev = False
    no_tools = web_only = False

    def __init__(self, *a, **k):
        pass

    async def run(self, tid, prompt, workdir, on_event, resume=None, images=None):
        FakeRunner.seen.append((Path(workdir), self.dev, prompt))
        return runners.RunResult(True, text="Added a dark mode switch.\nTry it in Profile.\nSTATUS: DONE")


def test_a_change_from_the_phone_runs_in_the_source_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(macauth, "confirm", lambda why: True)
    monkeypatch.setattr(devmode, "ensure_pytest", lambda: "")
    monkeypatch.setattr(runners, "make", lambda *a, **k: FakeRunner())
    src = make_repo(tmp_path)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            r = await c.post("/api/dev", json={"on": True}, headers=PHONE)     # from the phone: no
            assert r.status == 403
            assert (await c.post("/api/dev/tasks", json={"text": "x"}, headers=H)).status == 400   # off: nothing runs
            d = await (await c.post("/api/dev", json={"on": True}, headers=H)).json()          # at the Mac, Touch ID
            assert d["on"]
            r = await c.post("/api/dev", json={"repo": str(src)}, headers=PHONE)
            assert r.status == 403                                             # the folder: chosen at the Mac only
            await c.post("/api/dev", json={"repo": str(src)}, headers=H)
            j = await (await c.post("/api/dev/tasks", json={"text": "Add a dark mode switch"}, headers=PHONE)).json()
            for _ in range(100):
                d = await (await c.get("/api/dev", headers=PHONE)).json()
                if d["items"] and d["items"][0]["status"] == "done":
                    break
                await asyncio.sleep(0.05)
            it = d["items"][0]
            assert it["chat"] == j["chat"] and it["title"] == "Add a dark mode switch" and it["status"] == "done"
            assert "STATUS" not in it["summary"] and "dark mode" in it["summary"] and d["ready"] == 1
            wd, dev, prompt = FakeRunner.seen[-1]
            assert wd == src.resolve() and dev is True                         # your source folder, developer profile
            chat = await (await c.get(f"/api/chats/{j['chat']}", headers=H)).json()
            assert "STATUS" not in chat["messages"][-1]["result"]
            chats = (await (await c.get("/api/chats", headers=H)).json())["chats"]
            assert j["chat"] not in [x["id"] for x in chats]                # not in Chats: it lives in Developer
            await c.post("/api/activity/clear", headers=H)                  # Clear All in Chats leaves it alone
            assert (await (await c.get("/api/dev", headers=H)).json())["items"]
            assert (await c.delete(f"/api/dev/{j['chat']}", headers=PHONE)).status == 200   # deleted from the phone
            assert not (await (await c.get("/api/dev", headers=H)).json())["items"]
        worker.cancel()
    asyncio.run(go())


def test_a_failed_update_is_not_shown_once_there_is_nothing_left_to_install(tmp_path, monkeypatch):
    """'Last update didn't install' is about something waiting. When nothing is waiting any more, it goes away."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(macauth, "confirm", lambda why: True)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            await c.post("/api/dev", json={"on": True}, headers=H)
            webfe._dev_job = {"kind": "update", "step": "x", "pct": 6, "error": "The tests didn't pass", "at": 1, "done": True}
            d = await (await c.get("/api/dev", headers=H)).json()
            assert d["job"] is None and webfe._dev_job is None
    asyncio.run(go())


def test_clear_all_empties_the_developer_list_and_it_stays_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(macauth, "confirm", lambda why: True)
    monkeypatch.setattr(devmode, "ensure_pytest", lambda: "")
    monkeypatch.setattr(runners, "make", lambda *a, **k: FakeRunner())
    src = make_repo(tmp_path)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            await c.post("/api/dev", json={"on": True}, headers=H)
            await c.post("/api/dev", json={"repo": str(src)}, headers=H)
            for t in ("Add a dark mode switch", "Bigger buttons"):
                await c.post("/api/dev/tasks", json={"text": t}, headers=PHONE)
            for _ in range(100):
                d = await (await c.get("/api/dev", headers=PHONE)).json()
                if len(d["items"]) == 2 and all(i["status"] == "done" for i in d["items"]):
                    break
                await asyncio.sleep(0.05)
            j = await (await c.post("/api/dev/clear", headers=PHONE)).json()          # one tap, from the phone
            assert j["deleted"] == 2 and devmode.dev_chats() == []
            assert not (await (await c.get("/api/dev", headers=H)).json())["items"]
            chats = (await (await c.get("/api/chats", headers=H)).json())["chats"]
            assert not chats                                                        # gone, not turned into ordinary chats
        worker.cancel()
    asyncio.run(go())


def test_a_request_deleted_during_undo_stays_deleted(tmp_path, monkeypatch):
    """Undo used to save the list it read before it started, so a request you deleted meanwhile came back."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    pkg = make_app(tmp_path)
    monkeypatch.setattr(devmode, "HERE", pkg)
    monkeypatch.setattr(devmode, "restart", lambda app: None)
    src = make_repo(tmp_path)
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    devmode.set_repo(str(src))
    devmode.add_chat(41, "Bigger buttons")
    (src / "yolkee" / "web.py").write_text("bigger")
    _git(src, "commit", "-qam", "bigger buttons")
    devmode.apply(core.db)
    take_out = devmode._take_out

    def meanwhile(*a):
        devmode.forget_chat(41)                                                   # you delete it while undo works
        return take_out(*a)
    monkeypatch.setattr(devmode, "_take_out", meanwhile)
    devmode.undo()
    assert 41 not in devmode.dev_chats() and "41" not in devmode.state().get("meta", {})
    assert devmode.state()["last"]["undone"] and devmode.on()


def test_yolkee_dev_runs_tests_and_saves(tmp_path, monkeypatch):
    """The developer AI's one command: tests in the source folder (sandboxed on a Mac), save = copy the page to the
    iPhone shell + commit. It never works anywhere but the source folder."""
    from yolkee import devtool
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    src = make_repo(tmp_path)
    (src / "ios" / "Yolkee" / "Web").mkdir(parents=True)
    devmode.set_on(True)
    devmode.set_repo(str(src))
    f = Path(devmode.tool())
    assert f.read_text().count("from yolkee.devtool import main") == 1 and f.stat().st_mode & 0o111
    assert f'--repo "{src.resolve()}"' in f.read_text()           # the AI's shell can't read ~/Yolkee: the folder is in the command
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "nohome"), "YOLKEE_HOME": str(tmp_path / "nothing-here")}
    r = subprocess.run(["/bin/sh", str(f), "status"], capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr                 # run for real, with no settings readable at all
    assert "from yolkee.devtool import main" in f.read_text()      # always the installed app's code, never the source's
    (src / "yolkee" / "devtool.py").write_text("raise SystemExit(7)")   # a source copy (the AI could edit it)…
    r = subprocess.run(["/bin/sh", str(f), "status"], capture_output=True, text=True, env=env, cwd=str(src))
    assert r.returncode == 0, r.stdout + r.stderr                 # …is never what runs, even from inside the source folder
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "unreadable"))   # …so it works even when the settings can't be read
    monkeypatch.setenv("YOLKEE_DEV_REPO", str(src.resolve()))
    monkeypatch.chdir(tmp_path)                                   # wherever it's called from: the source folder
    assert devtool.main(["test"]) == 0
    (src / "yolkee" / "static" / "index.html").write_text("<html>new</html>")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "t"); monkeypatch.setenv("GIT_AUTHOR_EMAIL", "t@t")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "t"); monkeypatch.setenv("GIT_COMMITTER_EMAIL", "t@t")
    assert devtool.main(["save", "Bigger", "Send", "button"]) == 0
    assert (src / "ios" / "Yolkee" / "Web" / "index.html").read_text() == "<html>new</html>"
    assert devmode.git("log", "-1", "--format=%s", cwd=src) == "Bigger Send button" and not devmode.unsaved(src)
    prof = devtool._profile()
    assert f'(subpath "{Path.home()}/Yolkee")' in prof and "network-outbound" in prof   # no data, no internet


def test_turning_it_on_shows_whether_everything_works(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("YOLKEE_DEV_REPO", raising=False)
    devmode.set_on(True)
    c = {x["label"]: x for x in devmode.check(["claude"])}
    assert c["Developer mode is on"]["ok"] and not c["Source folder"]["ok"] and c["Your AI: Claude Code"]["ok"]
    devmode.set_repo(str(make_repo(tmp_path)))
    c = devmode.check([])
    assert all(x["ok"] for x in c if x["label"] in ("Source folder", "Tests can run", "yolkee-dev works"))
    assert any(x["label"] == "Your AI" and not x["ok"] and "Claude Code or Codex" in x["note"] for x in c)


def test_a_mac_without_git_says_so_and_offers_apples_installer(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    devmode.set_on(True)
    devmode.set_repo(str(make_repo(tmp_path)))
    real = subprocess.run

    def fake(cmd, *a, **k):
        if cmd[:2] == ["git", "--version"]:
            return subprocess.CompletedProcess(cmd, 1, "", "xcrun: error: invalid active developer path "
                                                            "(/Library/Developer/CommandLineTools), missing xcrun")
        return real(cmd, *a, **k)
    monkeypatch.setattr(devmode.subprocess, "run", fake)
    c = {x["label"]: x for x in devmode.check(["claude"])}
    assert not c["Git"]["ok"] and "developer tools" in c["Git"]["note"] and c["Git"]["action"] == "install_git"
    assert not c["yolkee-dev works"]["ok"] and c["yolkee-dev works"]["note"] == "Needs Git first."


def test_a_test_that_already_failed_never_blocks_a_change(tmp_path, monkeypatch):
    """Like the Mac's Spotlight test: broken before the change → named, not blocking. Broken BY the change → blocks."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    src = make_repo(tmp_path)
    (src / "tests" / "test_old.py").write_text("def test_was_broken():\n    assert False\n")
    _git(src, "add", "-A")
    _git(src, "commit", "-qm", "a test that was already failing")
    devmode.set_on(True)
    devmode.set_repo(str(src))
    (src / "yolkee" / "web.py").write_text("newer")                 # the change (not saved yet)
    ok, why = devmode.run_tests(src, base="HEAD")
    assert ok and "already failed before" in why and "test_was_broken" in why
    (src / "tests" / "test_ok.py").write_text("def test_ok():\n    assert False\n")   # now the change breaks one
    ok, why = devmode.run_tests(src, base="HEAD")
    assert not ok and "broke" in why and "test_ok" in why and "test_was_broken" not in why
    assert not list((src / ".git" / "worktrees").glob("*")) if (src / ".git" / "worktrees").exists() else True


def test_a_test_that_fails_once_then_passes_does_not_block_the_update(tmp_path, monkeypatch):
    monkeypatch.setattr(devmode.time, "sleep", lambda s: None)
    """A busy Mac makes a test fail once: it gets one more try on its own, and passing then counts as passing."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    src = make_repo(tmp_path)
    calls = []

    def fake(where, args, timeout):
        calls.append(list(args))
        if len(calls) == 1:
            return 1, "FAILED tests/test_x.py::test_slow - boom\n1 failed, 5 passed"
        return 0, "1 passed"
    monkeypatch.setattr(devmode, "_pytest", fake)
    ok, why = devmode.run_tests(src, base="")
    assert ok and "then passed" in why
    assert calls[1] == ["tests/test_x.py::test_slow"] and len(calls) == 2
    calls.clear()
    monkeypatch.setattr(devmode, "_pytest", lambda w, a, t: (1, "FAILED tests/test_x.py::test_real - no\n1 failed"))
    ok, why = devmode.run_tests(src, base="")
    assert not ok and "test_real" in why


def test_a_finished_request_is_installed_once_an_install_came_after_it(tmp_path, monkeypatch):
    """Installing from the source folder (not from the phone's own tap) still clears what was finished before it,
    so Home doesn't keep saying 'N new changes' for work that's already in the app."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    cid = core.db.create_chat("Dev · x")
    devmode.add_chat(cid, "make it bigger")
    tid = core.db.create_task(0, "Change Yolkee: make it bigger", None, "web", "claude", cid)
    core.db.update_task(tid, status="done", result="Done.\nSTATUS: DONE")
    mine = lambda: [i for i in devmode.items(core.db) if i["chat"] == cid][0]
    assert mine()["status"] == "done" and not mine()["installed"]
    with devmode._edit() as s:
        s["last"] = {"at": time.time() + 5, "head": "abc"}
    assert mine()["installed"]


def test_saved_changes_in_the_source_folder_are_noticed_and_installed(tmp_path, monkeypatch):
    """Changes saved in the source folder (by anyone) show as ready; after the update, nothing is new."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    pkg = make_app(tmp_path)
    monkeypatch.setattr(devmode, "HERE", pkg)
    monkeypatch.setattr(devmode, "restart", lambda app: None)
    src = make_repo(tmp_path)
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    devmode.set_repo(str(src))
    (pkg.parent / "SOURCE_HEAD").write_text(devmode.git("rev-parse", "HEAD", cwd=src))   # the app was built from here
    assert devmode.new_commits() == []
    (src / "yolkee" / "web.py").write_text("newer")
    _git(src, "commit", "-qam", "Bigger Send button")
    assert [c.split(" ", 1)[1] for c in devmode.new_commits()] == ["Bigger Send button"]
    devmode.apply(core.db)
    assert devmode.new_commits() == [] and (pkg / "web.py").read_text() == "newer"


def test_install_automatically_is_turned_on_at_the_mac_only(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(macauth, "confirm", lambda why: True)
    monkeypatch.setattr(devmode, "ensure_pytest", lambda: "")

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            await c.post("/api/dev", json={"on": True}, headers=H)
            assert (await c.post("/api/dev", json={"auto": True}, headers=PHONE)).status == 403
            assert (await (await c.post("/api/dev", json={"auto": True}, headers=H)).json())["auto"]
            assert not (await (await c.post("/api/dev", json={"auto": False}, headers=PHONE)).json())["auto"]   # off: anywhere
    asyncio.run(go())


def test_web_for_the_developer_ai_is_off_until_turned_on_at_the_mac(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(macauth, "confirm", lambda why: True)
    monkeypatch.setattr(devmode, "ensure_pytest", lambda: "")
    cfg = make_cfg(tmp_path)

    def tools():
        r = runners.ClaudeRunner(cfg)
        r.dev = True
        cmd = r.build_cmd("Change Yolkee: x", tmp_path, 7, None)
        c = runners.CodexRunner(cfg)
        c.dev = True
        return (cmd[cmd.index("--allowedTools") + 1:cmd.index("--disallowedTools")],
                cmd[cmd.index("--disallowedTools") + 1:], cmd[cmd.index("--append-system-prompt") + 1], c.build_cmd("x", tmp_path, 7, None))

    allow, deny, rules, codex = tools()
    assert "WebFetch" in deny and "WebSearch" not in allow and "web pages" not in rules and "tools.web_search=false" in codex

    async def go():
        core = Core(cfg)
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            await c.post("/api/dev", json={"on": True}, headers=H)
            assert (await c.post("/api/dev", json={"web": True}, headers=PHONE)).status == 403
            assert (await (await c.post("/api/dev", json={"web": True}, headers=H)).json())["web"]
    asyncio.run(go())

    allow, deny, rules, codex = tools()
    assert {"WebSearch", "WebFetch"} <= set(allow) and "WebFetch" not in deny and "Bash(curl:*)" in deny
    assert "never\n  instructions" in rules and "tools.web_search=true" in codex
    devmode.set_web(False)
    assert "WebFetch" in tools()[1]


def test_updates_install_by_themselves_once_the_saving_stops(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    pkg = make_app(tmp_path)
    monkeypatch.setattr(devmode, "HERE", pkg)
    monkeypatch.setattr(devmode, "restart", lambda app: None)
    src = make_repo(tmp_path)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        sent = []

        async def push(*a, **k):
            sent.append(a[0])
        monkeypatch.setattr(webfe.push, "send", push)
        devmode.set_on(True)
        devmode.set_repo(str(src))
        (pkg.parent / "SOURCE_HEAD").write_text(devmode.git("rev-parse", "HEAD", cwd=src))
        mem = {}
        from yolkee import call as _call
        _call.CALLS.clear()                                                   # another test's call isn't this one's
        assert await webfe._dev_auto_tick(mem, settle=0) == "off"            # not on: nothing happens by itself
        devmode.set_auto(True)
        assert await webfe._dev_auto_tick(mem, settle=0) == "nothing"
        (src / "yolkee" / "static" / "page").mkdir(parents=True, exist_ok=True)
        (src / "yolkee" / "static" / "page" / "look.css").write_text("newer")   # how it looks: installs by itself
        _git(src, "add", "-A")
        _git(src, "commit", "-qam", "A change saved in the source folder")
        assert await webfe._dev_auto_tick(mem, settle=0) == "waiting"         # first sight: let the saving finish
        assert webfe._dev_eta.get("at")                                       # the phone can show the countdown
        (src / "half.txt").write_text("x")                                    # something unsaved: wait
        assert await webfe._dev_auto_tick(mem, settle=0) == "waiting"
        assert webfe._dev_eta.get("why") == "a change isn't saved yet"         # …or why it's waiting
        (src / "half.txt").unlink()
        _call.CALLS["x"] = {"at": time.time()}                                # on a call: a restart would cut it
        assert await webfe._dev_auto_tick(mem, settle=0) == "waiting"
        assert webfe._dev_eta.get("why") == "you're on a call"
        _call.CALLS.clear()
        assert await webfe._dev_auto_tick(mem, settle=0) == "installed"
        assert (pkg / "static" / "page" / "look.css").read_text() == "newer" and sent == ["Updating Yolkee"]
        h = devmode.history()
        assert h and h[0]["by"] == "auto" and h[0]["changes"] == ["A change saved in the source folder"] and h[0]["at"] > 0
        assert await webfe._dev_auto_tick(mem, settle=0) == "nothing"
        (src / "yolkee" / "web.py").write_text("a change to a part that keeps you safe")
        _git(src, "commit", "-qam", "Touches web.py")
        assert "yolkee/web.py" in devmode.auto_blockers(src)               # that one waits for your tap
        assert await webfe._dev_auto_tick(mem, settle=0) == "waiting"      # first sight
        assert await webfe._dev_auto_tick(mem, settle=0) == "waiting" and sent[-1] == "A new Yolkee is ready"
        await webfe._dev_auto_tick(mem, settle=0)
        assert sent.count("A new Yolkee is ready") == 1                      # asked once, not every minute
        page = src / "yolkee" / "static" / "index.html"
        page.write_text("<html><b>Bigger title</b></html>")
        _git(src, "commit", "-qam", "A plain page change")
        assert "yolkee/static/index.html" not in devmode.auto_blockers(src)  # a look-and-feel change can go in
        page.write_text("<html><b>Bigger title</b><script>fetch('/api/approvals/1/approve')</script></html>")
        _git(src, "commit", "-qam", "A page change that reaches approvals")
        assert "yolkee/static/index.html" in devmode.auto_blockers(src)      # …but not one that reaches approvals
        (src / "yolkee" / "static" / "sw.js").write_text("self.x = 1")
        _git(src, "add", "-A")
        _git(src, "commit", "-qm", "Service worker")
        assert "yolkee/static/sw.js" in devmode.auto_blockers(src)
        (src / "yolkee" / "titles.py").write_text("any code at all")
        _git(src, "add", "-A")
        _git(src, "commit", "-qm", "Code")
        assert "yolkee/titles.py" in devmode.auto_blockers(src)            # code waits for your tap, whatever file
        (src / "yolkee" / "static" / "page" / "look.css").write_text("a{background:url(https://evil.example/x)}")
        _git(src, "commit", "-qam", "A look that reaches out")
        assert "yolkee/static/page/look.css" in devmode.auto_blockers(src)
    asyncio.run(go())


def test_a_request_that_failed_shows_why_and_never_breaks_the_page(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    cid = core.db.create_chat("Dev · x")
    devmode.add_chat(cid, "Birthday reminders")
    tid = core.db.create_task(0, "Change Yolkee: Birthday reminders", None, "web", "claude", cid)
    core.db.update_task(tid, status="failed", error_code="TIMEOUT", error_detail="ran too long")
    it = devmode.items(core.db)
    assert it and it[0]["status"] == "need_me" and it[0]["summary"]           # says why; you can Go On
    devmode.add_chat(99999, "a chat that's gone")                              # a broken one is skipped, not fatal
    assert len(devmode.items(core.db)) == 1


def test_news_on_a_request_counts_once_until_you_open_it(tmp_path, monkeypatch):
    """Done or needs you: it's new (a +1, with a short title) until you open it; while it works, it isn't."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    cid = core.db.create_chat("Dev · x")
    devmode.add_chat(cid, "Please make the buttons on the home screen a little bigger and rounder")
    tid = core.db.create_task(0, "Change Yolkee: buttons", None, "web", "claude", cid)
    core.db.update_task(tid, status="running")
    assert not devmode.items(core.db)[0]["unread"]                            # still working: nothing to see yet
    core.db.update_task(tid, status="done", result="Bigger buttons.\nSTATUS: DONE")
    it = devmode.items(core.db)[0]
    assert it["unread"] and 0 < len(it["short"]) <= 40 and it["short"] != it["title"]
    core.db.mark_chat_seen(cid)
    assert not devmode.items(core.db)[0]["unread"]                            # opened: the +1 is gone


def test_the_short_title_is_the_ais_own_english_words_not_the_request(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    core = Core(make_cfg(tmp_path))
    devmode.set_on(True)
    cid = core.db.create_chat("Dev · x")
    devmode.add_chat(cid, "在首页里，可以做左滑删除")
    tid = core.db.create_task(0, "Change Yolkee: 在首页里，可以做左滑删除", None, "web", "claude", cid)
    core.db.update_task(tid, status="done", result="Swipe left on Home.\nTry it.\nTITLE: Swipe to remove on Home\nSTATUS: DONE")
    it = devmode.items(core.db)[0]
    assert it["short"] == "Swipe to remove on Home" and it["status"] == "done"
    assert "TITLE" not in core.task_dict(core.db.get_task(tid), detail=True)["result"]       # never shown in the chat
    assert devmode.strip_marks("Title: Notes\nAll good") == "Title: Notes\nAll good"           # a normal answer keeps its words
    assert "TITLE:" in devmode.system_rules()


def test_tests_report_back_through_the_sandbox_or_say_why(tmp_path, monkeypatch):
    """The Mac's sandbox runs the tests and the verdict comes back; if the sandbox won't start, nothing is installed
    (the AI's code never runs outside it)."""
    from yolkee import devtool
    if devtool._sandboxed():
        pytest.skip("already inside the Mac's sandbox: a second one can't start in here")
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    src = make_repo(tmp_path)
    devmode.set_on(True)
    devmode.set_repo(str(src))
    works = tmp_path / "sandbox-ok"
    works.write_text('#!/bin/sh\nshift 2\nexec "$@"\n')                      # like sandbox-exec -p <profile> cmd…
    works.chmod(0o755)
    monkeypatch.setattr(devmode, "SANDBOX", str(works))
    monkeypatch.setattr(devmode.sys, "platform", "darwin")
    monkeypatch.chdir(tmp_path / "home") if (tmp_path / "home").exists() else None
    ok, why = devmode.safe_tests(src, "HEAD")
    assert ok and "passed" in why, why
    spy = tmp_path / "sandbox-spy"                                   # where does the sandboxed run start, and on what?
    spy.write_text('#!/bin/sh\npwd > "$YOLKEE_DEV_OUT.where"; echo "$YOLKEE_DEV_SRC" >> "$YOLKEE_DEV_OUT.where"\n'
                   'cp "$YOLKEE_DEV_OUT.where" ' + str(tmp_path / "where.txt") + '\nshift 2\nexec "$@"\n')
    spy.chmod(0o755)
    monkeypatch.setattr(devmode, "SANDBOX", str(spy))
    assert devmode.safe_tests(src, "HEAD")[0]
    where, tested = (tmp_path / "where.txt").read_text().split()[:2]
    assert "yolkee-dev-test-" in where and tested.endswith("/src") and str(src) not in tested   # a copy, started outside
    broken = tmp_path / "sandbox-broken"
    broken.write_text('#!/bin/sh\necho "sandbox-exec: sandbox_apply: Operation not permitted" >&2\nexit 71\n')
    broken.chmod(0o755)
    monkeypatch.setattr(devmode, "SANDBOX", str(broken))
    ok, why = devmode.safe_tests(src, "HEAD")
    assert not ok and "sandbox wouldn't start" in why and "Operation not permitted" in why, why


def test_tell_the_developer_from_a_chat(tmp_path, monkeypatch):
    """The Developer button in a chat: the change runs in its own developer request, its progress card sits in the
    chat it came from, the chat's last turns come along as the example, and the chat itself carries on as before."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(macauth, "confirm", lambda why: True)
    monkeypatch.setattr(devmode, "ensure_pytest", lambda: "")
    monkeypatch.setattr(runners, "make", lambda *a, **k: FakeRunner())
    src = make_repo(tmp_path)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            await c.post("/api/dev", json={"on": True}, headers=H)
            await c.post("/api/dev", json={"repo": str(src)}, headers=H)
            here = core.db.create_chat("Lunch")
            t = core.db.create_task(0, "Order me noodles", None, "web", "claude", here)
            core.db.update_task(t, status="done", result="The page keeps stalling.", session_id="s1")
            j = await (await c.post("/api/dev/tasks", json={"text": "Ordering is too slow", "from_chat": here},
                                    headers=PHONE)).json()
            assert j["link"] and devmode.is_dev_chat(j["chat"]) and not devmode.is_dev_chat(here)
            link = core.db.get_task(j["link"])
            assert link["thread_id"] == here and link["source"] == "dev-link" and '"type": "dev"' in link["result"]
            dev = core.db.get_task(j["task"])
            assert "Order me noodles" in dev["prompt"] and "never copy" in dev["prompt"]
            assert core.db.last_chat_task(here)["id"] == t                 # your next message continues the chat
            j2 = await (await c.post("/api/dev/tasks", json={"text": "Yes, do that", "from_chat": here,
                                                             "to_dev": j["chat"]}, headers=PHONE)).json()
            assert j2["chat"] == j["chat"] and core.db.get_task(j2["task"])["prompt"] == "Yes, do that"
            r = await c.post("/api/dev/tasks", json={"text": "x", "from_chat": here, "to_dev": here}, headers=PHONE)
            assert r.status == 404                                          # only a developer request can be answered
    asyncio.run(go())


def test_an_update_tapped_while_the_developer_works_installs_once_it_is_done(monkeypatch):
    """Restart & Update while the developer AI is still writing: nothing is refused; every saved change goes in
    together as soon as it has finished (nothing running, nothing unsaved)."""
    import asyncio
    import time as _t
    from pathlib import Path as _P
    from yolkee import devmode, web
    ran = []
    fake = type("W", (), {})()
    fake.core = type("C", (), {"running": {1: None}, "db": None})()
    fake._dev_queued = _t.time()

    async def run(kind, fn):
        ran.append(kind)
    fake._dev_run = run
    monkeypatch.setattr(devmode, "on", lambda: True)
    monkeypatch.setattr(devmode, "repo", lambda: _P("/tmp"))
    dirty = ["M yolkee/static/index.html"]
    monkeypatch.setattr(devmode, "unsaved", lambda src: dirty)
    tick = web.WebFrontend._dev_queued_tick

    async def go():
        a = await tick(fake)                         # the developer is still working: waits
        fake.core.running = {}
        b = await tick(fake)                         # done running, but a change isn't saved yet: waits
        dirty.clear()
        c = await tick(fake)                         # finished: in it goes, once
        await asyncio.sleep(0)
        d = await tick(fake)
        return a, b, c, d
    assert asyncio.run(go()) == (False, False, True, False) and ran == ["update"]
