"""The one-tap things hidden in text: a meeting's join link, a package's tracking page, a phone number to call, an
address for Maps, a code to copy. Found by plain rules (no AI), everywhere Yolkee shows an event or an email, so
you never dig through an invite for the Zoom link.

  join     Zoom, Google Meet, Teams, Webex, Whereby, FaceTime links (with the Zoom meeting ID and passcode)
  track    UPS, FedEx, USPS, DHL and Amazon tracking pages, or a bare tracking number from one of them
  call     a phone number (US style, or with a +country code)
  map      a street address
  code     a verification or confirmation code next to the word "code"
"""
from __future__ import annotations

import re
import urllib.parse

MEET = re.compile(r"https?://(?:[\w-]+\.)*(?:zoom\.us/(?:j|my|w|s)/[^\s<>\"')\]]+|zoom\.us/meeting/[^\s<>\"')\]]+|"
                  r"meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}[^\s<>\"')\]]*|teams\.microsoft\.com/l/meetup-join/[^\s<>\"')\]]+|"
                  r"teams\.live\.com/meet/[^\s<>\"')\]]+|[\w-]+\.webex\.com/[^\s<>\"')\]]+|whereby\.com/[^\s<>\"')\]]+|"
                  r"facetime\.apple\.com/join[^\s<>\"')\]]+)", re.I)
APP = {"zoom.us": "Zoom", "meet.google.com": "Google Meet", "teams.microsoft.com": "Teams", "teams.live.com": "Teams",
       "webex.com": "Webex", "whereby.com": "Whereby", "facetime.apple.com": "FaceTime"}
REGISTER = re.compile(r"/(?:meeting|webinar)/register/|/webinar/register|/j/\d+/register", re.I)
ZOOM_ID = re.compile(r"meeting id[:\s]*([\d ]{9,13})", re.I)
ZOOM_PW = re.compile(r"pass(?:code|word)[:\s]*([\w.@*-]{4,12})", re.I)
TRACK_URL = re.compile(r"https?://(?:www\.)?(?:ups\.com/track[^\s<>\"']*|fedex\.com/\w*/?tracking[^\s<>\"']*|"
                       r"tools\.usps\.com/go/TrackConfirmAction[^\s<>\"']*|dhl\.com/[^\s<>\"']*track[^\s<>\"']*|"
                       r"(?:www\.)?amazon\.com/(?:gp/your-account/ship-track|progress-tracker)[^\s<>\"']*)", re.I)
TRACK_NO = [("UPS", re.compile(r"\b1Z[0-9A-Z]{16}\b"), "https://www.ups.com/track?tracknum={}"),
            ("USPS", re.compile(r"\b(?:94|93|92|95)\d{20}\b"), "https://tools.usps.com/go/TrackConfirmAction?tLabels={}"),
            ("FedEx", re.compile(r"(?i:fedex)[^\n]{0,40}?\b(\d{12}|\d{15})\b"), "https://www.fedex.com/fedextrack/?trknbr={}")]
DIAL = re.compile(r"dial by your location|one tap mobile|join by phone|dial[- ]in(?: number)?s?\b|or dial|"
                  r"find your local number|audio only|call in \(audio only\)|join with a video conferencing", re.I)
DIAL_LINE = re.compile(r"[\s,]*(?:,,|#|pin\b|(?:US|UK|CA|AU|DE|FR|JP|CN|HK|SG|IN)\b(?:\s*\(|\s*$|\s+toll)|\((?:US|UK|Canada|toll|"
                       r"Toll|New York|Chicago|Washington|San Jose|Houston|Tacoma)[^)]*\)|toll[- ]free)", re.I)
PHONE = re.compile(r"(?<![\w/=.#-])(\+\d{1,3}[\s.-]?)?\(?\b(\d{3})\)?[\s.-]?(\d{3})[\s.-]?(\d{4})\b(?![\w/-])")
ADDRESS = re.compile(r"\b\d{1,5}\s+(?:[A-Z][\w'.-]*\s){1,4}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|"
                     r"Way|Court|Ct|Place|Pl|Square|Sq|Parkway|Pkwy|Highway|Hwy)\b\.?(?:,?\s+(?:Suite|Ste|Apt|Unit|#)\s*[\w-]+)?"
                     r"(?:,\s*[A-Z][A-Za-z'-]+(?:\s[A-Z][A-Za-z'-]+)*)?(?:,?\s*[A-Z]{2}(?:\s*\d{5})?\b)?")
