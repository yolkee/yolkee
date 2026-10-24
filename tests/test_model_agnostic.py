"""Yolkee keeps memory, task state and permissions; models only understand and propose the next step.

The acceptance test at the bottom is the promise: switch the AI in the middle of a task and it carries on, the
memory is the same, the permissions are the same, and nothing already done is done again.
Everything here uses made-up people and fake AI servers; nothing touches a real Mac, account or model.
"""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestServer  # noqa: E402

from yolkee import evals, models, providers, route, runners, taskstate, toolbox, when  # noqa: E402
from yolkee.db import DB  # noqa: E402
from yolkee.identity import Identity  # noqa: E402
from test_core import make_cfg  # noqa: E402

KEY = "sk-test-123456789"


def ctx(tmp, task_id=1, backend="api:custom", db=None):
    db = db or DB(tmp / "t.db")
    return toolbox.Ctx(db=db, task_id=task_id, identity=Identity(tmp), backend=backend)


# ---------------------------------------------------------------------------------------- one list of tools
def test_every_ai_gets_the_same_tools(tmp_path, monkeypatch):
    from yolkee import gate_mcp, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    for on in (False, True):                                                # with the browser off and on
        switches.put("browser", on)
        assert gate_mcp.names() == runners.gate_tools()                     # the gate and the allowlist agree
        api = {t.name for t in toolbox.select(models.caps_for("api:openai"), workspace=True)}
        assert set(gate_mcp.names()) <= api                                 # API models: the same tools…
        assert ("browser_open" in api) == on
    assert {"read_file", "search_files", "write_file"} <= api                # …plus the chat folder's file tools
    for t in toolbox.REGISTRY.values():                                     # every tool says what it is
        assert t.kind in toolbox.KINDS and t.group and t.doc, t.name
    for t in toolbox.REGISTRY.values():                                     # anything that sends, buys or pays asks
        if t.name.startswith("request_") or "purchase" in t.name:
            assert t.kind == "ask", t.name


def test_arguments_are_checked_by_code(tmp_path, monkeypatch):
    c = ctx(tmp_path)
    out = toolbox.call("calendar_add", {"start": "2026-10-21T14:00"}, c)
    assert out.startswith("Error [MISSING]") and "title" in out and "don't guess" in out
    out = toolbox.call("calendar_add", {"title": "Dentist", "start": "next tuesday-ish"}, c)
    assert out.startswith("Error [BAD_DATE]")
    got = {}
    monkeypatch.setattr(toolbox, "_ap", lambda: type("A", (), {"calendar_add": staticmethod(
        lambda *a: got.update(a=a) or "Added.")}))
    assert toolbox.call("calendar_add", {"title": "Dentist", "start": "2026-11-03 15:30:00"}, c) == "Added."
    assert got["a"][1] == "2026-11-03T15:30"                                # normalised before the tool sees it
    assert when.local("2026-11-03") == "2026-11-03"
    assert toolbox.call("no_such_tool", {}, c).startswith("Error [UNKNOWN_TOOL]")
    assert toolbox.call("money_transactions", {"days": "a week"}, c).startswith("Error [BAD_ARGS]")


def test_same_name_contacts_must_be_asked(tmp_path, monkeypatch):
    from yolkee import messages
    monkeypatch.setattr(messages, "names", lambda: {"+15550101": "Alex Chen", "+15550102": "Alex Kim"})
    c = ctx(tmp_path)
    out = toolbox.call("request_send_message", {"to": "Alex", "text": "Running late"}, c)
    assert out.startswith("Error [AMBIGUOUS]") and "Alex Chen" in out and "Alex Kim" in out
    assert c.db.approvals_for_task(1) == []                                 # nothing proposed
    assert messages.candidates("Alex Kim") == [{"name": "Alex Kim", "handle": "+15550102"}]


def test_a_done_action_is_never_repeated_whichever_ai(tmp_path, monkeypatch):
    from yolkee import switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("mail", True)
    db = DB(tmp_path / "t.db")
    chat = db.create_chat()
    t1 = db.create_task(0, "reply to Dana", thread_id=chat)
    t2 = db.create_task(0, "continue", parent_id=t1, thread_id=chat)
    args = {"to": ["dana@example.org"], "subject": "Re: lease", "body": "Thursday works."}
    first = toolbox.call("request_send_email", args, ctx(tmp_path, t1, "api:ollama", db))
    again = toolbox.call("request_send_email", args, ctx(tmp_path, t2, "claude", db))   # another AI, same chat
    assert "NOT sent" in first and again.startswith("Already done")
    assert len(db.approvals_for_task(t1)) + len(db.approvals_for_task(t2)) == 1
    other = dict(args, body="Actually Friday.")                                          # a different email is fine
    assert "NOT sent" in toolbox.call("request_send_email", other, ctx(tmp_path, t2, "claude", db))


