"""The iPhone app (ios/): its built-in copy of the web app stays in step, and its kept-pages list matches the web app's."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IOS = ROOT / "ios" / "Yolkee"


def test_bundled_page_matches_web_app():
    assert (IOS / "Web" / "index.html").read_bytes() == (ROOT / "yolkee" / "static" / "index.html").read_bytes(), \
        "copy yolkee/static/index.html to ios/Yolkee/Web/index.html"


def test_kept_pages_are_the_same_list_on_both_sides():
    js = (ROOT / "yolkee" / "static" / "index.html").read_text()
    sw = (IOS / "Store.swift").read_text()
    web = re.search(r'ok:p=>/\^\\/api\\/\((.*?)\)\(\\/\|\\\?\|\$\)/', js).group(1).replace("\\/", "/")
    app = re.search(r'\^/api/\((.*?)\)\(/\|\\\?\|\$\)', sw).group(1)
    assert web == app


def test_never_kept_on_the_phone():
    sw = (IOS / "Store.swift").read_text()
    lst = re.search(r'\^/api/\((.*?)\)\(/', sw).group(1).split("|")
    for private in ("logins", "wallet", "money", "vault", "approvals", "passkey"):
        assert private not in lst
    assert "records" not in sw.split("health/(")[1].split(")")[0]


def test_request_bodies_are_read_to_the_end():
    # a voice note's body arrives as a stream; stopping at the first "nothing yet" sent the Mac silence
    sw = (IOS / "SchemeHandler.swift").read_text()
    reader = sw.split("func read(")[1].split("\n    }\n")[0]
    assert "hasBytesAvailable" not in reader and "n <= 0" in reader


def test_siri_can_start_a_voice_message():
    talk = (IOS / "Talk.swift").read_text()
    shell = (IOS / "Shell.swift").read_text()
    js = (ROOT / "yolkee" / "static" / "index.html").read_text()
    assert "AppShortcutsProvider" in talk and "openAppWhenRun = true" in talk and "\\(.applicationName)" in talk
    assert ".yolkeeTalk" in shell and "__yolkeeTalk" in shell
    assert "window.__yolkeeTalk=" in js and "__yolkeeTalkPending" in js


def test_ai_on_the_phone_never_falls_back_to_a_paid_service():
    src = (IOS / "OnDeviceAI.swift").read_text().lower()
    assert "openai" not in src and "anthropic" not in src and "http" not in src
