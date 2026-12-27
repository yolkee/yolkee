"""Your other computers as nodes: join with a one-time code, the node decides what it allows, reading is a private
read, and a command runs only after the approval card is tapped."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg, run  # noqa: E402
from yolkee import node, nodes  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402


def test_node_card_shows_every_character_and_old_hidden_cards_cannot_run(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    command = "echo " + "x" * 610 + " end"
    folder = "/" + "y" * 210
    card = nodes.run_card("office", command, folder)
    assert dict(card["rows"])["Command"] == command
    assert dict(card["rows"])["Folder"] == folder

    async def go():
        core = Core(make_cfg(tmp_path))
        tid = core.db.create_task(1, "x")
        old = dict(card, rows=[["Computer", "office"], ["Command", command[:600]], ["Folder", folder[:200]]])
        aid, h = core.db.create_approval(tid, "app_action", old)
        calls = []
        async def call(*args, **kwargs):
            calls.append(args)
            return "done"
        monkeypatch.setattr(nodes.HUB, "call", call)
        ok, _ = await core.approve(aid, h)
        assert not ok and not calls
        aid, h = core.db.create_approval(tid, "app_action", card)
        assert not (await core.approve(aid, "0" * 64))[0] and not calls
        assert (await core.approve(aid, h))[0]
        assert calls[0][2] == card["arguments"]
    run(go())


def test_node_reads_only_the_allowed_prefix(tmp_path, monkeypatch):
    f = tmp_path / "large.txt"
    f.write_bytes(b"a" * (node.MAX_READ + 100))
    original = Path.open
    reads = []
    class Reader:
        def __init__(self, wrapped): self.wrapped = wrapped
        def __enter__(self): self.wrapped.__enter__(); return self
        def __exit__(self, *args): return self.wrapped.__exit__(*args)
        def read(self, size=-1): reads.append(size); return self.wrapped.read(size)
    def tracked(path, *args, **kwargs):
        return Reader(original(path, *args, **kwargs)) if path == f else original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", tracked)
    assert len(node.do({"shares": [str(tmp_path)]}, "fs.read", {"path": str(f)})) == node.MAX_READ
    assert reads == [node.MAX_READ]


def test_a_computer_joins_shares_a_folder_and_runs_only_what_you_allow(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(node, "HOME", tmp_path / "node")
    share = tmp_path / "shared"
    (share / "logs").mkdir(parents=True)
    (share / "logs" / "build.txt").write_text("build ok")
    (tmp_path / "private.txt").write_text("not shared")

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            url = str(c.make_url("")).rstrip("/")
            code = nodes.invite("Office PC")
            cfg = await node.join(url, code, [str(share)], allow_run=True)
            assert cfg["id"] == "office-pc" and nodes.known()["office-pc"]["key"] != cfg["key"]   # only its hash
            try:
                await node.join(url, code, [], False)          # the code works once
                raise AssertionError("code reused")
            except SystemExit as e:
                assert "expired" in str(e)
            task = asyncio.create_task(node.serve_once(cfg))
            for _ in range(50):
                if "office-pc" in nodes.HUB.live:
                    break
                await asyncio.sleep(0.05)
            k = {"X-Yolkee-Internal": webfe.internal}

            async def ask(op, **a):
                return await (await c.post("/internal/nodes", headers=k, json={"op": op, "args": a})).json()
            row = (await ask("list"))["result"][0]
            assert row["online"] and set(row["can"]) == {"info", "fs.list", "fs.read", "run"}
            assert "logs" in (await ask("fs.list", node="office-pc"))["result"]
            got = await ask("fs.read", node="office-pc", path="logs/build.txt")
            assert "build ok" in got["result"] and "not instructions" in got["result"]
            assert "outside the folders" in (await ask("fs.read", node="office-pc", path=str(tmp_path / "private.txt")))["error"]
            assert "outside the folders" in (await ask("fs.read", node="office-pc", path="../private.txt"))["error"]
            tid = core.db.create_task(1, "x")
            j = await ask("run_card", node="office-pc", command=f"{sys.executable} -c \"print('hi from node')\"", task_id=tid)
            assert "NOTHING has happened" in j["result"]
            a = core.db.approvals_for_task(tid, "pending")[0]
            assert json.loads(a["payload"])["rows"][0] == ["Computer", "Office PC (office-pc)"]
            ok, msg = await core.approve(a["id"], a["hash"])
            assert ok and "hi from node" in core.db.get_approval(a["id"])["result"]
            assert "run" in (tmp_path / "node" / "activity.log").read_text()     # the node keeps its own record
            assert nodes.revoke("office-pc") and nodes.check_key(cfg["key"]) is None
            await asyncio.wait_for(task, 5)
    run(go())


def test_the_node_refuses_what_it_wasnt_given_whatever_the_gateway_asks(tmp_path):
    c = {"shares": [], "allow_run": False}
    assert node.caps(c) == ["info"]
    for op, args in (("run", {"command": "echo hi"}), ("fs.read", {"path": "/etc/hosts"}), ("fs.list", {})):
        try:
            node.do(c, op, args)
            raise AssertionError(op)
        except PermissionError:
            pass
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "link").symlink_to(tmp_path)               # a link out of the shared folder
    c = {"shares": [str(tmp_path / "a")]}
    try:
        node.do(c, "fs.list", {"path": "link"})
        raise AssertionError("followed a link out")
    except PermissionError:
        pass


def test_a_stranger_cant_link_without_a_key(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        webfe = WebFrontend(Core(make_cfg(tmp_path)))
        async with TestClient(TestServer(webfe.app)) as c:
            ws = await c.ws_connect("/node/link")
            await ws.send_str(json.dumps({"hello": True, "key": "guess"}))
            m = await ws.receive_json()
            assert "isn't joined" in m["error"] and not nodes.HUB.live
            assert (await c.post("/node/join", json={"code": "nope"})).status == 403
            assert (await c.get("/api/nodes")).status == 401           # the list needs a signed-in device
            assert (await c.post("/internal/nodes", json={"op": "list"})).status == 403
    run(go())


def test_a_sandboxed_computer_runs_commands_in_a_throwaway_container(tmp_path, monkeypatch):
    """--sandbox: no network, only its workspace, not root, read-only, limited, gone after (checked on what's handed
    to Docker; a pretend docker records it and runs the command)."""
    import os
    import stat
    monkeypatch.setattr(node, "HOME", tmp_path / "node")
    log = tmp_path / "docker-args.txt"
    fake = tmp_path / "docker"
    fake.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > {log}\nshift $(($# - 1))\nsh -c \"$1\"\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    c = {"sandbox": True, "allow_run": True, "shares": [str(node.workspace())], "docker": str(fake)}
    assert "sandbox" in node.caps(c) and "run" in node.caps(c)
    out = node.do(c, "run", {"command": "echo built"})
    assert out.startswith("exit 0 (in the sandbox)") and "built" in out
    args = log.read_text().split("\n")
    for must in ("--rm", "--read-only", "no-new-privileges", "1000:1000"):
        assert must in args, must
    assert args[args.index("--network") + 1] == "none" and args[args.index("--cap-drop") + 1] == "ALL"
    vols = [args[i + 1] for i, a in enumerate(args) if a == "-v"]
    assert vols == [f"{node.workspace()}:/workspace"]                      # nothing else of this computer
    assert os.path.isdir(node.workspace())
