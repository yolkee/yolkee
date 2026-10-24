import sqlite3
import time

from yolkee import calls, messages

E = 978307200


def _ns(ts):
    return int((ts - E) * 1e9)


def make_chat_db(path):
    con = sqlite3.connect(path)
    con.executescript("""
    CREATE TABLE handle(ROWID INTEGER PRIMARY KEY, id TEXT);
    CREATE TABLE chat(ROWID INTEGER PRIMARY KEY, guid TEXT, chat_identifier TEXT, display_name TEXT, style INT);
    CREATE TABLE message(ROWID INTEGER PRIMARY KEY, text TEXT, attributedBody BLOB, handle_id INT, date INT,
                         is_from_me INT, is_read INT, item_type INT DEFAULT 0);
    CREATE TABLE chat_message_join(chat_id INT, message_id INT);""")
    now = time.time()
    con.execute("INSERT INTO handle VALUES (1, '+15555551234'), (2, '32665')")
    con.execute("INSERT INTO chat VALUES (1, 'iMessage;-;+15555551234', '+15555551234', '', 45),"
                " (2, 'SMS;-;32665', '32665', '', 45)")
    blob = b"\x04\x0bstreamtyped\x81\xe8\x03\x84\x01@\x84\x84\x84\x12NSAttributedString\x00\x84\x84\x08NSObject\x00\x85\x92\x84\x84\x84\x08NSString\x01\x94\x84\x01+\x1bAre you coming home Sunday?\x86"
    rows = [(1, "hi!", None, 1, _ns(now - 7200), 1, 1), (2, None, blob, 1, _ns(now - 3600), 0, 0),
            (3, "Your code is 123456", None, 2, _ns(now - 600), 0, 0)]
    con.executemany("INSERT INTO message(ROWID,text,attributedBody,handle_id,date,is_from_me,is_read) VALUES (?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO chat_message_join VALUES (?,?)", [(1, 1), (1, 2), (2, 3)])
    con.commit()
    con.close()


def test_threads_waiting_and_read(tmp_path, monkeypatch):
    db = tmp_path / "chat.db"
    make_chat_db(db)
    monkeypatch.setattr(messages, "DB", db)
    monkeypatch.setattr(messages, "_names", {"t": time.time(), "map": {"5555551234": "Mom"}})
    ts = messages.threads()
    assert ts[0]["with"] == "Mom" or ts[1]["with"] == "Mom"
    mom = next(t for t in ts if t["with"] == "Mom")
    assert mom["last"] == "Are you coming home Sunday?" and not mom["from_me"] and mom["unread"]
    w = messages.waiting()
    assert [x["with"] for x in w] == ["Mom"]                     # the 5-digit code sender stays out
    conv = messages.read("Mom")
    assert [m["from"] for m in conv["messages"]] == ["me", "Mom"]
    assert messages.resolve("Mom")["to"] == "+15555551234"


def test_missed_calls_skip_called_back(tmp_path, monkeypatch):
    db = tmp_path / "calls.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE ZCALLRECORD(Z_PK INTEGER PRIMARY KEY, ZADDRESS TEXT, ZNAME TEXT, ZDATE REAL, ZDURATION REAL, ZORIGINATED INT, ZANSWERED INT, ZCALLTYPE INT)")
    now = time.time() - E
    con.executemany("INSERT INTO ZCALLRECORD VALUES (?,?,?,?,?,?,?,?)", [
        (1, "+15555551234", "", now - 3000, 0, 0, 0, 1),     # missed from Mom
        (2, "+15555550000", "", now - 2000, 0, 0, 0, 1),     # missed from Bob…
        (3, "+15555550000", "", now - 1000, 120, 1, 1, 1)])  # …called back
    con.commit()
    con.close()
    monkeypatch.setattr(calls, "DB", db)
    monkeypatch.setattr(messages, "_names", {"t": time.time(), "map": {"5555551234": "Mom"}})
    m = calls.missed()
    assert [c["name"] for c in m] == ["Mom"]
    assert calls.tel("+1 (555) 555-1234") == "tel:+15555551234"


def test_watch_collects_texts_and_calls_and_hides_answered(tmp_path, monkeypatch):
    from yolkee import mailwatch, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "data"))
    db = tmp_path / "chat.db"
    make_chat_db(db)
    monkeypatch.setattr(messages, "DB", db)
    monkeypatch.setattr(messages, "_names", {"t": time.time(), "map": {"5555551234": "Mom"}})
    cdb = tmp_path / "calls.db"
    con = sqlite3.connect(cdb)
    con.execute("CREATE TABLE ZCALLRECORD(Z_PK INTEGER PRIMARY KEY, ZADDRESS TEXT, ZNAME TEXT, ZDATE REAL, ZDURATION REAL, ZORIGINATED INT, ZANSWERED INT, ZCALLTYPE INT)")
    con.execute("INSERT INTO ZCALLRECORD VALUES (1, '+18885550000', '', ?, 0, 0, 0, 1)", (time.time() - E - 500,))
    con.commit()
    con.close()
    monkeypatch.setattr(calls, "DB", cdb)
    monkeypatch.setattr(switches, "get", lambda k: False if k == "mail" else True)
    assert mailwatch.collect() == 3                      # Mom's text, the code text, the unknown missed call
    st = mailwatch.state()
    kinds = sorted(q["src"] for q in st["queue"])
    assert kinds == ["call", "text", "text"]
    p = mailwatch.prompt(st["queue"])
    assert "TEXT MESSAGE" in p and "MISSED CALL" in p and "(not in contacts)" in p and "Mom (in their contacts)" in p
    mom = next(q for q in st["queue"] if q["from"] == "Mom")
    found = mailwatch.parse(f'[{{"id": "{mom["id"]}", "why": "Asks if you are coming home Sunday", "reply": true}}]', st["queue"])
    st["items"] = found
    mailwatch.save(st)
    assert [i["src"] for i in mailwatch.important()] == ["text"]
    # you text Mom back → it leaves the home screen
    c = sqlite3.connect(db)
    c.execute("INSERT INTO message(ROWID,text,handle_id,date,is_from_me,is_read) VALUES (9,'Yes!',1,?,1,1)", (_ns(time.time()),))
    c.execute("INSERT INTO chat_message_join VALUES (1, 9)")
    c.commit()
    c.close()
    assert mailwatch.important() == []


