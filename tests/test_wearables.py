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
