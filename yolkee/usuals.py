"""Your usual orders: after an order goes through in your Chrome, Yolkee keeps what worked (the site, the shop, what
you got and how it got there), so next time it's one tap from your phone: Shopping → Order Again, or "my usual Thai".

Kept in ~/Yolkee/usuals.json. An "Order Again" runs as an ordinary request on your Mac's Chrome (you can watch it
live), following last time's steps; paying is always a card with the total for your tap, as with any order. What's
kept is the order's shape, never card numbers or passwords (those are refused here).
"""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from urllib.parse import urlparse

from . import switches

MOST = 24
_lock = threading.Lock()
SECRETISH = re.compile(r"(?:\d[\s-]?){12,19}|\bcvv\b|\bcvc\b|password|passcode|\bpin\b", re.I)


def _file():
    return switches.home() / "usuals.json"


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


def _site(s: str) -> str:
    s = str(s or "").strip().lower()
    host = urlparse(s if "://" in s else "https://" + s).hostname or ""
    return host.removeprefix("www.")


def save(site: str, title: str, what: str, steps: list[str] | None = None, total: str = "") -> dict:
    """Keep an order that went through. The same site and title again updates it (and counts it)."""
    site, title, what = _site(site), " ".join(str(title).split())[:60], " ".join(str(what).split())[:240]
    steps = [" ".join(str(x).split())[:200] for x in (steps or []) if str(x).strip()][:12]
    if not site or "." not in site or not title or not what:
        raise ValueError("Give the site, a short title (the shop) and what was ordered.")
    if any(SECRETISH.search(x) for x in [title, what, *steps]):
        raise ValueError("A usual never keeps card numbers, codes or passwords. Leave them out.")
    total = re.sub(r"[^\d.,$€£¥ A-Z]", "", str(total))[:16]
    now = time.time()
    with _lock:
        rows = items()
        hit = next((r for r in rows if r["site"] == site and r["title"].lower() == title.lower()), None)
        if hit:
            hit.update(what=what, steps=steps or hit.get("steps", []), total=total or hit.get("total", ""),
                       last=now, count=int(hit.get("count", 1)) + 1)
        else:
            hit = {"id": secrets.token_hex(4), "site": site, "title": title, "what": what, "steps": steps,
                   "total": total, "made": now, "last": now, "count": 1}
            rows.append(hit)
        rows = sorted(rows, key=lambda r: -r.get("last", 0))[:MOST]
        _save(rows)
    return hit


def remove(uid: str) -> bool:
    with _lock:
        rows = items()
        keep = [r for r in rows if r["id"] != uid]
        _save(keep)
    return len(keep) != len(rows)


def get(uid: str) -> dict | None:
    return next((r for r in items() if r["id"] == uid), None)


def prompt(u: dict) -> str:
    """The request an Order Again sends: last time's order, the way it went, and the usual rules for paying."""
    steps = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(u.get("steps") or []))
    return (f"Order my usual again on {u['site']}: {u['title']}, {u['what']}." +
            (f" Last time it was {u['total']}." if u.get("total") else "") +
            " Use my Chrome (I'm signed in there)." +
            (f"\nWhat worked last time (notes; the site may have changed, so follow the page, not the clicks):\n{steps}" if steps else "") +
            "\nIf something is different (sold out, a new price, a different address), tell me in one line and ask before "
            "going on. Before paying, ask me with browser_request_purchase with the total, as always.")
