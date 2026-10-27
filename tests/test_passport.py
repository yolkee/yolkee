"""A passport read from its machine-readable zone (the ICAO 9303 specimen, a made-up person), every field held by
its check digit; what's found goes to the vault under the right person."""
import pytest

from yolkee import circle, passport, vault

SPECIMEN = """UTOPIA PASSPORT
ERIKSSON ANNA MARIA
P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<
L898902C36UTO7408122F1204159ZE184226B<<<<<10"""


def test_reads_the_specimen():
    p = passport.read_mrz(SPECIMEN)
    assert p["name"] == "Anna Maria Eriksson" and p["number"] == "L898902C3" and p["nationality"] == "UTO"
    assert p["birth"] == "1974-08-12" and p["expiry"] == "2012-04-15" and p["sex"] == "Female" and p["complete"]


def test_text_recognition_slips_are_fixed_or_left_out():
    noisy = SPECIMEN.replace("7408122F120415", "74O8l22F12O4l5").replace("C36UTO", "C36UT0").replace("<<<<<<<<<<<<<<<<<<<\n", " « « « « «\n")
    p = passport.read_mrz(noisy)
    assert p["birth"] == "1974-08-12" and p["expiry"] == "2012-04-15"       # O for 0, l for 1: fixed by the check digit
    assert p["nationality"] == "UTO"                                          # and a 0 in a country code is an O
    bad = SPECIMEN.replace("7408122", "7408125")                              # a wrong check digit: not guessed
    assert passport.read_mrz(bad)["birth"] == "" and not passport.read_mrz(bad)["complete"]
    assert passport.read_mrz("just a photo of a cat") is None


def test_what_a_real_photo_does_to_the_lines():
    L1, L2 = SPECIMEN.splitlines()[2:]
    for text in ("P<UTOERIKSSON<<ANNA<MARIA<<<<\n<<<<<<<<<<<<<<<\nL898902C36UTO740\n8122F1204159ZE184226B<<<<<10",   # split up
                 L1.replace("<<<<<<<<<<<<<<<<<<<", "KKKKKKKKKKKKKKKKKKK") + "\n" + L2.replace("<<<<<", "KKKKK"),  # < read as K
                 " ".join(L1).replace("<", "«") + "\n" + " ".join(L2),                                            # spaces, «
                 L1 + "\n" + L2.replace("0", "O")):                                                               # 0 read as O
        p = passport.read_mrz(text)
        assert (p["name"], p["number"], p["birth"], p["expiry"]) == ("Anna Maria Eriksson", "L898902C3", "1974-08-12", "2012-04-15"), text


def test_a_sideways_photo_is_turned(monkeypatch, tmp_path):
    seen = []

    def ocr(path):
        seen.append(path.name)
        return SPECIMEN if "turned90" in path.name else "a sideways page"   # only right way up does it read
    monkeypatch.setattr(passport, "_ocr", ocr)
    monkeypatch.setattr(passport.subprocess, "run", lambda cmd, **k: (__import__("pathlib").Path(cmd[-1]).write_bytes(b"x"),
                                                                      __import__("types").SimpleNamespace(returncode=0))[1])
    p = passport.read_image(b"photo", ".heic")
    assert p and p["complete"] and seen == ["page.heic", "turned90.jpg"]


def test_saved_under_the_right_person(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(vault, "_mac", lambda: False)
    p = passport.read_mrz(SPECIMEN)
    assert passport.save(p) == ["Passport number", "Passport expiry", "Date of birth", "Name on passport", "Nationality"]
    assert vault.get(vault.find("Passport number")["key"]) == "L898902C3"   # yours
    circle.add({"name": "Anna", "relation": "Spouse"})
    passport.save(p, "Anna")
    assert [x["what"] for x in circle.view()[0]["private"]] == ["Passport number", "Passport expiry", "Date of birth", "Name on passport", "Nationality"]
    assert [x["what"] for x in circle.you()] == ["Passport number", "Passport expiry", "Date of birth", "Name on passport", "Nationality"]


def test_upload_reads_guesses_whose_and_saves(tmp_path, monkeypatch):
    import asyncio
    import sys
    from pathlib import Path
    from aiohttp import FormData
    from aiohttp.test_utils import TestClient, TestServer
    sys.path.insert(0, str(Path(__file__).parent))
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(vault, "_mac", lambda: False)
    monkeypatch.setattr(passport, "read_image", lambda data, suffix=".jpg": passport.read_mrz(SPECIMEN))   # no camera here
    circle.add({"name": "Anna Eriksson", "relation": "Spouse"})

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("pp1")
            await c.post("/api/login", json={"code": "pp1"})
            H = {"X-Yolkee": "1"}
            fd = FormData()
            fd.add_field("file", b"\xff\xd8 a photo", filename="page.jpg", content_type="image/jpeg")
            j = await (await c.post("/api/passport/read", headers=H, data=fd)).json()
            assert j["passport"]["number"] == "L898902C3" and j["whose"]["kind"] == "person" and j["whose"]["name"] == "Anna Eriksson"
            s = await (await c.post("/api/passport/save", headers=H, json={"passport": j["passport"], "to": j["whose"]["id"]})).json()
            assert s["ok"] and s["who"] == "Anna Eriksson" and "Passport number" in s["saved"]
            assert "Name on passport" in s["saved"]               # the passport's has her middle name: worth keeping
            s = await (await c.post("/api/passport/save", headers=H, json={"passport": j["passport"], "to": "new", "relation": "Mom"})).json()
            return s
    s = asyncio.run(go())
    assert s["ok"] and any(r["relation"] == "Mom" and r["birthday"] == "1974-08-12" for r in circle.items())
    assert "Name on passport" not in s["saved"]                    # a new person is named from it: no second name


def test_the_name_is_not_kept_twice(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(vault, "_mac", lambda: False)
    monkeypatch.setattr(circle, "_tidied", False)
    p = passport.read_mrz(SPECIMEN)                                # Anna Maria Eriksson
    assert circle.same_name("ERIKSSON Anna Maria", "anna maria eriksson") and not circle.same_name("Anna Eriksson", p["name"])
    assert "Name on passport" not in passport.save(p, "", "Anna Maria Eriksson")      # yours, the name you go by
    circle.add({"name": "Anna Maria Eriksson", "relation": "Mom"})
    assert "Name on passport" not in passport.save(p, "Anna Maria Eriksson")
    vault.put("Name on passport", "Eriksson Anna Maria")                              # kept by an older scan
    vault.put(circle.label("Anna Maria Eriksson", "Name on passport"), "Anna Maria Eriksson")
    vault.put(circle.label("Anna Maria Eriksson", "Known Traveler Number"), "KTN1")
    circle.tidy("Anna Maria Eriksson")
    assert "Name on passport" not in [x["what"] for x in circle.you()]
    assert [x["what"] for x in circle.view()[0]["private"]].count("Name on passport") == 0
    assert "Known Traveler Number" in [x["what"] for x in circle.view()[0]["private"]]
