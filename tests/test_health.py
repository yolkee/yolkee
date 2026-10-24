"""Apple Health numbers from the iPhone Shortcut: whatever shape Shortcuts sends, a private link, kept on the Mac."""
import asyncio
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import health  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402


def test_shapes_shortcuts_send():
    r = health.record({"steps": ["3,210", "4,000", 913], "resting": "61 count/min\n59 count/min",
                       "sleep": ["3 hours 30 minutes", "3:45"], "weight": "68.4 kg",
                       "date": (date.today() - timedelta(days=1)).isoformat()})
    s = r["saved"]
    assert s["steps"] == 8123 and s["resting"] == 60 and s["sleep"] == 7.25 and s["weight"] == 68.4
    o = health.overview()
    assert o["connected"] and o["metrics"]["weight"]["unit"] == "kg" and o["metrics"]["steps"]["latest_day"] == (date.today() - timedelta(days=1)).isoformat()
    assert "Steps: " in health.ai_summary() and "Latest 8123 " in health.ai_summary()
    assert health.record({"sleep": "99 hours"})["saved"] == {}        # nonsense is ignored


def test_private_link(tmp_path):
    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:          # no sign-in: the Shortcut only has the link
            r = await c.post("/hook/health/wrong-token", json={"steps": 10})
            assert r.status == 404
            tok = health.token()
            r = await c.post(f"/hook/health/{tok}", json={"steps": 5000, "date": "2026-10-10"})
            assert r.status == 200 and (await r.json())["saved"] == {"steps": 5000}
            assert (await c.get("/api/health")).status == 401         # reading still needs your session
            old = tok
            health.new_token()
            assert (await c.post(f"/hook/health/{old}", json={"steps": 1})).status == 404
    asyncio.run(go())


def test_shortcut_file_has_the_private_link():
    import plistlib
    wf = plistlib.loads(health.shortcut_plist("https://mac.example.ts.net/hook/health/SECRET"))
    acts = [a["WFWorkflowActionIdentifier"] for a in wf["WFWorkflowActions"]]
    assert acts == ["is.workflow.actions.filter.health.quantity", "is.workflow.actions.downloadurl"]
    flt = wf["WFWorkflowActions"][0]["WFWorkflowActionParameters"]["WFContentItemFilter"]["Value"]
    assert flt["WFActionParameterFilterPrefix"] == 0            # any type: one missing type never stops it
    assert [t["Values"]["Enumeration"]["Value"] for t in flt["WFActionParameterFilterTemplates"]] == health.TYPES
    post = wf["WFWorkflowActions"][-1]["WFWorkflowActionParameters"]
    assert post["WFURL"].endswith("/hook/health/SECRET") and post["WFHTTPMethod"] == "POST"
    keys = [f["WFKey"]["Value"]["string"] for f in post["WFJSONValues"]["Value"]["WFDictionaryFieldValueItems"]]
    assert keys == ["type", "value", "unit", "start", "end", "source", "v"]


def test_ask_yolkee_is_added_on_the_mac_with_one_click(tmp_path, monkeypatch):
    from yolkee import siri, switches
    from yolkee.api import voice as voice_routes
    opened = []
    monkeypatch.setattr(siri, "signed_shortcut", lambda url: b"SIGNED " + url.encode())
    monkeypatch.setattr(voice_routes.subprocess, "run", lambda cmd, **k: opened.append(cmd))

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        webfe._siri_link = lambda tok: "https://mac.example.ts.net/hook/ask/T"
        async with TestClient(TestServer(webfe.app)) as c:
            assert (await c.post("/api/siri/shortcut/mac", json={})).status == 401   # needs your session
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            r = await c.post("/api/siri/shortcut/mac", json={}, headers={"X-Yolkee": "1"})
            assert r.status == 200 and (await r.json())["ok"]
        f = switches.home() / "cache" / "shortcuts" / "Ask Yolkee.shortcut"
        assert f.read_bytes() == b"SIGNED https://mac.example.ts.net/hook/ask/T"
        assert ["open", "-a", "Shortcuts", str(f)] in opened                 # Shortcuts opens right here, no QR code
    asyncio.run(go())


