"""Real Mac app icons: only listed apps, only when installed, never a broken image."""
import subprocess

from yolkee import macicons, switches

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200


def test_only_listed_apps(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    assert macicons.icon("../../etc/passwd") is None
    assert macicons.icon("nope") is None


def test_installed_app_icon_is_drawn_once(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    app = tmp_path / "Mail.app"
    app.mkdir()
    monkeypatch.setattr(macicons, "APPS", {"mail": [str(app)], "gone": [str(tmp_path / "Gone.app")]})
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        open(cmd[-1], "wb").write(PNG)
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(macicons.subprocess, "run", fake_run)
    assert macicons.available() == ["mail"]
    assert macicons.icon("mail") == PNG
    assert macicons.icon("mail") == PNG
    assert len(calls) == 1 and calls[0][0] == "osascript" and calls[0][-2] == str(app)
    assert macicons.icon("gone") is None


def test_failed_draw_is_remembered(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    app = tmp_path / "Siri.app"
    app.mkdir()
    monkeypatch.setattr(macicons, "APPS", {"siri": [str(app)]})
    monkeypatch.setattr(macicons.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1))
    assert macicons.icon("siri") is None
    assert macicons.available() == []
