"""One main Mac, and other Macs as windows onto it.

Your mail, calendar, memory, approvals and files live on one Mac, the main one: only it reads them and only it runs
the background work, so two Macs never both answer the same email or add the same meeting twice. Another Mac of
yours (on the same Tailscale account) can still have Yolkee: it finds the main Mac and becomes a window onto it. A
window keeps no data and runs nothing in the background, and the main Mac never reads its files.

    main     this Mac is set up: it is your Yolkee
    window   this Mac opens the main Mac's Yolkee (~/Yolkee/mac_role.json says which)
    new      not set up yet

Finding the main Mac: Tailscale's own list of your devices (only those signed in to the same Tailscale account), and
for each Mac that's online, its Yolkee's /api/ping, which says what it is.
"""
from __future__ import annotations

import json
import re
import ssl
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import switches

_seen: dict = {"at": 0.0, "found": []}


def _path():
    return switches.home() / "mac_role.json"


def role_file() -> dict:
    try:
        d = json.loads(_path().read_text())
        return d if d.get("role") == "window" and re.fullmatch(r"https://[\w.-]+\.ts\.net", d.get("main_url", "")) else {}
    except (OSError, ValueError):
        return {}


def role(db=None) -> str:
    if role_file():
        return "window"
    from . import start
    return "main" if db is not None and start.done(db) else "new"


def model() -> str:
    from . import drive
    return drive.model()


_ts_cache: dict = {"at": 0.0, "st": {}}


def _ts_status(max_age: float = 0) -> dict:
    """Tailscale's own view of your devices. max_age: a copy up to that many seconds old is fine."""
    from . import setup_check
    ts = setup_check.tailscale_bin()
    if not ts:
        return {}
    if max_age and time.time() - _ts_cache["at"] < max_age:
        return _ts_cache["st"]
    try:
        out = subprocess.run([ts, "status", "--json"], capture_output=True, text=True, timeout=8).stdout
        st = json.loads(out[out.index("{"):]) if "{" in out else {}
    except (OSError, subprocess.SubprocessError, ValueError):
        st = {}
    _ts_cache.update(at=time.time(), st=st)
    return st


def self_login(st: dict | None = None) -> str:
    """The Tailscale account this Mac is signed in to (its login name), or "" if Tailscale is off or signed out."""
    st = _ts_status(max_age=60) if st is None else st
    uid = (st.get("Self") or {}).get("UserID")
    user = (st.get("User") or {}).get(str(uid)) or {}
    return str(user.get("LoginName") or "")


def tailscale(st: dict | None = None) -> dict:
    """For the first-run page: is Tailscale here, and is it signed in and running? {"installed", "running"}"""
    from . import setup_check
    if not setup_check.tailscale_bin():
        return {"installed": False, "running": False}
    st = _ts_status(max_age=10) if st is None else st
    return {"installed": True, "running": st.get("BackendState") == "Running"}


def peers(st: dict | None = None) -> list[dict]:
    """Your other Macs that are online on Tailscale, signed in to the same account as this one: [{"name", "dns"}]."""
    st = _ts_status() if st is None else st
    me = (st.get("Self") or {}).get("UserID")
    out = []
    for p in (st.get("Peer") or {}).values():
        if p.get("Online") and str(p.get("OS", "")).lower() == "macos" and me is not None and p.get("UserID") == me:
            dns = str(p.get("DNSName", "")).rstrip(".")
            if re.fullmatch(r"[\w-]+(\.[\w-]+)*\.ts\.net", dns):
                out.append({"name": p.get("HostName") or dns.split(".")[0], "dns": dns})
    return out


def _ping(dns: str) -> dict | None:
    """What that Mac's Yolkee says it is, or None (no Yolkee there, or it isn't on)."""
    try:
        req = urllib.request.Request(f"https://{dns}/api/ping", headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=4, context=ssl.create_default_context()) as r:
            j = json.loads(r.read(4000))
    except Exception:
        return None
    y = j.get("yolkee") if isinstance(j, dict) else None
    return y if isinstance(y, dict) and y.get("role") in ("main", "window", "new") else None


def find(force: bool = False) -> list[dict]:
    """Your other Macs with Yolkee: [{"name", "dns", "url", "role", "mac"}], mains first. Kept for a minute."""
    if not force and time.time() - _seen["at"] < 60:
        return _seen["found"]
    ps = peers()
    with ThreadPoolExecutor(max_workers=6) as ex:
        got = list(ex.map(lambda p: (p, _ping(p["dns"])), ps[:12]))
    found = [{"name": p["name"], "dns": p["dns"], "url": f"https://{p['dns']}", "role": y["role"],
              "mac": str(y.get("mac", ""))[:30] or "Mac"} for p, y in got if y]
    found.sort(key=lambda m: m["role"] != "main")
    _seen.update(at=time.time(), found=found)
    return found


def become_window(main_url: str, main_name: str) -> dict:
    """This Mac opens the main Mac's Yolkee from now on. Refused if this Mac is already set up as a main."""
    if not re.fullmatch(r"https://[\w-]+(\.[\w-]+)*\.ts\.net", main_url or ""):
        raise ValueError("That isn't one of your Macs on Tailscale.")
    d = {"role": "window", "main_url": main_url, "main_name": " ".join(str(main_name or "").split())[:40] or "your main Mac",
         "at": time.time()}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d))
    return d


def stop_window() -> None:
    """This Mac is its own again (to set it up as a main Mac)."""
    _path().unlink(missing_ok=True)


def view(db, force: bool = False) -> dict:
    """For the page: what this Mac is, the main Mac if it's a window, your other Macs, and whether Tailscale is ready."""
    r = role(db)
    out = {"role": r, "mac": model(), "others": find(force), "tailscale": tailscale()}
    if r == "window":
        rf = role_file()
        out["main"] = {"url": rf["main_url"], "name": rf.get("main_name", ""),
                       "online": any(m["url"] == rf["main_url"] for m in out["others"])}
    out["mains"] = [m for m in out["others"] if m["role"] == "main"]
    return out
