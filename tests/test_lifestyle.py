import json
import time

from yolkee import lifestyle, switches, trips


def _home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)


def test_classify():
    assert lifestyle.classify("Your Amazon.com order #112-334 confirmed", "Amazon <auto-confirm@amazon.com>") == "purchase"
    assert lifestyle.classify("Your order has shipped", "Target") == ""            # Packages handles shipping
    assert lifestyle.classify("50% off everything this weekend", "Gap") == ""
    assert lifestyle.classify("Order now and save 20%", "Gap") == ""
    assert lifestyle.classify("Fares from $49 — book now", "JetBlue <x@jetblue.com>") == ""
    assert lifestyle.classify("Your trip to Lisbon: itinerary", "Delta <x@delta.com>") == "travel"
    assert lifestyle.classify("Your flight to Tokyo: itinerary", "United Airlines <unitedairlines@united.com>") == "travel"
    assert lifestyle.classify("Reservation confirmed at Park Hyatt", "Hyatt") == "travel"


def test_quick_then_ai_tidy_makes_trips(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    now = time.time()
    cands = [{"id": "11", "ts": now - 86400, "from": "Amazon <auto-confirm@amazon.com>", "subject": "Your Amazon.com order of AirPods", "type": "purchase"},
             {"id": "12", "ts": now - 3600, "from": "United <x@united.com>", "subject": "Your flight itinerary", "type": "travel"},
             {"id": "13", "ts": now - 60, "from": "Gap", "subject": "Your order receipt", "type": "purchase"}]
    bodies = {"11": "Order total: $179.00", "12": "Confirmation code: ABC123", "13": "Total $20"}
    assert lifestyle.take_quick(cands, read=lambda rid: bodies[rid]) == 3
    v = lifestyle.shopping_view()
    assert v["count"] == 0 and v["pending"] == 2          # nothing shows until the AI has read it and confirmed it's yours
    assert lifestyle.state()["bookings"][0]["conf"] == "ABC123"
    assert lifestyle.take_quick(cands, read=lambda rid: bodies[rid]) == 0               # each one once
    lifestyle.apply(json.dumps([
        {"id": "11", "type": "purchase", "store": "Amazon", "what": "AirPods Pro", "total": 179, "cat": "Electronics", "brands": ["Apple"], "size": ""},
        {"id": "13", "type": "skip"},
        {"id": "12", "type": "travel", "kind": "flight", "carrier": "United Airlines", "title": "UA 837 SFO → NRT", "origin": "sfo", "place": "Tokyo", "when": "2026-11-20T11:00", "conf": "ABC123", "cabin": "economy", "program": "MileagePlus"}]))
    v = lifestyle.shopping_view()
    assert v["count"] == 1 and v["purchases"][0]["what"] == "AirPods Pro"
    assert lifestyle.state()["bookings"][0]["from"] == "United Airlines" and v["purchases"][0]["cat"] == "Electronics"
    lr = lifestyle.learned()
    assert lr["brands"] == [] and lr["airports"] == ["SFO"]      # AirPods: not clothes, so not a clothing brand and lr["programs"] == ["MileagePlus"]
    sug = lifestyle.suggestions("travel", lr)
    assert sug["home_airport"][0] == "SFO" and sug["loyalty"] == ["MileagePlus"]
    t = trips.view()
    assert any(x["place"] == "Tokyo" and x["title"] == "SFO → Tokyo" and x["items"][0]["conf"] == "ABC123" for x in t["upcoming"] + t["past"])


def test_prefs_reach_yolkee(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    lifestyle.save_prefs("shopping", {"sizes": "M tops, 9 shoes", "brands": "Patagonia, Muji", "budget": "Balanced", "evil": "x"})
    lifestyle.save_prefs("travel", {"seat": "Aisle", "airlines": ["Delta"]})
    p = lifestyle.state()["prefs"]
    assert p["shopping"]["brands"] == ["Patagonia", "Muji"] and "evil" not in p["shopping"]
    b = lifestyle.prompt_block()
    assert "Patagonia" in b and "seat: Aisle" in b and "Delta" in b


def test_photos_library(tmp_path, monkeypatch):
    import subprocess
    import pytest
    from yolkee import photoslib
    calls = []

    class R:
        def __init__(self, rc, err=""):
            self.returncode, self.stderr, self.stdout = rc, err, ""
    monkeypatch.setattr(subprocess, "run", lambda a, **k: calls.append(a) or R(0))
    f = tmp_path / 'my "meal".jpg'
    f.write_bytes(b"x")
    photoslib.add(f)
    assert 'import {POSIX file' in calls[-1][2] and '\\"meal\\"' in calls[-1][2]
    monkeypatch.setattr(subprocess, "run", lambda a, **k: R(1, "execution error: Not authorized to send Apple events (-1743)"))
    with pytest.raises(photoslib.PhotosError) as e:
        photoslib.check()
    assert "Automation" in str(e.value)


def test_strict_names_and_trips():
    from yolkee import lifestyle
    assert lifestyle.brand("24528") == "" and lifestyle.brand("rbm") == "" and lifestyle.brand("no-reply@x.com") == ""
    assert lifestyle.brand("JetBlue") == "JetBlue" and lifestyle.brand("Trader Joe's") == "Trader Joe's"
    T = lifestyle.group_trips([
        {"kind": "flight", "title": "B6 1123 BOS → SAV", "when": "2027-02-12T08:00", "place": "Savannah", "airport": "BOS", "from": "JetBlue"},
        {"kind": "stay", "title": "Harbor View Inn", "when": "2027-02-12", "end": "2027-02-18", "place": "Savannah", "from": "Harbor View Inn"},
        {"kind": "flight", "title": "B6 1124 SAV → BOS", "when": "2027-02-18T17:00", "place": "Boston", "airport": "SAV", "from": "JetBlue"},
        {"kind": "flight", "title": "UA 1 SFO → NRT", "when": "2027-05-01T11:00", "place": "Tokyo", "airport": "SFO", "from": "United"}])
    j = [t for t in T if t["place"] == "Savannah"][0]
    assert j["title"] == "BOS → Savannah" and j["start"] == "2027-02-12" and j["end"] == "2027-02-18" and len(j["items"]) == 2
    assert any(t["place"] == "Tokyo" for t in T)


def test_food_profile(tmp_path, monkeypatch):
    from yolkee import lifestyle, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    p = lifestyle.save_prefs("food", {"allergies": ["Peanuts", "Shellfish"], "diet": "Pescatarian", "avoid": ["Cilantro"],
                                      "loves": ["Sushi"], "spice": "Medium", "cuisines": ["Japanese"], "quiz": True, "quiz_at": "x"})
    assert p["allergies"] == ["Peanuts", "Shellfish"] and p["quiz_at"] > 0 and p["spice"] == "Medium"
    b = lifestyle.prompt_block()
    assert "ALLERGIC TO (never suggest these): Peanuts, Shellfish" in b and "Cilantro" in b


def test_name_parts(tmp_path):
    from yolkee.identity import Identity
    from yolkee import brief
    i = Identity(tmp_path)
    assert i.name_parts() == {"first": "", "last": ""}
    i.set_name("Jordan", "Lee")
    assert i.name_parts() == {"first": "Jordan", "last": "Lee"} and "Name: Jordan Lee" in i.read("user")
    assert brief.you_name(i) == "Jordan"


def test_not_food_logs_nothing(tmp_path, monkeypatch):
    from yolkee import health, meals
    monkeypatch.setattr(health, "home", lambda: tmp_path)
    m = meals.add("", "Lunch", b"\xff\xd8x", "x.jpg")
    assert any(x["id"] == m["id"] for x in meals.view(1)["today"])
    r = meals.estimate(m["id"], 0, name="NOT FOOD")
    assert r["removed"] and not any(x["id"] == m["id"] for x in meals.view(1)["today"])
    assert "doesn't" in meals.prompt(m) and "NOT FOOD" in meals.prompt(m)


def test_work_purchases_never_become_your_taste(tmp_path, monkeypatch):
    import json
    from yolkee import lifestyle, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    now = 1792300000
    cands = [{"id": str(i), "ts": now, "from": f, "subject": s, "type": "purchase"} for i, (f, s) in enumerate([
        ("Acme Sequencing", "Your order receipt"), ("Helix Labs", "Order confirmation"), ("Uniqlo", "Thanks for your order"),
        ("Whole Foods Market", "Your order receipt"), ("J SMITH", "Receipt")])]
    lifestyle.take_quick(cands, read=lambda rid: "Order total $20")
    lifestyle.apply(json.dumps([
        {"id": "0", "type": "purchase", "store": "Acme Sequencing", "what": "DNA sequencing", "cat": "Other"},   # the AI slipped
        {"id": "1", "type": "skip"},
        {"id": "2", "type": "purchase", "store": "Uniqlo", "what": "Heattech tops", "cat": "Clothing", "brands": ["Uniqlo"], "size": "M"},
        {"id": "3", "type": "purchase", "store": "Whole Foods Market", "what": "Groceries", "cat": "Groceries"},
        {"id": "4", "type": "skip"}]))
    v = lifestyle.shopping_view()
    assert sorted(p["store"] for p in v["purchases"]) == ["Uniqlo", "Whole Foods Market"]
    lr = lifestyle.learned()
    assert lr["brands"] == ["Uniqlo"] and "Acme Sequencing" not in lr["stores"]


def test_old_loose_records_are_read_again(tmp_path, monkeypatch):
    import json
    from yolkee import lifestyle, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "lifestyle.json").write_text(json.dumps({"purchases": [{"id": "9", "ts": 1792300000, "day": "2026-10-01",
        "store": "Helix Labs", "what": "x", "ai": True, "cat": "Other"}]}))
    assert lifestyle.shopping_view()["count"] == 0       # read by an older version: hidden until read again, strictly


def test_news_prefs_reach_yolkee(tmp_path, monkeypatch):
    from yolkee import lifestyle, switches
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    lifestyle.save_prefs("news", {"topics": ["Biotech", "AI"], "sources": ["STAT News"], "depth": "Short summaries", "lang": "Both", "quiz": True})
    b = lifestyle.prompt_block()
    assert "NEWS PREFERENCES" in b and "Biotech, AI" in b and "STAT News" in b


def test_mirror_workbook(tmp_path, monkeypatch):
    """~/Documents/<Yolkee>/<Yolkee>.xlsx: everything, text only, readable by any spreadsheet app."""
    import zipfile
    from pathlib import Path
    from yolkee import goals, lifestyle, mirror, switches, health, meals
    from yolkee.identity import Identity
    monkeypatch.setattr(switches, "home", lambda: tmp_path / "y")
    monkeypatch.setattr(health, "home", lambda: tmp_path / "h")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    i = Identity(tmp_path / "y")
    i.set_fields(name="Yolkee")
    i.set_name("Jordan", "Lee")
    i.remember("Prefers aisle seats")
    lifestyle.save_prefs("food", {"allergies": ["Peanuts"], "diet": "Pescatarian"})
    g = goals.add("Sleep by 11", times_=["22:30"])
    goals.checkin(g["id"], "done")
    meals.add("salad", "Lunch")
    p = mirror.write(i)
    assert p.endswith("Documents/Yolkee/Yolkee.xlsx") and Path(p).exists()
    z = zipfile.ZipFile(p)
    text = " ".join(z.read(n).decode() for n in z.namelist() if n.startswith("xl/worksheets/"))
    assert "Jordan" in text and "Peanuts" in text and "Sleep by 11" in text and "salad" in text and "Prefers aisle seats" in text
    assert not any(n.endswith((".jpg", ".png", ".heic")) for n in z.namelist())
    md = (Path(p).parent / "About me.md").read_text()
    assert "Peanuts" in md and "Sleep by 11" in md
    assert mirror.status(i)["exists"]


def test_mirror_follows_memory_right_away(tmp_path, monkeypatch):
    """Something new remembered (by any AI, or by you) shows up in the workbook within seconds, not 30 minutes."""
    import zipfile
    from pathlib import Path
    from yolkee import mirror, switches, health
    from yolkee.identity import Identity
    monkeypatch.setattr(switches, "home", lambda: tmp_path / "y")
    monkeypatch.setattr(health, "home", lambda: tmp_path / "h")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(mirror, "_last", {"hash": "", "ts": 0.0, "path": ""})
    i = Identity(tmp_path / "y")
    i.remember("Likes window seats")
    assert mirror.memory_changed(i)
    p = mirror.write(i)
    assert not mirror.memory_changed(i)
    mirror.write(i)                                   # nothing new: still quiet
    assert not mirror.memory_changed(i)
    time.sleep(0.02)
    i.remember("Drinks oat milk lattes")
    assert mirror.memory_changed(i)
    mirror.write(i)
    assert not mirror.memory_changed(i)
    z = zipfile.ZipFile(p)
    assert "oat milk" in " ".join(z.read(n).decode() for n in z.namelist() if n.startswith("xl/worksheets/"))
    assert "oat milk" in (Path(p).parent / "Memory.md").read_text()
