"""Phone features: location sent with a message, and encrypted notifications."""
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402

from yolkee import push as pushmod  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}


class FakePhone:
    """Plays the browser side of Web Push so we can check what the Mac sends."""
    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.auth = os.urandom(16)
        self.public = pushmod._raw_public(self.key)

    def keys(self):
        return {"p256dh": pushmod.b64u(self.public), "auth": pushmod.b64u(self.auth)}

    def decrypt(self, body: bytes) -> dict:
        salt, idlen = body[:16], body[20]
        as_public = body[21:21 + idlen]
        shared = self.key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public))
        ikm = pushmod._hkdf(self.auth, shared, b"WebPush: info\x00" + self.public + as_public, 32)
        cek = pushmod._hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
        nonce = pushmod._hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
        plain = AESGCM(cek).decrypt(nonce, body[21 + idlen:], None)
        assert plain.endswith(b"\x02")
        return json.loads(plain[:-1])


def test_push_roundtrip(tmp_path):
    phone = FakePhone()
    msg = {"title": "Yolkee", "body": "Done"}
    assert phone.decrypt(pushmod.encrypt(json.dumps(msg).encode(), **phone.keys())) == msg
    p = pushmod.Push(tmp_path)
    assert p.public_key == pushmod.Push(tmp_path).public_key          # key is kept
    hdr = p.vapid_header("https://web.push.apple.com/abc")
    assert hdr.startswith("vapid t=") and f"k={p.public_key}" in hdr
    try:
        p.add({"endpoint": "https://evil.example.com/x", "keys": phone.keys()})
        raise AssertionError("should refuse unknown push services")
    except ValueError:
        pass
    p.add({"endpoint": "https://web.push.apple.com/abc", "keys": phone.keys()}, "iPhone")
    assert len(p.devices()) == 1


def test_location_and_notifications(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CODEX_MODE", "ok")
    args_file = tmp_path / "codex-args.json"
    monkeypatch.setenv("FAKE_CODEX_ARGS_FILE", str(args_file))
    monkeypatch.setattr(Core, "place_name", lambda self, lat, lon: "Newbury Street, Boston")
    phone = FakePhone()
    got = []

    async def apple(request):
        got.append(phone.decrypt(await request.read()))
        assert request.headers["Content-Encoding"] == "aes128gcm"
        return web.Response(status=201)

    async def gone(request):
        return web.Response(status=410)

    async def go():
        papp = web.Application()
        papp.router.add_post("/push/ok", apple)
        papp.router.add_post("/push/gone", gone)
        async with TestServer(papp) as ps:
            core = Core(make_cfg(tmp_path))
            webfe = WebFrontend(core)
            worker = asyncio.create_task(core.worker())
            # register two devices directly (the test server isn't a real push service)
            webfe.push._save([{"endpoint": str(ps.make_url("/push/ok")), "keys": phone.keys(), "device": "iPhone"},
                              {"endpoint": str(ps.make_url("/push/gone")), "keys": phone.keys(), "device": "old"}])
            async with TestClient(TestServer(webfe.app)) as c:
                core.db.add_login_code("ph1")
                await c.post("/api/login", json={"code": "ph1"})
                assert (await (await c.get("/api/push/key")).json())["key"] == webfe.push.public_key
                tid = (await (await c.post("/api/tasks", json={
                    "prompt": "coffee near me", "ai": "codex",
                    "location": {"lat": 42.35, "lon": -71.08, "acc": 30}}, headers=H)).json())["id"]
                for _ in range(100):
                    if got:
                        break
                    await asyncio.sleep(0.1)
                prompt = json.loads(args_file.read_text())["argv"][-1]
                assert "Newbury Street, Boston (42.35, -71.08)" in prompt and "about 30 m" in prompt
                assert got and got[0]["url"].endswith("/#/chats") and got[0]["tag"] == f"task-{tid}"
                assert [d["device"] for d in webfe.push.devices()] == ["iPhone"]   # expired device dropped
                # bad location is ignored, not an error
                r = await c.post("/api/tasks", json={"prompt": "hi", "ai": "codex", "location": {"lat": "x"}}, headers=H)
                assert r.status == 200
            worker.cancel()

    asyncio.run(go())
