"""Your news feed: one trusted source, The Guardian, picked for you and getting better as you read.

Stories come from The Guardian's official Open Platform API, with the full text, so they read inside Yolkee. Yolkee
learns quietly from what you do: opening a story and staying a while counts a lot, a quick bounce or "Not
interested" counts against it. What you read is kept on your Mac in ~/Yolkee/feed/; it never leaves it.
The API works with a shared test key; your own free key (open-platform.theguardian.com) gives more headroom.
"""
from __future__ import annotations

import asyncio
import html as _html
import json
import math
import random
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from . import switches

API = "https://content.guardianapis.com/search"
SECTIONS = {"World": "world", "US": "us-news", "Tech": "technology", "Science": "science", "Business": "business",
            "Health": "society", "Environment": "environment", "Culture": "culture"}
SOURCE = "The Guardian"
REFRESH = 30 * 60
KEEP = 400
KEY_SERVICE = "yolkee-guardian"
STOP = set("""a an the and or but of to in on at for with from by as is are was were be been it its this that
these those after before over under about into than then new news says said will would could can may might not no
yes how why what who when where which amid up down out more most top latest live update updates report reports
you your we our they their he she his her him them us i my me vs via just first two three one year years day days
week weeks today new york times""".split())

_lock = asyncio.Lock()


def home() -> Path:
    d = switches.home() / "feed"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load(name: str, default):
    try:
        return json.loads((home() / name).read_text())
    except (OSError, ValueError):
        return default


def _save(name: str, data) -> None:
    (home() / name).write_text(json.dumps(data, ensure_ascii=False))


def words(text: str) -> list[str]:
    toks = re.findall(r"[a-z][a-z0-9+\-]{2,}", text.lower())
    out = [t for t in toks if t not in STOP]
    out += [f"{a} {b}" for a, b in zip(out, out[1:])]            # pairs catch names like "gene therapy"
    return out[:30]


# ------------------------------------------------------------------------------------------------ fetching
def api_key() -> str:
    try:
        from . import keychain
        return keychain.get(KEY_SERVICE, "key") or "test"
    except Exception:
        return "test"


def set_key(key: str) -> None:
    from . import keychain
    key = key.strip()
    if key:
        keychain.set(KEY_SERVICE, "key", key, "Yolkee: Guardian API key")
    else:
        keychain.delete(KEY_SERVICE, "key")


def _paras(body_html: str) -> list[str]:
    out = []
    for p in re.findall(r"<p[^>]*>(.*?)</p>", body_html or "", re.S):
        t = " ".join(_html.unescape(re.sub(r"<[^>]+>", "", p)).split())
        if len(t) >= 25:
            out.append(t[:2000])
    return out[:70]


def parse(data: dict, topic: str) -> list[dict]:
    items = []
    for r in (data.get("response") or {}).get("results") or []:
        url, title = r.get("webUrl", ""), (r.get("webTitle") or "").strip()
        if not title or not url.startswith("https://") or r.get("type") not in (None, "article", "liveblog"):
            continue
        f = r.get("fields") or {}
        try:
            ts = datetime.fromisoformat(r.get("webPublicationDate", "").replace("Z", "+00:00")).timestamp()
        except ValueError:
            ts = time.time()
        thumb = f.get("thumbnail") or ""
        items.append({"id": r.get("id", url)[-120:], "title": title[:300], "link": url, "source": r.get("sectionName") or topic,
                      "ts": ts, "topic": topic, "summary": " ".join(_html.unescape(re.sub(r"<[^>]+>", "", f.get("trailText") or "")).split())[:300],
                      "image": thumb if thumb.startswith("https://") else "", "byline": (f.get("byline") or "")[:120],
                      "body": _paras(f.get("body") or "")})
    return items


def interests(n: int = 4) -> list[str]:
    """What you seem to like most: from your reading, plus the 'Interests' Yolkee learned about you."""
    w = _load("prefs.json", {}).get("words", {})
    boost = lambda k, v: v * (1.7 if " " in k else 1.0)          # "gene therapy" says more than "therapy"
    liked = []
    for k, v in sorted(w.items(), key=lambda kv: -boost(*kv)):
        if boost(k, v) < 3 or len(liked) >= n:
            break
        if not any(k in x or x in k for x in liked):              # no "therapy" next to "gene therapy"
            liked.append(k)
    try:
        from . import learn
        for sec in learn.parse(learn.notes()):
            if sec["title"] == "Interests":
                for line in sec["items"][:3]:
                    k = " ".join(t for t in words(line) if " " not in t)[:40]
                    if k and k not in liked:
                        liked.append(" ".join(k.split()[:3]))
    except Exception:
        pass
    return liked[: n + 2]


def sources() -> list[tuple[str, dict]]:
    out = [(name, {"section": sec}) for name, sec in SECTIONS.items()]
    for q in interests():
        out.append((q.title(), {"q": q}))
    return out


