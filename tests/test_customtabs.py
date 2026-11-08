"""Your own tabs: a template filled in from what you say. Never code; only reads what it says it reads."""
from datetime import date


def test_a_tab_is_only_what_the_template_allows(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import customtabs as ct
    raw = {"title": "Plant Care <script>alert(1)</script>", "icon": "evil", "color": "#000", "about": "My plants",
           "blocks": [{"type": "checklist", "title": "Today", "items": ["Water the fern", "Mist the orchid"], "daily": True},
                      {"type": "html", "body": "<img src=x onerror=steal()>"},                     # not a block: dropped
                      {"type": "data", "source": "http://evil.example/steal"},                    # not a source: dropped
                      {"type": "data", "title": "Steps", "source": "steps"},
                      {"type": "counter", "title": "Glasses", "unit": "glasses", "goal": 8},
                      {"type": "ask", "ideas": ["Why are the leaves yellow?"], "onclick": "x()"}]}
    t = ct.clean(raw)
    assert "<" not in t["title"] and t["icon"] == "star" and t["color"] == "blue"
    assert [b["type"] for b in t["blocks"]] == ["checklist", "data", "counter", "ask"]
    assert t["reads"] == ["health"] and ct.permissions(t) == ["Your health numbers"]
    assert "onclick" not in t["blocks"][3]
    with pytest.raises(ct.TabError):
        ct.clean({"title": "x", "blocks": [{"type": "html"}]})


def test_add_use_and_remove_a_tab(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import customtabs as ct
    t = ct.save({"title": "Plants", "icon": "leaf", "color": "green",
                 "blocks": [{"type": "checklist", "items": ["Water", "Mist"]}, {"type": "counter", "title": "Cups"},
                            {"type": "notes", "title": "Notes"}]})
    assert ct.get(t["id"]) and [x["id"] for x in ct.items()] == [t["id"]]
    v = ct.set_state(t["id"], 0, "check", 1)
    assert v["values"][0]["done"] == [1]
    ct.set_state(t["id"], 1, "count")
    ct.set_state(t["id"], 1, "count")
    v = ct.set_state(t["id"], 2, "notes", "Fern by the window")
    assert v["values"][1]["today"] == 2 and v["values"][2]["text"] == "Fern by the window"
    assert v["values"][1]["week"][-1] == {"day": date.today().isoformat(), "value": 2}
    assert ct.remove(t["id"]) and not ct.items() and ct.get("../../etc/passwd") is None


def test_the_ai_draft_is_checked_too():
    from yolkee import customtabs as ct
    t = ct.parse_draft('Here you go:\n```json\n{"title":"Reading","icon":"book","color":"indigo","blocks":[{"type":"counter","title":"Pages","unit":"pages"},{"type":"data","source":"mail_important"}]}\n```')
    assert t["title"] == "Reading" and t["reads"] == ["mail"]
    p = ct.draft_prompt("track my reading")
    assert "track my reading" in p and "steps" in p and "```json" in p


def test_a_tab_shows_on_home_at_its_time():
    from datetime import datetime
    from yolkee import customtabs as ct
    blocks = [{"type": "notes"}]
    plans = ct.clean({"title": "Weekend Plans", "when": "weekend", "blocks": blocks})
    week = ct.clean({"title": "This Week", "when": "weekdays", "blocks": blocks})
    sat, mon_am, mon_pm = datetime(2026, 11, 7, 10), datetime(2026, 11, 9, 8), datetime(2026, 11, 9, 19)
    assert ct.due(plans, sat) and not ct.due(plans, mon_am)                  # the weekday planner gives way on Saturday
    assert ct.due(week, mon_am) and not ct.due(week, sat)
    assert ct.due(ct.clean({"title": "Wind Down", "when": "evenings", "blocks": blocks}), mon_pm)
    assert not ct.due(ct.clean({"title": "Wind Down", "when": "evenings", "blocks": blocks}), mon_am)
    assert ct.due(ct.clean({"title": "Pinned", "when": "always", "blocks": blocks}), sat)
    odd = ct.clean({"title": "Odd", "when": "javascript:x()", "blocks": blocks})
    assert odd["when"] == "" and not ct.due(odd, sat)                        # unknown: not on Home
    assert '"weekend"' in ct.draft_prompt("weekend plans")
