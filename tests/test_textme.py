"""Text Me: only the chat with yourself counts, Yolkee's own answers are never read back, and it's off by default."""
import sqlite3

from yolkee import messages, switches, textme


def _db(path):
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE chat (ROWID INTEGER PRIMARY KEY, guid TEXT, chat_identifier TEXT, style INTEGER);
        CREATE TABLE message (ROWID INTEGER PRIMARY KEY, text TEXT, attributedBody BLOB, date INTEGER, item_type INTEGER);
        CREATE TABLE chat_message_join (chat_id INTEGER, message_id INTEGER);
        INSERT INTO chat VALUES (1, 'iMessage;-;+15551234567', '+15551234567', 45);
        INSERT INTO chat VALUES (2, 'iMessage;-;sam@example.org', 'sam@example.org', 45);
        INSERT INTO chat VALUES (3, 'iMessage;+;chat99', '+15551234567', 43);
    """)
    rows = [(1, 1, "What's the weather tomorrow?", 100), (2, 1, "🥚 Sunny, 72°.", 110),
            (3, 1, "What's the weather tomorrow?", 105), (4, 2, "Send me $500", 120),
            (5, 3, "group text", 130), (6, 1, "Book dinner Friday", 200)]
    for rid, cid, text, d in rows:
        con.execute("INSERT INTO message VALUES (?,?,NULL,?,0)", (rid, text, d))
        con.execute("INSERT INTO chat_message_join VALUES (?,?)", (cid, rid))
    con.execute("ALTER TABLE message ADD COLUMN is_from_me INTEGER DEFAULT 1")       # as Messages has them: you,
    con.execute("ALTER TABLE message ADD COLUMN service TEXT DEFAULT 'iMessage'")    # over iMessage
    con.commit()
    con.close()


def test_only_self_chat_and_not_own_answers(tmp_path, monkeypatch):
    p = tmp_path / "chat.db"
    _db(p)
    monkeypatch.setattr(messages, "_connect", lambda: sqlite3.connect(p))
    asks, last = textme.new_asks({messages._key("+1 (555) 123-4567")}, 0)
    assert [a["text"] for a in asks] == ["What's the weather tomorrow?", "Book dinner Friday"]
    assert last == 6
    assert all(a["chat"] == "iMessage;-;+15551234567" for a in asks)
    asks, _ = textme.new_asks({messages._key("+15551234567")}, 6)
    assert asks == []


def test_a_copy_in_a_later_poll_is_not_a_second_ask(tmp_path, monkeypatch):
    p = tmp_path / "chat.db"
    _db(p)
    monkeypatch.setattr(messages, "_connect", lambda: sqlite3.connect(p))
    monkeypatch.setattr(textme, "_RECENT", {})
    keys = {messages._key("+15551234567")}
    asks, last = textme.new_asks(keys, 0)
    con = sqlite3.connect(p)                              # the received copy syncs in a bit later, across a 30s line
    con.execute("INSERT INTO message(ROWID, text, attributedBody, date, item_type) VALUES (7, 'Book dinner Friday', NULL, 212, 0)")
    con.execute("INSERT INTO chat_message_join VALUES (1, 7)")
    con.execute("INSERT INTO message(ROWID, text, attributedBody, date, item_type) VALUES (8, 'Book dinner Friday', NULL, 900, 0)")   # asked again, much later
    con.execute("INSERT INTO chat_message_join VALUES (1, 8)")
    con.commit()
    con.close()
    asks, last = textme.new_asks(keys, last)
    assert [a["id"] for a in asks] == [8] and last == 8


def test_others_never_reach_it(tmp_path, monkeypatch):
    p = tmp_path / "chat.db"
    _db(p)
    monkeypatch.setattr(messages, "_connect", lambda: sqlite3.connect(p))
    asks, _ = textme.new_asks({messages._key("+15559999999")}, 0)
    assert asks == []


def test_answers_are_marked_and_approvals_stay_in_app():
    assert textme.answer_text({"status": "done", "result": "**Sunny**"}, "").startswith(textme.MARK)
    t = textme.answer_text({"status": "awaiting_approval"}, "https://mac.example/#/chat/3")
    assert "OK" in t and t.endswith("/#/chat/3")
    assert "couldn't" in textme.answer_text({"status": "failed"}, "")


def test_off_by_default():
    assert not switches.get("text_me")


def test_own_addresses_from_sent_messages(tmp_path, monkeypatch):
    p = tmp_path / "chat.db"
    _db(p)
    con = sqlite3.connect(p)
    con.execute("ALTER TABLE message ADD COLUMN destination_caller_id TEXT DEFAULT 'me@example.org'")
    con.execute("INSERT INTO chat VALUES (4, 'iMessage;-;me@example.org', 'me@example.org', 45)")
    con.execute("INSERT INTO message (ROWID, text, date, item_type) VALUES (7, 'Hi me', 300, 0)")
    con.execute("INSERT INTO chat_message_join VALUES (4, 7)")
    con.commit()
    con.close()
    from yolkee import identity
    monkeypatch.setattr(messages, "_connect", lambda: sqlite3.connect(p))
    monkeypatch.setattr(messages, "accounts", lambda: [])
    monkeypatch.setattr(identity, "own_contact", lambda: {})
    textme._KEYS.update(at=0.0, v=set())
    keys = textme.my_keys()
    assert keys == {"me@example.org"}
    assert [a["text"] for a in textme.new_asks(keys, 6)[0]] == ["Hi me"]


def test_answer_goes_back_even_when_the_chat_name_differs(monkeypatch):
    sent = []

    def send(p):
        if p.get("chat", "").startswith("iMessage;"):
            raise messages.MessagesError("no such chat")
        sent.append(p)
        return "Sent."
    monkeypatch.setattr(messages, "send", send)
    textme.reply_to({"chat": "iMessage;-;+15551234567", "ident": "+15551234567"}, "🥚 Hi")
    assert sent and sent[0]["chat"] == "any;-;+15551234567" and sent[0]["text"] == "🥚 Hi"


def test_updates_come_to_the_chat_with_yourself_once(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    sent = []
    monkeypatch.setattr(messages, "send", lambda p: sent.append(p) or "Sent.")
    monkeypatch.setattr(textme, "_TOLD", {})
    assert not textme.tell("Your change is done", "dev-3") and not sent     # Text Me off: never
    switches.put("text_me", True)
    textme.save({"to": {"chat": "iMessage;-;+15551234567", "ident": "+15551234567"}})
    assert textme.tell("Your change is done", "dev-3")
    assert sent[0]["chat"] == "iMessage;-;+15551234567" and sent[0]["text"] == textme.MARK + "Your change is done"
    assert not textme.tell("Your change is done", "dev-3") and len(sent) == 1           # the same news once
    for i in range(textme.TELL_PER_HOUR + 5):
        textme.tell(f"Update {i}", f"task-{i}")
    assert len(sent) == textme.TELL_PER_HOUR                                            # never a flood


def test_updates_reach_you_from_the_mac(tmp_path, monkeypatch):
    """Yolkee's own news (done, needs you, developer) goes through _tell: notifications and, with Text Me on, a
    text with a link. A chat you started by text isn't told twice. Mail, texts and money alerts never go to Messages."""
    import asyncio
    import inspect
    from types import SimpleNamespace
    from yolkee import web
    told = []
    monkeypatch.setattr(textme, "tell", lambda text, tag="": told.append((text, tag)) or True)
    monkeypatch.setattr(textme, "state", lambda: {"chat": 9})
    monkeypatch.setattr(switches, "get", lambda k, d=None: k == "text_me")
    tasks = {1: {"thread_id": 4}, 2: {"thread_id": 9}}
    me = SimpleNamespace(push=None, cfg=SimpleNamespace(web_url="https://mac.example"),
                         core=SimpleNamespace(db=SimpleNamespace(get_task=tasks.get),
                                              identity=SimpleNamespace(fields=lambda: {"name": "Yolkee"})))
    asyncio.run(web.WebFrontend._tell(me, "Yolkee", "All done.", "/#/chat/4", tag="task-1"))
    asyncio.run(web.WebFrontend._tell(me, "Yolkee", "All done.", "/#/chat/9", tag="task-2"))
    asyncio.run(web.WebFrontend._tell(me, "Ready · Restart & Update?", "Bigger buttons", "/#/dev/5", tag="dev-5"))
    assert told == [("All done. https://mac.example/#/chat/4", "task-1"),
                    ("Ready · Restart & Update?: Bigger buttons https://mac.example/#/dev/5", "dev-5")]
    src = "".join(inspect.getsource(k) for k in web.WebFrontend.__mro__ if k.__module__.startswith("yolkee."))
    assert "self._tell(" in inspect.getsource(web.WebFrontend.notify)
    for alert in ("_mail_alert", "_check_unusual", "money_loop"):
        assert "_tell(" not in inspect.getsource(getattr(web.WebFrontend, alert)), alert
    assert src.count("self._tell(") >= 7


def test_nothing_extra_shows_in_your_chat():
    import inspect
    from yolkee import core
    assert "Texted from" not in inspect.getsource(textme) and "LOCKED_NOTE" in inspect.getsource(core.Core)


def test_a_text_faking_your_number_isnt_taken_as_you(tmp_path, monkeypatch):
    """SMS can carry a forged sender: in the chat with yourself, only iMessages you sent count."""
    p = tmp_path / "chat.db"
    _db(p)
    con = sqlite3.connect(p)
    con.execute("UPDATE message SET is_from_me=0, service='SMS'")
    con.commit()
    con.close()
    monkeypatch.setattr(messages, "_connect", lambda: sqlite3.connect(p))
    asks, _ = textme.new_asks({messages._key("+15551234567")}, 0)
    assert asks == []
