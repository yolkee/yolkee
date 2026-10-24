"""Watch a page: Yolkee checks a public web page every few hours and tells you once when what you asked for happens.

    kinds:  change   the page's text changed
            text     some words appear on it ("In stock", "Tickets on sale")
            below    the price on it falls to a number or lower (US dollars)

Kept in ~/Yolkee/watches.json. Only the page's address is ever fetched, the same way the AI's fetch_url does
(netguard: no addresses on this Mac, your network or Tailscale, every redirect checked), with no cookies and nothing
of yours. A watch made after a task read something private isn't made (its address could carry it out). When a watch
hits, you get one notification and one Activity line, and it stops; nothing is bought or sent.
"""
from __future__ import annotations

import hashlib
import html
import json
import logging
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request

from . import switches

log = logging.getLogger("yolkee.watch")
KINDS = ("change", "text", "below")
EVERY_H = 6
MOST = 20
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"
_lock = threading.Lock()


def _file():
    return switches.home() / "watches.json"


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


# ---------------------------------------------------------------------------------------------- reading a page
def fetch(url: str) -> str:
    """The page's HTML, through the same checks as the AI's fetch_url (each redirect too). No cookies."""
    from . import netguard

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    for _ in range(6):
        url = netguard.check(url)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US"})
        try:
            with opener.open(req, timeout=25) as r:
                return r.read(2_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers["Location"])
                continue
            raise
    raise RuntimeError("Too many redirects.")


def text_of(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", page)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


PRICE_META = [r'itemprop=["\']price["\'][^>]*content=["\']\$?([\d.,]+)', r'content=["\']\$?([\d.,]+)["\'][^>]*itemprop=["\']price',
              r'property=["\'](?:product|og):price:amount["\'][^>]*content=["\']([\d.,]+)', r'"price"\s*:\s*"?\$?([\d.,]+)']


def price_of(page: str) -> float | None:
    """The page's own price (its product data first), else the first dollar amount in its text."""
    for rx in PRICE_META:
        m = re.search(rx, page, re.I)
        if m:
            try:
                return float(m.group(1).replace(",", ""))
            except ValueError:
                pass
    m = re.search(r"\$\s?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?|\d+(?:\.\d{2})?)", text_of(page))
    return float(m.group(1).replace(",", "")) if m else None


def _sig(text: str) -> str:
    return hashlib.sha256(re.sub(r"\d{1,2}:\d{2}(:\d{2})?|\b\d{4}-\d{2}-\d{2}\b", "", text).encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------------------------- watches
def add(url: str, kind: str, value: str = "", label: str = "") -> dict:
    from . import netguard
    url = url.strip()
    if not url.startswith(("https://", "http://")):
        raise ValueError("Give the page's full address (https://…).")
    why = netguard.plain_link(url, strict=True)
    if why:
        raise ValueError(why)
    netguard.check(url)
    if kind not in KINDS:
        raise ValueError("kind is change, text or below.")
    if kind == "below":
        try:
            value = str(float(str(value).replace("$", "").replace(",", "")))
        except ValueError:
            raise ValueError("For below, give the price as a number, like 79.99.")
    if kind == "text" and not str(value).strip():
        raise ValueError("For text, give the words to look for.")
    page = fetch(url)                                      # the starting point (and a check that it opens)
    w = {"id": secrets.token_hex(4), "url": url, "kind": kind, "value": str(value).strip()[:120],
         "label": " ".join((label or urllib.parse.urlparse(url).netloc).split())[:60], "made": time.time(),
         "checked": time.time(), "sig": _sig(text_of(page)), "price": price_of(page), "done": False}
    with _lock:
        rows = [r for r in items() if not r.get("done")][-(MOST - 1):]
        _save(rows + [w])
    return w


def stop(wid: str) -> bool:
    with _lock:
        rows = items()
        keep = [r for r in rows if r["id"] != wid]
        _save(keep)
    return len(keep) != len(rows)


def hit(w: dict, page: str) -> str:
    """'' or one line saying what happened."""
    t = text_of(page)
    if w["kind"] == "change":
        return f"{w['label']} changed" if _sig(t) != w.get("sig") else ""
    if w["kind"] == "text":
        return f"“{w['value']}” is on {w['label']} now" if w["value"].lower() in t.lower() else ""
    p = price_of(page)
    if p is not None and p <= float(w["value"]):
        return f"{w['label']} is ${p:,.2f} now (you asked for ${float(w['value']):,.2f} or less)"
    return ""


def check_due(now: float | None = None) -> list[dict]:
    """Check the watches that are due. Returns the ones that hit (each stops)."""
    now = now or time.time()
    hits = []
    for w in items():
        if w.get("done") or now - w.get("checked", 0) < EVERY_H * 3600:
            continue
        try:
            page = fetch(w["url"])
            line = hit(w, page)
        except Exception as e:                             # offline, blocked, gone: try again next time
            log.info("watch %s: %s", w["id"], e)
            line = ""
            page = None
        with _lock:
            rows = items()
            for r in rows:
                if r["id"] == w["id"]:
                    r["checked"] = now
                    if page is not None and r["kind"] == "change" and not line:
                        r["sig"] = _sig(text_of(page))
                    if line:
                        r.update(done=True, hit=line, hit_at=now)
                        hits.append(r)
            _save(rows)
    return hits


async def loop(notify=None) -> None:
    import asyncio
    await asyncio.sleep(90)
    while True:
        try:
            for w in await asyncio.to_thread(check_due):
                if notify:
                    await notify("Yolkee", w["hit"], w["url"], tag=f"watch-{w['id']}")
                from . import activity
                activity.add("watch", w["hit"], area="watch")
        except Exception as e:
            log.info("watches: %s", e)
        await asyncio.sleep(600)
