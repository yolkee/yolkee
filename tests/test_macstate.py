"""The Mac's state on the phone, and plain reasons when the screen is black."""
from yolkee import macstate


def test_parsers():
    assert macstate.parse_batt("Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t72%; discharging; 4:10 remaining") == \
        {"source": "battery", "percent": 72, "charging": False}
    assert macstate.parse_batt("Now drawing from 'AC Power'\n -InternalBattery-0\t95%; charging; 0:20 remaining")["charging"]
    assert macstate.parse_sleep(" displaysleep         10\n sleep                0\n") == {"display_sleep": 10, "sleep": 0}
    assert macstate.idle_seconds('    "HIDIdleTime" = 125000000000\n') == 125


def test_diagnose_black_screen():
    issues = macstate.diagnose({"lid_closed": True, "locked": True, "power": {"source": "battery", "percent": 18}}, True, True)
    assert [i["id"] for i in issues] == ["lid", "locked", "battery"]
    assert [i["id"] for i in macstate.diagnose({"display_asleep": True, "power": {"source": "ac"}}, True, True)] == ["display"]
    assert macstate.diagnose({"power": {"source": "ac"}}, True, True) == []
    assert macstate.diagnose({}, False, None)[0]["id"] == "screen_view"
