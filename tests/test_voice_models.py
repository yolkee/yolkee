"""The speech models you can listen with: a list with sizes, download / use / delete, like Orca's voice settings."""
import os
from pathlib import Path

import pytest

from yolkee import switches, voice


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(voice, "MODELS", tmp_path / "models")
    voice.DOWNLOADS.clear()
    monkeypatch.setattr(voice, "_model", None)
    return tmp_path


def fake_download(mid: str, files=("model.bin", "config.json")):
    """What the real download leaves: snapshot files that point into the shared blobs folder."""
    d = voice._repo_dir(mid)
    snap, blobs = d / "snapshots" / "abc", voice.MODELS / "blobs"
    snap.mkdir(parents=True), blobs.mkdir(parents=True, exist_ok=True)
    for f in files:
        blob = blobs / f"{mid}-{f}"
        blob.write_bytes(b"x" * 10)
        os.symlink(blob, snap / f)


def test_the_list_shows_every_model_with_its_size_and_state(home):
    fake_download("small")
    rows = {m["id"]: m for m in voice.models()}
    assert list(rows) == ["tiny", "base", "small", "medium", "large-v3-turbo"]
    assert rows["small"]["state"] == "ready" and rows["small"]["in_use"] and rows["small"]["recommended"]
    assert rows["medium"]["state"] == "none" and rows["medium"]["size_mb"] > 1000 and not rows["medium"]["in_use"]


def test_use_needs_the_download_and_switches_what_hears_you(home):
    with pytest.raises(ValueError):
        voice.use("base")                                   # not downloaded yet
    fake_download("base")
    voice.use("base")
    assert voice.selected() == "base" and switches.get("voice_model") == "base" and voice.model_ready()
    assert [m["id"] for m in voice.models() if m["in_use"]] == ["base"]


def test_delete_removes_the_model_but_not_the_one_in_use(home):
    fake_download("small"), fake_download("base")
    with pytest.raises(ValueError):
        voice.delete("small")                               # in use
    voice.delete("base")
    assert not voice.ready("base") and not voice._repo_dir("base").exists()
    assert not list((voice.MODELS / "blobs").glob("base-*")) and list((voice.MODELS / "blobs").glob("small-*"))
    with pytest.raises(ValueError):
        voice.delete("nope")


def test_a_download_shows_progress_and_a_failure_can_be_retried(home, monkeypatch):
    class Instant:
        def __init__(self, target, daemon=None, name=None):
            self.target = target

        def start(self):
            self.target()
    monkeypatch.setattr(voice.threading, "Thread", Instant)
    monkeypatch.setattr(voice, "_ensure_path", lambda: None)
    import sys
    import types
    boom = {"on": True}

    def dl(mid, cache_dir=None):
        if boom["on"]:
            raise OSError("offline")
        fake_download(mid)
    fake = types.ModuleType("faster_whisper.utils")
    fake.download_model = dl
    monkeypatch.setitem(sys.modules, "faster_whisper", types.ModuleType("faster_whisper"))
    monkeypatch.setitem(sys.modules, "faster_whisper.utils", fake)
    voice.download("tiny")
    row = [m for m in voice.models() if m["id"] == "tiny"][0]
    assert row["state"] == "none" and "internet" in row["error"]          # said plainly, and Download is offered again
    boom["on"] = False
    voice.download("tiny")                                                # tapping it again tries again
    assert [m for m in voice.models() if m["id"] == "tiny"][0]["state"] == "ready"
    assert "error" not in [m for m in voice.models() if m["id"] == "tiny"][0]


def test_a_started_download_shows_how_far_along_it_is(home):
    voice.DOWNLOADS["medium"] = {}
    (voice.MODELS / "blobs").mkdir(parents=True)
    (voice.MODELS / "blobs" / "abc.incomplete").write_bytes(b"x" * 750_000_000)
    row = [m for m in voice.models() if m["id"] == "medium"][0]
    assert row["state"] == "downloading" and row["pct"] == 50
