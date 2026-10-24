"""Medical records stay on the Mac, the AI reads them only after the user allowed it, and portals are read-only."""
import json

import pytest

from yolkee import healthrecords as hr, switches


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    state = {"health_ai": False}
    monkeypatch.setattr(switches, "get", lambda k, *a: state.get(k, False))
    monkeypatch.setattr(switches, "put", lambda k, v: state.__setitem__(k, v))
    return state


def test_add_text_report_and_read_only_after_allowed(home, tmp_path):
    r = hr.add_file("CBC 2026.txt", b"Hemoglobin 13.1 g/dL (12.0-15.5)\nLDL 162 mg/dL (<100) H")
    assert r["title"] == "CBC" and not r["read"]
    assert (tmp_path / "health" / "records" / r["id"]).stat().st_mode & 0o777 == 0o700
    assert hr.ai_list() == hr.NOT_ALLOWED
    assert hr.ai_read(r["id"]) == hr.NOT_ALLOWED
    home["health_ai"] = True
    assert hr.ai_list()[0]["needs_reading"] is True
    assert "LDL 162" in hr.ai_read(r["id"])["text"]


def test_save_values_and_trends(home):
    a = hr.add_file("jan.txt", b"x")
    b = hr.add_file("jun.txt", b"y")
    hr.save_reading(a["id"], "Lipids", "2025-02-10", "LDL a bit high.",
                    [{"name": "LDL", "value": "152", "unit": "mg/dL", "range": "<100", "flag": "HIGH"}, {"value": "no name"}])
    hr.save_reading(b["id"], "Lipids", "2026-06-02", "Better.", [{"name": "ldl", "value": "118", "unit": "mg/dL", "flag": "weird"}])
    recs = hr.items()
    assert [r["date"] for r in recs] == ["2026-06-02", "2025-02-10"]
    assert recs[1]["values"] == [{"name": "LDL", "value": "152", "unit": "mg/dL", "range": "<100", "flag": "high"}]
    t = hr.trends()[0]
    assert t["name"] in ("LDL", "ldl") and len(t["points"]) == 2 and t["points"][0]["flag"] == ""


def test_rejects_bad_files_and_ids(home):
    with pytest.raises(hr.RecordError):
        hr.add_file("virus.exe", b"x")
    with pytest.raises(hr.RecordError):
        hr.add_file("a.pdf", b"")
    with pytest.raises(hr.RecordError):
        hr.remove("../../etc")
    with pytest.raises(hr.RecordError):
        hr.save_reading("../x")


def test_portals(home):
    with pytest.raises(hr.RecordError):
        hr.add_portal("Bad", "http://insecure.example.com")
    hr.add_portal("MGB", "https://patientgateway.massgeneralbrigham.org/")
    assert hr.is_portal("https://patientgateway.massgeneralbrigham.org/results")
    assert hr.is_portal("www.patientgateway.massgeneralbrigham.org")
    assert not hr.is_portal("https://example.com")
    hr.remove_portal("patientgateway.massgeneralbrigham.org")
    assert hr.portals() == []


def test_known_portals_are_https():
    from pathlib import Path
    rows = json.loads((Path(hr.__file__).parent / "extensions" / "health_portals.json").read_text())
    assert rows and all(not r["url"] or r["url"].startswith("https://") for r in rows)


def test_summary_puts_values_on_the_template(home):
    a = hr.add_file("jan.txt", b"x")
    b = hr.add_file("sep.txt", b"y")
    hr.save_reading(a["id"], "Labs", "2025-02-10", "", [{"name": "LDL Cholesterol, Calculated", "value": "152", "unit": "mg/dL", "flag": "high"},
                                                        {"name": "Ferritin", "value": "80", "unit": "ng/mL"}])
    hr.save_reading(b["id"], "Vitals", "2025-06-02", "", [{"name": "BP", "value": "128/84", "unit": "mmHg", "range": "90-120/60-80", "flag": "high"},
                                                          {"name": "Pulse", "value": "76", "unit": "bpm", "flag": "normal"},
                                                          {"name": "Something rare", "value": "3", "unit": ""},
                                                          {"name": "LDL", "value": "118", "unit": "mg/dL", "flag": "high"}])
    s = hr.summary()
    names = {g["group"]: [r["name"] for r in g["rows"]] for g in s["groups"]}
    assert names["Vitals"] == ["Blood pressure", "Heart rate"]
    assert names["Cholesterol"] == ["LDL"] and names["Other"] == ["Something rare"]
    ldl = next(r for g in s["groups"] for r in g["rows"] if r["key"].startswith("ldl|"))
    assert ldl["latest"]["value"] == "118" and [p["value"] for p in ldl["points"]] == ["118", "152"]
    bp = next(r for g in s["groups"] for r in g["rows"] if r["key"].startswith("bp|"))
    assert bp["range"] == "<120/80" and bp["latest"]["flag"] == "high"


