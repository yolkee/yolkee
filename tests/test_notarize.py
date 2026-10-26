import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "packaging"))
import notarize  # noqa: E402


def test_off_without_a_developer_id(monkeypatch, tmp_path):
    monkeypatch.delenv("YOLKEE_SIGN_ID", raising=False)
    monkeypatch.delenv("YOLKEE_NOTARY_PROFILE", raising=False)
    ran = []
    monkeypatch.setattr(notarize, "_run", ran.append)
    assert notarize.sign_app(tmp_path / "Yolkee.app") is False
    assert notarize.notarize_dmg(tmp_path / "Yolkee.dmg") is False
    assert ran == []


def test_signs_inside_out_and_notarizes(monkeypatch, tmp_path):
    app = tmp_path / "Yolkee.app"
    (app / "Contents/MacOS").mkdir(parents=True)
    (app / "Contents/Resources/lib").mkdir(parents=True)
    (app / "Contents/MacOS/Yolkee").write_bytes(b"\xcf\xfa\xed\xfe" + b"0" * 8)
    (app / "Contents/MacOS/yolkee-launcher").write_text("#!/bin/sh\n")
    (app / "Contents/Resources/lib/x.dylib").write_bytes(b"\xcf\xfa\xed\xfe")
    (app / "Contents/Resources/notes.txt").write_text("hi")
    monkeypatch.setenv("YOLKEE_SIGN_ID", "Developer ID Application: Test (ABCDE12345)")
    monkeypatch.setenv("YOLKEE_NOTARY_PROFILE", "p")
    ran = []
    monkeypatch.setattr(notarize, "_run", ran.append)
    assert notarize.sign_app(app)
    signed = [c[-1] for c in ran if c[0] == "codesign" and "--verify" not in c]
    assert signed[-1] == str(app)                                    # the app last, its insides first
    assert not any(s.endswith("notes.txt") or s.endswith("MacOS/Yolkee") for s in signed)
    assert all("--timestamp" in c and "runtime" in c for c in ran if c[0] == "codesign" and "--verify" not in c)
    ran.clear()
    sent = []
    monkeypatch.setattr(notarize, "_submit", lambda d, p: sent.append(p))
    assert notarize.notarize_dmg(tmp_path / "Yolkee.dmg")
    assert sent == ["p"]
    assert [c[1] if c[0] == "xcrun" else c[0] for c in ran] == ["codesign", "codesign", "stapler", "spctl"]
