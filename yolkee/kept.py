"""Kept sites: websites you pin in Browser (signed in to Starbucks once on the Mac, keep it). They sit under the page,
on the Mac and the iPhone; one tap opens the site in your Chrome where you left it last time (the last page you were
on there), signed in as you, because it's your own Chrome.

Kept in ~/Yolkee/kept-sites.json: the site, a name and the last page's address. Never cookies or passwords (those stay in
Chrome), and an address that looks like it carries a sign-in code or token is kept without its query.
"""
from __future__ import annotations

import json
import re
import threading
import time
from urllib.parse import urlparse, urlunparse

from . import switches

MOST = 16
_lock = threading.Lock()
TOKENISH = re.compile(r"(?:token|code|session|auth|key|sig|pass|otp|nonce|state|ticket)", re.I)


def _file():
    return switches.home() / "kept-sites.json"


def items() -> list[dict]:
    try:
        d = json.loads(_file().read_text())
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _save(rows: list[dict]) -> None:
    p = _file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, ensure_ascii=False, indent=1))


def host(url: str) -> str:
    try:
        return (urlparse(str(url or "")).hostname or "").removeprefix("www.")
    except ValueError:
        return ""


def clean(url: str) -> str:
    """The address to come back to: http(s) only, no #fragment, and no query if it looks like it holds a code."""
    u = urlparse(str(url or "").strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        return ""
    query = "" if TOKENISH.search(u.query or "") else u.query
    return urlunparse((u.scheme, u.netloc, u.path or "/", "", query, ""))[:500]


def _name(h: str) -> str:
    parts = h.split(".")
    core = parts[-2] if len(parts) >= 2 else h
    return core[:1].upper() + core[1:]


def keep(url: str, title: str = "") -> dict:
    """Pin the site you're on (again: it just moves to the front)."""
    u = clean(url)
    h = host(u)
    if not u or "." not in h:
        raise ValueError("Open a website first, then keep it.")
    title = " ".join(str(title or "").split())[:40] or _name(h)
    with _lock:
        rows = [r for r in items() if r.get("host") != h]
        row = {"host": h, "title": title, "url": u, "at": time.time()}
        rows = [row, *rows][:MOST]
        _save(rows)
    return row


def remove(h: str) -> bool:
    with _lock:
        rows = items()
        keep_ = [r for r in rows if r.get("host") != h]
        _save(keep_)
    return len(keep_) != len(rows)


def seen(url: str) -> None:
    """You're on a kept site: remember this page, so next time it opens where you left off."""
    u = clean(url)
    h = host(u)
    if not h:
        return
    with _lock:
        rows = items()
        hit = next((r for r in rows if r.get("host") == h), None)
        if hit and hit.get("url") != u:
            hit["url"] = u
            _save(rows)
