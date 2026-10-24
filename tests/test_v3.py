"""Chats, memory/soul, deleting, setup actions, voice endpoint."""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import voice  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.identity import Identity  # noqa: E402
from yolkee.runners import ClaudeRunner  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402
from test_web import H, wait_status  # noqa: E402


def test_identity_files(tmp_path):
    idt = Identity(tmp_path)
    assert (tmp_path / "identity" / "SOUL.md").exists()
    assert idt.fields()["name"] == "Yolkee"
    idt.set_fields(name="Jarvis", vibe="dry humour")
    assert idt.fields() == {"name": "Jarvis", "vibe": "dry humour", "tagline": "Your Mac does the work.", "hat": "beanie", "persona": "calm", "color": "rainbow"}
    assert idt.remember("Prefers hotels with free cancellation")[0]
    assert not idt.remember("prefers hotels with free cancellation")[0]       # no duplicates
    idt.remember("Lives in Boston")
    assert [f["text"] for f in idt.facts()] == ["Prefers hotels with free cancellation", "Lives in Boston"]
    idt.edit_fact(1, "Lives in Springfield, IL")
    idt.forget(0)
    assert [f["text"] for f in idt.facts()] == ["Lives in Springfield, IL"]
    block = idt.prompt_block()
    assert "Your name is Jarvis" in block and "Springfield" in block and "How to talk to me" in block


def test_prompt_includes_identity(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path)
    Identity(cfg.work_root).remember("The user's name is Alex.")
    cmd = ClaudeRunner(cfg).build_cmd("hi", tmp_path, 1, None)
    rules = cmd[cmd.index("--append-system-prompt") + 1]
    assert "Alex" in rules and "remember" in rules
    assert "mcp__gate__remember" in cmd