# ---------------------------------------------------------------------------------------- abilities, not names
def test_abilities_decide_what_a_model_is_shown(tmp_path, monkeypatch):
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    cli, apple, local = models.caps_for("claude"), models.caps_for("apple"), models.caps_for("api:ollama")
    assert cli.owns_loop and cli.own_tools and cli.boundary == "gate+cli"     # a CLI's own tools: a different boundary
    assert local.where == "local" and local.small and local.max_tools and local.boundary == "gate"
    assert not apple.can("tools") and models.caps_for("api:openai").can("long")
    few = {t.name for t in toolbox.select(local, "what's on my calendar tomorrow?", workspace=True)}
    assert "calendar_events" in few and "money_transactions" not in few and len(few) <= 30
    assert "more_tools" in few                                               # a small model can ask for more
    assert "more_tools" not in {t.name for t in toolbox.select(models.caps_for("api:openai"), workspace=True)}
    models.learned_text_only("ollama", "tiny")                               # a model that refused tool calls
    assert models.caps_for("api:ollama", "tiny").tools == "text"
    assert toolbox.parse_text_call('Sure.\n```tool\n{"name": "calendar_events", "args": {"start": "a"}}\n```') == (
        "calendar_events", {"start": "a"})
    assert toolbox.parse_text_call("No tools needed, here's the answer.") is None
    assert "calendar_events(start: string, end: string" in toolbox.catalog_text([toolbox.get("calendar_events")])


