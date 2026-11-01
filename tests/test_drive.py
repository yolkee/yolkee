"""The Drive tab: the cloud drives syncing to this Mac, found by themselves (Google Drive, iCloud Drive, Dropbox,
OneDrive), lit when found. Folders first, nothing hidden, nothing outside it, Google Docs open on Google's site,
and it's read-only."""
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
    monkeypatch.setattr(drive, "HOME", lambda: tmp_path / "me")
    monkeypatch.setattr(drive, "model", lambda: "MacBook Air")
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


def test_a_file_macos_wont_describe_is_still_listed(my_drive, monkeypatch):
    real = drive._row

    def picky(root, p, st=None):                    # macOS refuses a file's size and date (as it can for iCloud files)
        if p.is_file():
            raise PermissionError(1, "Operation not permitted")
        return real(root, p, st)
    monkeypatch.setattr(drive, "_row", picky)
    items = drive.view()["items"]
    assert {i["name"] for i in items} == {"Lab", "Budget.gsheet", "notes.txt"}          # files never vanish
    assert next(i for i in items if i["name"] == "notes.txt")["mtime"] == 0


def test_nothing_outside_your_drive(my_drive):
    for bad in ("..", "../..", "/etc", "Lab/../../.."):
        with pytest.raises(LookupError):
            drive.listing("google-0", bad)
    with pytest.raises(LookupError):
        drive.listing("nope-7", "")


def test_without_the_app_or_switched_off(my_drive, monkeypatch):
    switches.put("drive", False)
    assert drive.view() == {"installed": True, "on": False, "roots": drive.roots(), "providers": drive.providers()}
    monkeypatch.setattr(accounts, "drive_dirs", lambda: [])
    v = drive.view()
    assert v["installed"] is False and [p["on"] for p in v["providers"]] == [False] * 4


def test_the_four_drives_light_up_when_found(my_drive, tmp_path):
    me = tmp_path / "me"
    ic = me / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    ic.mkdir(parents=True)
    (ic / "Trip.pdf").write_bytes(b"%PDF")
    (ic / ".Taxes 2025.numbers.icloud").write_bytes(b"x")                        # in iCloud, not downloaded yet
    (me / "Library" / "CloudStorage" / "Dropbox").mkdir(parents=True)
    pv = {p["id"]: p for p in drive.providers()}
    assert [p for p in pv] == ["google", "icloud", "dropbox", "onedrive"]
    assert pv["google"]["on"] and pv["icloud"]["on"] and pv["dropbox"]["on"] and not pv["onedrive"]["on"]
    assert "Mac App Store" in pv["onedrive"]["get"]
    v = drive.view(rid=pv["icloud"]["root"])
    assert v["root"] == "icloud-0" and {i["name"]: i.get("cloud", False) for i in v["items"]} == {"Trip.pdf": False, "Taxes 2025.numbers": True}
    assert drive.view(rid="gone-3")["root"] == "google-0"                       # a drive that left: the first one


def test_a_meeting_link_typed_without_https():
    assert invites.check_link("zoom", "zoom.us/j/5550001234") == "https://zoom.us/j/5550001234"
