"""Core tests. No Telegram, Claude Code or Codex needed. Run: .venv/bin/python -m pytest -q tests"""
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from yolkee import errors, runners  # noqa: E402
from yolkee.config import Config  # noqa: E402
from yolkee.db import DB, payload_hash  # noqa: E402
from yolkee.runners import ClaudeRunner, CodexRunner, describe_tool  # noqa: E402

FAKE_CLAUDE = ROOT / "tests" / "fake_claude.py"
FAKE_CODEX = ROOT / "tests" / "fake_codex.py"


def _launcher(tmp: Path, fake: Path) -> str:
    """The pretend CLI, started with this Python (not `python3` from PATH: an AI's PATH has the sandboxed one)."""
    tmp.mkdir(parents=True, exist_ok=True)
    w = tmp / f".{fake.stem}"
    if not w.exists():
        w.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n')
        w.chmod(0o755)
    return str(w)


def make_cfg(tmp: Path, timeout: int = 30, codex: bool = True) -> Config:
    FAKE_CLAUDE.chmod(0o755)
    FAKE_CODEX.chmod(0o755)
    return Config(
        bot_token="", allowed_user_id=1, work_root=tmp, allowed_dirs=[tmp],
        claude_bin=_launcher(tmp, FAKE_CLAUDE), codex_bin=_launcher(tmp, FAKE_CODEX) if codex else str(tmp / "missing-codex"),
        default_backend="auto", codex_search=True, python_bin="python3", allow_python=True,
        task_timeout=timeout, max_turns=10, db_path=tmp / "d.db", mail_from="", whisper_bin=None, whisper_model=None)


async def collect(runner, tmp, task_id=1):
    events = []

    async def on_event(k, t):
        events.append((k, t))
    return await runner.run(task_id, "find invoices", tmp / "w", on_event), events


def run(c):
    return asyncio.run(c)


def test_classify():
    assert errors.classify("You've hit your limit · resets 6pm") == "QUOTA_EXHAUSTED"
    assert errors.classify("You've hit your usage limit. Try again at 6:00 PM.") == "QUOTA_EXHAUSTED"
    assert errors.classify("Invalid API key · Please run /login") == "AUTH_REQUIRED"
    assert errors.classify("", "error_max_turns") == "MAX_TURNS"
    assert "ChatGPT plan" in errors.explain("QUOTA_EXHAUSTED", "codex")


