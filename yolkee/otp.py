"""Sign-in codes: when a website you're signing in to inside Yolkee says "check your email / texts for the code",
Yolkee looks at the mail and texts that just arrived on this Mac and fills the code in for you.

Only messages from the last few minutes are looked at, only while a code box is on the page, and the code goes
straight into that page. It's never shown to the AI or kept.
"""
from __future__ import annotations

import re
import time

CODE = re.compile(r"(?<![\d.,:/$])(?<!\d-)(\d{4,8})(?!\d)(?![.,:/-]\d)")      # "G-123456" counts; "555-1234" doesn't
HINT = re.compile(r"code|verif|passcode|one[- ]time|otp|sign[- ]?in|log[- ]?in|security|confirm|\u9a8c\u8bc1\u7801|\u9a57\u8b49\u78bc|\u8a8d\u8a3c", re.I)


def pick(text: str) -> str:
    """The code in a message, or "" (numbers near words like "code" win; years and prices don't count)."""
    text = text or ""
    best, score = "", 0
    for m in CODE.finditer(text):
        n = m.group(1)
        around = text[max(0, m.start() - 80):m.end() + 40]
        s = 1 + (3 if HINT.search(around) else 0) + (1 if len(n) == 6 else 0)
        if len(n) == 4 and re.fullmatch(r"(19|20)\d\d", n) and not HINT.search(around):
            continue
        if s > score:
            best, score = n, s
    return best if score >= 4 or (score >= 2 and HINT.search(text)) else ""


def _brand(site: str) -> str:
    parts = [p for p in (site or "").lower().split(".") if p not in ("www", "com", "org", "net", "edu", "co", "io", "app")]
    return max(parts, key=len) if parts else ""


def find(site: str, since: float) -> dict:
    """The newest sign-in code that arrived after `since` (mail or texts), preferring ones from that site."""
    brand = _brand(site)
    found: list[tuple[int, float, dict]] = []
    try:
        from . import mailindex
        for m in mailindex._rows("m.date_received >= ?", (since,), 12):
            subj, sender = m.get("subject", ""), m.get("from", "")
            code = pick(subj)
            if not code and (HINT.search(subj) or (brand and brand[:4] in sender.lower())):
                try:
                    code = pick(mailindex.read(m["id"], 4000).get("body", ""))
                except Exception:
                    code = ""
            if code:
                mine = 2 if brand and (brand[:4] in sender.lower() or brand[:4] in subj.lower()) else 0
                who = re.sub(r"\s*<.*", "", sender).strip('" ') or "email"
                found.append((mine, m.get("ts", 0), {"code": code, "source": "email", "from": who}))
    except Exception:
        pass
    try:
        from . import messages
        for t in messages.incoming_since(since, 20):
            code = pick(t["text"])
            if code:
                mine = 2 if brand and brand[:4] in t["text"].lower() else 1 if t.get("short_code") else 0
                found.append((mine, t["ts"], {"code": code, "source": "text", "from": t.get("from") or "a text"}))
    except Exception:
        pass
    if not found:
        return {}
    found.sort(key=lambda f: (f[0], f[1]), reverse=True)
    return found[0][2]


def recent_window(seconds: int = 600) -> float:
    return time.time() - seconds
