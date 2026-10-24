import json
import plistlib
import time
from datetime import date, datetime, timedelta

import pytest

from yolkee import daily, finder, followups, packages, siri, switches, travel


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    return tmp_path


# ---------------------------------------------------------------- daily briefs
def test_plain_morning_and_evening():
    f = {"kind": "morning", "now": "", "weather_today": "62°F / 50°F, light rain, 70% chance of rain", "weather_tomorrow": "",
         "umbrella": True, "today": ["10 AM Lab meeting", "2 PM Journal club"], "tomorrow_first": "",
         "needs_you": ["Mom: coming Sunday?"], "bills": ["Sapphire due 2026-10-14"], "deliveries": ["AirPods case"]}
    t = daily.plain(f)
    assert t.startswith("62°F") and "umbrella" in t and "first 10 AM Lab meeting" in t and "1 waiting on you" in t
    e = daily.plain({**f, "kind": "evening", "tomorrow_first": "9 AM Seminar", "weather_tomorrow": "55°F / 40°F, clear",
                     "umbrella": False, "needs_you": [], "bills": [], "deliveries": []})
    assert e.startswith("Tomorrow starts with 9 AM Seminar") and e.endswith("Get some good rest.")


def test_due_once_and_catches_up_after_sleep():
    st = {"sent": {}}
    assert daily._due(st, "morning", "08:00", datetime(2026, 10, 12, 9, 30))       # Mac woke up late: still sends
    assert not daily._due(st, "morning", "08:00", datetime(2026, 10, 12, 11, 30))  # too late, skip
    st["sent"]["morning"] = "2026-10-12"
    assert not daily._due(st, "morning", "08:00", datetime(2026, 10, 12, 8, 1))
    assert not daily._due({"sent": {}}, "weekly", "18:00", datetime(2026, 10, 12, 18, 5), weekday=6)  # Monday


def test_weather(monkeypatch):
    def fake(url, timeout=10):
        if "geocoding" in url:
            return {"results": [{"name": "Springfield", "latitude": 39.8, "longitude": -89.64, "admin1": "Illinois", "country_code": "US"}]}
        assert "fahrenheit" in url
        return {"current": {"temperature_2m": 58.4, "weather_code": 3},
                "daily": {"temperature_2m_max": [63.2, 60], "temperature_2m_min": [49.6, 45], "precipitation_probability_max": [70, 10],
                          "weather_code": [61, 0]}}
    monkeypatch.setattr(daily, "_get", fake)
    daily._wx.update(t=0, key="", data=None)
    w = daily.weather("Springfield, IL")
    assert w["now"] == 58 and w["unit"] == "°F" and w["today"]["rain"] == 70
    assert daily.wx_line(w) == "63°F / 50°F, light rain, 70% chance of rain"


def test_week_text():
    t = daily.week_text({"week": 412, "usual": 492, "top": [("Food and Drink", 180), ("Shopping", 90)],
                         "biggest": [("Whole Foods", 64, "2026-10-10")], "subscriptions": 267,
                         "new_subscriptions": ["Equinox"], "price_up": ["Netflix"]})
    assert "$80 less than usual" in t and "Price went up: Netflix" in t and "New monthly charge: Equinox" in t


# ---------------------------------------------------------------- leave time
def test_leave_alert(monkeypatch):
    now = datetime(2026, 10, 12, 8, 37)
    monkeypatch.setattr(travel, "upcoming", lambda n, hours=3: [
        {"id": "e1", "title": "Lab meeting", "start": "2026-10-12T09:30", "location": "Room 210, Science Hall", "all_day": False}])
    monkeypatch.setattr(switches, "get", lambda k: "driving" if k == "travel_mode" else True)
    calls = []

    def eta(dest, mode, origin):
        calls.append(origin)
        return 40
    out = travel.check(None, now, eta)
    assert out and out[0]["body"] == "Leave by 8:45 AM for Lab meeting (40 min drive)."
    assert calls == [""]                                         # from where the Mac is first
    assert travel.check(None, now, eta) == []                    # only once
    assert travel.state()["next"]["title"] == "Lab meeting"