def test_claude_success_and_api_key_removed(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-leak")
    monkeypatch.setenv("FAKE_ARGS_FILE", str(tmp_path / "a.json"))
    monkeypatch.setenv("FAKE_MODE", "ok")
    res, events = run(collect(ClaudeRunner(make_cfg(tmp_path)), tmp_path))
    assert res.ok and "a.pdf" in res.text and res.session_id == "sess-123" and res.denials == ["Bash"]
    assert ("tool", "Run: mdfind -onlyin ~/Documents invoice") in events
    info = json.loads((tmp_path / "a.json").read_text())
    assert info["has_api_key"] is False
    assert "--strict-mcp-config" in info["argv"] and "Bash(rm:*)" in info["argv"]


def test_claude_quota_auth_crash(tmp_path, monkeypatch):
    for mode, code in (("quota", "QUOTA_EXHAUSTED"), ("auth", "AUTH_REQUIRED")):
        monkeypatch.setenv("FAKE_MODE", mode)
        res, _ = run(collect(ClaudeRunner(make_cfg(tmp_path)), tmp_path))
        assert res.error_code == code
    monkeypatch.setenv("FAKE_MODE", "crash")
    res, _ = run(collect(ClaudeRunner(make_cfg(tmp_path)), tmp_path))
    assert not res.ok and "something broke" in res.error_detail


def test_codex_success_and_events(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-leak")
    monkeypatch.setenv("FAKE_CODEX_ARGS_FILE", str(tmp_path / "c.json"))
    monkeypatch.setenv("FAKE_CODEX_MODE", "ok")
    res, events = run(collect(CodexRunner(make_cfg(tmp_path)), tmp_path))
    assert res.ok and res.text == "Found 2 files: a.pdf, b.pdf" and res.session_id == "thread-abc"
    tools = [t for k, t in events if k == "tool"]
    assert tools == ["Run: mdfind -onlyin ~/Documents invoice", "Web search: Back Bay hotels",
                     "Ask approval to send email: Re: meeting"]
    info = json.loads((tmp_path / "c.json").read_text())
    argv = info["argv"]
    assert info["has_api_key"] is False
    assert argv[:2] == ["exec", "--json"] and "workspace-write" in argv
    assert any(a.startswith("mcp_servers.gate.command=") for a in argv)
    assert 'approval_policy="never"' in argv
    assert "TASK FROM THE USER" in argv[-1]


def test_codex_resume_cmd(tmp_path):
    cmd = CodexRunner(make_cfg(tmp_path)).build_cmd("go on", tmp_path, 3, resume="thread-abc")
    assert cmd[-3:] == ["resume", "thread-abc", "go on"]


def test_codex_quota(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CODEX_MODE", "quota")
    res, _ = run(collect(CodexRunner(make_cfg(tmp_path)), tmp_path))
    assert not res.ok and res.error_code == "QUOTA_EXHAUSTED"


def test_codex_refuses_api_key_login(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CODEX_MODE", "apikey")
    args_file = tmp_path / "c.json"
    monkeypatch.setenv("FAKE_CODEX_ARGS_FILE", str(args_file))
    res, _ = run(collect(CodexRunner(make_cfg(tmp_path)), tmp_path))
    assert res.error_code == "API_KEY_LOGIN" and not args_file.exists(), "must not start a task that bills per use"


def test_pick_backend(tmp_path, monkeypatch):
    from yolkee import whichai
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    cfg = make_cfg(tmp_path)
    assert runners.detected(cfg) == ["claude", "codex"]
    assert runners.available(cfg) == ["claude"]           # one cloud AI in use, picked once: the first
    assert runners.pick(cfg, "codex") == "codex"          # asked for by name: that one task
    assert runners.pick(cfg, None) == "claude"
    whichai.choose(cfg, "codex")
    assert runners.pick(cfg, None) == "codex" and cfg.default_backend == "codex"
    cfg2 = make_cfg(tmp_path, codex=False)
    cfg2.claude_bin = str(tmp_path / "missing")
    assert runners.pick(cfg2, None) is None


def test_cancel_and_timeout(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "slow")
    r = ClaudeRunner(make_cfg(tmp_path))

    async def go():
        t = asyncio.create_task(collect(r, tmp_path))
        await asyncio.sleep(1.5)
        t0 = time.time()
        assert await r.cancel()
        res, _ = await t
        return res, time.time() - t0
    res, took = run(go())
    assert res.error_code == "CANCELLED" and took < 7
    res, _ = run(collect(ClaudeRunner(make_cfg(tmp_path, timeout=2)), tmp_path))
    assert res.error_code == "TIMEOUT"


def test_cli_missing(tmp_path):
    cfg = make_cfg(tmp_path)
    cfg.claude_bin = str(tmp_path / "nope")
    res, _ = run(collect(ClaudeRunner(cfg), tmp_path))
    assert res.error_code == "CLI_NOT_FOUND"


def test_approval_rules(tmp_path):
    db = DB(tmp_path / "a.db")
    tid = db.create_task(1, "x")
    payload = {"to": ["a@b.com"], "cc": [], "subject": "s", "body": "b"}
    aid, h = db.create_approval(tid, "send_email", payload)
    assert h == payload_hash(payload)
    assert db.claim_approval(aid, "deadbeef", "approved") is None
    assert db.claim_approval(aid, h[:16], "approved") is not None
    assert db.claim_approval(aid, h[:16], "approved") is None


def test_gate_creates_approval_only(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_DB", str(tmp_path / "g.db"))
    monkeypatch.setenv("YOLKEE_TASK_ID", "7")
    import importlib
    import yolkee.gate_mcp as gate
    importlib.reload(gate)
    msg = gate.request_send_email(["wang@example.edu"], "Re: meeting", "Hi")
    assert "NOT sent" in msg                      # the same words from every AI's tools (toolbox.py)
    assert len(gate.db.approvals_for_task(7, "pending")) == 1
    assert gate.request_send_email(["not-an-email"], "s", "b").startswith("Error")


def test_describe_tool():
    assert describe_tool("WebSearch", {"query": "Boston hotel"}) == "Web search: Boston hotel"
    assert describe_tool("mcp__gate__request_send_email", {"subject": "Re: hi"}) == "Ask approval to send email: Re: hi"


def test_tasks_run_side_by_side(tmp_path, monkeypatch):
    """Different conversations run at the same time; one conversation stays in order."""
    import asyncio
    from yolkee.core import Core

    async def go():
        core = Core(make_cfg(tmp_path))
        live, peak, order = set(), [0], []

        async def fake_execute(tid):
            live.add(tid)
            peak[0] = max(peak[0], len(live))
            await asyncio.sleep(0.2)
            order.append(tid)
            live.discard(tid)
            core.db.update_task(tid, status="done")
        monkeypatch.setattr(core, "execute", fake_execute)
        w = asyncio.create_task(core.worker())
        a, b = core.db.create_chat(), core.db.create_chat()
        t1, _ = await core.submit("one", "web", thread_id=a)
        t2, _ = await core.submit("two", "web", thread_id=b)
        t3, _ = await core.submit("three", "web", thread_id=a)
        for _ in range(40):
            await asyncio.sleep(0.05)
            if len(order) == 3:
                break
        w.cancel()
        assert peak[0] >= 2                         # side by side
        assert order.index(t1) < order.index(t3)    # same chat: in order
    asyncio.run(go())


def test_gate_keeps_the_thread(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_DB", str(tmp_path / "g.db"))
    monkeypatch.setenv("YOLKEE_TASK_ID", "8")
    import importlib
    import yolkee.gate_mcp as gate
    from yolkee import mailindex
    monkeypatch.setattr(mailindex, "read", lambda rid, n=8000: {"from": "Prof. Wang <wang@example.edu>", "to": "me@example.org",
                                                                   "cc": "", "date": "", "subject": "Meeting", "body": ""})
    importlib.reload(gate)
    gate.request_send_email(["wang@example.edu"], "Re: meeting", "Sounds good", reply_to="4521")
    gate.request_send_email(["wang@example.edu"], "Hi", "New", reply_to="x; drop")
    a, b = gate.db.approvals_for_task(8, "pending")
    assert json.loads(a["payload"])["reply_to"] == "4521"
    assert "reply_to" not in json.loads(b["payload"])


def test_reply_threads_then_falls_back(tmp_path, monkeypatch):
    from yolkee import mailer
    from yolkee.core import Core
    calls = []
    monkeypatch.setattr(mailer, "_quoted", lambda mid: "\n\n> original")
    monkeypatch.setattr(mailer, "_osa", lambda script, *a, **k: calls.append(("reply" if script is mailer._REPLY else "new", a)) or found[0])
    found = ["ok"]
    assert mailer.reply_email("4521", ["a@b.com"], "Re: x", "Yes") is True
    kind, args = calls[-1]
    assert kind == "reply" and args[0] == "4521" and args[1] == "Yes\n\n> original" and args[6] == "0"
    found[0] = "notfound"
    assert mailer.reply_email("4521", ["a@b.com"], "Re: x", "Yes") is False
    assert mailer.reply_email("not-a-number", ["a@b.com"], "Re: x", "Yes") is False

    sent = []
    monkeypatch.setattr(mailer, "reply_email", lambda *a, **k: sent.append(("reply", a)) or replied[0])
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: sent.append(("new", a)) or "ok")
    replied = [True]

    async def go():
        core = Core(make_cfg(tmp_path))
        tid = core.db.create_task(1, "x")
        aid, h = core.db.create_approval(tid, "send_email", {"to": ["a@b.com"], "cc": [], "subject": "Re: x", "body": "Yes", "reply_to": "4521"})
        ok, _ = await core.approve(aid, h[:16])
        assert ok and [k for k, _ in sent] == ["reply"]
        replied[0] = False                       # the original is gone: a new email instead
        aid, h = core.db.create_approval(tid, "send_email", {"to": ["a@b.com"], "cc": [], "subject": "Re: x", "body": "Yes", "reply_to": "4521"})
        ok, _ = await core.approve(aid, h[:16])
        assert ok and [k for k, _ in sent] == ["reply", "reply", "new"]
        aid, h = core.db.create_approval(tid, "send_email", {"to": ["a@b.com"], "cc": [], "subject": "Hi", "body": "New"})
        await core.approve(aid, h[:16])
        assert [k for k, _ in sent][-1] == "new" and len(sent) == 4
    run(go())


def test_you_edit_the_email_yourself(tmp_path):
    from yolkee.core import Core

    async def go():
        core = Core(make_cfg(tmp_path))
        tid = core.db.create_task(1, "x")
        core.db.update_task(tid, status="awaiting_approval")
        aid, h = core.db.create_approval(tid, "send_email", {"to": ["a@b.com"], "cc": [], "subject": "Re: x", "body": "Old", "reply_to": "12"})
        same, h2 = await core.edit_email(aid, h[:16], "My own words")
        a = core.db.get_approval(aid)                          # the same card, your words: no second copy
        p = json.loads(a["payload"])
        assert same == aid and a["status"] == "pending" and p["body"] == "My own words" and p["reply_to"] == "12" and p["subject"] == "Re: x"
        assert a["hash"] == h2 != h and len(core.db.approvals_for_task(tid)) == 1
        try:
            await core.edit_email(aid, h[:16], "again")           # the old version can't be edited or sent any more
            raise AssertionError("stale edit")
        except ValueError:
            pass
        mid, mh = core.db.create_approval(tid, "send_message", {"to": "+15555550002", "name": "Sam", "text": "Hi"})
        _, mh2 = await core.edit_email(mid, mh[:16], "Hi Sam, Friday works")
        assert json.loads(core.db.get_approval(mid)["payload"])["text"] == "Hi Sam, Friday works"
        assert core.db.claim_approval(mid, mh2[:16], "approved")      # and it can be sent with the new hash
    run(go())


def test_a_reply_goes_to_everyone_on_it(tmp_path, monkeypatch):
    """Replying to a group email: everyone who was on it by default (never yourself); just the sender if asked."""
    monkeypatch.setenv("YOLKEE_DB", str(tmp_path / "g.db"))
    monkeypatch.setenv("YOLKEE_TASK_ID", "9")
    import importlib
    import yolkee.gate_mcp as gate
    from yolkee import mailer, mailindex, textme
    monkeypatch.setattr(mailindex, "read", lambda rid, n=8000: {"from": "Prof. Wang <wang@example.edu>",
                                                                   "to": "me@example.org, Ana <ana@example.edu>",
                                                                   "cc": "lab@example.edu", "date": "", "subject": "Plan", "body": ""})
    monkeypatch.setattr(mailer, "accounts", lambda: [{"email": "me@example.org"}])
    monkeypatch.setattr(textme, "my_keys", lambda: [])
    importlib.reload(gate)
    gate.request_send_email(["wang@example.edu"], "Re: Plan", "Works for me", reply_to="77")
    p = json.loads(gate.db.approvals_for_task(9, "pending")[0]["payload"])
    assert p["to"] == ["wang@example.edu"] and p["cc"] == ["ana@example.edu", "lab@example.edu"] and p["reply_to"] == "77"
    gate.request_send_email(["wang@example.edu"], "Re: Plan", "Just you", reply_to="77", only_sender=True)
    p = json.loads(gate.db.approvals_for_task(9, "pending")[1]["payload"])
    assert p["cc"] == [] and p["reply_to"] == "77"