def test_batch_of_samples_becomes_days():
    rows = [  # newest first, as the Shortcut sends them
        ("Steps", "1200", "count", "2026-10-17T09:00:00-04:00", "2026-10-17T09:10:00-04:00", "Watch"),
        ("Steps", "800", "count", "2026-10-17T08:00:00-04:00", "2026-10-17T08:10:00-04:00", "Watch"),
        ("Steps", "1500", "count", "2026-10-17T08:00:00-04:00", "2026-10-17T08:10:00-04:00", "iPhone"),
        ("Sleep Analysis", "Asleep Core", "", "2026-10-17T03:00:00-04:00", "2026-10-17T07:00:00-04:00", "Watch"),
        ("Sleep Analysis", "Awake", "", "2026-10-17T02:50:00-04:00", "2026-10-17T03:00:00-04:00", "Watch"),
        ("Sleep Analysis", "Asleep Deep", "", "2026-10-16T23:30:00-04:00", "2026-10-17T02:50:00-04:00", "Watch"),
        ("Resting Heart Rate", "58", "count/min", "2026-10-17T00:00:00-04:00", "2026-10-17T00:00:00-04:00", "Watch"),
        ("Weight", "68.4", "kg", "Oct 12, 2026 at 7:05 AM", "Oct 12, 2026 at 7:05 AM", "Scale"),
    ]
    payload = {k: "\n".join(r[i] for r in rows) for i, k in enumerate(["type", "value", "unit", "start", "end", "source"])}
    r = health.record(payload)
    assert r["day"] == "2026-10-17" and r["saved"]["steps"] == 2000 and r["saved"]["resting"] == 58
    assert abs(r["saved"]["sleep"] - 7.33) < 0.02                  # awake time left out, night counted on wake day
    days = {d: v for d, m, v, u in health.db().execute("SELECT * FROM daily WHERE metric='weight'")}
    assert days == {"2026-10-12": 68.4}


def test_phone_date_text_is_understood():
    assert health._when("2026年10月17日 下午7:12") == ("2026-10-17", 19 * 60 + 12)
    assert health._when("17 Oct 2026 at 07:12") == ("2026-10-17", 7 * 60 + 12)
    assert health._when("garbage") is None


def test_apple_health_export_fills_every_day(tmp_path):
    import zipfile
    xml = '''<?xml version="1.0"?><HealthData>
<Record type="HKQuantityTypeIdentifierStepCount" sourceName="Watch" unit="count" startDate="2024-03-01 08:00:00 -0500" endDate="2024-03-01 08:10:00 -0500" value="900"/>
<Record type="HKQuantityTypeIdentifierStepCount" sourceName="Watch" unit="count" startDate="2024-03-01 09:00:00 -0500" endDate="2024-03-01 09:10:00 -0500" value="600"/>
<Record type="HKQuantityTypeIdentifierStepCount" sourceName="iPhone" unit="count" startDate="2024-03-01 08:00:00 -0500" endDate="2024-03-01 08:10:00 -0500" value="1000"/>
<Record type="HKQuantityTypeIdentifierStepCount" sourceName="iPhone" unit="count" startDate="2025-07-04 08:00:00 -0400" endDate="2025-07-04 08:10:00 -0400" value="4321"/>
<Record type="HKQuantityTypeIdentifierBodyMass" sourceName="Scale" unit="lb" startDate="2025-07-04 07:00:00 -0400" endDate="2025-07-04 07:00:00 -0400" value="150.2"/>
<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="Watch" startDate="2025-07-03 23:00:00 -0400" endDate="2025-07-04 06:30:00 -0400" value="HKCategoryValueSleepAnalysisAsleepCore"/>
<Workout workoutActivityType="x"/></HealthData>'''
    z = tmp_path / "export.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("apple_health_export/export.xml", xml)
    r = health.import_apple_export(z)
    assert r["days"] == 2 and r["from"] == "2024-03-01" and r["to"] == "2025-07-04"
    h = {p["day"]: p["value"] for p in health.history("steps")["points"]}
    assert h["2024-03-01"] == 1500 and h["2025-07-04"] == 4321          # busiest device, not doubled
    assert health.history("weight")["unit"] == "lb"
    assert {p["day"]: p["value"] for p in health.history("sleep")["points"]}["2025-07-04"] == 7.5


