"""One-tap updates. The Mac checks a small JSON feed you publish next to the download:

  {"version": "0.6.0", "url": "https://…/Yolkee-mac.zip", "sha256": "…", "notes": "What's new"}

Updating downloads the zip, checks its SHA-256, swaps the app in place and restarts Yolkee. Chats, memory and
sign-ins stay. Phones need nothing: they load Yolkee from the Mac, so they're on the new version right after.
The feed address is baked in at build time (packaging/build_mac_app.py, YOLKEE_UPDATE_FEED).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def current() -> str:
    try:
        return (HERE.parent / "VERSION").read_text().strip()
    except OSError:
        return "dev"


def public_key() -> str:
    try:
        return (HERE.parent / "UPDATE_PUBKEY").read_text().strip()
    except OSError:
        return ""


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise urllib.error.URLError("refused a non-HTTPS redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_open = urllib.request.build_opener(_HttpsOnly).open


BASE_FIELDS = ("version", "url", "sha256", "notes")
SIGNED_EXTRAS = ("released", "min_version", "min_macos", "channel")   # covered by the signature when the feed has them


def payload_bytes(info: dict) -> bytes:
    """What the release signature covers. A field that was signed can't be removed or changed without breaking it."""
    d = {k: info.get(k, "") for k in BASE_FIELDS}
    d.update({k: str(info[k]) for k in SIGNED_EXTRAS if k in info})
    return json.dumps(d, sort_keys=True, separators=(",", ":")).encode()


def mode() -> str:
    """off: never check on its own. notify (default): look now and then, tell you, you tap. auto: install when idle."""
    from . import switches
    m = switches.get("update_mode")
    return m if m in ("off", "notify", "auto") else "notify"


def delay_days() -> int:
    """A release must have been public this many days before it's offered (0 = at once). A required update ignores it."""
    from . import switches
    try:
        return max(0, min(30, int(switches.get("update_delay_days") or 0)))
    except (TypeError, ValueError):
        return 0


def macos() -> str:
    import platform
    return platform.mac_ver()[0] or "99"


def _when(s: str) -> float:
    from datetime import datetime, timezone
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()
    except ValueError:
        return 0.0


def verify(info: dict) -> bool:
    """Releases are signed with the publisher's Ed25519 key; the matching public key ships inside the app."""
    import base64
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    pk = public_key()
    if not pk or not info.get("sig"):
        return False
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(pk)).verify(base64.b64decode(info["sig"]),
                                                                       payload_bytes(info))
        return True
    except (InvalidSignature, ValueError):
        return False


def feed_url() -> str:
    url = os.environ.get("YOLKEE_UPDATE_FEED", "").strip()
    if not url:
        try:
            url = (HERE.parent / "UPDATE_FEED").read_text().strip()
        except OSError:
            url = ""
    if not url.startswith("https://"):
        return ""
    from . import icons                                    # a pink Yolkee updates to a pink Yolkee (latest-pink.json)
    c = icons.bundle_color()
    return url.replace("latest.json", f"latest-{c}.json") if c != "yellow" and url.endswith("latest.json") else url


def _v(s: str) -> tuple:
    return tuple(int(p) if p.isdigit() else 0 for p in s.split("-")[0].split("."))


def _stage() -> str:
    """A folder for an update on its way in: inside your Yolkee folder, which no sandboxed test can read or write."""
    from . import switches
    d = switches.home() / ".stage"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return str(d)


