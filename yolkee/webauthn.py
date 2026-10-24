"""Face ID / Touch ID lock with passkeys (WebAuthn), verified on the Mac.

The private key is made inside the iPhone's Secure Enclave and never leaves it; Yolkee only stores the public key.
Each unlock is a fresh signature over a one-time challenge, so a copied cookie alone can't open Yolkee.
Only what's needed is implemented: ES256 keys, "none" attestation, user verification required.
"""
from __future__ import annotations

import base64
import hashlib
import json
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec


class WebAuthnError(ValueError):
    pass


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    except Exception:
        raise WebAuthnError("Bad encoding")


# ---- minimal CBOR (RFC 8949) decoder: enough for attestation objects and COSE keys ----------------
def cbor_decode(data: bytes, pos: int = 0):
    if pos >= len(data):
        raise WebAuthnError("Truncated CBOR")
    ib = data[pos]
    major, info = ib >> 5, ib & 31
    pos += 1
    if info < 24:
        val = info
    elif info in (24, 25, 26, 27):
        n = 1 << (info - 24)
        if pos + n > len(data):
            raise WebAuthnError("Truncated CBOR")
        val = int.from_bytes(data[pos:pos + n], "big")
        pos += n
    else:
        raise WebAuthnError("Unsupported CBOR")
    if major == 0:
        return val, pos
    if major == 1:
        return -1 - val, pos
    if major in (2, 3):
        chunk = data[pos:pos + val]
        if len(chunk) != val:
            raise WebAuthnError("Truncated CBOR")
        return (chunk if major == 2 else chunk.decode()), pos + val
    if major == 4:
        out = []
        for _ in range(val):
            item, pos = cbor_decode(data, pos)
            out.append(item)
        return out, pos
    if major == 5:
        out = {}
        for _ in range(val):
            k, pos = cbor_decode(data, pos)
            v, pos = cbor_decode(data, pos)
            out[k] = v
        return out, pos
    if major == 7:
        return {20: False, 21: True, 22: None}.get(info), pos
    raise WebAuthnError("Unsupported CBOR")


def _client_data(raw_b64: str, kind: str, challenge: str, origins: set[str]) -> bytes:
    raw = unb64u(raw_b64)
    try:
        cd = json.loads(raw)
    except ValueError:
        raise WebAuthnError("Bad client data")
    if cd.get("type") != kind:
        raise WebAuthnError("Wrong ceremony")
    if cd.get("challenge") != b64u(challenge.encode()):   # the page sends the challenge text as bytes
        raise WebAuthnError("Challenge mismatch")
    if cd.get("origin") not in origins:
        raise WebAuthnError("Wrong origin")
    return raw


def _auth_data(ad: bytes, rp_id: str) -> tuple[int, int]:
    if len(ad) < 37:
        raise WebAuthnError("Short authenticator data")
    if ad[:32] != hashlib.sha256(rp_id.encode()).digest():
        raise WebAuthnError("Wrong site")
    flags = ad[32]
    if not flags & 0x01:
        raise WebAuthnError("User not present")
    if not flags & 0x04:
        raise WebAuthnError("Face ID / passcode wasn't used")
    return flags, struct.unpack(">I", ad[33:37])[0]


def verify_registration(client_data_b64: str, attestation_b64: str, challenge: str, rp_id: str,
                        origins: set[str]) -> dict:
    _client_data(client_data_b64, "webauthn.create", challenge, origins)
    att, _ = cbor_decode(unb64u(attestation_b64))
    if not isinstance(att, dict) or "authData" not in att:
        raise WebAuthnError("Bad attestation")
    ad = att["authData"]
    flags, count = _auth_data(ad, rp_id)
    if not flags & 0x40:
        raise WebAuthnError("No credential in response")
    cred_len = struct.unpack(">H", ad[53:55])[0]
    cred_id = ad[55:55 + cred_len]
    key, _ = cbor_decode(ad, 55 + cred_len)
    if not isinstance(key, dict) or key.get(1) != 2 or key.get(3) != -7 or key.get(-1) != 1:
        raise WebAuthnError("Only P-256 passkeys are supported")
    x, y = key.get(-2), key.get(-3)
    if not (isinstance(x, bytes) and isinstance(y, bytes) and len(x) == len(y) == 32):
        raise WebAuthnError("Bad public key")
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + x + y)   # validates the point
    return {"id": b64u(cred_id), "x": b64u(x), "y": b64u(y), "count": count}


def verify_assertion(cred: dict, cred_id: str, client_data_b64: str, auth_data_b64: str, signature_b64: str,
                     challenge: str, rp_id: str, origins: set[str]) -> int:
    if cred_id != cred.get("id"):
        raise WebAuthnError("Unknown passkey")
    raw_cd = _client_data(client_data_b64, "webauthn.get", challenge, origins)
    ad = unb64u(auth_data_b64)
    _, count = _auth_data(ad, rp_id)
    pub = ec.EllipticCurvePublicKey.from_encoded_point(
        ec.SECP256R1(), b"\x04" + unb64u(cred["x"]) + unb64u(cred["y"]))
    try:
        pub.verify(unb64u(signature_b64), ad + hashlib.sha256(raw_cd).digest(), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise WebAuthnError("Signature didn't match")
    if count and cred.get("count") and count <= cred["count"]:
        raise WebAuthnError("This passkey looks copied")
    return count
