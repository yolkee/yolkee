"""Notifications on your iPhone (Web Push, RFC 8030/8291/8292), with no extra service.

The Mac encrypts each notification for your phone and hands it to Apple's push service; Apple can't read it.
Keys live in ~/Yolkee/push/. Subscriptions are per device and are dropped when the device says they're gone.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import time
from pathlib import Path
from urllib.parse import urlparse

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

log = logging.getLogger("yolkee.push")
CONTACT = "mailto:hello@yolkee.dev"


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _hkdf(salt: bytes, ikm: bytes, info: bytes, n: int) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=n, salt=salt, info=info).derive(ikm)


def _raw_public(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def encrypt(payload: bytes, p256dh: str, auth: str) -> bytes:
    """aes128gcm content encoding for Web Push (RFC 8291), single record."""
    ua_public = unb64u(p256dh)
    auth_secret = unb64u(auth)
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    as_public = _raw_public(ephemeral)
    shared = ephemeral.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public))
    ikm = _hkdf(auth_secret, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    salt = os.urandom(16)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    body = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)
    return salt + (4096).to_bytes(4, "big") + bytes([len(as_public)]) + as_public + body


class Push:
    def __init__(self, home: Path):
        self.dir = home / "push"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.subs_file = self.dir / "devices.json"
        kf = self.dir / "vapid.pem"
        if kf.exists():
            self.key = serialization.load_pem_private_key(kf.read_bytes(), password=None)
        else:
            self.key = ec.generate_private_key(ec.SECP256R1())
            kf.write_bytes(self.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                  serialization.NoEncryption()))
            os.chmod(kf, 0o600)
        self.public_key = b64u(_raw_public(self.key))

    # ---- devices ------------------------------------------------------------------------------
    def devices(self) -> list[dict]:
        try:
            return json.loads(self.subs_file.read_text())
        except (OSError, ValueError):
            return []

    def _save(self, subs: list[dict]) -> None:
        tmp = self.subs_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(subs, indent=1))
        os.chmod(tmp, 0o600)
        tmp.replace(self.subs_file)

    def add(self, sub: dict, device: str = "") -> None:
        ep = str(sub.get("endpoint", ""))
        keys = sub.get("keys") or {}
        host = urlparse(ep).hostname or ""
        if not ep.startswith("https://") or not keys.get("p256dh") or not keys.get("auth"):
            raise ValueError("That doesn't look like a notification subscription.")
        if not any(host == d or host.endswith("." + d) for d in ("push.apple.com", "googleapis.com", "mozilla.com",
                                                                   "notify.windows.com", "mozaws.net")):
            raise ValueError("Unknown notification service.")
        subs = [s for s in self.devices() if s["endpoint"] != ep]
        subs.append({"endpoint": ep, "keys": {"p256dh": keys["p256dh"], "auth": keys["auth"]},
                     "device": device[:80], "added": int(time.time())})
        self._save(subs)

    def remove(self, endpoint: str) -> None:
        self._save([s for s in self.devices() if s["endpoint"] != endpoint])

    # ---- sending ------------------------------------------------------------------------------
    def vapid_header(self, endpoint: str) -> str:
        u = urlparse(endpoint)
        header = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
        claims = b64u(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(time.time()) + 12 * 3600,
                                  "sub": CONTACT}).encode())
        r, s = decode_dss_signature(self.key.sign(f"{header}.{claims}".encode(), ec.ECDSA(hashes.SHA256())))
        sig = b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
        return f"vapid t={header}.{claims}.{sig}, k={self.public_key}"

    async def send(self, title: str, body: str, url: str = "/", tag: str = "", badge: int | None = None) -> int:
        import aiohttp
        payload = json.dumps({"title": title, "body": body[:180], "url": url, "tag": tag,
                              **({"badge": badge} if badge is not None else {})}).encode()
        sent, gone = 0, []
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http:
            for s in self.devices():
                try:
                    data = encrypt(payload, s["keys"]["p256dh"], s["keys"]["auth"])
                    async with http.post(s["endpoint"], data=data, headers={
                            "Authorization": self.vapid_header(s["endpoint"]), "Content-Encoding": "aes128gcm",
                            "Content-Type": "application/octet-stream", "TTL": "86400", "Urgency": "high"}) as r:
                        if r.status in (404, 410):
                            gone.append(s["endpoint"])
                        elif r.status < 300:
                            sent += 1
                        else:
                            log.warning("push to %s failed: %s %s", s.get("device"), r.status, (await r.text())[:200])
                except Exception as e:      # offline etc. — never let a notification break a task
                    log.warning("push failed: %s", e)
        for ep in gone:
            self.remove(ep)
        return sent
