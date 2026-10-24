"""Put a photo into your Apple Photos library on the Mac (iCloud Photos then puts it on your iPhone too).
Only when you said yes to "keep every meal photo in Photos". Yolkee itself keeps no copy."""
from __future__ import annotations

import subprocess
from pathlib import Path

NO_ACCESS = ("One step on your Mac: when it asks to let Yolkee use Photos, click OK. If you missed it: System Settings → "
             "Privacy & Security → Automation → Yolkee → turn on Photos.")


class PhotosError(Exception):
    pass


def _osa(script: str, timeout: int = 60) -> str:
    try:
        p = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise PhotosError("Photos didn't answer. Try again in a moment.") from e
    if p.returncode != 0:
        err = p.stderr or ""
        raise PhotosError(NO_ACCESS if ("-1743" in err or "Not authorized" in err or "-1744" in err) else "Photos couldn't add it.")
    return p.stdout.strip()


def check() -> None:
    """Asks the Mac for permission once (the system box), or raises with what to do."""
    _osa('tell application "Photos" to count of albums', 30)


def add(path: str | Path) -> None:
    p = Path(path).resolve()
    if not p.is_file():
        raise PhotosError("No photo to add.")
    safe = str(p).replace("\\", "\\\\").replace('"', '\\"')
    _osa(f'tell application "Photos" to import {{POSIX file "{safe}"}} skip check duplicates true')
