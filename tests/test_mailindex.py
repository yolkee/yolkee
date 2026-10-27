"""Mail read straight from Mail's own index and message files (fast with 100,000+ messages)."""
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import mailindex  # noqa: E402


def make_mail(root: Path):
    d = root / "V10" / "MailData"
    d.mkdir(parents=True)
    con = sqlite3.connect(d / "Envelope Index")
    con.executescript("""
      CREATE TABLE messages(ROWID INTEGER PRIMARY KEY, sender INT, subject INT, date_received INT, mailbox INT, read INT, deleted INT);
      CREATE TABLE subjects(ROWID INTEGER PRIMARY KEY, subject TEXT);
      CREATE TABLE addresses(ROWID INTEGER PRIMARY KEY, address TEXT, comment TEXT);
      CREATE TABLE mailboxes(ROWID INTEGER PRIMARY KEY, url TEXT);
      INSERT INTO mailboxes VALUES (1,'imap://abc/INBOX'),(2,'imap://abc/Sent Messages');
      INSERT INTO addresses VALUES (1,'kim@example.edu','Prof. Kim'),(2,'news@shop.com','Shop');
      INSERT INTO subjects VALUES (1,'Thesis draft comments'),(2,'Big sale today'),(3,'Old thing'),(4,'Sent by me');""")
    now = int(time.time())
    con.executemany("INSERT INTO messages VALUES (?,?,?,?,?,?,?)", [
        (101, 1, 1, now - 60, 1, 0, 0), (102, 2, 2, now - 120, 1, 1, 0),
        (103, 1, 3, now - 5 * 86400, 1, 1, 0), (104, 1, 4, now - 30, 2, 1, 0), (105, 2, 2, now - 10, 1, 0, 1)])
    con.commit()
    con.close()
    msg = (b"From: Prof. Kim <kim@example.edu>\nMessage-ID: <abc.123@mail.example.edu>\nSubject: Thesis draft comments\nDate: Sun, 11 Oct 2026 10:00:00 -0400\n"
           b"Content-Type: text/plain; charset=utf-8\n\nPlease send comments by Friday.\nJoin: https://example.zoom.us/j/123\n")
    box = root / "V10" / "abc" / "INBOX.mbox" / "STORE-UUID" / "Data" / "Messages"     # how Mail lays it out
    box.mkdir(parents=True)
    (box / "101.emlx").write_bytes(str(len(msg)).encode() + b"\n" + msg + b"<?xml version='1.0'?><plist/>")


def test_index_today_search_read(tmp_path, monkeypatch):
    make_mail(tmp_path)
    monkeypatch.setattr(mailindex, "MAIL", tmp_path)
    monkeypatch.setattr(mailindex.subprocess, "run", lambda *a, **k: type("P", (), {"stdout": ""})())   # no Spotlight
    today = mailindex.today()
    assert [r["id"] for r in today] == ["101", "102"]                 # inbox only, not deleted, not sent, not old
    assert today[0]["from"] == "Prof. Kim <kim@example.edu>" and today[0]["read"] is False
    assert [r["id"] for r in mailindex.search("kim")] == ["101", "103"]
    m = mailindex.read("101")
    assert m["subject"] == "Thesis draft comments" and "zoom.us/j/123" in m["body"] and "plist" not in m["body"]
    assert mailindex.message_link("101") == "message://%3Cabc.123@mail.example.edu%3E"     # opens it in Apple Mail


def test_no_access_means_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(mailindex, "MAIL", tmp_path / "nothing")
    try:
        mailindex.today()
        assert False
    except mailindex.Unavailable:
        pass


def test_no_full_disk_access_fails_fast(monkeypatch):
    import pytest
    from yolkee import mailer, mailindex
    monkeypatch.setattr(mailer, "_require_on", lambda: None)
    monkeypatch.setattr(mailindex.os, "listdir", lambda p: (_ for _ in ()).throw(PermissionError("denied")))
    monkeypatch.setattr(mailer, "_list", lambda *a: pytest.fail("should not fall back to the slow Mail app"))
    with pytest.raises(mailer.MailError, match="Full Disk Access"):
        mailer.mail_today()


