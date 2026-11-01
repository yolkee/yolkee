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


def test_a_pdf_in_any_drive_opens(my_drive, tmp_path):
    """Tapping a PDF in Drive opens it (any drive Drive shows, not only Documents/Desktop/Downloads), unsandboxed so
    Chrome's PDF viewer can draw it; other files keep the sandbox."""
    import asyncio
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee import finder
    from yolkee.core import Core
    from yolkee.web import WebFrontend

    async def go():
        cfg = make_cfg(tmp_path)
        cfg.allowed_dirs = [tmp_path / "elsewhere"]                    # the drive isn't in the usual folders
        fe = WebFrontend(Core(cfg))
        async with TestClient(TestServer(fe.app)) as c:
            fe.core.db.add_login_code("c1")
            await c.post("/api/login", json={"code": "c1"})
            r = await c.get(finder.link_for(str(my_drive / "Lab" / "protocol.pdf")))
            assert r.status == 200 and "sandbox" not in r.headers["Content-Security-Policy"]
            r = await c.get(finder.link_for(str(my_drive / "notes.txt")))
            assert r.status == 200 and "sandbox" in r.headers["Content-Security-Policy"]
            assert (await c.get(finder.link_for(str(tmp_path / "secret.txt")))).status == 404   # outside: no
    (tmp_path / "secret.txt").write_text("x")
    asyncio.run(go())


def test_a_pdf_opens_as_pages_inside_yolkee(my_drive, tmp_path, monkeypatch):
    """The phone's Home Screen app can't show a PDF itself: the Mac draws each page, the page shows them with Done."""
    import asyncio
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee import finder, pdfpages
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setattr(pdfpages, "count", lambda path: 2)                     # tests never call into macOS itself
    monkeypatch.setattr(pdfpages, "page_png", lambda path, n, mtime=0: b"\x89PNG-page" if 1 <= n <= 2 else b"")

    async def go():
        fe = WebFrontend(Core(make_cfg(tmp_path)))
        async with TestClient(TestServer(fe.app)) as c:
            fe.core.db.add_login_code("c1")
            await c.post("/api/login", json={"code": "c1"})
            link = finder.link_for(str(my_drive / "Lab" / "protocol.pdf"))
            assert (await (await c.get(link + "?pages=1")).json())["pages"] == 2
            r = await c.get(link + "?page=2")
            assert r.status == 200 and r.content_type == "image/png" and (await r.read()) == b"\x89PNG-page"
            assert (await c.get(link + "?page=3")).status == 404
            assert (await c.get(finder.link_for(str(my_drive / "notes.txt")) + "?page=1")).status == 200   # not a PDF: the file
    asyncio.run(go())


def test_files_only_in_the_cloud_can_be_opened(monkeypatch):
    """macOS refuses to bring an iCloud-only file down for a background program unless it asks (errno 11)."""
    import ctypes
    import sys
    calls = []

    class Libc:
        def setiopolicy_np(self, *a):
            calls.append(a)
            return 0
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(ctypes, "CDLL", lambda name: Libc())
    assert drive.allow_cloud_downloads() and calls == [(3, 0, 2)]