def test_online_meetings_are_not_places():
    assert not travel.is_place("https://zoom.us/j/123") and not travel.is_place("Microsoft Teams Meeting")
    assert travel.is_place("12 Oak St, Springfield")


# ---------------------------------------------------------------- follow-ups
def test_asks_ignores_quoted_text():
    assert followups._asks("Could you send the slides by Friday?\n\nOn Mon, Alex wrote:\n> Are you coming?") == \
        "Could you send the slides by Friday?"
    assert followups._asks("Thanks, sounds good.") == ""


def test_manual_followup_until_they_reply(monkeypatch):
    monkeypatch.setattr(switches, "get", lambda k: False if k == "followups" else True)
    monkeypatch.setattr(followups, "_heard_from", lambda who, since: False)
    followups.add("Alex", "thesis draft", (date.today() - timedelta(days=1)).isoformat())
    d = followups.due(now=time.time())
    assert d[0]["who"] == "Alex" and d[0]["text"].startswith("No reply yet")
    monkeypatch.setattr(followups, "_heard_from", lambda who, since: True)
    assert followups.due(now=time.time()) == []


# ---------------------------------------------------------------- packages
def test_packages_parse_merge_label():
    mails = [{"id": "11", "ts": time.time() - 3600, "date": "", "from": "Amazon", "subject": "Shipped: AirPods case", "body": ""},
             {"id": "12", "ts": time.time(), "date": "", "from": "Amazon", "subject": "Out for delivery", "body": ""}]
    st = packages.state()
    packages.merge(st, packages.parse('[{"id":"11","what":"AirPods case","from":"Amazon","status":"shipped","eta":"%s","order":"113-1"}]'
                                      % (date.today() + timedelta(days=1)).isoformat(), mails))
    packages.save(st)
    assert packages.label(packages.visible()[0]) == "Arriving tomorrow"
    st = packages.state()
    packages.merge(st, packages.parse('[{"id":"12","what":"AirPods case","from":"Amazon","status":"out_for_delivery","eta":"","order":"113-1"}]', mails))
    packages.save(st)
    assert len(packages.visible()) == 1 and [p["what"] for p in packages.arriving_today()] == ["AirPods case"]
    packages.done(packages.visible()[0]["id"])
    assert packages.visible() == []


# ---------------------------------------------------------------- Siri and Shortcuts
def test_siri_spoken_and_shortcut():
    assert siri.spoken('Your next meeting is at **10 AM**.\n```cards\n[{"type":"week"}]\n```') == "Your next meeting is at 10 AM."
    wf = plistlib.loads(siri.shortcut_plist("https://mac.ts.net/hook/ask/abc"))
    ids = [a["WFWorkflowActionIdentifier"] for a in wf["WFWorkflowActions"]]
    assert ids == ["is.workflow.actions.ask", "is.workflow.actions.downloadurl", "is.workflow.actions.speaktext"]
    ask, post = wf["WFWorkflowActions"][0], wf["WFWorkflowActions"][1]
    sent = post["WFWorkflowActionParameters"]["WFJSONValues"]["Value"]["WFDictionaryFieldValueItems"][0]["WFValue"]
    assert sent["Value"]["attachmentsByRange"]["{0, 1}"]["OutputUUID"] == ask["WFWorkflowActionParameters"]["UUID"]
    assert len(siri.token()) >= 32
    siri.set_always("Lights Off")
    assert siri.always() == ["Lights Off"]


# ---------------------------------------------------------------- files
def test_find_files_links_only_inside(tmp_path, monkeypatch):
    docs = tmp_path / "Documents"
    docs.mkdir()
    f = docs / "Insurance card.pdf"
    f.write_bytes(b"%PDF")

    class P:
        stdout = f"{f}\n/etc/passwd\n{docs}/.hidden/x.pdf\n"
    monkeypatch.setattr(finder.subprocess, "run", lambda *a, **k: P())
    out = finder.find_files("insurance", [docs])
    assert [x["name"] for x in out] == ["Insurance card.pdf"]
    assert finder.path_for(out[0]["link"].rsplit("/", 1)[-1]) == str(f)
    assert finder.path_for("nope") is None