def test_late_downloaded_mail_is_not_missed(tmp_path, monkeypatch):
    """Mail sometimes downloads an email late; it still carries its earlier date. Yolkee finds it anyway."""
    from yolkee import mailwatch, switches
    make_mail(tmp_path)
    monkeypatch.setattr(mailindex, "MAIL", tmp_path)
    monkeypatch.setattr(mailindex.subprocess, "run", lambda *a, **k: type("P", (), {"stdout": ""})())
    monkeypatch.setattr(switches, "get", lambda k: True)
    st = {"since": 0, "items": [], "queue": [], "last_ai": 0}
    mailwatch._collect_mail(st)
    assert {q["id"] for q in st["queue"]} == {"101"} and st["rowid"] == 102          # 102 is a newsletter: filtered
    st["since"] = time.time()                                    # (the old check would now ignore anything older)
    con = sqlite3.connect(tmp_path / "V10" / "MailData" / "Envelope Index")
    con.execute("INSERT INTO subjects VALUES (5,'Aliquots ready')")
    con.execute("INSERT INTO messages VALUES (110,1,5,?,1,0,0)", (int(time.time()) - 1800,))   # dated 30 min ago
    con.commit(); con.close()
    assert mailwatch._collect_mail(st) == 1 and st["queue"][-1]["id"] == "110" and st["rowid"] == 110
    assert mailwatch._collect_mail(st) == 0                      # and only once


def test_search_covers_all_mail(tmp_path, monkeypatch):
    """Not just the last few hundred, not just the inbox, not just this year: every word in subject, sender or
    the first lines, every mailbox but Trash, Junk and Drafts; Gmail's second copy (All Mail) shows once."""
    d = tmp_path / "V10" / "MailData"
    d.mkdir(parents=True)
    con = sqlite3.connect(d / "Envelope Index")
    con.executescript("""
      CREATE TABLE messages(ROWID INTEGER PRIMARY KEY, sender INT, subject INT, date_received INT, mailbox INT, read INT,
                            deleted INT, summary INT);
      CREATE TABLE subjects(ROWID INTEGER PRIMARY KEY, subject TEXT);
      CREATE TABLE addresses(ROWID INTEGER PRIMARY KEY, address TEXT, comment TEXT);
      CREATE TABLE mailboxes(ROWID INTEGER PRIMARY KEY, url TEXT);
      CREATE TABLE summaries(ROWID INTEGER PRIMARY KEY, summary TEXT);
      INSERT INTO mailboxes VALUES (1,'imap://abc/INBOX'),(2,'imap://abc/%5BGmail%5D/All%20Mail'),(3,'imap://abc/Archive'),
                                   (4,'imap://abc/%5BGmail%5D/Trash'),(5,'imap://abc/Sent%20Messages'),(6,'imap://abc/Drafts');
      INSERT INTO addresses VALUES (1,'dana@example.org','Dana Lee'),(2,'me@example.org','');
      INSERT INTO subjects VALUES (1,'Meeting tomorrow'),(2,'Re: Meeting tomorrow'),(3,'Lunch?');
      INSERT INTO summaries VALUES (1,'Can we meet on Zoom at 10:30?'),(2,'Sure, Zoom works.'),(3,'Noodles?');""")
    now = int(time.time())
    con.executemany("INSERT INTO messages VALUES (?,?,?,?,?,?,?,?)", [
        (1, 1, 1, now - 3 * 365 * 86400, 3, 1, 0, 1),        # three years ago, archived
        (2, 2, 2, now - 100, 5, 1, 0, 2),                    # your reply, in Sent
        (3, 1, 2, now - 50, 1, 1, 0, 2), (4, 1, 2, now - 50, 2, 1, 0, 2),   # Gmail: in Inbox and All Mail
        (5, 1, 3, now - 10, 4, 1, 0, 3),                     # in the Trash
        (6, 2, 1, now - 5, 6, 0, 0, 1)])                     # a draft
    con.commit()
    con.close()
    monkeypatch.setattr(mailindex, "MAIL", tmp_path)
    got = mailindex.find("zoom dana")                        # words in any order, from sender and first lines
    assert [r["id"] for r in got] == ["3", "1"] and got[0]["box"] == "Inbox" and got[1]["box"] == "Archive"
    assert [r["id"] for r in mailindex.find("zoom")] == ["3", "2", "1"]          # Sent too; All Mail's copy once
    assert mailindex.find("noodles") == [] and mailindex.find("lunch") == []      # not from the Trash
    assert len(mailindex.find("", 2)) == 2