CODE = re.compile(r"(?:verification|security|confirmation|one-time|access|login|sign-in)?\s*(?<!pass)code\s*(?:is|:)?\s*([A-Z0-9]{4,8})\b", re.I)


ANY_URL = re.compile(r"\s*\(?(?:https?://|www\.)[^\s<>\"')]+\)?")


def clean_title(title: str) -> str:
    """An event title with the links taken out ("Lab training" plus a Zoom link → "Lab training"): the link
    becomes the Join button instead. The full title stays on the event, so editing it never drops the link."""
    t = ANY_URL.sub(" ", title or "")
    t = re.sub(r"\s{2,}", " ", t).strip(" \t-–—|:·,")
    if t:
        return t
    j = join(title or "")                                  # nothing but a link: say what it is
    return f"{j['app']} meeting" if j and j["app"] != "the meeting" else (title or "").strip()


def _app(url: str) -> str:
    host = urllib.parse.urlparse(url).hostname or ""
    return next((name for h, name in APP.items() if host == h or host.endswith("." + h)), "the meeting")


def join(*texts: str) -> dict | None:
    """The meeting's join link from an event's location, notes or URL (or an invite email)."""
    blob = "\n".join(t for t in texts if t)
    found = list(MEET.finditer(blob))
    if not found:
        return None
    m = next((x for x in found if not REGISTER.search(x.group(0))), found[0])   # your own link over a sign-up page
    url = m.group(0).rstrip(".,;")
    out = {"kind": "join", "url": url, "app": _app(url), "label": f"Join {_app(url)}"}
    if REGISTER.search(url):                              # sign up first; Zoom emails your own join link after
        out.update(register=True, label=f"Register on {_app(url)}")
    if out["app"] == "Zoom":
        i, p = ZOOM_ID.search(blob), ZOOM_PW.search(blob)
        if i:
            out["meeting_id"] = " ".join(i.group(1).split())
        if p and "pwd=" not in url:
            out["passcode"] = p.group(1)
    return out


def find(text: str, limit: int = 6) -> list[dict]:
    """Every one-tap thing in a piece of text, most useful first, each once."""
    text = text or ""
    out, seen = [], set()

    def add(d):
        k = (d["kind"], d.get("url") or d.get("value"))
        if k not in seen and len(out) < limit:
            seen.add(k)
            out.append(d)
    j = join(text)
    if j:
        add(j)
    for m in TRACK_URL.finditer(text):
        add({"kind": "track", "url": m.group(0).rstrip(".,;"), "label": "Track Package"})
    for name, rx, url in TRACK_NO:
        m = rx.search(text)
        if m:
            n = m.group(1) if m.groups() else m.group(0)
            add({"kind": "track", "url": url.format(n), "label": f"Track with {name}", "value": n})
    for m in CODE.finditer(text):
        v = m.group(1)
        if re.search(r"(?:zip|postal|post|area|country|source|discount|promo|coupon)\s*$", text[max(0, m.start() - 12):m.start() + len(m.group(0)) - len(v)].replace("code", "").rstrip(" :"), re.I):
            continue                                       # a zip or area code, not one to type in
        if any(ch.isdigit() for ch in v):
            add({"kind": "code", "value": v, "label": f"Copy {v}"})
            break
    for m in ADDRESS.finditer(text):
        a = " ".join(m.group(0).split()).strip(" ,")
        add({"kind": "map", "value": a, "url": "https://maps.apple.com/?q=" + urllib.parse.quote(a), "label": "Directions"})
    dial = DIAL.search(text)                               # a meeting's dial-in list starts here (Zoom, Meet, Teams, Webex)
    for m in PHONE.finditer(text):
        cc, a, b, c = m.groups()
        num = (cc or "").replace(" ", "").replace(".", "").replace("-", "") + a + b + c
        before = text[max(0, m.start() - 80):m.start()]
        line = text[m.end():(text.find("\n", m.end()) + 1 or len(text) + 1) - 1]
        if MEET.search(before) or re.search(r"\d", text[m.end():m.end() + 1] or "") or (j and re.search(r"dial|tap mobile|meeting id", before, re.I)):
            continue                                       # part of a link, a longer number, or a meeting's dial-in
        if DIAL_LINE.match(line) or (dial and m.start() > dial.start() and not re.search(r"(?:call|phone|tel|mobile|cell)\W{0,3}$", before[-12:], re.I)):
            continue                                       # in the dial-in list ("+1 646 558 8656 US (New York)"), not a person's number
        if re.search(r"(?:order|ref|reference|invoice|account|acct|confirmation|tracking|no\.?|number|id)\s*[:#]?\s*$", before[-24:], re.I):
            continue                                       # an order or reference number that happens to have 10 digits
        if not cc and not re.search(r"[\s.()-]", m.group(0).strip()) and not re.search(r"(?:call|phone|tel|mobile|cell)\W{0,3}$", before[-12:], re.I):
            continue                                       # ten bare digits with nothing saying it's a phone
        add({"kind": "call", "value": f"({a}) {b}-{c}" if not cc else f"{cc.strip()} {a} {b} {c}", "url": f"tel:{num}",
             "label": "Call"})
    calls = [d for d in out if d["kind"] == "call"]
    if len(calls) > 1:                                     # two numbers: say which is which
        for d in calls:
            d["label"] = f"Call {d['value']}"
    return out