def test_weather_follows_the_phone(monkeypatch):
    seen = []

    def fake(url, timeout=10):
        seen.append(url)
        return {"current": {"temperature_2m": 71, "weather_code": 0},
                "daily": {"temperature_2m_max": [75, 74], "temperature_2m_min": [60, 61], "precipitation_probability_max": [0, 0],
                          "weather_code": [0, 1]}}
    monkeypatch.setattr(daily, "_get", fake)
    monkeypatch.setattr(daily, "place_of", lambda lat, lon: "Miami, FL")
    daily._wx.update(t=0, key="", data=None)
    daily.set_where(25.7617, -80.1918)
    w = daily.here_weather(None)
    assert w["place"] == "Miami, FL" and w["unit"] == "°F" and "latitude=25.7617" in seen[-1]
    assert not any("geocoding" in u for u in seen)            # GPS, not the home city


def test_locker_pickup_code_stays_until_picked_up():
    mails = [{"id": "sms5", "ts": time.time(), "date": "", "from": "Amazon", "subject": "Text message", "body": "", "text": True}]
    found = packages.parse('[{"id":"sms5","what":"Amazon package","from":"Amazon","status":"ready_for_pickup",'
                           '"delivered_at":"2026-10-12T15:10","where":"Amazon Locker - Maple, 1 Main St, Springfield",'
                           '"pickup_code":"482 913","pickup_by":"%s","order":""}]' % (date.today() + timedelta(days=3)).isoformat(), mails)
    st = packages.state()
    packages.merge(st, found)
    packages.save(st)
    v = packages.visible()[0]
    assert v["code"] == "482 913" and v["via"] == "text" and v["where"].startswith("Amazon Locker")
    assert packages.label(v).startswith("Ready for pickup · code 482 913 · by ")
    title, notes = packages.reminder_text(v)
    assert title == "Pick up Amazon package · code 482 913" and "Where: Amazon Locker" in notes
    st = packages.state()                                    # stays even days later, until you say Picked Up
    st["items"][0]["ts"] = time.time() - 2 * 86400
    packages.save(st)
    assert len(packages.visible()) == 1
    packages.done(v["id"])
    assert packages.visible() == []


def test_temperature_unit_choice(monkeypatch):
    urls = []
    monkeypatch.setattr(daily, "_get", lambda url, timeout=10: urls.append(url) or {
        "current": {"temperature_2m": 20, "weather_code": 0},
        "daily": {"temperature_2m_max": [22, 21], "temperature_2m_min": [12, 11], "precipitation_probability_max": [0, 0], "weather_code": [0, 0]}})
    monkeypatch.setattr(daily, "place_of", lambda lat, lon: "Boston, MA")
    real = switches.get
    monkeypatch.setattr(switches, "get", lambda k: "C" if k == "temp_unit" else real(k))
    daily._wx.update(t=0, key="", data=None)
    w = daily.weather("", 42.36, -71.06)
    assert w["unit"] == "°C" and "celsius" in urls[-1]


def test_pin_keeps_package_until_done():
    mails = [{"id": "41", "ts": time.time() - 3 * 86400, "date": "", "from": "UPS", "subject": "Delivered", "body": ""}]
    st = packages.state()
    packages.merge(st, packages.parse('[{"id":"41","what":"Shoes","from":"UPS","status":"delivered","where":"Front desk"}]', mails))
    packages.save(st)
    assert packages.visible() == []                          # delivered days ago: normally gone
    iid = packages.state()["items"][0]["id"]
    assert packages.state()["items"][0]["delivered_at"]      # when the message came, if it didn't say
    packages.pin(iid)
    assert [i["what"] for i in packages.visible()] == ["Shoes"]
    packages.done(iid)
    assert packages.visible() == []