def test_profile(home):
    hr.save_profile(medications=["Lisinopril 10 mg daily", "Lisinopril 10 mg daily", " "], allergies=["Penicillin"])
    assert hr.profile()["medications"] == ["Lisinopril 10 mg daily"] and hr.profile()["allergies"] == ["Penicillin"]
    hr.save_profile(conditions=["Migraine"])
    assert hr.profile()["medications"] == ["Lisinopril 10 mg daily"] and hr.profile()["conditions"] == ["Migraine"]


def test_portal_hops_and_stubs(home):
    hr.add_portal("City Clinic", "https://health.stateu.edu/")
    hr.note_hop("https://health.stateu.edu/x", "https://cityclinic.patientportal.example.com/person/1")
    hr.note_hop("https://health.stateu.edu/x", "https://www.google.com/")              # not part of it
    assert hr.is_portal("https://cityclinic.patientportal.example.com/results")
    assert not hr.is_portal("https://google.com")
    assert hr.portal_of("cityclinic.patientportal.example.com")["name"] == "City Clinic"
    stub = hr.add_text("Outpatient visit (summary listed)", "Outpatient visit Jun 4", "2025-06-04", "City Clinic")
    assert hr.is_stub(stub)
    up = hr.add_file("mine.txt", b"x")
    with pytest.raises(hr.RecordError):
        hr.remove_stub(up["id"])
    hr.remove_stub(stub["id"])
    assert [r["id"] for r in hr.items()] == [up["id"]]
    assert "browser_sign_in" in hr.sync_prompt(hr.portals()[0])


def test_documents_filed_in_folder(home, tmp_path):
    home["health_folder"] = str(tmp_path / "Health Records")
    r = hr.add_file("scan_0042.pdf", b"%PDF-1.4 lipids")
    out = hr.save_reading(r["id"], "Lipid panel", "2026-06-02", "LDL high.",
                          [{"name": "LDL", "value": "162", "unit": "mg/dL", "range": "<100", "flag": "high"}], kind="lab")
    f = tmp_path / "Health Records" / "Lab results" / "2026-06-02 Lipid panel.pdf"
    assert f.read_bytes() == b"%PDF-1.4 lipids" and out["exported"] == str(f)
    hr.save_reading(r["id"], kind="visit", title="Lipid panel/visit")              # re-filed: no copy left behind
    assert not f.exists() and (tmp_path / "Health Records" / "Visits" / "2026-06-02 Lipid panel visit.pdf").exists()
    import zipfile
    with zipfile.ZipFile(tmp_path / "Health Records" / "Health Results.xlsx") as z:
        names = z.read("xl/workbook.xml").decode()
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert "Needs attention" in names and "All results" in names and "Trends" in names and "Where tested" in names
    assert "LDL" in sheet and "162" in sheet and "&lt;100" in sheet and "High" in sheet


def test_app_exports_and_app_sync(home, tmp_path):
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Takeout/Fitbit/sleep-2026-10.json", '[{"dateOfSleep":"2026-10-10","minutesAsleep":431}]')
        z.writestr("Takeout/Fitbit/photo.jpg", b"\xff\xd8")
    r = hr.add_file("takeout.zip", buf.getvalue())
    home["health_ai"] = True
    assert "minutesAsleep" in hr.ai_read(r["id"])["text"]
    p = hr.add_portal("Oura", "https://cloud.ouraring.com/", "app")
    assert p["kind"] == "app" and "per week" in hr.sync_prompt(p)
    assert "patient" not in hr.sync_prompt(hr.add_portal("MGB", "https://pg.example.org/")).lower()


def test_signed_in_mark(home):
    p = hr.add_portal("City Clinic", "https://health.stateu.edu/")
    assert not p.get("signed_in")
    hr.note_hop("https://health.stateu.edu/", "https://city.patientportal.us.example.com/x")
    hr.mark_signed_in("https://city.patientportal.us.example.com/home")
    assert hr.portals()[0]["signed_in"] > 0


def test_conditions_clean_and_newest_first(home):
    hr.save_profile(conditions=["Eczema", "Seasonal allergies (May 2024)", "Migraine (check-up booked, Sep 2025)",
                                           {"name": "Asthma", "date": "2019-04"}])
    assert hr.profile()["conditions"] == ["Migraine", "Seasonal allergies", "Asthma", "Eczema"]
    hr.save_profile(medications=["Vitamin D"])          # other lists keep their dates
    assert hr.profile()["conditions"][0] == "Migraine"