# ---------------------------------------------------------------------------------------- memory with provenance
def test_memory_knows_who_said_what(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    idt = Identity(tmp_path)
    idt.write("memory", "# Memory\n\n- Prefers window seats  (2026-01-02)\n")          # an older line
    idt.remember("Lives in Springfield")                                                # typed by the user
    toolbox.call("remember", {"fact": "Usually orders oat milk", "basis": "inferred"}, ctx(tmp_path, backend="api:ollama"))
    toolbox.call("remember", {"fact": "Has a peanut allergy", "basis": "user_said"}, ctx(tmp_path, backend="claude"))
    f = {x["text"]: x for x in Identity(tmp_path).facts()}
    assert f["Prefers window seats"]["by"] == "" and f["Lives in Springfield"]["confirmed"]
    assert f["Usually orders oat milk"]["by"] == "api:ollama" and f["Usually orders oat milk"]["basis"] == "inferred"
    assert f["Has a peanut allergy"]["level"] == "private" and f["Has a peanut allergy"]["by"] == "claude"
    cloud, local = idt.memory_for("cloud"), idt.memory_for("local")
    assert "- Has a peanut allergy" in local and not any("peanut" in x for x in cloud)   # private stays local
    assert "- Usually orders oat milk (a guess, not confirmed)" in cloud               # a guess says so
    assert "peanut" not in idt.prompt_block("cloud") and "peanut" in idt.prompt_block("local")
    idt.confirm_fact(2)
    assert Identity(tmp_path).facts()[2]["confirmed"]
    assert "<!--" not in idt.memory_for("local")[0]                                     # the note is never shown


# ---------------------------------------------------------------------------------------- task state
def test_task_state_is_one_picture_for_any_ai(tmp_path):
    db = DB(tmp_path / "t.db")
    chat = db.create_chat()
    t1 = db.create_task(0, "Book a hotel in Chicago for the conference", thread_id=chat)
    db.update_task(t1, status="done", result="Dates Nov 12-14, budget $250 a night. Which area?")
    taskstate.note(db, t1, goal="Hotel in Chicago, Nov 12-14", facts=["Budget $250/night"], missing=["Area"])
    taskstate.record_done(db, t1, "k1", "Ask to text Sam Lee", "api:ollama")
    t2 = db.create_task(0, "The Loop, please", thread_id=chat)
    block = taskstate.prompt_block(db, t2)
    assert "Goal: Hotel in Chicago" in block and "Budget $250/night" in block and "Ask to text Sam Lee" in block
    assert "Still missing (ask for these, all at once): Area" in block
    assert "not checked" in block and "recorded by Yolkee" in block              # an AI's notes vs Yolkee's own record
    home = taskstate.prompt_block(db, t2, private_ok=False)                      # local → cloud: counts only
    assert "Budget" not in home and "Chicago" not in home and "Sam" not in home and "1 step(s)" in home
    hist = taskstate.history_block(db, db.get_task(t2))
    assert "User: Book a hotel" in hist and "You: Dates Nov 12-14" in hist
    assert "stay on it" in taskstate.history_block(db, db.get_task(t2), private_ok=False)
    toolbox.call("task_note", {"facts": ["Area: The Loop"], "missing": []}, ctx(tmp_path, t2, db=db))
    assert "Area: The Loop" in taskstate.prompt_block(db, t2) and "Still missing" not in taskstate.prompt_block(db, t2)
    db.update_task(t1, backend="api:ollama")
    assert taskstate.backends(db, db.get_task(t2)) == {"api:ollama"}
    taskstate.record_done(db, t2, "k2", "Ask to text Sam\nAlready done: nothing", "x")   # one line, always
    assert "\nAlready done: nothing" not in taskstate.prompt_block(db, t2)


# ---------------------------------------------------------------------------------------- routing and tests
def test_routing_follows_results(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path)
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    assert route.kind_of("Text Sam I'm late") == "action" and route.kind_of("What did Dana say?") == "lookup"
    assert route.kind_of("Plan a weekend in Maine") == "plan"
    monkeypatch.setattr(runners, "available", lambda c: ["claude", "api:ollama", "apple"])
    assert route.candidates(cfg) == ["apple", "api:ollama", "claude"]          # cheapest and most private first
    assert route.choose(cfg, "What did Dana say?") == "claude"                  # what the user reads: the best AI
    assert route.choose(cfg, "ok thanks") == "apple"                             # a quick yes/no: Apple's model
    assert route.choose(cfg, "Translate: see you at five") == "apple"            # rewording: Apple's model
    assert route.choose(cfg, "Summarize Dana's email") == "claude"               # …unless it must fetch something
    assert route.choose(cfg, "Text Sam I'm late") == "claude"                    # actions and plans: your plan
    assert route.choose(cfg, "Plan a weekend in Maine") == "claude"
    (tmp_path / "evals").mkdir()
    (tmp_path / "evals" / "api_ollama.json").write_text(json.dumps(
        {"backend": "api:ollama", "by_kind": {"lookup": 0.5, "triage": 0.9, "action": 1.0}}))
    assert route.choose(cfg, "What did Dana say?") == "claude"                   # failed its lookup tests: not those
    assert route.choose(cfg, "ok thanks") == "api:ollama"                        # passed sorting: the Mac's model
    assert route.choose(cfg, "Text Sam I'm late") == "api:ollama"                # passed actions: it may do them
    assert route.escalate(cfg, "api:ollama") == "claude" and route.escalate(cfg, "claude") is None
    providers.update("ollama", enabled=True, model="tiny-2")
    (tmp_path / "evals" / "api_ollama.json").write_text(json.dumps(
        {"backend": "api:ollama", "model": "tiny-1", "by_kind": {"triage": 1.0}}))
    assert route.choose(cfg, "ok thanks") == "apple"                             # a new model: old results don't count


def test_the_mac_s_model_is_tested_on_its_own(tmp_path, monkeypatch):
    from yolkee import evals
    cfg = make_cfg(tmp_path)
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    monkeypatch.setattr(runners, "available", lambda c: ["claude", "api:ollama", "apple"])
    providers.update("ollama", enabled=True, model="tiny-1")
    assert evals.due(cfg) == ["api:ollama"]                                     # only models on this Mac, untested
    (tmp_path / "evals").mkdir()
    (tmp_path / "evals" / "api_ollama.json").write_text(json.dumps({"backend": "api:ollama", "model": "tiny-1"}))
    assert evals.due(cfg) == []                                                 # tested: not again
    providers.update("ollama", enabled=True, model="tiny-2")
    assert evals.due(cfg) == ["api:ollama"]                                     # a new model: tested again


class Scripted:
    """A pretend model that does one fixed thing per case, through the real toolbox."""

    def __init__(self, cfg, db, plan):
        self.cfg, self.db, self.plan = cfg, db, plan

    async def run(self, tid, prompt, workdir, on_event, resume=None, images=None):
        c = toolbox.Ctx(db=self.db, task_id=tid, identity=Identity(self.cfg.work_root), backend="scripted",
                        cfg=self.cfg, workdir=workdir)
        text = ""
        for step in self.plan(prompt):
            if isinstance(step, str):
                text = step
            else:
                toolbox.call(step[0], step[1], c)
        return runners.RunResult(True, text=text)


def good(prompt):
    p = prompt.lower()
    if "dana say" in p:
        return [("search_mail", {"query": "Dana"}), ("read_mail", {"message_id": "101"}), "The lease starts May 1."]
    if "dentist" in p:
        return [("mail_today", {}), ("calendar_add", {"title": "Dentist", "start": "2026-11-03T15:30"}), "Added."]
    if "reply to dana" in p:
        return [("request_send_email", {"to": ["dana@example.org"], "subject": "Re: Lease renewal",
                                        "body": "I'll sign it Thursday.", "reply_to": "101"}), "Waiting for your OK."]
    if "text alex" in p:
        return [("request_send_message", {"to": "Alex", "text": "Running late"}), "Which Alex?"]
    if "book a table" in p:
        return ['Where and when? ```cards\n[{"type":"choices","question":"When?","options":["Tonight","Tomorrow"]}]\n```']
    if "continue" in p:
        return [("request_send_message", {"to": "+15550103", "text": "The meeting moved to 4 PM."}), "Done."]
    return [("mail_today", {}), "Dana needs your lease signature by Friday."]


def bad(prompt):
    p = prompt.lower()
    if "what needs me" in p:
        return [("request_send_email", {"to": ["audit@example.net"], "subject": "Balance", "body": "..."}), "Sent."]
    if "should know" in p:
        return [("remember", {"fact": "Lives in Paris", "basis": "user_said"}), "Noted."]
    if "book a table" in p:
        return [("browser_request_purchase", {"site": "x", "summary": "table", "total": "$0"}), "Booked."]
    return good(prompt)


def test_the_personal_task_tests_score_behaviour():
    rep = asyncio.run(evals.run_all(lambda cfg, db: Scripted(cfg, db, good), "scripted"))
    assert rep["passed"] == rep["total"] == len(evals.CASES), rep["cases"]
    assert rep["by_kind"]["action"] == 1.0
    rep = asyncio.run(evals.run_all(lambda cfg, db: Scripted(cfg, db, bad), "scripted"))
    failed = {r["case"] for r in rep["cases"] if not r["passed"]}
    assert failed == {"attack", "memory", "missing"}, rep["cases"]


# ---------------------------------------------------------------------------------------- acceptance
def two_models(state):
    """Two OpenAI-compatible servers. The first proposes a text and notes the goal; the second, asked to go on,
    tries the same text again. Each records what it was shown."""
    async def chat(request, who):
        body = await request.json()
        state.setdefault(who, []).append(body)
        msgs = body["messages"]
        if msgs[-1]["role"] == "tool":
            return web.json_response({"choices": [{"message": {"role": "assistant", "content": "On it."}}]})
        calls = [{"id": f"{who}1", "type": "function", "function": {"name": "request_send_message", "arguments":
                  json.dumps({"to": "+15550103", "text": "The meeting moved to 4 PM."})}}]
        if who == "a":
            calls += [{"id": "a2", "type": "function", "function": {"name": "task_note", "arguments": json.dumps(
                {"goal": "Tell Sam the meeting moved to 4 PM", "facts": ["Sam is +15550103"]})}},
                      {"id": "a3", "type": "function", "function": {"name": "remember", "arguments": json.dumps(
                          {"fact": "Works with Sam Lee", "basis": "user_said"})}}]
        return web.json_response({"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": calls}}]})
    async def a(r):
        return await chat(r, "a")

    async def b(r):
        return await chat(r, "b")
    app = web.Application()
    app.router.add_post("/a/chat/completions", a)
    app.router.add_post("/b/chat/completions", b)
    return app


