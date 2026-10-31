"""Oura / WHOOP in Health: day by day next to Apple's numbers (the ring wins for sleep and heart), a Today card
with advice, and a message in Chat once it's connected that says what came in."""
import time
from datetime import date, timedelta

from yolkee import health, wearables


def test_ring_numbers_today_card_and_welcome(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    today, y = date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()
    con = health.db()
    con.execute("INSERT INTO daily VALUES (?,?,?,?)", (y, "sleep", 6.0, "h"))
    con.execute("INSERT INTO daily VALUES (?,?,?,?)", (y, "steps", 9000, ""))
    con.commit()
    con.close()
    days = {(date.today() - timedelta(days=i)).isoformat(): {"hrv": 50, "resting": 52, "readiness": 80, "sleep": 7.5} for i in range(2, 8)}
    days[y] = {"sleep": 7.2, "hrv": 48, "readiness": 81, "steps": 3000}
    days[today] = {"sleep": 5.9, "hrv": 35, "resting": 60, "readiness": 62, "sleepscore": 64}
    assert health.save_wearable("Oura", days, {"sleep": "h", "hrv": "ms", "resting": "bpm"}) > 0
    health.save_now("Oura", {"hr": 71, "hr_at": "2026-10-26T09:12:00+00:00"})
    o = health.overview(30)
    m = o["metrics"]
    assert m["sleep"]["latest"] == 5.9 and m["sleep"]["source"] == "Oura"                 # last night, from the ring
    assert [p["value"] for p in m["sleep"]["series"] if p["day"] == y] == [7.2]           # the ring's sleep beats Apple's
    assert [p["value"] for p in m["steps"]["series"] if p["day"] == y] == [9000]          # Apple's steps stay
    w = o["wear"]
    assert w["source"] == "Oura" and w["day"] == today and w["hr"] == 71 and w["usual"]["hrv"] > 45
    t = [a["title"] for a in w["advice"]]
    assert t[0] == "Go easy today" and t[1].startswith("Short night") and t[2].startswith("HRV low") and len(t) == 3   # three at most
    assert health.advice({"resting": 60}, {"resting": 52})[0]["title"] == "Resting heart rate up"
    msg = wearables.welcome({"name": "Oura", "ok": True, "values": w["values"]})
    assert msg.startswith("🎉 Oura is connected. Last night: 5h 54m of sleep (score 64), readiness 62, HRV 35 ms")
    assert "open the Oura app" in wearables.welcome({"name": "Oura", "ok": False, "values": {}})
    r = health.home_ring()                                     # the ring on Home: last night, the usual, readiness
    assert r["sleep"] == 5.9 and r["usual"] == 7.5 and r["readiness"] == 62 and r["steps"] is None


def test_no_ring_no_card(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    assert health.today_card() == {"wear": None}
    assert health.home_ring() is None                          # nothing yet: no ring on Home


def test_today_shows_only_today_and_waits_for_last_night(tmp_path, monkeypatch):
    from datetime import date, timedelta
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    y = (date.today() - timedelta(days=1)).isoformat()
    health.save_wearable("Oura", {y: {"sleep": 6.17, "readiness": 80}}, {"sleep": "h", "readiness": ""})
    w = health.today_card()["wear"]
    assert w["values"] == {} and w["waiting"]                           # yesterday is never shown as today
    health.save_wearable("Oura", {date.today().isoformat(): {"sleep": 5.33, "readiness": 66}}, {"sleep": "h", "readiness": ""})
    w = health.today_card()["wear"]
    assert w["values"]["sleep"] == 5.33 and not w["waiting"] and w["usual"]["sleep"] == 6.2