# ---- a meeting whose link is only in an email: the invite, or the confirmation after you register ---------------
_from_mail: dict[str, tuple[float, dict | None]] = {}


def join_from_mail(title: str, start: str, personal: bool = False) -> dict | None:
    """The join link from this meeting's email (same title, sent in the two weeks before). personal: only your own
    link from the registration confirmation (never another registration page). Found once; a miss is looked at
    again the moment new mail arrives (forget_misses), or after ten minutes."""
    import time as _t
    key = f"{title}|{start[:10]}|{personal}"
    hit = _from_mail.get(key)
    if hit and (hit[1] or _t.time() - hit[0] < 600):          # new mail clears a miss at once (forget_misses)
        return hit[1]
    found = None
    t = re.sub(r"^(?:updated invitation|invitation|fwd?|re)\s*:\s*", "", clean_title(title or ""), flags=re.I).strip()
    if len(t) >= 4:
        try:
            from . import mailindex
            words = [w for w in re.findall(r"[A-Za-z0-9]+", t.lower()) if len(w) >= 3]
            near = lambda subj: sum(w in (subj or "").lower() for w in words) >= min(2, len(words))
            seen, cands = set(), []
            for q in [t[:60], " ".join(t.split()[:3]), "zoom.us", "zoom"]:   # the title, its first words, Zoom's own mail
                for m in mailindex.search(q, 12):
                    if m["id"] not in seen and (q == t[:60] or near(m.get("subject", ""))):
                        seen.add(m["id"])
                        cands.append(m)
            for m in sorted(cands, key=lambda m: m.get("ts", 0) or 0, reverse=True)[:10]:   # newest first
                j = join((mailindex.read(m["id"], 12000) or {}).get("body", ""))
                if j and not (personal and j.get("register")):
                    found = j
                    break
        except Exception:
            found = None
    _from_mail[key] = (_t.time(), found)
    return found


_place_mail: dict[str, tuple[float, str]] = {}
WHERE_LINE = re.compile(r"^[ \t>*•-]*(?:where|location|place|venue|address|meet(?:ing)? (?:at|point))\s*[:：]\s*(.{3,120}?)\s*$",
                        re.I | re.M)


def place_in(text: str) -> str:
    """Where a meeting is, from an email about it: a "Where: …" line (not a video link), else a street address."""
    for m in WHERE_LINE.finditer(text or ""):
        v = " ".join(m.group(1).split()).strip(" ,.;")
        if v and not re.search(r"https?://|zoom|teams|google meet|webex|tbd|to be decided|online|virtual", v, re.I):
            return v[:100]
    a = ADDRESS.search(text or "")
    return " ".join(a.group(0).split()).strip(" ,")[:100] if a else ""