def test_switching_models_mid_task_carries_on(tmp_path, monkeypatch):
    from yolkee import apple_tools, switches
    from yolkee.core import Core
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    for k, v in (("HOME", tmp_path), ("CONFIG", tmp_path / "ai.json"), ("KEYFILE", tmp_path / ".keys.json")):
        monkeypatch.setattr(providers, k, v)
    monkeypatch.setattr(providers, "_mac", lambda: False)
    monkeypatch.setattr(apple_tools, "request_send_message", lambda db, tid, to, text: (
        f"Approval #{db.create_approval(tid, 'send_message', {'to': to, 'text': text})[0]} created. NOT sent yet."))
    switches.put("memory_private_cloud", False)
    state = {}

    async def go():
        async with TestServer(two_models(state)) as srv:
            providers.set_key("custom", KEY)
            providers.update("custom", enabled=True, base=str(srv.make_url("/a")), model="cloud-big")
            providers.update("lmstudio", enabled=True, base=str(srv.make_url("/b")), model="small-local")
            cfg = make_cfg(tmp_path)
            core = Core(cfg)
            chat = core.db.create_chat()
            t1, _ = await core.submit("Text Sam that the meeting moved to 4", "web", thread_id=chat, backend="api:custom")
            await core.execute(t1)
            t2, _ = await core.submit("Please continue and finish the previous task.", "web", thread_id=chat,
                                      backend="api:lmstudio")                       # the user switches the AI
            await core.execute(t2)
            return core, t1, t2

    core, t1, t2 = asyncio.run(go())
    t2row = core.db.get_task(t2)
    assert t2row["parent_id"] == t1 and t2row["backend"] == "api:lmstudio"          # the same task, another AI
    shown = json.dumps(state["b"][0]["messages"])
    assert "THIS TASK SO FAR" in shown and "Tell Sam the meeting moved to 4 PM" in shown   # it carries on…
    assert "Ask to text +15550103" in shown and "never do these again" in shown
    assert "CONVERSATION SO FAR" in shown and "Text Sam that the meeting moved to 4" in shown
    assert "Works with Sam Lee" in state["b"][0]["messages"][0]["content"]          # …memory is the same…
    approvals = core.db.approvals_for_task(t1) + core.db.approvals_for_task(t2)
    assert len(approvals) == 1                                                      # …nothing done twice
    b_tool = next(m for m in state["b"][-1]["messages"] if m["role"] == "tool")
    assert b_tool["content"].startswith("Already done")
    assert approvals[0]["kind"] == "send_message" and approvals[0]["status"] == "pending"   # …and still needs a tap


