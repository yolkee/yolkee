"""Signing a Shortcut so the iPhone will import it. macOS signs it with Apple's service (`shortcuts sign`), which
sometimes answers "error 500" for a while. So: try a few times, and keep the last signed copy for the same contents,
so most of the time nothing needs signing at all."""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
import time
from pathlib import Path

from . import switches


class SignError(RuntimeError):
    pass


def _cache(key: str) -> Path:
    d = switches.home() / "cache" / "shortcuts"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{key}.shortcut"


VERSION = "4"        # bump when a Shortcut's steps change, so old signed copies aren't reused


def sign(name: str, plist: bytes, key: str = "", tries: int = 3) -> bytes:
    """`key` says what makes it different (its private link): the same name and key reuse the signed copy."""
    key = hashlib.sha256(f"{VERSION}\0{name}\0{key}".encode() + (b"" if key else plist)).hexdigest()[:32]
    c = _cache(key)
    if c.exists() and c.stat().st_size > 100:
        return c.read_bytes()
    err = ""
    for i in range(tries):
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / f"{name}.shortcut", Path(t) / "signed.shortcut"
            src.write_bytes(plist)
            try:
                p = subprocess.run(["shortcuts", "sign", "--mode", "anyone", "--input", str(src), "--output", str(dst)],
                                   capture_output=True, text=True, timeout=60)
            except (OSError, subprocess.SubprocessError) as e:
                err = str(e)
                p = None
            if p is not None and p.returncode == 0 and dst.exists():
                data = dst.read_bytes()
                c.write_bytes(data)
                return data
            if p is not None:
                err = (p.stderr or p.stdout or "").strip()
        if i < tries - 1:
            time.sleep(3 * (i + 1))
    if "500" in err or "NSURLError" in err:
        raise SignError("Apple's Shortcut signing service isn't answering right now. Try again in a few minutes.")
    raise SignError(err[:200] or "Couldn't sign the Shortcut.")
