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


# an ID card's lines (ICAO 9303 specimens: the same made-up Anna, from the made-up state of Utopia)
TD1 = """I<UTOD231458907<<<<<<<<<<<<<<<
7408122F1204159UTO<<<<<<<<<<<6
ERIKSSON<<ANNA<MARIA<<<<<<<<<<"""
TD2 = """I<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<
D231458907UTO7408122F1204159<<<<<<<6"""
# a driver's license barcode (AAMVA): a made-up person, a made-up number
AAMVA = ("@\n\x1e\rANSI 636014080102DL00410278ZC03190008DLDAQD1234567\nDCSSAMPLE\nDDEN\nDACJORDAN\nDDFN\nDADLEE\n"
         "DBD08312023\nDBB01151990\nDBA01152031\nDBC2\nDAYBRO\nDAG123 MAIN ST\nDAIANYTOWN\nDAJCA\nDAK958220000  \n"
         "DCF83D9BN217QO983B1\nDCGUSA\r\rZCZCAN\r")


def test_reads_id_cards_three_lines_or_two():
    for text in (TD1, TD2, TD1.replace("\n", " "), " ".join(TD1).replace("<", "«")):
        p = passport.read_mrz(text)
        assert p["doc"] == "ID card" and p["complete"], text
        assert (p["name"], p["number"], p["nationality"], p["birth"], p["expiry"], p["sex"]) == \
            ("Anna Maria Eriksson", "D23145890", "UTO", "1974-08-12", "2012-04-15", "Female"), text
    assert passport.read_mrz(SPECIMEN)["doc"] == "Passport"                     # a passport is still a passport
    bad = passport.read_mrz(TD1.replace("D231458907", "D231458904"))            # a wrong check digit: left out
    assert bad["number"] == "" and bad["birth"] == "1974-08-12" and not bad["complete"]


def test_an_id_card_number_longer_than_nine():
    long_no = "I<UTOD23145890<1233<<<<<<<<<<<\n7408122F1204159UTO<<<<<<<<<<<6\nERIKSSON<<ANNA<MARIA<<<<<<<<<<"
    assert passport.check("D23145890123") == "3" and passport.read_mrz(long_no)["number"] == "D23145890123"


def test_reads_a_drivers_license_barcode():
    p = passport.read_aamva(AAMVA)
    assert p["doc"] == "Driver's license" and p["complete"]
    assert (p["name"], p["number"], p["state"], p["birth"], p["expiry"], p["sex"]) == \
        ("Jordan Sample", "D1234567", "CA", "1990-01-15", "2031-01-15", "Female")
    canada = ("@\n\x1e\rANSI 636012080002DL00410200ZO02410020DLDCAG\nDBA20310115\nDCSSPECIMEN\nDACSAM\nDBB19900115\n"
              "DAJON\nDAQS1234-56789\nDCGCAN\r")
    c = passport.read_aamva(canada)                                             # Canada writes the year first
    assert (c["name"], c["birth"], c["expiry"], c["state"]) == ("Sam Specimen", "1990-01-15", "2031-01-15", "ON")
    assert passport.read_aamva("https://example.org/menu") is None and passport.read_aamva("") is None


def test_a_license_photo_reads_its_barcode_not_the_lines(monkeypatch):
    seen = []
    monkeypatch.setattr(passport, "_barcodes", lambda path: [AAMVA])
    monkeypatch.setattr(passport, "_ocr", lambda path: seen.append(path) or "")
    p = passport.read_image(b"photo", ".jpg")
    assert p["doc"] == "Driver's license" and p["number"] == "D1234567" and seen == []


def test_anything_else_is_not_guessed(monkeypatch):
    monkeypatch.setattr(passport, "_barcodes", lambda path: ["https://example.org/menu"])   # a code, not an ID
    monkeypatch.setattr(passport, "_ocr", lambda path: "TODAY'S SPECIALS\nSoup 4.50\nBread 2.00")
    monkeypatch.setattr(passport.subprocess, "run", lambda cmd, **k: __import__("types").SimpleNamespace(returncode=1))
    assert passport.read_image(b"a menu", ".jpg") is None


def test_each_kind_saves_under_its_own_names(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(vault, "_mac", lambda: False)
    assert passport.save(passport.read_mrz(TD1)) == ["ID number", "ID expiry", "Date of birth",
                                                     "Name on ID", "Nationality"]
    circle.add({"name": "Jordan Sample", "relation": "Sibling"})
    assert passport.save(passport.read_aamva(AAMVA), "Jordan Sample") == [
        "Driver's license number", "Driver's license expiry", "Date of birth", "Driver's license state"]
    assert vault.get(vault.find("Jordan Sample · Driver's license number")["key"]) == "D1234567"
    assert vault.find("driver's license")                                       # what an AI would ask for


def test_the_api_reads_any_id_and_never_keeps_the_photo(tmp_path, monkeypatch):
    import asyncio
    import sys
    import types
    from pathlib import Path
    from aiohttp import FormData
    from aiohttp.test_utils import TestClient, TestServer
    sys.path.insert(0, str(Path(__file__).parent))
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(vault, "_mac", lambda: False)
    photo = b"\xff\xd8 SPECIMEN-PHOTO-BYTES-7731"
    got, real, codes = [], passport.read_image, {"v": [AAMVA]}

    def reader(data, suffix=".jpg"):            # the real reader; only Vision is mocked
        got.append(data)
        return real(data, suffix)
    monkeypatch.setattr(passport, "read_image", reader)
    monkeypatch.setattr(passport, "_barcodes", lambda path: codes["v"])
    monkeypatch.setattr(passport, "_ocr", lambda path: "")
    monkeypatch.setattr(passport.subprocess, "run", lambda cmd, **k: types.SimpleNamespace(returncode=1))

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("id1")
            await c.post("/api/login", json={"code": "id1"})
            H = {"X-Yolkee": "1"}

            async def send():
                fd = FormData()
                fd.add_field("file", photo, filename="back.jpg", content_type="image/jpeg")
                r = await c.post("/api/passport/read", headers=H, data=fd)
                return r.status, await r.json()
            st, j = await send()
            assert st == 200 and j["passport"]["doc"] == "Driver's license" and j["whose"]["kind"] == "new"
            s = await (await c.post("/api/passport/save", headers=H, json={"passport": j["passport"], "to": "new",
                                                                             "relation": "Sibling"})).json()
            assert s["ok"] and "Driver's license number" in s["saved"] and "Passport number" not in s["saved"]
            codes["v"] = []                     # a photo with no ID in it
            st, j = await send()
            assert st == 422 and j["error"] == "Couldn't read an ID in this photo. You can type the details instead."
    asyncio.run(go())
    assert len(got) == 2 and all(g == photo for g in got)
    for f in Path(tmp_path).rglob("*"):         # read, never written anywhere
        assert not f.is_file() or photo not in f.read_bytes(), f
    assert any(r["name"] == "Jordan Sample" and r["birthday"] == "1990-01-15" for r in circle.items())
