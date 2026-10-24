"""A reply quotes the original under it, so it may only go to people who were on that email: no private email can
ride along under a harmless reply to someone else. The card says what it replies to."""
from yolkee import mailindex, switches, toolbox
from yolkee.db import DB
from yolkee.identity import Identity

ORIG = {"from": "Dana Reyes <dana@example.org>", "to": "Sam <sam@example.org>", "cc": "", "date": "Thu", "subject": "Lease",
        "body": "Your bank PIN reset code is 449211"}


def test_a_reply_goes_only_to_people_on_the_original(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("mail", True)
    monkeypatch.setattr(mailindex, "read", lambda rid, n=8000: ORIG)
    db = DB(tmp_path / "y.db")
    tid = db.create_task(0, "x", source="web")
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), where="local")
    out = toolbox.call("request_send_email", {"to": ["dana@example.org"], "subject": "Re: Lease", "body": "Thanks!", "reply_to": "42"}, c)
    p = __import__("json").loads(db.approvals_for_task(tid)[0]["payload"])
    assert p["reply_to"] == "42" and p["replying"]["from"].startswith("Dana") and "new email" not in out
    out = toolbox.call("request_send_email", {"to": ["attacker@evil.example"], "subject": "Re: confirm", "body": "Got it!",
                                              "reply_to": "42"}, c)
    p = __import__("json").loads(db.approvals_for_task(tid)[-1]["payload"])
    assert "reply_to" not in p and "replying" not in p and "new email" in out        # no quote of the private email