async def refresh(force: bool = False) -> list[dict]:
    async with _lock:
        cache = _load("items.json", {"at": 0, "items": []})
        cache["items"] = [i for i in cache["items"] if "theguardian.com" in i.get("link", "")]   # one source only
        if not force and time.time() - cache["at"] < REFRESH and cache["items"]:
            return cache["items"]
        import aiohttp
        key = await asyncio.to_thread(api_key)
        got: dict[str, dict] = {i["id"]: i for i in cache["items"]}
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as http:
            async def one(topic, params):
                q = {"api-key": key, "page-size": "30", "order-by": "newest", "show-fields": "trailText,thumbnail,body,byline",
                     **params}
                try:
                    async with http.get(f"{API}?{urlencode(q)}", allow_redirects=False) as r:
                        if r.status == 200:
                            return parse(await r.json(), topic)
                except Exception:
                    pass
                return []
            for batch in await asyncio.gather(*(one(t, p) for t, p in sources())):
                for it in batch:
                    got[it["id"]] = {**got.get(it["id"], {}), **it}
        items = sorted(got.values(), key=lambda i: -i["ts"])[:KEEP]
        _save("items.json", {"at": time.time(), "items": items})
        return items


def story(item_id: str) -> dict | None:
    it = next((i for i in _load("items.json", {"items": []})["items"] if i["id"] == item_id), None)
    if not it:
        return None
    return {"title": it["title"], "url": it["link"], "paragraphs": it.get("body") or [], "image": it.get("image", ""),
            "byline": it.get("byline", "")}


# ------------------------------------------------------------------------------------------------ learning
def _bump(prefs: dict, item: dict, amount: float) -> None:
    w = prefs.setdefault("words", {})
    for t in set(words(item["title"])):
        w[t] = round(max(-10.0, min(30.0, w.get(t, 0.0) + amount * (0.6 if " " in t else 1.0))), 3)
    for key, name in (("sources", item.get("source")), ("topics", item.get("topic"))):
        if name:
            d = prefs.setdefault(key, {})
            d[name] = round(max(-10.0, min(30.0, d.get(name, 0.0) + amount * 0.5)), 3)


def record(item_id: str, kind: str, seconds: float = 0.0) -> None:
    """kind: seen (scrolled past), open, read (came back after `seconds`), hide, more."""
    items = {i["id"]: i for i in _load("items.json", {"items": []})["items"]}
    item = items.get(item_id)
    if not item:
        return
    prefs = _load("prefs.json", {})
    if kind == "seen":
        _bump(prefs, item, -0.05)
    elif kind == "open":
        _bump(prefs, item, 0.5)
        prefs.setdefault("opened", {})[item_id] = int(time.time())
    elif kind == "read":
        s = max(0.0, min(float(seconds), 900.0))
        _bump(prefs, item, 2.5 if s >= 60 else 1.5 if s >= 20 else 0.4 if s >= 8 else -0.6)
    elif kind == "hide":
        _bump(prefs, item, -3.0)
        prefs.setdefault("hidden", {})[item_id] = int(time.time())
    elif kind == "more":
        _bump(prefs, item, 3.0)
    for k in ("opened", "hidden"):                     # keep these lists short
        d = prefs.get(k, {})
        if len(d) > 2000:
            prefs[k] = dict(sorted(d.items(), key=lambda kv: kv[1])[-1500:])
    _save("prefs.json", prefs)


def score(item: dict, prefs: dict, now: float) -> float:
    w = prefs.get("words", {})
    toks = set(words(item["title"]))
    taste = sum(w.get(t, 0.0) for t in toks) / math.sqrt(len(toks) or 1)
    taste += prefs.get("sources", {}).get(item.get("source", ""), 0.0) + prefs.get("topics", {}).get(item.get("topic", ""), 0.0)
    age_h = max(0.0, (now - item["ts"]) / 3600)
    fresh = 3.0 * math.exp(-age_h / 18)
    return taste + fresh


def ranked(items: list[dict], limit: int = 40, seed: int | None = None) -> list[dict]:
    prefs = _load("prefs.json", {})
    hidden, opened = prefs.get("hidden", {}), prefs.get("opened", {})
    now = time.time()
    rng = random.Random(seed)
    pool = [i for i in items if i["id"] not in hidden and now - i["ts"] < 4 * 86400]
    scored = sorted(pool, key=lambda i: -(score(i, prefs, now) - (1.5 if i["id"] in opened else 0)))
    out, seen_titles, per_source = [], set(), {}
    for it in scored:
        key = re.sub(r"\W+", " ", it["title"].lower())[:60]
        if key in seen_titles or per_source.get(it["source"], 0) >= 8:
            continue
        seen_titles.add(key)
        per_source[it["source"]] = per_source.get(it["source"], 0) + 1
        out.append(it)
        if len(out) >= limit:
            break
    # a little exploration: every fifth slot is something outside your usual taste, so the feed can grow
    rest = [i for i in scored[limit:limit * 3] if i not in out]
    for pos in range(4, len(out), 5):
        if rest:
            out[pos] = rest.pop(rng.randrange(len(rest)))
    return out


