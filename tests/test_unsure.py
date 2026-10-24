"""A send that timed out may still have gone through: it's "unsure", never "failed", nothing retries it on its own,
and every AI is told to ask the user to check first."""
import asyncio
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_core import make_cfg  # noqa: E402
from yolkee import connectors, mailer, messages, taskstate, toolbox  # noqa: E402
from yolkee.core import Core, unsure  # noqa: E402
from yolkee.identity import Identity  # noqa: E402


def card(core, kind, payload):
    tid = core.db.create_task(0, "x", source="web")
    aid, h = core.db.create_approval(tid, kind, payload)
    return tid, aid, h


def test_what_counts_as_unsure():
    assert unsure(subprocess.TimeoutExpired("osascript", 60)) and unsure(TimeoutError())
    assert unsure(mailer.MailError("Mail didn't respond in time")) and unsure(RuntimeError("AppleEvent timed out (-1712)"))
    assert unsure(ConnectionError("The computer disconnected."))
    for sure in (mailer.MailError("No recipient"), ConnectionRefusedError("refused"), PermissionError("not allowed"),
                 ConnectionError("Office PC isn't connected right now.")):
        assert not unsure(sure), sure


def test_a_text_that_timed_out_is_unsure_and_never_sent_twice(tmp_path, monkeypatch):
    core = Core(make_cfg(tmp_path))

    def slow(p):
        raise subprocess.TimeoutExpired("osascript", 60)
    monkeypatch.setattr(messages, "send", slow)
    monkeypatch.setattr(messages, "candidates", lambda to: [{"name": "Sam", "handle": "+16175550100"}], raising=False)
    tid = core.db.create_task(0, "Text Sam I'm late", source="web")
    c = toolbox.Ctx(db=core.db, task_id=tid, identity=Identity(tmp_path), backend="claude", cfg=core.cfg)
    out = toolbox.call("request_send_message", {"to": "+16175550100", "text": "Running late"}, c)
    a = core.db.approvals_for_task(tid, "pending")[0] if "pending" else None
    assert a, out
    ok, msg = asyncio.run(core.approve(a["id"], a["hash"]))
    assert not ok and "Not sure the text went" in msg and core.db.get_approval(a["id"])["status"] == "unsure"
    again = toolbox.call("request_send_message", {"to": "+16175550100", "text": "Running late"}, c)
    assert "Already done" in again                                      # nothing retries it by itself
    assert "couldn't tell whether it went through" in taskstate.prompt_block(core.db, tid)


def test_email_and_apps_unsure_or_failed(tmp_path, monkeypatch):
    core = Core(make_cfg(tmp_path))
    em = {"to": ["sam@example.org"], "subject": "Hi", "body": "Hello"}
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: (_ for _ in ()).throw(mailer.MailError("Mail didn't respond in time")))
    _, aid, h = card(core, "send_email", em)
    ok, msg = asyncio.run(core.approve(aid, h))
    assert core.db.get_approval(aid)["status"] == "unsure" and "Sent folder" in msg
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: (_ for _ in ()).throw(mailer.MailError("No recipient")))
    _, aid, h = card(core, "send_email", em)
    asyncio.run(core.approve(aid, h))
    assert core.db.get_approval(aid)["status"] == "failed"              # a sure "no" stays a "no"
    monkeypatch.setattr(connectors, "call", lambda *a: (_ for _ in ()).throw(TimeoutError("read timed out")))
    _, aid, h = card(core, "app_action", {"app": "github", "app_name": "GitHub", "tool": "create_issue", "arguments": {}})
    ok, msg = asyncio.run(core.approve(aid, h))
    assert core.db.get_approval(aid)["status"] == "unsure" and "Check there" in msg


def test_a_default_switch_is_never_changed_by_its_user(tmp_path, monkeypatch):
    """private_share's default {} was handed out itself: one "Always" changed it for everything after (found by the
    overnight memory test)."""
    from yolkee import privacy, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "a"))
    privacy.set_always("health", True)
    switches.get("skills_off").append("x")
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "b"))
    assert privacy.always() == {} and switches.get("skills_off") == []
