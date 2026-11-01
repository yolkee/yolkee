"""A release is never built unsigned by accident: macOS would keep asking people for their password."""
import importlib.util
from pathlib import Path


def _load():
    spec = importlib.util.spec_from_file_location("release_colors", Path(__file__).parent.parent / "packaging" / "release_colors.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_a_release_needs_a_developer_id(monkeypatch):
    m = _load()
    monkeypatch.delenv("YOLKEE_SIGN_ID", raising=False)
    ran = []
    monkeypatch.setattr(m.subprocess, "run", lambda *a, **k: ran.append(a) or type("R", (), {"returncode": 1})())
    assert m.main([]) == 2 and not ran                       # nothing is built without a signing identity
    assert m.main(["--unsigned", "pink"]) == 1 and ran      # a test build on purpose: it goes ahead
