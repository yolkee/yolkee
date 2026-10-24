"""A file Spotlight hasn't indexed yet (just downloaded, a new folder) is still found, by its name."""
import subprocess

from yolkee import finder


def test_found_by_name_when_spotlight_has_nothing(tmp_path, monkeypatch):
    (tmp_path / "Taxes").mkdir()
    (tmp_path / "Taxes" / "invoice-2025.pdf").write_text("x")
    (tmp_path / ".hidden").mkdir()
    (tmp_path / ".hidden" / "invoice-secret.pdf").write_text("x")
    monkeypatch.setattr(finder.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(finder, "link_for", lambda p: "")
    got = finder.find_files("invoice", [tmp_path])
    assert [x["name"] for x in got] == ["invoice-2025.pdf"]       # never from hidden folders
