"""The service's private key for its own helpers (the gate server and the AI's tools).
It lives only in this process's memory and in the gate's config file (in ~/Yolkee/.gate, unreadable to the AI's
file tools). It is never put into the environment that commands the AI runs inherit."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

INTERNAL = os.environ.pop("YOLKEE_INTERNAL", "") or secrets.token_urlsafe(32)


def gate_dir(home: Path) -> Path:
    d = home / ".gate"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d
