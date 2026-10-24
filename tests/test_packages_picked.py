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
