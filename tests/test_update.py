import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yolkee import updater  # noqa: E402


class R(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_check(monkeypatch):
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.generate()
    pub = base64.b64encode(key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    monkeypatch.setattr(updater, "current", lambda: "0.5.0")
    monkeypatch.setattr(updater, "feed_url", lambda: "")
    assert updater.check()["configured"] is False
    monkeypatch.setattr(updater, "feed_url", lambda: "https://example.com/latest.json")
    monkeypatch.setattr(updater, "public_key", lambda: pub)
    feed = {"version": "0.10.0", "url": "https://example.com/Yolkee-mac.zip", "sha256": "a" * 64, "notes": "Faster"}
    monkeypatch.setattr(updater, "_open", lambda req, timeout=0: R(json.dumps(feed).encode()))
    try:
        updater.check()
        raise AssertionError("unsigned feed must be refused")
    except RuntimeError as e:
        assert "signed" in str(e)
    feed["sig"] = base64.b64encode(key.sign(updater.payload_bytes(feed))).decode()
    c = updater.check()
    assert c["available"] and c["latest"] == "0.10.0" and c["notes"] == "Faster"       # 0.10 > 0.5, not text order
    feed["version"] = "0.5.0"
    feed["sig"] = base64.b64encode(key.sign(updater.payload_bytes(feed))).decode()
    assert not updater.check()["available"]
    feed["url"] = "https://evil.example.com/x.zip"            # tampered after signing
    try:
        updater.check()
        raise AssertionError("tampered feed must be refused")
    except RuntimeError:
        pass
    try:
        updater.install({"url": "http://insecure", "sha256": "x"})
        raise AssertionError("must refuse")
    except RuntimeError:
        pass


def test_a_signed_update_reaches_install_as_it_was_signed(tmp_path, monkeypatch):
    """check() hands install() exactly what the publisher signed (it used to drop the signature, so nothing installed),
    and install() still refuses anything that isn't signed."""
    import json as _json
    from yolkee import updater
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    signed = {"version": "9.9.9", "url": "https://example.org/Yolkee-mac.zip", "sha256": "a" * 64, "notes": "x", "sig": "s"}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return _json.dumps(signed).encode()
    monkeypatch.setattr(updater, "feed_url", lambda: "https://example.org/latest.json")
    monkeypatch.setattr(updater, "public_key", lambda: "k")
    monkeypatch.setattr(updater, "_open", lambda req, timeout=10: R())
    monkeypatch.setattr(updater, "verify", lambda info: info.get("sig") == "s")
    out = updater.check()
    assert out["signed"] == signed
    seen = {}

    def stop(*a, **k):
        seen["got_past_verify"] = True
        raise RuntimeError("stop here")
    monkeypatch.setattr(updater, "_open", stop)
    monkeypatch.setenv("YOLKEE_APP", str(tmp_path / "Yolkee.app"))
    (tmp_path / "Yolkee.app").mkdir()
    try:
        updater.install(out)
    except RuntimeError:
        pass
    assert seen.get("got_past_verify")                                      # a signed update gets to the download
    try:
        updater.install({**out, "signed": {**signed, "sig": "forged"}})
        raise AssertionError("installed a forged update")
    except RuntimeError as e:
        assert "isn't signed" in str(e)


def test_build_refuses_a_feed_without_a_signing_key(monkeypatch):
    import pytest
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "packaging"))
    import build_mac_app
    monkeypatch.setenv("YOLKEE_UPDATE_FEED", "https://example.com/latest.json")
    monkeypatch.delenv("YOLKEE_SIGNING_KEY", raising=False)
    assert build_mac_app.signing_key() is None
    src = Path(build_mac_app.__file__).read_text()
    assert "YOLKEE_UPDATE_FEED is set but YOLKEE_SIGNING_KEY isn't" in src


def _signed_feed(monkeypatch, tmp_path, **extra):
    """A signed feed at version 0.9.0 (installed: 0.5.0), with the given extra signed fields."""
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    key = Ed25519PrivateKey.generate()
    pub = base64.b64encode(key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    monkeypatch.setattr(updater, "current", lambda: "0.5.0")
    monkeypatch.setattr(updater, "feed_url", lambda: "https://example.com/latest.json")
    monkeypatch.setattr(updater, "public_key", lambda: pub)
    feed = {"version": "0.9.0", "url": "https://example.com/Yolkee-mac.zip", "sha256": "a" * 64, "notes": "", **extra}
    feed["sig"] = base64.b64encode(key.sign(updater.payload_bytes(feed))).decode()
    monkeypatch.setattr(updater, "_open", lambda req, timeout=0: R(json.dumps(feed).encode()))
    return feed


def _iso(delta_days):
    import datetime
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=delta_days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_signed_extras_cannot_be_stripped_or_changed(monkeypatch, tmp_path):
    feed = _signed_feed(monkeypatch, tmp_path, min_version="0.8.0", released=_iso(-1))
    assert updater.verify(feed)
    for k in ("min_version", "released"):                 # removing or editing a signed field breaks the signature
        f = dict(feed)
        f.pop(k)
        assert not updater.verify(f)
        f = dict(feed, **{k: "0.0.1" if k == "min_version" else _iso(-30)})
        assert not updater.verify(f)
    old = {"version": "1", "url": "https://x/y.zip", "sha256": "b" * 64, "notes": "n"}      # a feed from before the extras
    assert json.loads(updater.payload_bytes(old)) == old


def test_update_mode_defaults_and_delay(monkeypatch, tmp_path):
    from yolkee import switches
    _signed_feed(monkeypatch, tmp_path, released=_iso(0))
    assert updater.mode() == "notify" and updater.delay_days() == 0
    assert updater.check()["available"]                     # no delay set: offered at once
    switches.put("update_delay_days", 3)
    c = updater.check()
    assert c["delayed"] and not c["available"] and c["available_at"] > 0      # public less than 3 days: not offered yet
    assert updater.check(ignore_delay=True)["available"]    # you asked for it yourself
    switches.put("update_mode", "bogus")
    assert updater.mode() == "notify"


def test_a_required_update_skips_the_waiting_period(monkeypatch, tmp_path):
    from yolkee import switches
    _signed_feed(monkeypatch, tmp_path, released=_iso(0), min_version="0.8.0")
    switches.put("update_delay_days", 7)
    c = updater.check()
    assert c["required"] and c["available"] and not c["delayed"]
    _signed_feed(monkeypatch, tmp_path, released=_iso(0), min_version="0.4.0")   # this build is still allowed to wait
    c = updater.check()
    assert not c["required"] and c["delayed"] and not c["available"]


def test_an_update_this_mac_is_too_old_for_is_not_offered(monkeypatch, tmp_path):
    _signed_feed(monkeypatch, tmp_path, min_macos="14.0")
    monkeypatch.setattr(updater, "macos", lambda: "12.7.4")
    c = updater.check()
    assert c["unsupported"] and not c["available"] and c["min_macos"] == "14.0"
    monkeypatch.setattr(updater, "macos", lambda: "14.1")
    assert updater.check()["available"]
    monkeypatch.setattr(updater, "macos", lambda: "12.7.4")
    (tmp_path / "Yolkee.app").mkdir()
    monkeypatch.setenv("YOLKEE_APP", str(tmp_path / "Yolkee.app"))
    try:
        updater.install(updater.check()["signed"])
        raise AssertionError("must refuse on a Mac that is too old")
    except RuntimeError as e:
        assert "macOS 14.0" in str(e)
