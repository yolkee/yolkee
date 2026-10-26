"""Pairing a phone from the QR code, the devices list, and the Face ID lock (passkeys)."""
import asyncio
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402

from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from yolkee.webauthn import b64u  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}


def cbor(v) -> bytes:
    def head(major, n):
        if n < 24:
            return bytes([major << 5 | n])
        if n < 256:
            return bytes([major << 5 | 24, n])
        return bytes([major << 5 | 25]) + n.to_bytes(2, "big")
    if isinstance(v, bool):
        return bytes([0xF5 if v else 0xF4])
    if isinstance(v, int):
        return head(0, v) if v >= 0 else head(1, -1 - v)
    if isinstance(v, bytes):
        return head(2, len(v)) + v
    if isinstance(v, str):
        return head(3, len(v.encode())) + v.encode()
    if isinstance(v, dict):
        return head(5, len(v)) + b"".join(cbor(k) + cbor(x) for k, x in v.items())
    raise TypeError(v)


class FakeFaceID:
    """A tiny platform authenticator: what the iPhone's Secure Enclave does when you use Face ID."""
    def __init__(self, rp_id, origin):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.cred_id = os.urandom(16)
        self.rp, self.origin, self.count = rp_id, origin, 0

    def _cd(self, kind, challenge):
        return json.dumps({"type": kind, "challenge": b64u(challenge.encode()), "origin": self.origin}).encode()

    def create(self, challenge):
        n = self.key.public_key().public_numbers()
        cose = cbor({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")})
        ad = (hashlib.sha256(self.rp.encode()).digest() + bytes([0x45]) + struct.pack(">I", 0) + b"\0" * 16
              + struct.pack(">H", 16) + self.cred_id + cose)
        return {"clientDataJSON": b64u(self._cd("webauthn.create", challenge)),
                "attestationObject": b64u(cbor({"fmt": "none", "attStmt": {}, "authData": ad}))}

    def get(self, challenge, uv=True):
        self.count += 1
        cd = self._cd("webauthn.get", challenge)
        ad = hashlib.sha256(self.rp.encode()).digest() + bytes([0x05 if uv else 0x01]) + struct.pack(">I", self.count)
        sig = self.key.sign(ad + hashlib.sha256(cd).digest(), ec.ECDSA(hashes.SHA256()))
        return {"id": b64u(self.cred_id), "clientDataJSON": b64u(cd), "authenticatorData": b64u(ad),
                "signature": b64u(sig)}


def test_pairing_devices_and_face_id(tmp_path):
    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as phone, TestClient(TestServer(webfe.app)) as home:
            # scanned the QR in Safari: signed in, plus a code for the Home Screen copy
            core.db.add_login_code("qr-code-1")
            j = await (await phone.post("/api/login", json={"code": "qr-code-1", "device": "iPhone · Safari",
                                                            "pair": True})).json()
            assert j["ok"] and len(j["home_code"]) >= 12
            m = await (await phone.get(f"/manifest.webmanifest?code={j['home_code']}")).json()
            assert m["start_url"] == f"/?code={j['home_code']}" and m["display"] == "standalone"
            assert (await (await phone.get("/manifest.webmanifest?code=<bad>")).json())["start_url"] == "/"
            # the Home Screen app opens with that code and gets its own sign-in
            assert (await home.post("/api/login", json={"code": j["home_code"], "device": "iPhone · Home Screen"})).status == 200
            assert (await home.post("/api/login", json={"code": j["home_code"]})).status == 400        # once only
            d = await (await home.get("/api/devices")).json()
            names = {x["name"]: x for x in d["devices"]}
            assert set(names) == {"iPhone · Safari", "iPhone · Home Screen"} and names["iPhone · Home Screen"]["current"]
            # private address never reaches the page
            s = await (await home.get("/api/setup")).json()
            assert s["phone_url"] == "" and "ts.net" not in json.dumps(s)
            # sign the Safari copy out from the Home Screen app
            await home.delete(f"/api/devices/{names['iPhone · Safari']['id']}", headers=H)
            assert (await phone.get("/api/state")).status == 401

            # Face ID on: register a passkey
            host = f"{home.server.host}:{home.server.port}"
            face = FakeFaceID(home.server.host, f"http://{host}")
            c = await (await home.post("/api/passkey/challenge", headers=H, json={})).json()
            assert (await home.post("/api/passkey/register", headers=H, json=face.create(c["challenge"]))).status == 200
            assert (await home.get("/api/state")).status == 200                  # just turned on: unlocked
            # 10 minutes later: locked
            tok = home.session.cookie_jar.filter_cookies(home.make_url("/"))["yolkee_session"].value
            core.db.update_session(tok, unlocked_until=0)
            r = await home.get("/api/chats")
            assert r.status == 423 and (await r.json())["locked"]
            assert (await (await home.get("/api/ping")).json())["locked"] is True
            # wrong: no Face ID used (user verification flag missing)
            c = await (await home.post("/api/passkey/challenge", headers=H, json={})).json()
            assert c["cred_id"] == b64u(face.cred_id)
            assert (await home.post("/api/passkey/unlock", headers=H, json=face.get(c["challenge"], uv=False))).status == 400
            # replayed challenge refused
            c = await (await home.post("/api/passkey/challenge", headers=H, json={})).json()
            good = face.get(c["challenge"])
            assert (await home.post("/api/passkey/unlock", headers=H, json=good)).status == 200
            assert (await home.post("/api/passkey/unlock", headers=H, json=good)).status == 400
            assert (await home.get("/api/chats")).status == 200
            # a different key can't unlock
            core.db.update_session(tok, unlocked_until=0)
            other = FakeFaceID(home.server.host, f"http://{host}")
            other.cred_id = face.cred_id
            c = await (await home.post("/api/passkey/challenge", headers=H, json={})).json()
            assert (await home.post("/api/passkey/unlock", headers=H, json=other.get(c["challenge"]))).status == 400
            assert (await home.get("/api/chats")).status == 423
            # the iPhone app: after a passkey unlock it keeps a key behind Face ID; next time one Face ID is enough
            assert (await home.post("/api/passkey/facekey", headers=H, json={})).status == 423      # only when unlocked
            c = await (await home.post("/api/passkey/challenge", headers=H, json={})).json()
            assert (await home.post("/api/passkey/unlock", headers=H, json=face.get(c["challenge"]))).status == 200
            key = (await (await home.post("/api/passkey/facekey", headers=H, json={})).json())["secret"]
            assert key not in json.dumps(dict(core.db.session(tok)))                                  # only its hash is kept
            core.db.update_session(tok, unlocked_until=0)
            assert (await home.post("/api/passkey/faceunlock", headers=H, json={"secret": "guess"})).status == 403
            assert (await home.post("/api/passkey/faceunlock", headers=H, json={"secret": key})).status == 200
            assert (await home.get("/api/chats")).status == 200
            core.db.update_session(tok, unlocked_until=0)
            for _ in range(5):                                                                        # guessing drops it
                await home.post("/api/passkey/faceunlock", headers=H, json={"secret": "nope"})
            assert (await home.post("/api/passkey/faceunlock", headers=H, json={"secret": key})).status == 403
    asyncio.run(go())


def test_fresh_start(tmp_path):
    from yolkee.fresh import fresh_start
    (tmp_path / "yolkee.db").write_text("x")
    (tmp_path / "chats" / "chat-0001").mkdir(parents=True)
    (tmp_path / "identity").mkdir()
    (tmp_path / "ai.json").write_text("{}")
    (tmp_path / "phone_url.txt").write_text("https://x")
    where = fresh_start(tmp_path)
    assert (where / "yolkee.db").exists() and (where / "chats" / "chat-0001").exists()
    assert not (tmp_path / "yolkee.db").exists() and not (tmp_path / "identity").exists()
    assert (tmp_path / "ai.json").exists() and (tmp_path / "phone_url.txt").exists()     # sign-ins kept
    assert fresh_start(tmp_path) is None


def test_perms_status(tmp_path, monkeypatch):
    from yolkee import perms, screen
    monkeypatch.setattr(screen, "allowed", lambda: False)
    monkeypatch.setattr(perms, "HOME", tmp_path)
    (tmp_path / "Documents").mkdir()
    st = perms.status()
    assert st["files"] is True and st["full_disk"] is False and st["screen"] is False
    assert set(st) == {"files", "full_disk", "mail", "messages", "notes", "contacts", "calendar", "reminders", "screen"}