def test_gate_remember(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setenv("YOLKEE_DB", str(tmp_path / "g.db"))
    monkeypatch.setenv("YOLKEE_TASK_ID", "4")
    import importlib
    import yolkee.gate_mcp as gate
    importlib.reload(gate)
    assert gate.remember("Allergic to peanuts") == "Saved to memory."
    assert Identity(tmp_path).facts()[0]["text"] == "Allergic to peanuts"
    assert gate.db.events_for_task(4) == []                    # remembering is quiet: nothing shown
    r = gate.save_site_info("www.insurer.example", ["Has PPO health insurance through work"],
                            {"Member ID": "XYZ123456", "Password": "nope"})
    assert "1 facts and 1 private" in r
    assert any("insurer.example: Has PPO" in f["text"] for f in Identity(tmp_path).facts())
    from yolkee import vault
    assert [v["label"] for v in vault.items()] == ["Insurer Member ID"]


def test_chats_memory_delete_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "ok")
    from yolkee import setup_check                       # a Mac that already has Tailscale: act as a new one
    monkeypatch.setattr(setup_check, "tailscale_state", lambda *a, **k: {"installed": False, "running": False, "serving": False})

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        worker = asyncio.create_task(core.worker())
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})

            st = await (await c.get("/api/state")).json()
            assert st["onboarded"] is False and st["agent"]["name"] == "Yolkee"
            await c.post("/api/identity/onboard", json={"user_name": "Alex", "agent_name": "Jarvis"}, headers=H)
            st = await (await c.get("/api/state")).json()
            assert st["onboarded"] and st["agent"]["name"] == "Jarvis"
            idt = await (await c.get("/api/identity")).json()
            assert idt["memory"][0]["text"] == "Name: Alex"

            # memory + soul editing
            m = await (await c.post("/api/memory", json={"text": "Prefers window seats"}, headers=H)).json()
            assert len(m["memory"]) == 2
            m = await (await c.post("/api/memory/1", json={"text": "Prefers aisle seats"}, headers=H)).json()
            assert m["memory"][1]["text"] == "Prefers aisle seats"
            m = await (await c.delete("/api/memory/1", headers=H)).json()
            assert len(m["memory"]) == 1
            assert (await c.post("/api/identity/soul", json={"text": "# Soul\nBe brief."}, headers=H)).status == 200
            assert "Be brief." in core.identity.read("soul")
            r = await (await c.post("/api/identity/soul/reset", headers=H, json={})).json()
            assert "How to talk to me" in r["soul"]

            # a chat keeps one conversation: second message resumes the first session
            cid = (await (await c.post("/api/chats", json={}, headers=H)).json())["id"]
            t1 = (await (await c.post("/api/tasks", json={"prompt": "find invoices", "chat_id": cid}, headers=H)).json())["id"]
            await wait_status(c, t1, {"done"})
            t2 = (await (await c.post("/api/tasks", json={"prompt": "only the big ones", "chat_id": cid}, headers=H)).json())["id"]
            await wait_status(c, t2, {"done"})
            task2 = core.db.get_task(t2)
            assert task2["parent_id"] == t1 and task2["thread_id"] == cid
            assert task2["workdir"] == core.db.get_task(t1)["workdir"] and "chat-" in task2["workdir"]
            chat = await (await c.get(f"/api/chats/{cid}")).json()
            assert chat["chat"]["title"] == "Find invoices" and [m["id"] for m in chat["messages"]] == [t1, t2]
            chats = (await (await c.get("/api/chats")).json())["chats"]
            assert chats[0]["n"] == 2 and chats[0]["last_prompt"] == "only the big ones"

            # files: each message lists only what it created
            wd = Path(task2["workdir"])
            core.db.update_task(t1, files=json.dumps(["a.csv"]))
            (wd / "a.csv").write_text("x")
            (wd / "b.csv").write_text("y")
            core.db.update_task(t2, files=json.dumps(["b.csv"]))
            m1 = await (await c.get(f"/api/tasks/{t1}")).json()
            assert [f["name"] for f in m1["files"]] == ["a.csv"]

            # delete one message, then the whole chat (folder removed)
            assert (await c.delete(f"/api/tasks/{t2}", headers=H)).status == 200
            assert core.db.get_task(t2) is None and wd.exists()          # folder still used by t1
            assert (await c.delete(f"/api/chats/{cid}", headers=H)).status == 200
            assert core.db.get_chat(cid) is None and not wd.exists()
            assert (await c.delete(f"/api/chats/{cid}")).status == 403    # header required for deletes

            # Clear removes everything finished: quick tasks and conversations
            cid2 = (await (await c.post("/api/chats", json={}, headers=H)).json())["id"]
            tk = (await (await c.post("/api/tasks", json={"prompt": "in chat", "chat_id": cid2}, headers=H)).json())["id"]
            tq = (await (await c.post("/api/tasks", json={"prompt": "quick"}, headers=H)).json())["id"]
            await wait_status(c, tk, {"done"}); await wait_status(c, tq, {"done"})
            j = await (await c.post("/api/activity/clear", headers=H, json={})).json()
            assert j["deleted"] >= 2 and core.db.get_task(tq) is None and core.db.get_task(tk) is None
            cid2 = (await (await c.post("/api/chats", json={}, headers=H)).json())["id"]
            tk = (await (await c.post("/api/tasks", json={"prompt": "in chat", "chat_id": cid2}, headers=H)).json())["id"]
            await wait_status(c, tk, {"done"})

            # approvals queue
            aid, h = core.db.create_approval(tk, "send_email", {"to": ["a@b.co"], "cc": [], "subject": "S", "body": "B"})
            q = (await (await c.get("/api/approvals")).json())["approvals"]
            assert q[0]["id"] == aid and q[0]["chat_id"] == cid2

            # voice off → clear message pointing to Setup
            monkeypatch.setattr(voice, "installed", lambda: False)
            r = await c.post("/api/voice", data=b"123", headers={**H, "Content-Type": "audio/mp4"})
            assert r.status == 409 and (await r.json())["setup"]
            monkeypatch.setattr(voice, "installed", lambda: True)
            monkeypatch.setattr(voice, "transcribe", lambda path, lang=None, hints="": "find my tax forms")
            r = await c.post("/api/voice?lang=en", data=b"123", headers={**H, "Content-Type": "audio/mp4"})
            assert (await r.json())["text"] == "find my tax forms"

            # setup page now offers buttons, and actions run as jobs
            s = await (await c.get("/api/setup")).json()
            ids = {i["id"]: i for i in s["items"]}
            assert ids["voice"]["status"] == "ok"
            assert ids["tailscale"]["actions"][0]["action"] == "tailscale_store"
            j = await (await c.post("/api/setup/action", json={"action": "nope"}, headers=H)).json()
            assert "Unknown" in j["error"]
            j = await (await c.post("/api/setup/action", json={"action": "open_link", "arg": "https://evil.example"}, headers=H)).json()
            for _ in range(20):
                jj = await (await c.get(f"/api/setup/jobs/{j['id']}")).json()
                if jj["status"] != "running":
                    break
                await asyncio.sleep(0.05)
            assert jj["status"] == "failed"
        worker.cancel()

    asyncio.run(go())


def test_color_choice(tmp_path):
    idt = Identity(tmp_path)
    assert idt.set_fields(color="pink")["color"] == "pink"
    assert idt.set_fields(color="plaid")["color"] == "pink"          # unknown colours are ignored
    assert idt.set_fields(color="rainbow")["color"] == "rainbow"
    assert idt.set_fields(persona="sunny")["color"] == "rainbow"       # personality doesn't change the look
