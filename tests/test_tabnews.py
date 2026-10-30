"""A dot on a page with something new since you last opened it; never for what you already saw in its chat."""
import time

from yolkee import jobs, packages, tabnews
from yolkee.db import DB


def test_dots_once_and_not_for_what_you_saw(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    db = DB(tmp_path / "y.db")
    assert tabnews.dots(db) == {"news": False, "shopping": False, "tasks": False}      # first look: nothing is "new"
    time.sleep(0.01)
    st = packages.state()
    st["items"] = [{"id": "p1", "what": "Lamp", "from": "IKEA", "status": "out_for_delivery", "ts": time.time() + 5, "eta": ""}]
    packages.save(st)
    assert tabnews.dots(db)["shopping"] == 1
    st["items"].append({"id": "p2", "what": "Mug", "from": "Etsy", "status": "ready_for_pickup", "ts": time.time() + 5, "eta": ""})
    packages.save(st)
    assert tabnews.dots(db)["shopping"] == 2                                            # a count, not just a dot
    tabnews.seen(db, "shopping", time.time() + 10)                                      # you opened Shopping
    assert not tabnews.dots(db)["shopping"]
    cid = db.create_chat("Flights")
    j = jobs.add("Cheap flights", "watch", "hours", cid)
    jobs.update(j["id"], new_at=time.time() + 20)
    assert tabnews.dots(db)["tasks"]
    db._x("UPDATE chats SET seen_at=? WHERE id=?", (time.time() + 30, cid))              # read it in its chat
    assert not tabnews.dots(db)["tasks"]
