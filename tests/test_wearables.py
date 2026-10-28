"""WHOOP / Oura / Withings: your own developer app, read-only, weekly numbers into Health."""
import json

import pytest

from yolkee import connectors, healthrecords as hr, switches, wearables


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(switches, "get", lambda k, *a: False)
    store = {}
    monkeypatch.setattr(wearables, "_get", lambda pid: dict(store.get(pid, {})))
    monkeypatch.setattr(wearables, "_set", lambda pid, v: store.pop(pid, None) if v is None else store.__setitem__(pid, v))
    return store


def test_app_then_sign_in_then_weekly_sync(env, monkeypatch):
    with pytest.raises(wearables.WearableError):
        wearables.start("whoop", "https://mac.ts.net/connect/callback")
    wearables.set_app("whoop", "client-123", "secret-456")
    url = wearables.start("whoop", "https://mac.ts.net/connect/callback")
    assert url.startswith("https://api.prod.whoop.com/oauth/oauth2/auth?") and "read%3Arecovery" in url
    state = url.split("state=")[1]
    calls = []

    def http(u, data=None, headers=None, method=None, timeout=40):
        calls.append(u)
        if "token" in u:
            return 200, {}, json.dumps({"access_token": "A", "refresh_token": "R", "expires_in": 3600}).encode()
        if "/v2/recovery" in u:
            return 200, {}, json.dumps({"records": [
                {"created_at": "2026-10-06T07:00:00Z", "score": {"recovery_score": 60, "hrv_rmssd_milli": 50.0, "resting_heart_rate": 58}},
                {"created_at": "2026-10-07T07:00:00Z", "score": {"recovery_score": 80, "hrv_rmssd_milli": 70.0, "resting_heart_rate": 54}}]}).encode()
        if "/v2/activity/sleep" in u:
            return 200, {}, json.dumps({"records": [{"end": "2026-10-07T06:30:00Z", "nap": False, "score": {
                "sleep_performance_percentage": 88, "stage_summary": {"total_light_sleep_time_milli": 14_400_000,
                "total_slow_wave_sleep_time_milli": 5_400_000, "total_rem_sleep_time_milli": 7_200_000}}}]}).encode()
        return 404, {}, b"{}"
    monkeypatch.setattr(connectors, "_http", http)
    assert wearables.finish(state, "code") == "whoop"
    assert env["whoop"]["access"] == "A" and not wearables.owns(state)
    assert wearables.sync("whoop") == 1
    recs = hr.items()
    assert len(recs) == 1 and recs[0]["title"] == "WHOOP · weekly" and recs[0]["kind"] == "vitals"
    v = {x["name"]: x["value"] for x in recs[0]["values"]}
    assert v["Readiness"] == "70.0" and v["HRV"] == "60.0" and v["Sleep"] == "7.5"
    assert wearables.sync("whoop") == 1 and len(hr.items()) == 1                 # same week updated, not duplicated
    assert any(g["group"] == "Sleep & recovery" for g in hr.summary()["groups"])
    assert not any("POST" in str(c) for c in calls if "developer" in c)


def test_not_offered_and_unknown(env):
    assert "Apple Health" in wearables.NOT_OFFERED["garmin"]
    with pytest.raises(wearables.WearableError):
        wearables.set_app("nope", "x" * 8, "y" * 8)


def test_a_night_you_woke_up_in_counts_both_parts(monkeypatch):
    """Asleep at 11, awake from 1:30 to 3, asleep again until 8: Oura gives two periods, WHOOP two sleeps. The night
    is both added up (6.5 h), the heart numbers come from the longer part, and an afternoon nap isn't the night."""
    oura = [{"day": "2026-10-28", "type": "sleep", "bedtime_start": "2026-10-27T23:00:00-04:00", "bedtime_end": "2026-10-28T01:30:00-04:00",
             "total_sleep_duration": 8100, "average_hrv": 30},
            {"day": "2026-10-28", "type": "long_sleep", "bedtime_start": "2026-10-28T03:00:00-04:00", "bedtime_end": "2026-10-28T08:00:00-04:00",
             "total_sleep_duration": 15300, "average_hrv": 48, "lowest_heart_rate": 52},
            {"day": "2026-10-28", "type": "sleep", "bedtime_start": "2026-10-28T14:00:00-04:00", "bedtime_end": "2026-10-28T14:40:00-04:00",
             "total_sleep_duration": 2100},
            {"day": "2026-10-28", "type": "late_nap", "bedtime_start": "2026-10-28T19:00:00-04:00", "bedtime_end": "2026-10-28T19:30:00-04:00",
             "total_sleep_duration": 1500}]
    monkeypatch.setattr(wearables, "_api", lambda pid, url, *a, **k: {"data": oura} if "/sleep?" in url else {"data": []})
    d = wearables._oura(3)["2026-10-28"]
    assert d["Sleep"] == 6.5 and d["HRV"] == 48 and d["Resting heart rate"] == 52
    early = [{"day": "2026-10-27", "type": "long_sleep", "bedtime_start": "2026-10-27T19:30:00-04:00", "bedtime_end": "2026-10-27T22:30:00-04:00",
              "total_sleep_duration": 10800},
             {"day": "2026-10-28", "type": "long_sleep", "bedtime_start": "2026-10-28T01:00:00-04:00", "bedtime_end": "2026-10-28T06:00:00-04:00",
              "total_sleep_duration": 18000}]
    monkeypatch.setattr(wearables, "_api", lambda pid, url, *a, **k: {"data": early} if "/sleep?" in url else {"data": []})
    assert wearables._oura(3)["2026-10-28"]["Sleep"] == 8.0                       # asleep early, up, asleep again

    ms = lambda h: {"total_light_sleep_time_milli": int(h * 3_600_000)}
    whoop = [{"end": "2026-10-28T05:30:00Z", "timezone_offset": "-04:00", "nap": False, "score": {"sleep_performance_percentage": 60, "stage_summary": ms(2.5)}},
             {"end": "2026-10-28T12:00:00Z", "timezone_offset": "-04:00", "nap": False, "score": {"sleep_performance_percentage": 85, "stage_summary": ms(4)}}]
    monkeypatch.setattr(wearables, "_api", lambda pid, url, *a, **k: {"records": whoop} if "/activity/sleep" in url else {"records": []})
    d = wearables._whoop(3)["2026-10-28"]
    assert d["Sleep"] == 6.5 and d["Sleep score"] == 85