def test_export_breakdown_has_years_workouts_and_hospital_records(tmp_path):
    import json as _j
    import zipfile
    xml = '''<HealthData><Me HKCharacteristicTypeIdentifierDateOfBirth="1995-05-01" HKCharacteristicTypeIdentifierBiologicalSex="HKBiologicalSexFemale" HKCharacteristicTypeIdentifierBloodType="HKBloodTypeNotSet"/>
<Record type="HKQuantityTypeIdentifierStepCount" sourceName="P" unit="count" startDate="2023-05-01 08:00:00 -0400" endDate="2023-05-01 08:10:00 -0400" value="5000"/>
<Record type="HKQuantityTypeIdentifierStepCount" sourceName="P" unit="count" startDate="2025-05-01 08:00:00 -0400" endDate="2025-05-01 08:10:00 -0400" value="9000"/>
<Record type="HKQuantityTypeIdentifierBodyFatPercentage" sourceName="S" unit="%" startDate="2025-05-01 08:00:00 -0400" endDate="2025-05-01 08:00:00 -0400" value="0.22"/>
<Workout workoutActivityType="HKWorkoutActivityTypeTraditionalStrengthTraining" duration="45" durationUnit="min" startDate="2025-05-02 18:00:00 -0400" endDate="2025-05-02 18:45:00 -0400"/>
</HealthData>'''
    obs = {"resourceType": "Observation", "code": {"text": "Hemoglobin A1c"}, "effectiveDateTime": "2024-03-05",
           "valueQuantity": {"value": 5.9, "unit": "%"}, "referenceRange": [{"low": {"value": 4}, "high": {"value": 5.6}}]}
    z = tmp_path / "export.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("apple_health_export/export.xml", xml)
        f.writestr("apple_health_export/clinical-records/Observation-1.json", _j.dumps(obs))
    r = health.import_apple_export(z)
    assert r["workouts"] == 1 and r["clinical"] == 1 and "bodyfat" in r["metrics"]
    s = health.ai_summary()
    assert "By year: 2023 5000.0/day (1d), 2025 9000.0/day (1d)" in s and "Female" in s and "Strength Training ×1" in s
    assert "Body fat [%]" in s and "22.0" in s
    from yolkee import healthrecords
    assert any(x["title"] == "Lab results from Apple Health" for x in healthrecords.items())


def test_export_upload_runs_in_background(tmp_path):
    import zipfile
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as f:
        f.writestr("apple_health_export/export.xml", '<HealthData><Record type="HKQuantityTypeIdentifierStepCount" sourceName="P" unit="count" startDate="2024-01-02 08:00:00 -0500" endDate="2024-01-02 08:10:00 -0500" value="700"/></HealthData>')

    async def go():
        core = Core(make_cfg(tmp_path))
        async with TestClient(TestServer(WebFrontend(core).app)) as c:
            core.db.add_login_code("k")
            await c.post("/api/login", json={"code": "k"})
            r = await c.post("/api/health/apple-export", data=buf.getvalue(), headers={"X-Yolkee": "1"})
            assert r.status == 200 and (await r.json())["running"]
            for _ in range(50):
                j = await (await c.get("/api/health/apple-export/status")).json()
                if not j["running"]:
                    break
                await asyncio.sleep(0.1)
            assert j["result"]["days"] == 1 and not j["error"]
            assert not list(health.home().glob("tmp*.zip"))           # the upload is removed afterwards
    asyncio.run(go())
