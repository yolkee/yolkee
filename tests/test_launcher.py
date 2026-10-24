"""The Mac app starts Python with -P, so a folder named "yolkee" lying in the data folder is never run as Yolkee."""
import re
from pathlib import Path

LAUNCHER = Path(__file__).resolve().parents[1] / "packaging" / "launcher.sh"


def test_every_start_ignores_the_data_folder():
    s = LAUNCHER.read_text()
    starts = re.findall(r'"\$(?:RUNPY|PY)"\s+(-\S+\s+)*-m yolkee', s) + re.findall(r"<string>-m</string><string>yolkee</string>", s)
    assert starts, "no Yolkee start found in the launcher"
    for line in s.splitlines():
        if re.search(r'"\$(RUNPY|PY)"[^|>]*-m yolkee', line):
            assert " -P -m yolkee" in line, line
    assert "<string>-P</string><string>-m</string><string>yolkee</string>" in s


def test_the_mac_window_app_and_quiet_restarts(tmp_path, monkeypatch):
    """Yolkee opens as its own Mac window (packaging/mac/main.swift): the launcher hands it the signed-in address
    instead of opening a browser, and a restart after an update runs the launcher quietly, never popping a window."""
    from yolkee import devmode
    src = LAUNCHER.read_text()
    assert 'if [ -n "$YOLKEE_NATIVE" ]; then' in src and 'echo "YOLKEE_URL=$URL"' in src
    assert src.index('echo "YOLKEE_URL=$URL"') < src.index('open -na "Google Chrome"')
    app = tmp_path / "Yolkee.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    assert devmode.relaunch_cmd(app, 2)[2].endswith('open -g "$0"')                 # an older app: opened as before
    (app / "Contents" / "MacOS" / "yolkee-launcher").write_text("#!/bin/sh\n")
    cmd = devmode.relaunch_cmd(app, 2)
    assert "YOLKEE_NATIVE=1" in cmd[2] and cmd[3].endswith("yolkee-launcher") and "open" not in cmd[2]
    swift = (LAUNCHER.parent / "mac" / "main.swift").read_text()
    assert "applicationShouldHandleReopen" in swift and "NSWorkspace.shared.open(u)" in swift
    assert 'origin.host == "127.0.0.1" && origin.port == port ? .grant : .deny' in swift   # the mic: only Yolkee's page


def test_the_app_builds_without_swiftc(monkeypatch, tmp_path):
    import sys
    sys.path.insert(0, str(LAUNCHER.parent))
    import build_mac_app
    monkeypatch.setattr(build_mac_app.sys, "platform", "linux")
    assert build_mac_app.native_window(tmp_path / "Yolkee") is False                 # then the launcher is the app


def test_the_python_download_is_checked_before_it_runs():
    src = LAUNCHER.read_text()
    assert 'PBS_SHA_aarch64="84cb7acb' in src and 'PBS_SHA_x86_64="f76a921e' in src
    assert src.index('[ "$GOT" != "${!WANT}" ]') < src.index('/usr/bin/tar -xzf "$TMP/py.tgz"')   # checked before unpacking