def test_ratio_is_not_total_cholesterol_and_repeats_count_once(home):
    tpl = hr.template()
    assert hr._match("Cholesterol/HDL ratio", tpl)["key"] == "chol_ratio"
    assert hr._match("Cholesterol, Total", tpl)["key"] == "chol"


def test_you_can_edit_your_medicines(home):
    hr.save_profile(medications=["Lisinopril 10 mg (2025-03)"])
    hr.med_change(add="Metformin · 500 mg · Twice a day")
    assert hr.profile()["medications"] == ["Metformin · 500 mg · Twice a day", "Lisinopril 10 mg"]
    hr.med_change(replace="Metformin · 500 mg · Twice a day", add="Metformin · 1000 mg · Once a day")
    hr.med_change(remove="Lisinopril 10 mg")
    assert hr.profile()["medications"] == ["Metformin · 1000 mg · Once a day"]


def test_one_standard_for_every_result(home):
    a = hr.add_file("whoop.csv", b"x")
    b = hr.add_file("whoop2.txt", b"y")
    c = hr.add_file("clinic.txt", b"z")
    hr.save_reading(a["id"], "WHOOP biomarkers", "2025-06-10", "", [{"name": "LDL Cholesterol", "value": "141", "unit": "mg/dL", "range": "<100"},
                                                                    {"name": "HDL", "value": "37", "unit": "mg/dL", "range": "> 39"}], lab="Labcorp via WHOOP")
    hr.save_reading(b["id"], "WHOOP Labs", "2025-06-10", "", [{"name": "LDL", "value": "141", "unit": "mg/dL", "range": "<100"}], lab="WHOOP")
    hr.save_reading(c["id"], "Labs", "2024-03-05", "", [{"name": "LDL", "value": "171", "unit": "mg/dL", "range": "50-100"},
                                                       {"name": "Strep test", "value": "Negative", "range": "Negative"}], lab="City Clinic")
    rows = hr.results()
    ldl = [x for x in rows if x["key"] == "ldl"]
    assert len(ldl) == 2                                            # the same result from two places counts once
    assert set(ldl[0]["sources"]) == {"WHOOP"} and ldl[0]["flag"] == "high"
    assert next(x for x in rows if x["key"] == "hdl")["flag"] == "low"
    assert next(x for x in rows if x["test"] == "Strep test")["flag"] == "normal"
    ser = [s_ for s_ in hr.series() if s_["test"] == "LDL"]
    assert len(ser) == 1 and [p["value"] for p in ser[0]["points"]] == ["141", "171"]   # one trend, all labs, one US range
    assert ser[0]["range"] == "<100" and all(p["flag"] == "high" for p in ser[0]["points"])
    att = hr.summary()["attention"]
    assert {x["name"] for x in att} >= {"LDL", "HDL"}
    assert hr.flag_for("4.0", "4.0-5.6") == "normal" and hr.flag_for("6", "<5.6 %") == "high" and hr.flag_for("x", "") == ""


def test_same_unit_spelled_differently_gets_the_standard_range():
    from yolkee import healthrecords as h
    for a, b in (("mEq/L", "mmol/L"), ("mL/min/1.73m2", "mL/min/1.73m²"), ("Thousand/uL", "K/µL"), ("x10E3/uL", "10^3/uL")):
        assert h.canon_unit(a) == h.canon_unit(b)
    assert h.canon_unit("mg/dL") != h.canon_unit("mmol/L")
    assert h.flag_for("121", "") == "" and h.flag_for("121", ">=60") == "normal"


def test_deleting_a_report_removes_its_copy_and_excel_row(home, tmp_path):
    home["health_folder"] = str(tmp_path / "Health Records")
    r = hr.add_file("lipids.pdf", b"%PDF-1.4 x", "upload")
    hr.save_reading(r["id"], "Lipid panel", "2026-06-02", "LDL high", [{"name": "LDL", "value": "162", "unit": "mg/dL"}], "lab")
    copy = hr._load(r["id"])["exported"]
    assert copy and (tmp_path / "Health Records").exists() and __import__("os").path.exists(copy)
    hr.remove(r["id"])
    assert not __import__("os").path.exists(copy) and not hr.items()
    assert not any(x["test"] == "LDL" for x in hr.results())


def test_insurer_signs_in_on_another_address(home):
    """Added as healthplanco.org, you sign in on member.healthplanco.com: that's the same account (read-only, documents kept)."""
    hr.add_portal("Blue Cross", "https://www.healthplanco.org/")
    assert hr.is_portal("https://member.healthplanco.com/myclaims")
    assert not hr.is_portal("https://www.google.com/") and not hr.is_portal("https://bluecross.example.net/")