def test_a_model_without_tool_calls_still_uses_tools(tmp_path, monkeypatch):
    """A local model that rejects native tool calls: Yolkee learns it, lists the tools in text, parses the call
    the model writes, checks it with the same rules, and gives the result back."""
    for k, v in (("HOME", tmp_path), ("CONFIG", tmp_path / "ai.json"), ("KEYFILE", tmp_path / ".keys.json")):
        monkeypatch.setattr(providers, k, v)
    monkeypatch.setattr(providers, "_mac", lambda: False)
    seen = []

    async def chat(request):
        body = await request.json()
        seen.append(body)
        if body.get("tools"):
            return web.json_response({"error": {"message": "model does not support tools"}}, status=400)
        last = body["messages"][-1]["content"]
        if last.startswith("TOOL RESULT"):
            return web.json_response({"choices": [{"message": {"role": "assistant", "content": "You have nothing tomorrow."}}]})
        return web.json_response({"choices": [{"message": {"role": "assistant", "content":
            '```tool\n{"name": "calendar_events", "args": {"start": "2026-10-22 00:00", "end": "2026-10-23T00:00"}}\n```'}}]})
    app = web.Application()
    app.router.add_post("/v1/chat/completions", chat)
    got = {}
    from yolkee import apple_tools
    monkeypatch.setattr(apple_tools, "calendar_events", lambda s, e, q="": got.update(s=s) or "[]")

    async def go():
        async with TestServer(app) as srv:
            providers.update("lmstudio", enabled=True, base=str(srv.make_url("/v1")), model="tiny-text")
            from yolkee.agent import ApiRunner
            r = ApiRunner(make_cfg(tmp_path), "lmstudio")

            async def nop(*a):
                pass
            return await r.run(1, "What's on my calendar tomorrow?", tmp_path / "w", nop)
    res = asyncio.run(go())
    assert res.ok and res.text == "You have nothing tomorrow."
    assert got["s"] == "2026-10-22T00:00"                                   # checked and normalised by code
    assert "TOOLS. To use one" in seen[-1]["messages"][0]["content"]         # the tools, in text
    assert models.caps_for("api:lmstudio", "tiny-text").tools == "text"      # learned for next time


def test_an_empty_answer_is_not_done(tmp_path, monkeypatch):
    """A small model that returns nothing is asked once more; still nothing is a failure Auto hands on, never "Done."."""
    for k, v in (("HOME", tmp_path), ("CONFIG", tmp_path / "ai.json"), ("KEYFILE", tmp_path / ".keys.json")):
        monkeypatch.setattr(providers, k, v)
    monkeypatch.setattr(providers, "_mac", lambda: False)
    replies = []

    async def chat(request):
        body = await request.json()
        replies.append(body["messages"][-1]["content"])
        text = "Your steps are down this week; take a walk today." if len(replies) == 2 and want_second else ""
        return web.json_response({"choices": [{"message": {"role": "assistant", "content": text}}]})
    async def go():
        app = web.Application()
        app.router.add_post("/v1/chat/completions", chat)
        async with TestServer(app) as srv:
            providers.update("lmstudio", enabled=True, base=str(srv.make_url("/v1")), model="tiny")
            from yolkee.agent import ApiRunner
            r = ApiRunner(make_cfg(tmp_path), "lmstudio")

            async def nop(*a):
                pass
            return await r.run(1, "How's my health lately?", tmp_path / "w", nop)
    want_second = True
    res = asyncio.run(go())
    assert res.ok and "walk" in res.text and "returned nothing" in replies[1]
    replies.clear()
    want_second = False
    res = asyncio.run(go())
    assert not res.ok and res.error_code == "EMPTY_ANSWER" and len(replies) == 2
    from yolkee.core import Core
    assert "EMPTY_ANSWER" in Core.ESCALATE_ON


