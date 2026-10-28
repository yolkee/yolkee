"""Shopping: say what you want, Yolkee compares it, you pick, it buys, you watch it arrive.

1. Search: Yolkee looks the way you would (Google Shopping, including the sponsored products at the top), picks the
   6 products most people look at, and for each one lists what the main stores charge. Read only.
2. You pick a product and a store. Yolkee opens that store in its own browser, signs in with the login you saved
   (or you sign in once on your phone and it's kept), fills in your shipping details from here, and stops at the
   final step: you approve the exact item and total on your phone. Card details are never typed by Yolkee.
3. The order is tracked: ordered → shipped → out for delivery → delivered, from the store's page and your shipping
   emails.

Everything is kept on this Mac in ~/Yolkee/shopping/ (readable only by you).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import time
from pathlib import Path

from . import addresses, switches

STEPS = ("ordered", "shipped", "out_for_delivery", "delivered")


def _dir() -> Path:
    d = switches.home() / "shopping"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def _load(name: str, default):
    try:
        return json.loads((_dir() / name).read_text())
    except (OSError, ValueError):
        return default


def _save(name: str, data) -> None:
    p = _dir() / name
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    os.chmod(tmp, 0o600)
    tmp.replace(p)


def _s(v, n=120) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _price(v) -> float | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 2)
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(v or ""))
    return round(float(m.group(0).replace(",", "")), 2) if m else None


def _url(v) -> str:
    u = _s(v, 600)
    return u if re.match(r"^https://[^\s/]+\.[^\s/]+", u) else ""


def _img(v) -> str:
    u = str(v or "").strip()
    if u.startswith("data:image/") and len(u) < 300_000:        # Google inlines small product photos
        return u
    return _url(u)


# ---------------------------------------------------------------------------------------------------- shipping info
def profile(saved: dict | None = None, me: dict | None = None) -> dict:
    """Where orders go. `choice` is one of your saved addresses (Home, Work… from Settings, read fresh every time)
    or "other" for one typed here. Name, phone and email fall back to the ones in Settings."""
    p = _load("profile.json", {})
    saved = {k: v for k, v in (saved or {}).items() if addresses.one_line(v)}
    me = me or {}
    choice = p.get("choice") or ("other" if p.get("address") else next(iter(saved), ""))
    addr = saved.get(choice) if choice in saved else (p.get("address") or {}) if choice == "other" else {}
    return {"choice": choice if (choice in saved or (choice == "other" and addr)) else "",
            "name": p.get("name") or me.get("name", ""), "phone": p.get("phone") or me.get("phone", ""),
            "email": p.get("email") or me.get("email", ""), "address": addr or {}, "other": p.get("address") or {},
            "notes": p.get("notes", ""), "line": addresses.one_line(addr) if addr else "",
            "saved": [{"label": k, "line": addresses.one_line(v)} for k, v in saved.items()]}


def save_profile(name="", phone="", email="", address=None, notes="", choice: str = "", saved=None, me=None) -> dict:
    p = _load("profile.json", {})
    p.update({"name": _s(name, 80), "phone": _s(phone, 30), "email": _s(email, 120), "notes": _s(notes, 200)})
    if choice:
        p["choice"] = _s(choice, 20)
    if isinstance(address, dict) and any(_s(v) for v in address.values()):
        p["address"] = addresses.normalize(address)
    elif isinstance(address, str) and address.strip():
        p["address"] = addresses.parse(address)
    _save("profile.json", p)
    return profile(saved, me)


# ---------------------------------------------------------------------------------------------------- your stores
STORES = [("Amazon", "amazon.com", "Prime"), ("Walmart", "walmart.com", "Walmart+"), ("Target", "target.com", "Target Circle 360"),
          ("Best Buy", "bestbuy.com", "My Best Buy Plus"), ("Costco", "costco.com", "Costco membership"), ("Apple", "apple.com", ""),
          ("eBay", "ebay.com", ""), ("Home Depot", "homedepot.com", ""), ("Lowe's", "lowes.com", ""), ("Macy's", "macys.com", ""),
          ("Nordstrom", "nordstrom.com", ""), ("Sephora", "sephora.com", "Beauty Insider"), ("Ulta", "ulta.com", "Ultamate Rewards"),
          ("Wayfair", "wayfair.com", ""), ("Chewy", "chewy.com", "Chewy+"), ("Newegg", "newegg.com", ""), ("Sam's Club", "samsclub.com", "Sam's Club membership")]
MARGIN_USD, MARGIN_PCT = 5.0, 3.0


def _store_key(name: str) -> str:
    n = (name or "").lower().replace(".com", "").replace("'", "").strip()
    for nm, dom, _m in STORES:
        if n == nm.lower().replace("'", "") or n.startswith(dom.split(".")[0]) or dom.split(".")[0] in n.replace(" ", ""):
            return dom
    return n


def _signed_in() -> set[str]:
    try:
        from . import logins
        return {r["site"] for r in logins.items()}
    except Exception:
        return set()


def stores() -> dict:
    """Your stores: the ones you shop at (ticked from your saved logins the first time), memberships, and whether
    to look only there."""
    pref = _load("stores.json", None)
    signed = _signed_in()
    if pref is None:
        pref = {"chosen": [d for _n, d, _m in STORES if d in signed], "member": [], "only": False}
    return {"stores": [{"name": n, "domain": d, "membership": m, "chosen": d in pref["chosen"], "member": d in pref["member"],
                        "signed_in": d in signed} for n, d, m in STORES],
            "only": bool(pref.get("only")), "margin_usd": MARGIN_USD, "margin_pct": MARGIN_PCT}


def save_stores(chosen=None, member=None, only=None) -> dict:
    cur = stores()
    known = {d for _n, d, _m in STORES}
    pref = {"chosen": [d for d in (chosen if chosen is not None else [x["domain"] for x in cur["stores"] if x["chosen"]]) if d in known],
            "member": [d for d in (member if member is not None else [x["domain"] for x in cur["stores"] if x["member"]]) if d in known],
            "only": bool(cur["only"] if only is None else only)}
    _save("stores.json", pref)
    return stores()


def stores_text() -> str:
    st = stores()
    mine = [f'{x["name"]}{" (" + x["membership"] + " member)" if x["member"] and x["membership"] else ""}' for x in st["stores"] if x["chosen"]]
    if not mine:
        return ""
    return (f"My stores: {', '.join(mine)}. Check these first. If one of them is within ${MARGIN_USD:g} or {MARGIN_PCT:g}% of the "
            "cheapest total, I'd rather buy there (count member prices and free shipping). "
            + ("Only look at my stores. " if st["only"] else ""))


def _prefer(offers: list[dict]) -> list[dict]:
    """Cheapest first, unless one of your stores is close enough (a few dollars): then that one, with why."""
    if not offers:
        return offers
    st = stores()
    mine = {x["domain"]: x for x in st["stores"] if x["chosen"]}
    for o in offers:
        k = _store_key(o["store"])
        o["mine"] = k in mine
        o["member"] = bool(mine.get(k, {}).get("member"))
    if st["only"] and any(o["mine"] for o in offers):
        offers = [o for o in offers if o["mine"]]
    offers.sort(key=lambda o: o["price"])
    c = offers[0]
    if not c.get("mine"):
        close = [o for o in offers if o.get("mine") and o["price"] - c["price"] <= max(MARGIN_USD, c["price"] * MARGIN_PCT / 100)]
        if close:
            p = close[0]
            why = "you're a member" if p["member"] else "your store"
            if mine[_store_key(p["store"])]["signed_in"]:
                why += ", already signed in"
            p["pick_note"] = f"${p['price'] - c['price']:.2f} more than {c['store']}, but {why}"
            offers.remove(p)
            offers.insert(0, p)
    return offers


# ---------------------------------------------------------------------------------------------------- searches
def searches() -> list[dict]:
    return _load("searches.json", [])


def new_search(q: str) -> dict:
    s = {"id": secrets.token_hex(5), "q": _s(q, 200), "created": time.time(), "status": "searching", "results": [],
         "task": 0, "chat": 0}
    lst = [s] + searches()
    _save("searches.json", lst[:40])
    return s


def update_search(sid: str, **kw) -> dict | None:
    lst = searches()
    for s in lst:
        if s["id"] == sid:
            s.update(kw)
            _save("searches.json", lst)
            return s
    return None


def remove_search(sid: str) -> None:
    _save("searches.json", [s for s in searches() if s["id"] != sid])


def _clean_result(r: dict, rank: int) -> dict | None:
    title = _s(r.get("title"), 140)
    if not title:
        return None
    offers = []
    for o in (r.get("offers") or [])[:8]:
        if not isinstance(o, dict):
            continue
        pr = _price(o.get("price"))
        store = _s(o.get("store"), 40)
        if pr is None or not store:
            continue
        tot = _price(o.get("total"))
        offers.append({"store": store, "price": pr, "url": _url(o.get("url")), "shipping": _s(o.get("shipping"), 40),
                       "note": _s(o.get("note"), 60), "total": tot if tot and tot >= pr else None,
                       "delivery": _s(o.get("delivery"), 30)})
    offers = _prefer(offers)
    img = _img(r.get("image"))
    try:
        rating = round(float(r.get("rating")), 1) if r.get("rating") not in (None, "") else None
    except (TypeError, ValueError):
        rating = None
    return {"rank": rank, "title": title, "brand": _s(r.get("brand"), 40), "image": img, "rating": rating, "cheapest": min((o["price"] for o in offers), default=None),
            "reviews": _s(r.get("reviews"), 20), "why": _s(r.get("why"), 90), "sponsored": bool(r.get("sponsored")),
            "offers": offers, "low": min((o["price"] for o in offers), default=_price(r.get("price"))),
            "high": max((o["price"] for o in offers), default=_price(r.get("price")))}


def google_url(q: str) -> str:
    from urllib.parse import quote_plus
    return "https://www.google.com/search?tbm=shop&hl=en&gl=us&q=" + quote_plus(q)


def from_page(sid: str, products: list) -> dict:
    """Results read straight off the Google Shopping page: one price and store each (Google's), to show at once."""
    res = [{"title": p.get("title"), "image": p.get("image"), "rating": p.get("rating"), "sponsored": p.get("sponsored"),
            "offers": [{"store": p.get("store") or "Google Shopping", "price": p.get("price"), "url": p.get("url")}]}
           for p in products if isinstance(p, dict)]
    return save_results(sid, res)


def save_offers(sid: str, index: int, offers: list, extra: dict | None = None) -> dict:
    """A deeper look at one product: what each store charges."""
    lst = searches()
    s = next((x for x in lst if x["id"] == sid), None)
    if not s or not (0 <= int(index) < len(s["results"])):
        raise ValueError("No such product")
    r = s["results"][int(index)]
    merged = _clean_result({**r, **(extra or {}), "offers": (offers or []) + r["offers"]}, r["rank"])
    seen, keep = set(), []
    for o in merged["offers"]:                       # one line per store, cheapest kept
        k = o["store"].lower().replace(".com", "").strip()
        if k not in seen:
            seen.add(k)
            keep.append(o)
    merged["offers"] = _prefer(keep)
    keep = merged["offers"]
    merged["low"], merged["high"] = (min(o["price"] for o in keep), max(o["price"] for o in keep)) if keep else (r["low"], r["high"])
    merged["compared"] = True
    s["results"][int(index)] = merged
    _save("searches.json", lst)
    return {"ok": True, "stores": len(keep)}


def compare_prompt(s: dict, i: int) -> str:
    r = s["results"][i]
    return (f'Compare prices for one product (search id {s["id"]}, index {i}): "{r["title"]}". Read only, don\'t buy. '
            "In your browser, check what Amazon, Walmart, Target, Best Buy, Costco and the brand's own store charge for "
            "this exact product (same model and size), with each store's product link and shipping. Then call "
            "shopping_save_offers with id, index and offers: [{store, price, url, shipping, note}]. Reply in one line: "
            "the cheapest place. " + stores_text())


def _site(v: str) -> str:
    v = re.sub(r"^https?://", "", (v or "").strip().lower()).split("/")[0].removeprefix("www.")
    return v if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", v) else ""


def where_memory() -> dict:
    """The site you last chose for each kind of thing (clothes → uniqlo.com), so it's offered first next time."""
    return _load("where.json", {})


def remember_where(cat: str, where: dict) -> None:
    if not cat or not where or where.get("mode") != "site" or not _site(where.get("site", "")):
        return
    m = where_memory()
    m[_s(cat, 30)] = _site(where["site"])
    _save("where.json", m)


ASK_FOR = ("{title, brand, rating, reviews, why (one line: why it fits my needs), offers: [{store, price, url (the "
           "product page), shipping, total (price + shipping + estimated sales tax to my address), delivery (e.g. "
           "'Thu, Oct 23'), note}] cheapest total first}")


def guided_prompt(s: dict, needs: dict, where: dict | None = None) -> str:
    want = "; ".join(f"{k}: {v}" for k, v in needs.items() if v) or "no preferences given"
    where = where or {}
    site = _site(where.get("site", "")) if where.get("mode") == "site" else ""
    from . import stores
    head = (f'Help me buy "{s["q"]}" (search id {s["id"]}). What I told you I need: {want}. Work in your browser. '
            + stores.prompt_line())
    tail = (f" Then call shopping_save_results with id and exactly those 3 products {ASK_FOR}, and "
            "shopping_save_comparison with picks [0,1,2], rows (4-6 rows on what matters for my needs, short values), "
            "best (the one you'd pick for me) and verdict (two short sentences). Don't buy anything. Reply with the verdict.")
    if site:
        return (head + f"Shop only on {site}: go to {site}, search it (its own search box and filters, e.g. size, "
                "color, price), and pick the 3 best options there for my needs (different trade-offs). For each, open "
                "the product page: price, sizes/colors in stock, shipping and delivery, any sale or code shown." + tail)
    mine = where.get("mode") == "mine"
    return (head + "1) Search Google Shopping (and a trusted review site if it helps) for products that fit; 2) narrow "
            "to the 3 best for me (different trade-offs: best value, best overall, a cheaper or premium option); 3) for "
            "each, find the SAME exact model at " + ("my stores only" if mine else "the main stores that sell it (big "
            "retailers and the brand's own store)") + ": price, shipping, delivery date, any coupon or member price; "
            "work out the cheapest total way to get it." + tail + " " + stores_text()
            + ("Only look at my stores." if mine and "Only look" not in stores_text() else ""))


def compare_many_prompt(s: dict, picks: list[int]) -> str:
    names = "; ".join(f'{i}: "{s["results"][i]["title"]}" ({s["results"][i]["offers"][0]["store"] if s["results"][i]["offers"] else "?"}'
                      f'{", $%.2f" % s["results"][i]["low"] if s["results"][i].get("low") else ""})' for i in picks)
    return (f'Help me choose between these (search id {s["id"]}, indexes {picks}): {names}. Read only, don\'t buy. '
            "I'm watching your browser, so work in it: open each product (its page on the store or the maker's site) "
            "and compare them properly: what's different that matters to a buyer (e.g. noise cancelling, battery, fit, "
            "size, materials, warranty, what's in the box), ratings and what reviewers like or dislike, and the price at "
            "the main stores. For each product call shopping_save_offers (id, index, offers). Then call "
            "shopping_save_comparison with id, picks (the indexes), rows: [{label, values: [one short value per pick, "
            "same order]}] (6-8 rows, short values), best (the index you'd pick for most people) and verdict (two short "
            "sentences: which and why, and who should pick the other). Then reply with the same verdict.")


def save_comparison(sid: str, picks: list, rows: list, best=None, verdict: str = "") -> dict:
    lst = searches()
    s = next((x for x in lst if x["id"] == sid), None)
    if not s:
        raise ValueError("No such search")
    picks = [int(i) for i in (picks or []) if str(i).lstrip("-").isdigit() and 0 <= int(i) < len(s["results"])][:4]
    clean = []
    for r in (rows or [])[:10]:
        if isinstance(r, dict) and _s(r.get("label")):
            vals = [_s(v, 60) for v in (r.get("values") or [])][:len(picks)]
            clean.append({"label": _s(r["label"], 40), "values": vals + [""] * (len(picks) - len(vals))})
    s["comparison"] = {"picks": picks, "rows": clean, "best": int(best) if str(best).isdigit() and int(best) in picks else
                       (picks[0] if picks else None), "verdict": _s(verdict, 400), "at": time.time()}
    _save("searches.json", lst)
    return {"ok": True}


def save_results(sid: str, results: list) -> dict:
    """Yolkee's comparison: up to 6 products, each with what the main stores charge."""
    out = [c for i, r in enumerate((results or [])[:6]) if isinstance(r, dict) and (c := _clean_result(r, i + 1))]
    s = update_search(sid, results=out, status="ready" if out else "empty", updated=time.time())
    if not s:
        raise ValueError("No such search")
    return {"ok": True, "saved": len(out)}


# ---------------------------------------------------------------------------------------------------- orders
def orders() -> list[dict]:
    return _load("orders.json", [])


def new_order(sid: str, ri: int, oi: int) -> dict:
    s = next((x for x in searches() if x["id"] == sid), None)
    if not s or ri >= len(s["results"]):
        raise ValueError("Pick a product first.")
    r = s["results"][ri]
    if oi >= len(r["offers"]):
        raise ValueError("Pick a store first.")
    o = r["offers"][oi]
    od = {"id": secrets.token_hex(5), "title": r["title"], "image": r["image"], "store": o["store"], "price": o["price"],
          "url": o["url"], "status": "buying", "created": time.time(), "events": [], "order_no": "", "carrier": "",
          "tracking": "", "eta": "", "total": None, "search": sid, "task": 0, "chat": 0}
    _save("orders.json", ([od] + orders())[:100])
    return od


def update_order(oid: str, **kw) -> dict | None:
    lst = orders()
    for o in lst:
        if o["id"] == oid:
            o.update(kw)
            _save("orders.json", lst)
            return o
    return None


def record(oid: str, status: str = "", order_no: str = "", total=None, carrier: str = "", tracking: str = "",
           eta: str = "", note: str = "") -> dict:
    """Yolkee reports how an order is going: placed (with order number and total), shipped, out for delivery,
    delivered; or that it couldn't be placed."""
    lst = orders()
    o = next((x for x in lst if x["id"] == oid), None)
    if not o:
        raise ValueError("No such order")
    st = _s(status, 20).lower().replace(" ", "_")
    if st in ("placed", "ordered"):
        st = "ordered"
    if st in STEPS or st in ("failed", "cancelled"):
        if st not in ("failed", "cancelled") and o["status"] in STEPS and STEPS.index(st) < STEPS.index(o["status"]):
            st = o["status"]                                    # never goes backwards
        if st != o["status"]:
            o["events"].append({"status": st, "at": time.time(), "note": _s(note, 120)})
        o["status"] = st
    for k, v in (("order_no", order_no), ("carrier", carrier), ("tracking", tracking)):
        if _s(v):
            o[k] = _s(v, 60)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", _s(eta, 10)):
        o["eta"] = _s(eta, 10)
    t = _price(total)
    if t is not None:
        o["total"] = t
    if note and st in ("failed", "cancelled"):
        o["problem"] = _s(note, 160)
    _save("orders.json", lst)
    return o


def link_packages() -> None:
    """Shipping emails Yolkee already reads (packages) move orders along: shipped, out for delivery, delivered."""
    try:
        from . import packages
        items = packages.state().get("items", [])
    except Exception:
        return
    lst = orders()
    changed = False
    for o in lst:
        if o["status"] not in ("ordered", "shipped", "out_for_delivery"):
            continue
        store = o["store"].lower().split()[0] if o["store"] else ""
        for p in items:
            text = " ".join(str(p.get(k, "")) for k in ("what", "from", "title", "order", "tracking")).lower()
            hit = (o["order_no"] and o["order_no"].lower() in text) or (o["tracking"] and o["tracking"].lower() in text) or \
                (store and store in text and p.get("ts", 0) >= o["created"] - 3600)
            if not hit:
                continue
            st = p.get("status", "")
            if st in STEPS and STEPS.index(st) > STEPS.index(o["status"]):
                o["events"].append({"status": st, "at": p.get("ts") or time.time(), "note": "From your shipping email"})
                o["status"] = st
                changed = True
            if p.get("eta") and not o["eta"]:
                o["eta"], changed = p["eta"], True
            if p.get("tracking") and not o["tracking"]:
                o["tracking"], changed = str(p["tracking"])[:60], True
    if changed:
        _save("orders.json", lst)


def view(saved: dict | None = None, me: dict | None = None) -> dict:
    link_packages()
    return {"profile": profile(saved, me), "searches": searches()[:20], "orders": orders()[:40], "where": where_memory()}


# ---------------------------------------------------------------------------------------------------- what Yolkee is told
def search_prompt(s: dict) -> str:
    from . import stores
    return (f'Shopping search (id {s["id"]}): "{s["q"]}". Read only, don\'t buy anything. ' + stores.prompt_line() + "In your browser, search "
            "Google Shopping for it (shopping.google.com or google.com with the Shopping tab), including the sponsored "
            "products at the top. Pick the 6 products people are most likely to want (best match, well rated, a mix of "
            "price levels; mark ones that were sponsored). For each, open it and note what the main stores charge "
            "(Amazon, Walmart, Target, Best Buy, Costco, the brand's own store and others shown), with the link to that "
            "store's product page, shipping cost/speed if shown, rating and review count, and the product image link. "
            "Then call shopping_save_results with id and results: [{title, brand, image, rating, reviews, why (one short "
            "line: what it's good for), sponsored, offers: [{store, price, url, shipping, note}]}]. Prices as numbers in "
            "USD. Then reply in one or two sentences: the best value and the cheapest place.")


def buy_prompt(o: dict, p: dict) -> str:
    who = ", ".join(x for x in (p["name"], p["phone"], p["email"]) if x)
    return (f'Buy this for me (order id {o["id"]}): "{o["title"]}" from {o["store"]} at about ${o["price"]:.2f}'
            f'{" — " + o["url"] if o["url"] else ""}. Use your browser. Sign in to {o["store"]} with browser_sign_in '
            "(my saved login is used; if there isn't one, I'll sign in on my phone and it's kept). Add exactly this item "
            f"(quantity 1) to the cart. Ship to: {p['line'] or 'my saved address on that site'}"
            f"{' for ' + who if who else ''}{'. Delivery notes: ' + p['notes'] if p['notes'] else ''}. Choose standard "
            "shipping unless faster is free. Go all the way to the last page, the one with the final total and the Place Order "
            "button (on Amazon: after choosing the payment method), then call browser_request_purchase with the item, shipping "
            "address and the total you see; Yolkee reads the total from the page too and shows it to me. Wait for my OK. "
            "If the page needs card details, call browser_request_card (I add the card myself; never type it). Then click "
            "Place Order once. If the total changes after my OK, ask again. "
            "When the order is placed, call shopping_order with id, status \"ordered\", the order number, total and "
            "estimated delivery date. If anything stops you (out of stock, price changed by more than 10%, sign-in "
            "fails, or the site blocks you or asks for a check only I can do), call shopping_order with status \"failed\" "
            "and a short note (say \"open the store\" if I can finish it myself), and tell me.")


def track_prompt(o: dict) -> str:
    return (f'Check my order {o["order_no"] or ""} from {o["store"]} ("{o["title"]}", order id {o["id"]}). Read only: '
            "open the store's order page in your browser (signed in with my saved login) and see where it is. Call "
            "shopping_order with id and the status (ordered, shipped, out_for_delivery, delivered), carrier, tracking "
            "number and estimated delivery date. Then tell me in one sentence.")


RULES = ("SHOPPING: when the user asks to buy or compare something, the Shopping tab does it: a search compares the top "
         "6 products and their prices across stores (shopping_save_results), then the user picks one and you buy it "
         "following the order's instructions (sign in with browser_sign_in, browser_request_purchase before paying, "
         "never type card numbers, then shopping_order). Keep orders updated with shopping_order. "
         "ORDER AGAIN: once an order went through (paid and placed), call save_usual with the site, the shop, what was "
         "ordered and the few steps that worked, so the user can order it again with one tap. For \"my usual …\" or "
         "\"order that again\", start from usuals_list.")
