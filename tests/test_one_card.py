"""Changing a draft in chat ("make it 10:30 Zoom instead") leaves one card to approve, not one per change."""
from yolkee.db import DB


def _db(tmp_path):
    return DB(tmp_path / "y.db")


def test_a_new_draft_replaces_the_one_waiting(tmp_path):
    db = _db(tmp_path)
    chat = db.create_chat()
    mail = {"to": ["Dana@example.org"], "cc": [], "subject": "Re: Meeting", "body": "Tomorrow at 10?", "reply_to": "77"}
    t1 = db.create_task(0, "reply to Dana", thread_id=chat)
    a1, _ = db.create_approval(t1, "send_email", mail)
    db.update_task(t1, status="awaiting_approval")
    t2 = db.create_task(0, "make it 10:30", thread_id=chat)
    a2, _ = db.create_approval(t2, "send_email", {**mail, "body": "Tomorrow at 10:30?"})
    t3 = db.create_task(0, "and on Zoom", thread_id=chat)
    a3, _ = db.create_approval(t3, "send_email", {**mail, "body": "Tomorrow at 10:30 on Zoom?"})
    st = {a: db.get_approval(a)["status"] for a in (a1, a2, a3)}
    assert st == {a1: "superseded", a2: "superseded", a3: "pending"}
    assert db.get_approval(a1)["result"] == f"Replaced by #{a2}"
    assert db.get_task(t1)["status"] == "done"                 # nothing left to approve there


def test_other_people_and_other_chats_are_left_alone(tmp_path):
    db = _db(tmp_path)
    c1, c2 = db.create_chat(), db.create_chat()
    t1 = db.create_task(0, "text Mia", thread_id=c1)
    m1, _ = db.create_approval(t1, "send_message", {"to": "+15555550101", "name": "Mia", "text": "Running late"})
    e1, _ = db.create_approval(t1, "send_email", {"to": ["a@example.org"], "subject": "Hi", "body": "x"})
    t2 = db.create_task(0, "text Leo", thread_id=c1)
    db.create_approval(t2, "send_message", {"to": "+15555550102", "name": "Leo", "text": "Running late"})
    db.create_approval(t2, "send_email", {"to": ["b@example.org"], "subject": "Hi", "body": "x"})
    t3 = db.create_task(0, "text Mia too", thread_id=c2)
    db.create_approval(t3, "send_message", {"to": "+15555550101", "name": "Mia", "text": "On my way"})
    assert db.get_approval(m1)["status"] == "pending" and db.get_approval(e1)["status"] == "pending"
    t4 = db.create_task(0, "change it", thread_id=c1)
    db.create_approval(t4, "send_message", {"to": "+15555550101", "name": "Mia", "text": "10 minutes late"})
    assert db.get_approval(m1)["status"] == "superseded" and db.get_approval(e1)["status"] == "pending"
    db.create_approval(t4, "calendar_change", {"changes": []})          # not a draft to someone: never replaced
    db.create_approval(t4, "calendar_change", {"changes": []})
    assert len(db._x("SELECT id FROM approvals WHERE kind='calendar_change' AND status='pending'").fetchall()) == 2
