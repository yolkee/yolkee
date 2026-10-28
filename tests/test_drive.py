"""The Drive tab: your Google Drive from the Drive app's folder on the Mac. Folders first, nothing hidden, nothing
outside it, Google Docs open on Google's site, and it's read-only."""
import json
import os
import time

import pytest

from yolkee import accounts, drive, invites, switches


@pytest.fixture()
def my_drive(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "home"))
    root = tmp_path / "GoogleDrive-sam@example.org" / "My Drive"
    (root / "Lab" / "2026").mkdir(parents=True)
    (root / "Lab" / "protocol.pdf").write_bytes(b"%PDF-1.4")
    (root / "Budget.gsheet").write_text(json.dumps({"doc_id": "1AbC_dEf-123", "email": "sam@example.org"}))
    (root / "notes.txt").write_text("hello")
    (root / ".hidden").write_text("x")
    (root / "~$draft.docx").write_text("x")
    old = time.time() - 40 * 86400
    os.utime(root / "notes.txt", (old, old))
    monkeypatch.setattr(accounts, "drive_dirs", lambda: [str(root)])
    monkeypatch.setattr(drive, "_mdfind", lambda args, root, limit: [])
    return root


def test_a_folder_lists_folders_first_and_hides_the_rest(my_drive):
    d = drive.view()
    assert d["installed"] and d["on"] and d["roots"][0]["name"] == "sam@example.org"
    names = [i["name"] for i in d["items"]]
    assert names[0] == "Lab" and set(names) == {"Lab", "Budget.gsheet", "notes.txt"}
    sheet = next(i for i in d["items"] if i["name"] == "Budget.gsheet")
    assert sheet["kind"] == "sheet" and sheet["link"] == "https://docs.google.com/open?id=1AbC_dEf-123"
    assert next(i for i in d["items"] if i["name"] == "notes.txt")["link"].startswith("/api/file/")
    assert {r["name"] for r in d["recent"]} == {"Budget.gsheet", "protocol.pdf"}           # lately changed, any folder
    lab = drive.view(rel="Lab")
    assert [i["name"] for i in lab["items"]] == ["2026", "protocol.pdf"] and lab["crumbs"] == [{"name": "Lab", "path": "Lab"}]


def test_nothing_outside_your_drive(my_drive):
    for bad in ("..", "../..", "/etc", "Lab/../../.."):
        with pytest.raises(LookupError):
            drive.listing("0", bad)
    with pytest.raises(LookupError):
        drive.listing("7", "")


def test_without_the_app_or_switched_off(my_drive, monkeypatch):
    switches.put("drive", False)
    assert drive.view() == {"installed": True, "on": False, "roots": drive.roots()}
    monkeypatch.setattr(accounts, "drive_dirs", lambda: [])
    assert drive.view()["installed"] is False


def test_a_meeting_link_typed_without_https():
    assert invites.check_link("zoom", "zoom.us/j/5550001234") == "https://zoom.us/j/5550001234"
