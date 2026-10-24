"""A five-minute link to one file, for viewers that can't carry the session (the iPhone's preview, Share)."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from test_core import make_cfg  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402

H = {"X-Yolkee": "1"}


def test_a_link_opens_one_file_for_five_minutes(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    async def go():
        core = Core(make_cfg(tmp_path))
        fe = WebFrontend(core)
        wd = tmp_path / "w"
        wd.mkdir()
        (wd / "report.pdf").write_bytes(b"%PDF-1.4 report")
        (wd / ".secret").write_text("no")
        (tmp_path / "outside.txt").write_text("no")
        tid = core.db.create_task(0, "x", source="web")
        core.db.update_task(tid, workdir=str(wd))
        async with TestClient(TestServer(fe.app)) as c:
            assert (await c.post("/api/share-link", json={"path": f"/api/files/{tid}/report.pdf"}, headers=H)).status == 401
            core.db.add_login_code("l1")
            await c.post("/api/login", json={"code": "l1"})
            j = await (await c.post("/api/share-link", json={"path": f"/api/files/{tid}/report.pdf"}, headers=H)).json()
            assert j["expires_in"] == 300 and j["url"].startswith("/f/")
            for bad in (f"/api/files/{tid}/.secret", f"/api/files/{tid}/../outside.txt", "/api/health/records/1",
                        "/api/vault/passport"):
                assert (await c.post("/api/share-link", json={"path": bad}, headers=H)).status == 404, bad
            c.session.cookie_jar.clear()                                    # a viewer with no session
            r = await c.get(j["url"])
            assert r.status == 200 and await r.read() == b"%PDF-1.4 report"
            assert "sandbox" in r.headers["Content-Security-Policy"] and r.headers["Cache-Control"] == "private, no-store"
            exp, sig, p = j["url"].split("/")[2:5]
            assert (await c.get(f"/f/{exp}/{'0' * 32}/{p}")).status == 410  # a made-up signature
            assert (await c.get(f"/f/{int(exp) + 999}/{sig}/{p}")).status == 410   # a longer life it wasn't given
            monkeypatch.setattr(time, "time", lambda: int(exp) + 1)
            assert (await c.get(j["url"])).status == 410                   # five minutes later
    asyncio.run(go())
