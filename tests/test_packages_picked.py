"""Ready for pickup → you tap 'I picked it up' → done (shown done a couple of days, then gone)."""
import time

from yolkee import packages


def test_picked_up(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = packages.state()
    st["items"] = [{"id": "pk-1", "what": "Shoes", "from": "Nike", "status": "ready_for_pickup", "ts": time.time(), "eta": "", "code": "4821"}]
    packages.save(st)
    assert [i["status"] for i in packages.visible()] == ["ready_for_pickup"]
    assert packages.picked("pk-1")["status"] == "picked_up"
    v = packages.visible()
    assert v[0]["status"] == "picked_up" and packages.label(v[0]) == "Picked up"
    st = packages.state()
    st["items"][0]["picked_at"] = time.time() - 3 * 86400
    packages.save(st)
    assert packages.visible() == []
    assert packages.picked("nope") is None


def test_got_it_without_an_email(tmp_path, monkeypatch):
    """No delivery email came: you swipe Got It and it's delivered (done for a couple of days); a pickup is picked up."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = packages.state()
    st["items"] = [{"id": "pk-2", "what": "Lamp", "from": "IKEA", "status": "shipped", "ts": time.time() - 5 * 86400, "eta": ""},
                   {"id": "pk-3", "what": "Shoes", "from": "Nike", "status": "ready_for_pickup", "ts": time.time(), "eta": ""}]
    packages.save(st)
    i = packages.got("pk-2")
    assert i["status"] == "delivered" and i["by_you"] and packages.label(i).startswith("Delivered")
    assert packages.got("pk-3")["status"] == "picked_up"
    assert {x["id"]: x["status"] for x in packages.visible()} == {"pk-2": "delivered", "pk-3": "picked_up"}
    assert packages.got("nope") is None