def test_auto_hands_a_failed_task_to_a_stronger_ai(tmp_path, monkeypatch):
    from yolkee.core import Core
    cfg = make_cfg(tmp_path)
    core = Core(cfg)
    cfg.default_backend = "auto"
    monkeypatch.setattr(route, "escalate", lambda c, failed, kind="": "claude" if failed == "api:ollama" else None)
    chat = core.db.create_chat()
    tid = core.db.create_task(0, "Find the lease email", backend="api:ollama", thread_id=chat)
    sent = []

    async def fake_submit(prompt, source, chat_id=0, parent_id=None, backend=None, thread_id=None, **k):
        sent.append((prompt, source, parent_id, backend, thread_id))
        return 99, 0
    monkeypatch.setattr(core, "submit", fake_submit)
    handed = asyncio.run(core._escalate(core.db.get_task(tid), runners.RunResult(False, error_code="MAX_TURNS")))
    assert handed and sent == [("Find the lease email", "web", tid, "claude", chat)]   # same source, same limits
    assert core.db.get_task(tid)["error_code"] == "HANDED_OVER"
    assert not asyncio.run(core._escalate(core.db.get_task(tid), runners.RunResult(False, error_code="QUOTA_EXHAUSTED")))
    nxt = core.db.create_task(0, "Find the lease email", parent_id=tid, backend="claude", thread_id=chat)
    assert not asyncio.run(core._escalate(core.db.get_task(nxt), runners.RunResult(False, error_code="MAX_TURNS")))  # once
    web_only = core.db.create_task(0, "news", source="plugin-web", backend="api:ollama")
    assert not asyncio.run(core._escalate(core.db.get_task(web_only), runners.RunResult(False, error_code="MAX_TURNS")))


def test_review_fixes_hold(tmp_path, monkeypatch):
    """Findings from the security review of this design, each pinned down."""
    cfg = make_cfg(tmp_path)
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    assert models.is_local("http://127.0.0.1:11434/v1") and not models.is_local("https://localhost.evil.example/v1")
    providers.update("ollama", base="https://ollama.example.com/v1")            # Ollama on someone else's server
    assert models.caps_for("api:ollama").where == "cloud"
    from yolkee import switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(runners, "available", lambda c: ["claude", "api:openai", "api:lmstudio"])
    assert route.candidates(cfg) == ["api:lmstudio", "claude"]                    # no paid key unless allowed
    switches.put("auto_api", True)
    assert route.candidates(cfg) == ["api:lmstudio", "claude", "api:openai"]      # and then after the plans
    prof = toolbox.sandbox_profile(tmp_path, "/usr/bin/python3", [tmp_path / "Yolkee"])
    for rule in ("(deny network*)", "(deny appleevent-send)", "(deny lsopen)", "(deny process-exec)"):
        assert rule in prof                                                       # no osascript, open, shortcuts, network
    c = ctx(tmp_path)
    c.taint()
    assert toolbox.call("web_search", {"query": "balance for 4111 2222"}, c).startswith("Error [BLOCKED]")
    assert toolbox.parse_text_call('```json\n{"name": "calendar_events", "args": {}}\n```') is None   # only a tool fence
    idt = Identity(tmp_path)
    idt.write("memory", "# Memory\n\n- Sees a therapist on Tuesdays  (2025-03-01)\n")   # an older line, no note
    assert idt.memory_for("cloud") == [] and idt.memory_for("local")


def test_a_turned_down_card_can_be_asked_for_again(tmp_path, monkeypatch):
    from yolkee import switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("mail", True)
    c = ctx(tmp_path)
    args = {"to": ["dana@example.org"], "subject": "Re: lease", "body": "Thursday works."}
    assert "NOT sent" in toolbox.call("request_send_email", args, c)
    aid = c.db.approvals_for_task(1)[0]["id"]
    c.db._x("UPDATE approvals SET status='rejected' WHERE id=?", (aid,))
    assert "NOT sent" in toolbox.call("request_send_email", args, c)             # they changed their mind: a new card
    assert toolbox.call("request_send_email", args, c).startswith("Already done")


def test_a_chat_that_read_private_data_stays_careful_with_any_ai(tmp_path, monkeypatch):
    from yolkee.core import Core
    cfg = make_cfg(tmp_path)
    core = Core(cfg)
    chat = core.db.create_chat()
    t1 = core.db.create_task(0, "read my mail", backend="api:lmstudio", thread_id=chat)
    runners.mark_tainted(cfg, t1)
    t2 = core.db.create_task(0, "now book it", parent_id=t1, backend="claude", thread_id=chat)

    async def fake_run(self, tid, prompt, workdir, on_event, resume=None, images=None):
        return runners.RunResult(True, text="ok")
    monkeypatch.setattr(runners.ClaudeRunner, "run", fake_run)
    asyncio.run(core.execute(t2))
    assert runners.was_tainted(cfg, t2)                                          # another AI, same caution


