"""Signing a Shortcut: retried when Apple's service hiccups, and reused when nothing changed."""
import subprocess

import pytest

from yolkee import shortcut_sign, switches


def test_retry_then_reuse(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(shortcut_sign.time, "sleep", lambda s: None)
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if len(calls) == 1:
            return subprocess.CompletedProcess(cmd, 1, "", "Error: (NSURLErrorDomain error 500.)")
        open(cmd[cmd.index("--output") + 1], "wb").write(b"SIGNED" * 40)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(shortcut_sign.subprocess, "run", run)
    assert shortcut_sign.sign("Yolkee Health", b"plist-1", key="https://m/hook/health/a").startswith(b"SIGNED")
    assert len(calls) == 2
    assert shortcut_sign.sign("Yolkee Health", b"plist-2-new-uuids", key="https://m/hook/health/a").startswith(b"SIGNED")
    assert len(calls) == 2                       # same link: no signing at all


def test_apple_down_message(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(shortcut_sign.time, "sleep", lambda s: None)
    monkeypatch.setattr(shortcut_sign.subprocess, "run",
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "NSURLErrorDomain error 500"))
    with pytest.raises(shortcut_sign.SignError, match="isn't answering"):
        shortcut_sign.sign("Ask Yolkee", b"x", key="k")
