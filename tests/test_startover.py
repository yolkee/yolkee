"""Start Over on This Mac: everything Yolkee keeps here is removed (the folder to the Trash), then setup begins."""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from yolkee import keychain, startover  # noqa: E402


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    (h / ".Trash").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: h))
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    ran = []
    monkeypatch.setattr(startover.subprocess, "run", lambda a, **k: ran.append(a))
    return h, ran


def test_everything_goes_and_the_folder_is_in_the_trash(home):
    h, ran = home
    root = h / "Yolkee"
    (root / "chats").mkdir(parents=True)
    (root / "yolkee.db").write_text("x")
    (root / "chats" / "1.json").write_text("{}")
    keychain.set("yolkee-vault", "passport_number", "X1")
    keychain.set("yolkee-api", "openai", "sk-1")
    keychain.set("yolkee-logins", "a", "pw")
    keychain.set("someone-else", "k", "keep")
    done = startover.wipe(root)
    assert done["keychain"] == 3 and keychain.get("someone-else", "k") == "keep" and not keychain.get("yolkee-vault", "passport_number")
    assert root.is_dir() and not list(root.iterdir())                          # empty, new
    assert (Path(done["trash"]) / "chats" / "1.json").exists() and Path(done["trash"]).parent == h / ".Trash"
    assert ["tccutil", "reset", "All", "app.yolkee.mac"] in ran and ["tccutil", "reset", "All", "app.yolkee.agent"] in ran


def test_never_a_folder_that_isnt_yolkees(home):
    h, _ = home
    (h / "Documents").mkdir()
    (h / "yolkee.db").write_text("x")
    for bad in (h, h.parent, h / "Documents"):
        with pytest.raises(ValueError):
            startover.wipe(bad)
    assert (h / "Documents").exists() and (h / "yolkee.db").exists()


def test_every_keychain_service_is_listed():
    import re
    root = Path(startover.__file__).parent
    used = set()
    for f in root.rglob("*.py"):
        used |= set(re.findall(r'^(?:KEY_)?SERVICE = "([^"]+)"', f.read_text(), re.M))
    assert used <= set(startover.services())


def test_only_at_the_mac_and_only_when_confirmed(tmp_path, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee import macauth
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    wiped, exits = [], []
    monkeypatch.setattr(startover, "wipe", lambda root, window=None: wiped.append(root) or {"keychain": 0, "trash": "t"})
    monkeypatch.setattr("yolkee.api.setup.os._exit", lambda c: exits.append(c))
    answer = {"v": False}
    monkeypatch.setattr(macauth, "confirm", lambda reason: answer["v"])

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("so1")
            await c.post("/api/login", json={"code": "so1"})
            H = {"X-Yolkee": "1"}
            far = await c.post("/api/start/over", headers={**H, "Tailscale-User-Login": "me@example.org"}, json={})
            assert far.status == 403 and not wiped                              # from the phone: no
            assert (await c.post("/api/start/over", headers=H, json={})).status == 403 and not wiped   # Touch ID said no
            answer["v"] = True
            r = await c.post("/api/start/over", headers=H, json={})
            assert r.status == 200 and wiped == [core.cfg.work_root]
            await asyncio.sleep(1.2)
            assert exits == [3]                                                 # the service restarts, new
    asyncio.run(go())