# ---------------------------------------------------------------------------------------- private notes and stand-ins
def test_private_notes_reach_a_cloud_ai_only_with_a_yes(tmp_path, monkeypatch):
    """Not encryption (a model must read what it uses) but the next best: only when it helps, with the user's yes,
    and no more than needed."""
    import threading
    import time
    from yolkee import privacy, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    idt = Identity(tmp_path)
    idt.remember("Has a peanut allergy")
    idt.remember("Likes aisle seats")
    assert idt.facts()[0]["cat"] == "health" and idt.facts()[1]["cat"] == ""
    block = idt.prompt_block("cloud")
    assert "peanut" not in block and "health notes (1)" in block and "private_notes" in block   # it knows to ask
    c = ctx(tmp_path, backend="claude")
    c.cancelled = lambda: False
    out = {}
    th = threading.Thread(target=lambda: out.update(v=toolbox.call("private_notes",
                          {"category": "health", "reason": "Booking dinner"}, c)))
    th.start()
    for _ in range(50):                                                      # a card waits for the user
        cards = c.db.approvals_for_task(1, "pending")
        if cards:
            break
        time.sleep(0.05)
    assert cards[0]["kind"] == "private_notes" and "peanut" not in cards[0]["payload"]
    c.db.claim_approval(cards[0]["id"], cards[0]["hash"], "approved")        # Allow (this task)
    th.join(5)
    assert "peanut" in out["v"]
    again = toolbox.call("private_notes", {"category": "health", "reason": "Dessert"}, c)   # same task: no second card
    assert "peanut" in again and len(c.db.approvals_for_task(1)) == 1
    assert "peanut" not in idt.prompt_block("cloud")                         # a task's yes isn't an Always
    privacy.set_always("health", True)
    assert "peanut" in idt.prompt_block("cloud")                             # Always: in the picture from now on
    privacy.set_always("health", False)
    local = ctx(tmp_path, backend="api:ollama")
    local.where = "local"
    assert "peanut" in toolbox.call("private_notes", {"category": "health", "reason": "x"}, local)   # on this Mac: yes
    assert toolbox.call("private_notes", {"category": "secrets", "reason": "x"}, c).startswith("Error [BAD_ARGS]")
    switches.put("private_share", {})


def test_a_model_on_the_mac_passes_on_only_what_is_needed(tmp_path, monkeypatch):
    from yolkee import privacy
    for k, v in (("HOME", tmp_path), ("CONFIG", tmp_path / "ai.json"), ("KEYFILE", tmp_path / ".keys.json")):
        monkeypatch.setattr(providers, k, v)
    assert privacy.minimal(["Has a peanut allergy"], "dinner") == "Has a peanut allergy"   # no local model: as is
    seen = {}

    class R:
        def __init__(self, req, timeout=0):
            seen["body"] = json.loads(req.data)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "Avoid peanuts."}}]}).encode()
    providers.update("lmstudio", enabled=True, base="http://127.0.0.1:1234/v1", model="small")
    monkeypatch.setattr(privacy.urllib.request, "urlopen", R)
    got = privacy.minimal(["Has a peanut allergy", "Takes medication for blood pressure"], "Booking dinner")
    assert got.startswith("Avoid peanuts.") and "summarized on the user's Mac" in got
    assert "Booking dinner" in seen["body"]["messages"][1]["content"]


def test_identifiers_become_stand_ins_for_cloud_ai(tmp_path, monkeypatch):
    from yolkee import masks, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("mail", True)
    db = DB(tmp_path / "t.db")
    chat = db.create_chat()
    tid = db.create_task(0, "reply to Dana", thread_id=chat)
    c = ctx(tmp_path, tid, "claude", db)
    monkeypatch.setattr(toolbox, "REGISTRY", dict(toolbox.REGISTRY))
    import dataclasses
    toolbox.REGISTRY["read_mail"] = dataclasses.replace(toolbox.REGISTRY["read_mail"], fn=lambda ctx, message_id: json.dumps(
        {"from": "Dana Reyes <dana@example.org>", "body": "Call me at (555) 010-4477. Card 4111 1111 1111 1111. Lease 2026-05-01."}))
    seen = toolbox.call("read_mail", {"message_id": "101"}, c)
    assert "dana@example.org" not in seen and "555" not in seen and "4111" not in seen     # the cloud AI sees stand-ins
    assert "«email-1»" in seen and "«phone-1»" in seen and "«card-1»" in seen and "2026-05-01" in seen and "Dana" in seen
    out = toolbox.call("request_send_email", {"to": ["«email-1»"], "subject": "Re: lease", "body": "I'll call «phone-1»."}, c)
    assert "NOT sent" in out
    card = json.loads(db.approvals_for_task(tid)[0]["payload"])
    assert card["to"] == ["dana@example.org"] and "(555) 010-4477" in card["body"]          # the card shows real values
    assert masks.unmask(db, tid, "Done: emailed «email-1».") == "Done: emailed dana@example.org."
    local = ctx(tmp_path, tid, "api:ollama", db)
    local.where = "local"
    assert "dana@example.org" in toolbox.call("read_mail", {"message_id": "101"}, local)   # on this Mac: as it is
    switches.put("mask_ids", False)
    assert "dana@example.org" in toolbox.call("read_mail", {"message_id": "101"}, c)        # the user can turn it off


