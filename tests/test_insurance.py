import os

import pytest

from yolkee import healthrecords, insurance, switches


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    state = {}
    monkeypatch.setattr(switches, "get", lambda k, *a: state.get(k, False))
    monkeypatch.setattr(switches, "put", lambda k, v: state.__setitem__(k, v))
    return state


def test_plans_and_claims_are_merged_not_duplicated(home, tmp_path):
    insurance.save(plans=[{"insurer": "Aetna", "type": "Medical", "member_id": "W123", "group": "777",
                           "deductible": "$1,500", "deductible_met": "$300.50", "copays": {"Primary": "$25"}}],
                   claims=[{"date": "2026-09-02", "provider": "City Clinic", "billed": "$240", "you_owe": "40",
                            "status": "Paid"}])
    v = insurance.save(plans=[{"insurer": "Aetna", "member_id": "W123", "type": "medical", "deductible_met": 900}],
                       claims=[{"date": "2026-09-02", "provider": "city clinic", "billed": 240, "status": "paid"},
                               {"date": "2026-10-01", "provider": "Lab", "billed": 80, "status": "in process"}])
    assert len(v["plans"]) == 1 and v["plans"][0]["deductible"] == 1500 and v["plans"][0]["deductible_met"] == 900
    assert v["plans"][0]["site"] == "aetna.com"
    assert [c["provider"] for c in v["claims"]] == ["Lab", "City Clinic"] and v["claims"][0]["status"] == "processing"
    assert oct(os.stat(tmp_path / "health" / "insurance.json").st_mode)[-3:] == "600"
    v = insurance.remove("claim", v["claims"][0]["id"])
    assert len(v["claims"]) == 1


def test_ai_needs_permission(home):
    assert isinstance(insurance.ai_view(), str)
    home["health_ai"] = True
    assert insurance.ai_view()["plans"] == []