def test_two_sams_picks_the_one_who_just_texted(tmp_path, monkeypatch):
    db = tmp_path / "chat.db"
    con = sqlite3.connect(db)
    con.executescript("""
    CREATE TABLE handle(ROWID INTEGER PRIMARY KEY, id TEXT);
    CREATE TABLE chat(ROWID INTEGER PRIMARY KEY, guid TEXT, chat_identifier TEXT, display_name TEXT, style INT);
    CREATE TABLE message(ROWID INTEGER PRIMARY KEY, text TEXT, attributedBody BLOB, handle_id INT, date INT,
                         is_from_me INT, is_read INT, item_type INT DEFAULT 0);
    CREATE TABLE chat_message_join(chat_id INT, message_id INT);""")
    now = time.time()
    con.execute("INSERT INTO handle VALUES (1, '+15555550001'), (2, '+15555550002')")
    con.execute("INSERT INTO chat VALUES (1, 'a', '+15555550001', '', 45), (2, 'b', '+15555550002', '', 45)")
    con.executemany("INSERT INTO message(ROWID,text,attributedBody,handle_id,date,is_from_me,is_read) VALUES (?,?,?,?,?,?,?)",
                    [(1, "old news", None, 1, _ns(now - 86400 * 30), 0, 1), (2, "dinner tonight?", None, 2, _ns(now - 300), 0, 0)])
    con.executemany("INSERT INTO chat_message_join VALUES (?,?)", [(1, 1), (2, 2)])
    con.commit()
    con.close()
    monkeypatch.setattr(messages, "DB", db)
    monkeypatch.setattr(messages, "_names", {"t": time.time(), "map": {"5555550001": "Sam Lee", "5555550002": "Sam Park"}})
    conv = messages.read("Sam")
    assert conv["with"] == "Sam Park" and conv["messages"][-1]["text"] == "dinner tonight?"
    assert messages.read("+15555550001")["with"] == "Sam Lee"       # an exact number still wins


def test_open_by_tapped_message_and_by_sender(tmp_path, monkeypatch):
    db = tmp_path / "chat.db"
    make_chat_db(db)
    con = sqlite3.connect(db)                          # Sam texts you from a chat whose identifier is his email
    con.execute("INSERT INTO handle VALUES (3, '+15555550009')")
    con.execute("INSERT INTO chat VALUES (3, 'iMessage;-;sam@icloud.com', 'sam@icloud.com', '', 45)")
    con.execute("INSERT INTO message(ROWID,text,attributedBody,handle_id,date,is_from_me,is_read) VALUES (9,'you up?',NULL,3,?,0,0)",
                (_ns(time.time() - 60),))
    con.execute("INSERT INTO chat_message_join VALUES (3, 9)")
    con.commit()
    con.close()
    monkeypatch.setattr(messages, "DB", db)
    monkeypatch.setattr(messages, "_names", {"t": time.time(), "map": {}})
    assert messages.read("msg:9")["messages"][-1]["text"] == "you up?"           # the exact text you tapped
    assert messages.read("+1 (555) 555-0009")["messages"][-1]["text"] == "you up?"  # or the sender's number


def test_unnamed_group_is_called_by_its_people(tmp_path, monkeypatch):
    db = tmp_path / "chat.db"
    make_chat_db(db)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE chat_handle_join(chat_id INT, handle_id INT)")
    con.execute("INSERT INTO handle VALUES (4, '+15555550004'), (5, '+15555550005'), (6, '+15555550006')")
    con.execute("INSERT INTO chat VALUES (7, 'iMessage;+;chat1006656214', 'chat1006656214', '', 43)")
    con.executemany("INSERT INTO chat_handle_join VALUES (7, ?)", [(4,), (5,), (6,)])
    con.execute("INSERT INTO message(ROWID,text,attributedBody,handle_id,date,is_from_me,is_read) VALUES (20,'dinner at 7?',NULL,4,?,0,0)",
                (_ns(time.time() - 30),))
    con.execute("INSERT INTO chat_message_join VALUES (7, 20)")
    con.commit()
    con.close()
    monkeypatch.setattr(messages, "DB", db)
    monkeypatch.setattr(messages, "_names", {"t": time.time(), "map": {"5555550004": "Sam Park", "5555550005": "Ann Lee", "5555550006": "Bo Jordan"}})
    conv = messages.read("msg:20")
    assert conv["with"] == "Sam, Ann & 1 other" and conv["group"] and len(conv["members"]) == 3
    assert all("chat1006656214" not in t["with"] for t in messages.threads())
    inc = [m for m in messages.incoming_since(time.time() - 120) if m["id"] == 20][0]
    assert inc["chat"] == "Sam, Ann & 1 other"