def summary() -> list[str]:
    """Top interests in plain words, for the portable Me.md."""
    w = _load("prefs.json", {}).get("words", {})
    return [k for k, v in sorted(w.items(), key=lambda kv: -kv[1]) if v >= 5 and " " not in k][:8]


# ---- your own sources: any site's RSS or Atom feed (read only; nothing is sent to them) --------------------------
SUGGESTED = [("BBC News", "https://feeds.bbci.co.uk/news/rss.xml"), ("NPR", "https://feeds.npr.org/1001/rss.xml"),
             ("Hacker News", "https://news.ycombinator.com/rss"), ("Nature", "https://www.nature.com/nature.rss"),
             ("MIT Technology Review", "https://www.technologyreview.com/feed/"), ("STAT News", "https://www.statnews.com/feed/")]
RSS_REFRESH = 30 * 60
MAX_FEED_BYTES = 3_000_000


def rss_sources() -> list[dict]:
    return _load("rss.json", [])


def _safe_url(url: str) -> str:
    """https only, and never something on this Mac or your home network (a feed link mustn't reach your devices)."""
    import ipaddress
    import socket
    from urllib.parse import urlparse
    u = (url or "").strip()
    p = urlparse(u)
    if p.scheme != "https" or not p.hostname:
        raise ValueError("Use the feed's https:// address.")
    try:
        infos = socket.getaddrinfo(p.hostname, 443, proto=socket.IPPROTO_TCP)
    except OSError:
        raise ValueError("Couldn't find that website.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise ValueError("That address is on your own network, so it can't be a news source.")
    return u


def add_rss(name: str, url: str) -> list[dict]:
    url = _safe_url(url)
    rows = [r for r in rss_sources() if r["url"] != url]
    rows.append({"name": " ".join(str(name or "").split())[:60] or url.split("/")[2], "url": url})
    _save("rss.json", rows[:30])
    _save("rss_items.json", {"at": 0, "items": []})
    return rows


def remove_rss(url: str) -> list[dict]:
    rows = [r for r in rss_sources() if r["url"] != url]
    _save("rss.json", rows)
    _save("rss_items.json", {"at": 0, "items": []})
    return rows


def parse_feed(xml_bytes: bytes, source: str) -> list[dict]:
    """RSS 2.0 or Atom → [{id, title, link, source, ts, summary}]. No external entities are ever resolved."""
    import hashlib
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    if b"<!ENTITY" in xml_bytes[:5000]:
        return []                                    # entity tricks: not a normal feed
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []
    def txt(el, *names):
        for n in names:
            x = el.find(n)
            if x is not None and (x.text or x.get("href")):
                return (x.text or x.get("href") or "").strip()
        return ""
    def when(s):
        if not s:
            return 0.0
        try:
            return parsedate_to_datetime(s).timestamp()
        except (TypeError, ValueError):
            try:
                return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
            except ValueError:
                return 0.0
    A = "{http://www.w3.org/2005/Atom}"
    out = []
    for it in list(root.iter("item")) + list(root.iter(A + "entry")):
        title = _html.unescape(re.sub(r"<[^>]+>", "", txt(it, "title", A + "title")))
        link = txt(it, "link", A + "link")
        if not title or not link.startswith("http"):
            continue
        summ = _html.unescape(re.sub(r"<[^>]+>", " ", txt(it, "description", A + "summary", A + "content")))
        out.append({"id": "r" + hashlib.sha1(link.encode()).hexdigest()[:12], "title": " ".join(title.split())[:200],
                    "link": link, "source": source, "ts": when(txt(it, "pubDate", A + "updated", A + "published")) or time.time(),
                    "summary": " ".join(summ.split())[:240]})
    return out[:40]


async def rss_items(force: bool = False) -> list[dict]:
    cache = _load("rss_items.json", {"at": 0, "items": []})
    srcs = rss_sources()
    if not srcs:
        return []
    if not force and time.time() - cache["at"] < RSS_REFRESH and cache["items"]:
        return cache["items"]
    import aiohttp
    got: list[dict] = []
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http:
        async def one(s):
            try:
                _safe_url(s["url"])
                async with http.get(s["url"], allow_redirects=False, headers={"User-Agent": "Yolkee news reader"}) as r:
                    if r.status == 200:
                        return parse_feed(await r.content.read(MAX_FEED_BYTES), s["name"])
            except Exception:
                pass
            return []
        for batch in await asyncio.gather(*(one(s) for s in srcs)):
            got.extend(batch)
    items = sorted(got, key=lambda i: -i["ts"])[:150]
    _save("rss_items.json", {"at": time.time(), "items": items})
    return items