def check(ignore_delay: bool = False) -> dict:
    """ignore_delay: you asked for it yourself (Settings → Updates), so the waiting period doesn't apply."""
    out = {"current": current(), "latest": None, "available": False, "notes": "", "delayed": False, "required": False,
           "unsupported": False, "mode": mode(), "delay_days": delay_days(),
           "configured": bool(feed_url() and public_key())}
    if not out["configured"]:
        return out
    req = urllib.request.Request(feed_url() + ("&" if "?" in feed_url() else "?") + f"t={int(time.time())}",
                                 headers={"User-Agent": f"Yolkee/{current()}"})
    with _open(req, timeout=10) as r:
        info = json.loads(r.read(100_000))
    if not verify(info):
        raise RuntimeError("The update isn't signed by Yolkee's publisher, so it was ignored.")
    out.update(latest=str(info.get("version", "")), notes=str(info.get("notes", ""))[:1000],
               url=str(info.get("url", "")), sha256=str(info.get("sha256", "")).lower(), signed=info)   # as it was signed
    newer = bool(out["latest"]) and out["current"] != "dev" and _v(out["latest"]) > _v(out["current"])
    minv, minmac = str(info.get("min_version", "")), str(info.get("min_macos", ""))
    out["required"] = bool(newer and minv and _v(out["current"]) < _v(minv))      # an old build that must update
    out["unsupported"] = bool(newer and minmac and _v(macos()) < _v(minmac))     # this Mac is too old: keep this build
    out["min_macos"] = minmac
    due = _when(info.get("released", "")) + out["delay_days"] * 86400
    out["delayed"] = bool(newer and not ignore_delay and not out["required"] and due > time.time())
    out["available_at"] = due if out["delayed"] else 0
    out["available"] = newer and not out["delayed"] and not out["unsupported"]
    return out


def install(info: dict, log=lambda m: None) -> None:
    """Download, verify, swap Yolkee.app, relaunch. Raises with a plain reason if anything is off."""
    app = Path(os.environ.get("YOLKEE_APP", "/Applications/Yolkee.app"))
    info = info.get("signed") or info                    # exactly what the publisher signed, never a copy of it
    url, want = str(info.get("url", "")), str(info.get("sha256", "")).lower()
    if not url.startswith("https://") or len(want) != 64:
        raise RuntimeError("The update information is incomplete.")
    if not verify(info):
        raise RuntimeError("The update isn't signed by Yolkee's publisher. Nothing was changed.")
    if not app.is_dir() or app.suffix != ".app":
        raise RuntimeError("Couldn't find Yolkee in Applications.")
    if info.get("min_macos") and _v(macos()) < _v(str(info["min_macos"])):
        raise RuntimeError(f"This update needs macOS {info['min_macos']} or newer. Nothing was changed.")
    tmp = Path(tempfile.mkdtemp(prefix="yolkee-update-", dir=_stage()))   # where nothing sandboxed can reach it
    try:
        log("Downloading…")
        z = tmp / "Yolkee-mac.zip"
        h = hashlib.sha256()
        with _open(urllib.request.Request(url, headers={"User-Agent": f"Yolkee/{current()}"}),
                   timeout=60) as r, open(z, "wb") as f:
            while chunk := r.read(1 << 16):
                h.update(chunk)
                f.write(chunk)
        if h.hexdigest() != want:
            raise RuntimeError("The download didn't match. Nothing was changed.")
        log("Installing…")
        subprocess.run(["/usr/bin/ditto", "-x", "-k", str(z), str(tmp / "x")], check=True, capture_output=True)
        new = next((tmp / "x").glob("**/Yolkee.app"), None)
        if not new:
            raise RuntimeError("The download didn't contain Yolkee.")
        if subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(new)], capture_output=True).returncode:
            raise RuntimeError("The new Yolkee's code signature is broken. Nothing was changed.")
        subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", str(new)], capture_output=True)
        old = app.with_name("Yolkee (old).app")
        shutil.rmtree(old, ignore_errors=True)
        app.rename(old)
        try:
            shutil.move(str(new), str(app))
        except Exception:
            old.rename(app)
            raise
        shutil.rmtree(old, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    try:                                                   # what this version brings, for the What's New page
        from . import switches
        (switches.home() / "whatsnew.json").write_text(json.dumps(
            {"version": str(info.get("version", "")), "notes": str(info.get("notes", ""))[:2000], "at": time.time()}))
    except Exception:
        pass
    log("Restarting…")
    # The new app's launcher notices the new build, restarts the background service and reopens the window.
    from .devmode import relaunch_cmd
    subprocess.Popen(relaunch_cmd(app, 1), start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
