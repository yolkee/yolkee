"""Your people (partner, children, parents…): kept on the Mac, known to every AI, their private details in the
vault under their name (the AI sees only that they're saved). Made-up people only."""
import pytest

from yolkee import circle, vault


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(vault, "_mac", lambda: False)
    return tmp_path


def test_people_with_what_helps(home):
    mia = circle.add({"name": "Mia Kim", "relation": "Spouse", "birthday": "1991-03-14", "email": "mia@example.org",
                      "about": "Allergic to shellfish. Aisle seat."})
    circle.add({"name": "Leo", "relation": "Child", "birthday": "05-02"})
    vault.put(circle.label("Mia Kim", "Passport number"), "X1234567")
    v = circle.view()
    assert [p["name"] for p in v] == ["Mia Kim", "Leo"] and [x["what"] for x in v[0]["private"]] == ["Passport number"] and v[0]["private"][0]["hint"] == "•••• 67"
    block = circle.prompt_block()
    assert "Mia Kim (Spouse; birthday 03-14; mia@example.org; saved privately: Passport number): Allergic to shellfish" in block
    assert "X1234567" not in block and "use_private_info" in block and "Name · Passport number" in block
    with pytest.raises(ValueError):
        circle.add({"name": ""})
    with pytest.raises(ValueError):
        circle.add({"name": "Sam", "email": "not-an-email"})
    circle.update(mia["id"], {"name": "Mia Lee"})                      # renamed: the passport follows
    assert [x["what"] for x in circle.view()[0]["private"]] == ["Passport number"] and vault.find("Mia Lee · Passport number")
    assert circle.remove(mia["id"]) and not vault.items()               # removed: their private details too
    assert [p["name"] for p in circle.view()] == ["Leo"]


def test_every_ai_knows_them(home, tmp_path):
    from yolkee.identity import Identity
    circle.add({"name": "Ana", "relation": "Mom", "about": "Lives in Springfield."})
    ident = Identity(tmp_path / "identity")
    assert "THE USER'S PEOPLE" in ident.prompt_block() and "Ana (Mom): Lives in Springfield." in ident.prompt_block()
