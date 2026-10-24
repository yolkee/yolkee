"""Search from a page looks on the Mac: Inbox finds every email and text, each with what it needs to open."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def test_inbox_search_finds_mail_and_texts_that_open(tmp_path, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from yolkee import mailindex, messages
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    from test_core import make_cfg
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(mailindex, "search", lambda q, n=10: [
        {"id": "41", "from": "Riverside Dental <hi@example.com>", "subject": "Your cleaning", "date": "Mon Oct 19 09:12"}])
    monkeypatch.setattr(messages, "search", lambda q, n=15: [
        {"id": 977, "handle": "+15550100", "with": "Sam Lee", "from": "Sam Lee", "text": "see you at the dentist?",
         "when": "Tue Oct 20 6:05 PM"}])

    async def go():
        fe = WebFrontend(Core(make_cfg(tmp_path)))
        async with TestClient(TestServer(fe.app)) as c:
            fe.core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            items = (await (await c.get("/api/search?scope=inbox&q=dentist", headers={"X-Yolkee": "1"})).json())["items"]
            assert items[0] == {"kind": "email", "id": "41", "title": "Riverside Dental", "sub": "Your cleaning",
                                "when": "Mon Oct 19 09:12"}
            assert items[1]["kind"] == "text" and items[1]["id"] == 977 and items[1]["handle"] == "+15550100"
            short = (await (await c.get("/api/search?scope=inbox&q=d", headers={"X-Yolkee": "1"})).json())["items"]
            assert short == []                                         # one letter: nothing yet
    asyncio.run(go())


def test_text_search_keeps_the_message_and_who_it_was_with(tmp_path, monkeypatch):
    import sqlite3
    from yolkee import messages
    db = tmp_path / "chat.db"
    con = sqlite3.connect(db)
    con.executescript("""
      CREATE TABLE message (ROWID INTEGER PRIMARY KEY, text TEXT, attributedBody BLOB, date INTEGER, is_from_me INTEGER, handle_id INTEGER);
      CREATE TABLE handle (ROWID INTEGER PRIMARY KEY, id TEXT);
      CREATE TABLE chat (ROWID INTEGER PRIMARY KEY, chat_identifier TEXT, display_name TEXT);
      CREATE TABLE chat_message_join (chat_id INTEGER, message_id INTEGER);
      INSERT INTO handle VALUES (1, '+15550100');
      INSERT INTO message VALUES (7, 'see you at the dentist?', NULL, 0, 0, 1);
      INSERT INTO message VALUES (8, 'lunch?', NULL, 0, 0, 1);""")
    con.commit()
    con.close()
    monkeypatch.setattr(messages, "_connect", lambda: sqlite3.connect(db))
    monkeypatch.setattr(messages, "name_of", lambda h: "Sam Lee" if h else "")
    found = messages.search("dentist")
    assert len(found) == 1 and found[0]["id"] == 7 and found[0]["handle"] == "+15550100" and found[0]["with"] == "Sam Lee"
