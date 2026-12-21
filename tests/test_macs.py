"""One main Mac; another Mac of yours can be a window onto it. Only your own Macs on Tailscale (same account) count,
a window keeps nothing and says which Mac is the main one, and a Mac already set up never becomes a window."""
import json

import pytest

from yolkee import macs, start, switches

ST = {"Self": {"UserID": 7, "DNSName": "air.tail1.ts.net."},
      "Peer": {"a": {"UserID": 7, "OS": "macOS", "Online": True, "HostName": "studio", "DNSName": "studio.tail1.ts.net."},
               "b": {"UserID": 7, "OS": "iOS", "Online": True, "HostName": "iphone", "DNSName": "iphone.tail1.ts.net."},
               "c": {"UserID": 9, "OS": "macOS", "Online": True, "HostName": "labmate", "DNSName": "labmate.tail1.ts.net."},
               "d": {"UserID": 7, "OS": "macOS", "Online": False, "HostName": "old", "DNSName": "old.tail1.ts.net."}}}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(macs, "model", lambda: "MacBook Air")
    macs._seen.update(at=0.0, found=[])
    return tmp_path


def test_only_your_own_macs_that_are_on(home):
    assert macs.peers(ST) == [{"name": "studio", "dns": "studio.tail1.ts.net"}]   # not the iPhone, a labmate's Mac, or one that's off


def test_finding_the_main_mac_and_becoming_a_window(home, monkeypatch):
    monkeypatch.setattr(macs, "_ts_status", lambda max_age=0: ST)
    monkeypatch.setattr(macs, "_ping", lambda dns: {"role": "main", "mac": "Mac Studio"})
    monkeypatch.setattr(start, "done", lambda db: False)
    v = macs.view(None)
    assert v["role"] == "new" and v["mains"] == [{"name": "studio", "dns": "studio.tail1.ts.net", "url": "https://studio.tail1.ts.net",
                                                  "role": "main", "mac": "Mac Studio"}]
    macs.become_window("https://studio.tail1.ts.net", "Mac Studio")
    v = macs.view(None)
    assert v["role"] == "window" and v["main"] == {"url": "https://studio.tail1.ts.net", "name": "Mac Studio", "online": True}
    assert json.loads((home / "mac_role.json").read_text())["role"] == "window"
    macs.stop_window()
    assert macs.role(None) == "new"
    for bad in ("http://studio.tail1.ts.net", "https://evil.example", "https://studio.tail1.ts.net/x"):
        with pytest.raises(ValueError):
            macs.become_window(bad, "x")


def test_a_set_up_mac_is_the_main_one(home, monkeypatch):
    monkeypatch.setattr(start, "done", lambda db: True)
    assert macs.role(object()) == "main"
    (home / "mac_role.json").write_text(json.dumps({"role": "window", "main_url": "https://evil.example"}))
    assert macs.role_file() == {}                                                   # only a Mac on your Tailscale