def place_from_mail(title: str, start: str) -> str:
    """The place for an event that has none, from its email (same title, the newest few). Found once, like the join
    link; "" when the email doesn't say."""
    import time as _t
    key = f"{title}|{start[:10]}"
    hit = _place_mail.get(key)
    if hit and (hit[1] or _t.time() - hit[0] < 600):
        return hit[1]
    found = ""
    t = re.sub(r"^(?:updated invitation|invitation|fwd?|re)\s*:\s*", "", clean_title(title or ""), flags=re.I).strip()
    t = re.sub(r"\s*\([^)]*\)\s*$", "", t)                # "Lunch with Sam Lee (visiting speaker)": the name part
    if len(t) >= 4:
        try:
            from . import mailindex
            words = [w for w in re.findall(r"[A-Za-z0-9]+", t.lower()) if len(w) >= 3]
            near = lambda subj: sum(w in (subj or "").lower() for w in words) >= min(2, len(words))
            seen, cands = set(), []
            for q in [t[:60], " ".join(t.split()[:3])]:
                for m in mailindex.search(q, 12):
                    if m["id"] not in seen and (q == t[:60] or near(m.get("subject", ""))):
                        seen.add(m["id"])
                        cands.append(m)
            for m in sorted(cands, key=lambda m: m.get("ts", 0) or 0, reverse=True)[:6]:
                found = place_in((mailindex.read(m["id"], 12000) or {}).get("body", ""))
                if found:
                    break
        except Exception:
            found = ""
    _place_mail[key] = (_t.time(), found)
    return found


def known(title: str, start: str, personal: bool = False) -> dict | None:
    """What an earlier look in the mail already found for this meeting (no new search)."""
    hit = _from_mail.get(f"{title}|{start[:10]}|{personal}")
    return hit[1] if hit else None


def forget_misses() -> None:
    """New mail arrived: every meeting whose link wasn't found yet is looked for again right away (a registration
    confirmation turns Register into Join within seconds of landing), and so is every place."""
    for k in [k for k, (_, v) in _from_mail.items() if v is None]:
        _from_mail.pop(k, None)
    for k in [k for k, (_, v) in _place_mail.items() if not v]:
        _place_mail.pop(k, None)


def enrich(events: list[dict], mail: bool = True, limit: int = 12) -> list[dict]:
    """Events with their join link: from the event itself, or else its invite email (a few, the soonest first).
    And their place: an event with no place, and no video link, gets the one its email gives ("location_from":
    "mail"). Every page and every AI reads events through here, so all of them show the same place."""
    n = 0
    places = 0
    for e in events:
        if not (e.get("location") or "").strip() and not e.get("all_day") and not join(e.get("title", ""), "", e.get("notes", ""), e.get("url", "")):
            t0, s0 = e.get("title_full") or e.get("title", ""), e.get("start", "")
            got = (place_from_mail(t0, s0) if mail and places < limit else (_place_mail.get(f"{t0}|{s0[:10]}") or (0, ""))[1])
            places += 1 if mail else 0
            if got:
                e["location"], e["location_from"] = got, "mail"
        if not e.get("join"):                              # in the event itself first: title, place, notes, link
            e["join"] = join(e.get("title_full") or e.get("title", ""), e.get("location", ""), e.get("notes", ""), e.get("url", ""))
            if e["join"] and not e.get("title_full") and clean_title(e.get("title", "")) != e.get("title", ""):
                e["title_full"], e["title"] = e["title"], clean_title(e["title"])
        if e.get("join") and e["join"].get("register"):   # registered? your own link, from the confirmation email
            t0 = e.get("title_full") or e.get("title", "")
            mine = join_from_mail(t0, e.get("start", ""), personal=True) if mail else known(t0, e.get("start", ""), True)
            if mine:
                e["join"] = mine
            continue
        if not e.get("join") and not mail:                 # a quick look: what the mail already gave, nothing new
            e["join"] = known(e.get("title_full") or e.get("title", ""), e.get("start", ""))
        if e.get("join") or e.get("all_day") or not mail or n >= limit:
            continue
        if re.search(r"meet|call|sync|1:1|interview|zoom|teams|webinar|seminar|talk|office hours|chat|standup|review|catch",
                     e.get("title", ""), re.I) or e.get("invited") or e.get("attendees"):
            n += 1
            e["join"] = join_from_mail(e.get("title", ""), e.get("start", ""))
    try:                                                   # a booking tool's "You and Magnify": the real name
        from . import eventnames
        eventnames.shown(events)
    except Exception:
        pass
    return events