def test_locker_email_and_text_are_one_package():
    now = time.time()
    st = packages.state()
    st["items"] = [   # what an older version saved twice
        {"key": "a", "id": "pk-a", "what": "Amazon package", "from": "Amazon", "status": "ready_for_pickup", "code": "470595",
         "pickup_by": (__import__("datetime").date.today() + __import__("datetime").timedelta(days=2)).isoformat(), "where": "", "ts": now - 3600, "eta": "", "order": "", "delivered_at": "", "via": "text"},
        {"key": "b", "id": "pk-b", "what": "Amazon package", "from": "Amazon Locker", "status": "delivered", "code": "",
         "where": "Amazon Locker - Maple", "ts": now - 4000, "eta": "", "order": "", "delivered_at": (__import__("datetime").datetime.now() - __import__("datetime").timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"), "via": "email"}]
    packages.save(st)
    v = packages.visible()
    assert len(v) == 1
    one = v[0]
    assert one["status"] == "ready_for_pickup" and one["code"] == "470595" and one["where"] == "Amazon Locker - Maple"
    assert one["delivered_at"] == st["items"][1]["delivered_at"]


def test_two_real_packages_stay_apart():
    a = {"what": "Running shoes", "from": "Nike", "status": "shipped", "ts": time.time(), "order": "N1"}
    b = {"what": "Socks", "from": "Nike", "status": "shipped", "ts": time.time(), "order": "N2"}
    assert not packages.same(a, b)
    assert not packages.same({**a, "order": ""}, {**b, "order": ""})


def test_ai_same_as_folds_into_known_package():
    st = packages.state()
    st["items"] = [{"key": "k", "id": "pk-k", "what": "Desk lamp", "from": "IKEA", "status": "shipped", "ts": time.time() - 86400,
                    "code": "", "where": "", "eta": "", "order": "", "delivered_at": "", "via": "email"}]
    mails = [{"id": "77", "ts": time.time(), "date": "", "from": "FedEx", "subject": "Delivered", "body": ""}]
    packages.merge(st, packages.parse('[{"id":"77","what":"Package","from":"FedEx","status":"delivered","same_as":"pk-k"}]', mails))
    assert len(st["items"]) == 1 and st["items"][0]["status"] == "delivered" and st["items"][0]["what"] == "Desk lamp"


def test_mailwatch_duplicate_matter_refreshes_existing():
    from yolkee import mailwatch
    batch = [{"id": "t5", "src": "text", "from": "Chase", "subject": "", "ts": time.time(), "body": "Did you make a $500 purchase?"}]
    out = mailwatch.parse('[{"id":"t5","why":"Asks to confirm $500 charge","reply":false,"same_as":"881"}]', batch)
    assert out[0]["dup_of"] == "881"
    assert "ALREADY SHOWN" in mailwatch.prompt(batch, [{"id": "881", "from": "Chase", "why": "Fraud alert"}])


def test_what_to_wear():
    from yolkee import daily
    assert daily.wear(30, 0, 5).startswith("A T-shirt and shorts")
    assert daily.wear(12, 60, 35) == "A sweater or a jacket, plus an umbrella and something windproof."
    assert daily.wear(-5, 0, 0) == "A heavy coat, hat and gloves."
    hours = [{"t": f"2026-10-16T{h:02d}:00", "temp": t, "feels": t, "rain": r, "sky": "clear", "wind": 10}
             for h, t, r in ((8, 45, 0), (10, 50, 0), (14, 62, 10), (16, 60, 50), (19, 52, 0), (21, 48, 0))]
    o = daily.outfits(hours, "°F")
    assert [x["part"] for x in o] == ["Morning", "Afternoon", "Evening"]
    assert o[0]["wear"] == "A warm coat." and "umbrella" in o[1]["wear"] and (o[1]["low"], o[1]["high"]) == (60, 62)
