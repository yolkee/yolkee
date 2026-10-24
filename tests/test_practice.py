"""The cloud AI plans, this Mac fills in; and the model on this Mac learns from real requests without doing anything.

Made-up people and fake AI servers only; nothing touches a real Mac, account or model.
"""
import asyncio
import dataclasses
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestServer  # noqa: E402

from yolkee import experience, masks, practice, providers, route, runners, switches, toolbox  # noqa: E402
from yolkee.db import DB  # noqa: E402
from yolkee.identity import Identity  # noqa: E402
from test_core import make_cfg  # noqa: E402

MAIL = {"from": "Dana Reyes <dana@example.org>",
        "body": "Hi! It's Dana Reyes. Let's meet at 12 Elm St, Apt 4 on Friday. Ms. Reyes will bring the lease. "
                "Sam Lee says hi."}


def _setup(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    for k, v in (("HOME", tmp_path), ("CONFIG", tmp_path / "ai.json"), ("KEYFILE", tmp_path / ".keys.json")):
        monkeypatch.setattr(providers, k, v)
    monkeypatch.setattr(providers, "_mac", lambda: False)
    switches.put("mail", True)
    monkeypatch.setattr(masks, "_PEOPLE_CACHE", lambda: [("Sam", "Lee")])
    monkeypatch.setattr(toolbox, "REGISTRY", dict(toolbox.REGISTRY))
    toolbox.REGISTRY["read_mail"] = dataclasses.replace(toolbox.REGISTRY["read_mail"],
                                                        fn=lambda ctx, message_id: json.dumps(MAIL))


def test_the_cloud_sees_first_names_and_no_addresses(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    db = DB(tmp_path / "t.db")
    tid = db.create_task(0, "reply to Dana", thread_id=db.create_chat())
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), backend="claude")
    seen = toolbox.call("read_mail", {"message_id": "101"}, c)
    assert "Reyes" not in seen and "Elm St" not in seen and "Lee" not in seen       # who and where stay on this Mac
    assert "Dana «name-1»" in seen and "Ms. «name-1»" in seen and "Sam «name-2»" in seen and "«address-1»" in seen
    assert "Hi!" in seen and "Friday" in seen                                       # what it needs to help stays
    out = toolbox.call("request_send_email", {"to": ["«email-1»"], "subject": "Re: lease",
                                              "body": "Hi Dana, see you at «address-1». Dana «name-1» is on the lease."}, c)
    assert "NOT sent" in out
    card = json.loads(db.approvals_for_task(tid)[0]["payload"])
    assert "12 Elm St, Apt 4" in card["body"] and "Dana Reyes" in card["body"]      # this Mac fills in the real details
    assert masks.unmask(db, tid, "Meeting Sam «name-2».") == "Meeting Sam Lee."


def test_practice_reads_but_never_does(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    db = DB(tmp_path / "t.db")
    tid = db.create_task(0, "reply to Dana", thread_id=db.create_chat())
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), backend="api:ollama", where="local", dry=True)
    assert "Dana Reyes" in toolbox.call("read_mail", {"message_id": "101"}, c)       # reading runs
    out = toolbox.call("request_send_email", {"to": ["dana@example.org"], "subject": "Re", "body": "Yes"}, c)
    assert out.startswith("Practice run") and db.approvals_for_task(tid) == []      # no card, nothing sent
    toolbox.call("remember", {"fact": "Has a lease with Dana"}, c)
    assert Identity(tmp_path).facts() == []                                         # nothing kept either
    assert [n for n, _ in c.seen] == ["read_mail", "request_send_email", "remember"]
    assert practice.steps(db, tid) == []                                            # practice isn't a real step
    real = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), backend="claude")
    toolbox.call("read_mail", {"message_id": "101"}, real)
    toolbox.call("task_note", {"goal": "reply"}, real)
    assert practice.steps(db, tid) == ["read_mail"]


def test_answers_are_judged_on_what_matters():
    assert practice.agrees(set(), "Your cleaning is Nov 3 at 3:30 PM at Bright Smile.", set(),
                           "It's on Nov 3, 3:30 PM (Bright Smile Dental).", True)
    assert not practice.agrees(set(), "Your cleaning is Nov 3 at 3:30 PM.", set(), "It's Nov 4 at 10 AM.", True)
    assert practice.agrees(set(), "Sure.", set(), "OK", True) is None               # too little to judge: not counted
    assert practice.agrees({"email:a"}, "", {"email:a"}, "", True)
    assert not practice.agrees({"email:a"}, "", {"email:b"}, "", True)


def test_the_mac_s_model_earns_requests_by_practising(tmp_path, monkeypatch):
    """A stronger AI answers; its steps are kept as an example; the model on this Mac tries the same request when
    idle, doing nothing; once it keeps getting that kind right, Auto lets it answer that kind."""
    _setup(tmp_path, monkeypatch)
    cfg = make_cfg(tmp_path)
    monkeypatch.setattr(runners, "available", lambda c: ["claude", "api:ollama"])
    asked = []

    async def chat(request):
        body = await request.json()
        asked.append(body["messages"][-1]["content"])
        last = body["messages"][-1]
        if last.get("role") == "tool" or str(last.get("content", "")).startswith("TOOL RESULT"):
            return web.json_response({"choices": [{"message": {"role": "assistant",
                                                               "content": "Dana says the lease starts May 1."}}]})
        return web.json_response({"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
            {"id": "1", "type": "function", "function": {"name": "read_mail", "arguments": "{\"message_id\": \"101\"}"}}]}}]})

    from yolkee.core import Core

    async def go():
        app = web.Application()
        app.router.add_post("/v1/chat/completions", chat)
        async with TestServer(app) as srv:
            providers.update("ollama", enabled=True, base=str(srv.make_url("/v1")), model="tiny")
            core = Core(cfg)
            verdicts = []
            for k in range(6):
                tid = core.db.create_task(0, f"What did Dana say about the lease? ({k})", thread_id=core.db.create_chat())
                c = toolbox.Ctx(db=core.db, task_id=tid, identity=Identity(tmp_path), backend="claude")
                toolbox.call("read_mail", {"message_id": "101"}, c)               # the stronger AI's steps
                core.db.update_task(tid, status="done", backend="claude",
                                    result="Dana says the new lease starts May 1 and rent stays the same.")
                practice.after(core, core.db.get_task(tid), "lookup")
                verdicts.append(await practice.practise(core, tid))
            return core, verdicts
    core, verdicts = asyncio.run(go())
    assert all(verdicts) and len(verdicts) == 6
    assert "a stronger AI got it right with these steps: read mail" in experience.prompt_block("What did Dana say?")
    assert "WHAT WORKED BEFORE" in asked[0]                                           # it practises with the example
    assert practice.scores(core.db, "api:ollama", "tiny") == {"lookup": 1.0}
    assert route.choose(cfg, "What did Dana say?", "lookup") == "api:ollama"        # earned
    providers.update("ollama", enabled=True, model="tiny-2")
    assert route.choose(cfg, "What did Dana say?", "lookup") == "claude"            # a new model starts again