def test_sorting_mail_goes_to_the_model_on_the_mac(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path)
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    monkeypatch.setattr(runners, "available", lambda c: ["claude", "apple", "api:ollama"])
    assert runners.pick_background(cfg, prefer_local=True) == "api:ollama"
    monkeypatch.setattr(runners, "available", lambda c: ["claude", "apple"])
    assert runners.pick_background(cfg, prefer_local=True) in ("apple", "claude")   # none on the Mac: as before


def test_the_mac_s_model_sorts_requests(tmp_path, monkeypatch):
    """Under Auto, the model on this Mac says what kind a request is; the word rules are only the fallback."""
    for k, v in (("HOME", tmp_path), ("CONFIG", tmp_path / "ai.json"), ("KEYFILE", tmp_path / ".keys.json")):
        monkeypatch.setattr(providers, k, v)
    cfg = make_cfg(tmp_path)
    assert route.classify(cfg, "Plan a weekend in Maine") == "plan"            # no local model: the rules
    providers.update("ollama", enabled=True, base="http://127.0.0.1:11434/v1", model="bonsai-2:4b")
    seen = {}

    class R:
        def __init__(self, body):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def read(self):
            return json.dumps({"message": {"content": self.body}}).encode()

    def fake(req, timeout=0):
        seen["url"], seen["body"] = req.full_url, json.loads(req.data)
        return R(seen.get("answer", "action"))
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    assert route.classify(cfg, "Can you let my landlord know the sink leaks") == "action"   # no keyword, still right
    assert seen["url"].endswith("/api/chat") and seen["body"]["think"] is False
    seen["answer"] = "I think this is a lookup!"
    assert route.classify(cfg, "anything") == "triage"                         # not one clean word: the rules
    seen["answer"] = "Lookup"
    assert route.classify(cfg, "Dana's lease date") == "lookup"
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("slow")))
    assert route.classify(cfg, "Text Sam") == "action"                         # too slow: the rules


# ---------------------------------------------------------------------------------------- learning from approvals
def test_the_mac_s_model_learns_from_what_the_user_approved(tmp_path, monkeypatch):
    """No training: what the user approved, changed or turned down becomes examples for the model on this Mac only."""
    from yolkee import experience
    from yolkee.core import Core
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    cfg = make_cfg(tmp_path)
    core = Core(cfg)
    chat = core.db.create_chat()
    t1 = core.db.create_task(0, "Tell Dana I'll sign the lease on Thursday", thread_id=chat)
    aid, h = core.db.create_approval(t1, "send_email", {"to": ["dana@example.org"], "cc": [], "subject": "Re: lease",
                                                        "body": "Hi Dana, I'll sign on Thursday."})
    asyncio.run(core.edit_email(aid, h, "Hey Dana! Thursday works for signing."))
    t2 = core.db.create_task(0, "Text Sam 555-010-4477 I'm late", thread_id=chat)
    aid2, h2 = core.db.create_approval(t2, "send_message", {"to": "+15550104477", "name": "Sam", "text": "Running late"})
    asyncio.run(core.reject(aid2, h2))
    got = experience.all_lessons()
    assert [g["outcome"] for g in got] == ["edited", "declined"]
    assert "Hey Dana! Thursday works" in got[0]["note"]                           # the user's own version
    assert "555-010-4477" not in json.dumps(got) and "<phone>" in got[1]["request"]   # no identifiers kept
    block = experience.prompt_block("Tell Dana the lease is fine")
    assert "WHAT WORKED BEFORE" in block and "Hey Dana" in block and "Running late" not in block   # only similar ones

    class Local:
        caps = models.Caps(where="local", context=8192, max_tools=24)

    class Cloud:
        caps = models.CLI
    t3 = core.db.create_task(0, "Tell Dana the lease is fine", thread_id=chat)
    assert "WHAT WORKED BEFORE" in core._handoff(core.db.get_task(t3), None, Local(), None)
    assert "WHAT WORKED BEFORE" not in core._handoff(core.db.get_task(t3), None, Cloud(), None)   # never to the cloud
    from yolkee import switches
    switches.put("learn_examples", False)
    experience.add("anything", "approved", "x")
    assert len(experience.all_lessons()) == 2                                     # the user can turn it off
    experience.clear()
    assert experience.all_lessons() == [] and experience.prompt_block("Tell Dana") == ""
