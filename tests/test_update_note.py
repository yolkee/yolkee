"""An update that waits for your tap arrives as one message in the Updates chat, with Update Now in it."""
import json
import types

from yolkee import devmode
from yolkee.db import DB
from yolkee.web import WebFrontend


def test_one_note_per_waiting_version(tmp_path, monkeypatch):
    db = DB(tmp_path / "y.db")
    me = types.SimpleNamespace(core=types.SimpleNamespace(db=db))
    monkeypatch.setattr(devmode, "installed_head", lambda: "aaa1111")
    cid = WebFrontend._update_note(me, ["bbb2222 Text Me answers back", "ccc3333 One Take Over"])
    assert cid and db.get_chat(cid)["title"] == "Updates"
    tid = int(db.get_setting("updates_note"))
    t = db.get_task(tid)
    assert t["source"] == "yolkee" and "Text Me answers back" in t["result"]
    card = json.loads(t["result"].split("```cards\n")[1].split("\n```")[0])
    assert card == [{"type": "update", "head": "bbb2222"}]
    assert WebFrontend._update_note(me, ["ddd4444 More", "bbb2222 Text Me answers back"]) == cid
    assert int(db.get_setting("updates_note")) == tid and "More" in db.get_task(tid)["result"]   # same message, updated
    monkeypatch.setattr(devmode, "installed_head", lambda: "ddd4444")
    WebFrontend._update_note(me, ["eee5555 Next"])
    assert int(db.get_setting("updates_note")) != tid                                          # installed: a new one next time
