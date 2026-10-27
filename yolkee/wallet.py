"""Your Wallet: payment cards kept in the macOS Keychain (encrypted by macOS), used only to fill a store's own payment
fields after you approve the order (with Face ID where it's on). Yolkee keeps the brand, last four digits and expiry
in plain view; the number and security code stay in the Keychain. The AI never sees them. Apple Pay is preferred
whenever a store offers it: then no card number is used at all."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from . import keychain, switches

SERVICE = "yolkee-wallet"
_lock = threading.Lock()


def _home() -> Path:
    return Path(os.environ.get("YOLKEE_HOME") or os.environ.get("WORK_ROOT") or str(Path.home() / "Yolkee")).expanduser()


def _index() -> Path:
    return _home() / "identity" / "wallet.json"


def _mac() -> bool:
    return bool(shutil.which("security")) and os.uname().sysname == "Darwin"


def luhn(d: str) -> bool:
    s, alt = 0, False
    for ch in reversed(d):
        n = int(ch)
        if alt:
            n = n * 2 - 9 if n > 4 else n * 2
        s += n
        alt = not alt
    return len(d) >= 13 and s % 10 == 0


def brand(d: str) -> str:
    if re.match(r"^4", d):
        return "Visa"
    if re.match(r"^(5[1-5]|2[2-7])", d):
        return "Mastercard"
    if re.match(r"^3[47]", d):
        return "Amex"
    if re.match(r"^(6011|65|64[4-9])", d):
        return "Discover"
    if re.match(r"^35", d):
        return "JCB"
    if re.match(r"^62", d):
        return "UnionPay"
    return "Card"


def items() -> list[dict]:
    try:
        rows = json.loads(_index().read_text())
        return rows if isinstance(rows, list) else []
    except (OSError, ValueError):
        return []


def _save(rows: list[dict]) -> None:
    p = _index()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, indent=1))
    os.chmod(p, 0o600)


def _secret_file() -> Path:
    return _home() / "identity" / ".wallet-values.json"


def _put_secret(cid: str, value: str) -> None:
    if _mac():
        keychain.set(SERVICE, cid, value, "Yolkee Wallet card")
        return
    f = _secret_file()                       # off macOS (tests): a private file
    f.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(f.read_text())
    except (OSError, ValueError):
        data = {}
    data[cid] = value
    f.write_text(json.dumps(data))
    os.chmod(f, 0o600)


def _get_secret(cid: str) -> str:
    if _mac():
        return keychain.get(SERVICE, cid) or ""
    try:
        return json.loads(_secret_file().read_text()).get(cid, "")
    except (OSError, ValueError):
        return ""


def _del_secret(cid: str) -> None:
    if _mac():
        keychain.delete(SERVICE, cid)
        return
    f = _secret_file()
    try:
        data = json.loads(f.read_text())
        data.pop(cid, None)
        f.write_text(json.dumps(data))
    except (OSError, ValueError):
        pass


def add(number: str, exp: str, cvc: str = "", name: str = "", label: str = "", agent: bool = False, per: float = 0,
        month: float = 0) -> dict:
    d = re.sub(r"\D", "", number or "")
    if not luhn(d) or len(d) > 19:
        raise ValueError("That card number doesn't look right.")
    m = re.match(r"\s*(\d{1,2})\s*[/-]\s*(\d{2,4})\s*$", exp or "")
    if not m or not 1 <= int(m.group(1)) <= 12:
        raise ValueError("Add the expiry as MM/YY.")
    mm, yy = m.group(1).zfill(2), m.group(2)[-2:]
    c = re.sub(r"\D", "", cvc or "")[:4]
    with _lock:
        rows = items()
        old = next((r for r in rows if r["last4"] == d[-4:] and r["brand"] == brand(d) and r["exp"] == f"{mm}/{yy}"), None)
        cid = old["id"] if old else secrets.token_hex(6)
        _put_secret(cid, json.dumps({"number": d, "cvc": c}))
        row = {"id": cid, "brand": brand(d), "last4": d[-4:], "exp": f"{mm}/{yy}", "name": " ".join(str(name).split())[:60],
               "label": " ".join(str(label).split())[:30], "added": (old or {}).get("added", int(time.time()))}
        if agent:                                          # the one card just for Yolkee, with its own limits
            for r in rows:
                r.pop("agent", None)
            row.update(agent=True, per=_amount(per), month=_amount(month), spent=(old or {}).get("spent", []))
        rows = [r for r in rows if r["id"] != cid] + [row]
        if not agent and not any(r.get("default") for r in rows if not r.get("agent")):
            row["default"] = True
        _save(rows)
    d = c = ""
    return row


# ---- the Agent Card: a card made just for Yolkee (a virtual card from your bank, Privacy.com and the like), with a
# limit for each purchase and for each month. A purchase over either is stopped before the card reaches the page.
def _amount(v) -> float:
    try:
        return max(0.0, round(float(re.sub(r"[^\d.]", "", str(v or "")) or 0), 2))
    except ValueError:
        return 0.0


def dollars(text: str) -> float | None:
    """$1,234.50 → 1234.5, €1.234,56 → 1234.56 (the largest amount in the text: the total). Read the same way as
    the checkout check reads the page (browser.money_value), so a limit can't be slipped under by number format."""
    from .browser import money_value
    vals = [v for v in (money_value(x) for x in re.findall(r"\d[\d.,]*", str(text or ""))) if v is not None]
    return max(vals) if vals else None


def agent_card() -> dict | None:
    return next((r for r in items() if r.get("agent")), None)


def _this_month(row: dict, now: float | None = None) -> float:
    m = time.strftime("%Y-%m", time.localtime(now or time.time()))
    return round(sum(a for t, a in row.get("spent", []) if time.strftime("%Y-%m", time.localtime(t)) == m), 2)


def agent_check(cid: str, amount: float | None) -> str:
    """Why this purchase can't go on the Agent Card ("" when it can)."""
    row = next((r for r in items() if r["id"] == cid), None)
    if not row or not row.get("agent"):
        return ""
    if amount is None:
        return "The Agent Card needs the order total first."
    if row.get("per") and amount > row["per"]:
        return f"${amount:,.2f} is over the Agent Card's ${row['per']:,.0f} limit for one purchase."
    if row.get("month") and _this_month(row) + amount > row["month"]:
        return f"That would go over the Agent Card's ${row['month']:,.0f} for this month."
    return ""


def agent_spend(cid: str, amount: float, now: float | None = None) -> None:
    with _lock:
        rows = items()
        for r in rows:
            if r["id"] == cid and r.get("agent"):
                r["spent"] = [s for s in r.get("spent", []) if (now or time.time()) - s[0] < 400 * 86400] + [[now or time.time(), amount]]
        _save(rows)


def set_limits(cid: str, per, month) -> None:
    with _lock:
        rows = items()
        for r in rows:
            if r["id"] == cid and r.get("agent"):
                r["per"], r["month"] = _amount(per), _amount(month)
        _save(rows)


def remove(cid: str) -> None:
    with _lock:
        rows = [r for r in items() if r["id"] != cid]
        normal = [r for r in rows if not r.get("agent")]
        if normal and not any(r.get("default") for r in normal):
            normal[0]["default"] = True
        _save(rows)
        _del_secret(cid)


def set_default(cid: str) -> None:
    with _lock:
        rows = items()
        for r in rows:
            r["default"] = r["id"] == cid
        _save(rows)


def card(cid: str) -> dict | None:
    """The full card, only for filling a store's payment fields right now. Never logged, never returned to a client."""
    row = next((r for r in items() if r["id"] == cid), None)
    if not row:
        return None
    try:
        sec = json.loads(_get_secret(cid) or "{}")
    except ValueError:
        sec = {}
    if not sec.get("number"):
        return None
    return {"number": sec["number"], "cvc": sec.get("cvc", ""), "exp": row["exp"], "name": row.get("name", "")}


def prefer() -> str:
    v = switches.get("pay_prefer")
    return v if v in ("applepay", "card") else "applepay"


def view() -> dict:
    rows = sorted(items(), key=lambda r: (not r.get("default"), -r.get("added", 0)))
    out = lambda r: {k: r.get(k, "") for k in ("id", "brand", "last4", "exp", "name", "label")} | {"default": bool(r.get("default"))}
    ag = agent_card()
    return {"cards": [out(r) for r in rows if not r.get("agent")], "prefer": prefer(),
            "agent": out(ag) | {"per": ag.get("per", 0), "month": ag.get("month", 0), "spent": _this_month(ag)} if ag else None}


# ---- scan a card: a photo read on this Mac by Apple's own text recognition. The photo is never kept and never sent to
# any AI; what was read waits here (not on the phone) for a few minutes until you add the code from the back and save.
_scans: dict[str, dict] = {}
SCAN_TTL = 600
_NOT_NAME = re.compile(r"visa|master|card|bank|debit|credit|valid|thru|good|member|since|expires?|platinum|gold|"
                       r"rewards|signature|world|elite|business|chase|amex|american|express|capital|citi|discover|"
                       r"wells|fargo|boa|america|preferred|sapphire|freedom|venture|\d", re.I)


def read_card(text: str) -> dict:
    """Number (passes the checksum), expiry (the latest date on the card, so 'valid from' isn't taken) and the name."""
    digits = re.sub(r"[^\d\n ]", " ", text)
    runs = re.findall(r"\d[\d ]{11,24}\d", digits)
    groups = re.findall(r"\d{4,}", text)                  # groups in reading order: a number split over two lines joins up
    joined = ["".join(groups[i:j]) for i in range(len(groups)) for j in range(i + 1, min(len(groups), i + 5) + 1)]
    number = ""
    for c in [re.sub(r"\D", "", r) for r in runs] + sorted(joined, key=lambda x: abs(len(x) - 16)):
        if 13 <= len(c) <= 19 and luhn(c):
            number = c
            break
    exp, best = "", (0, 0)
    for m, y in re.findall(r"\b(0[1-9]|1[0-2])\s*[/-]\s*(\d{4}|\d{2})\b", text):
        yy = int(y) % 100
        if (yy, int(m)) > best:
            best, exp = (yy, int(m)), f"{m}/{yy:02d}"
    name = ""
    for ln in text.splitlines():
        t = " ".join(ln.split())
        if 2 <= len(t.split()) <= 4 and re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", t) and not _NOT_NAME.search(t) and t.upper() == t:
            name = t.title()
            break
    return {"number": number, "exp": exp, "name": name}


def scan(image: bytes) -> dict:
    """Read a card photo on this Mac. Returns a token plus what you'll see (last four, expiry, name), never the number."""
    import subprocess
    import tempfile
    from . import healthrecords
    if not image:
        raise ValueError("Take a photo of the front of the card.")
    fd, tmp = tempfile.mkstemp(prefix="yk-card-", suffix=".jpg")
    try:
        os.chmod(tmp, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(image)
        try:
            p = subprocess.run(["osascript", "-e", healthrecords._OCR, tmp], capture_output=True, text=True, timeout=60)
            text = p.stdout or ""
        except (OSError, subprocess.SubprocessError):
            text = ""
    finally:
        try:
            os.unlink(tmp)                                   # the photo is gone the moment it's read
        except OSError:
            pass
    got = read_card(text)
    text = ""
    if not got["number"]:
        raise ValueError("Couldn't read the card number. Try again with the card flat, in good light, filling the frame.")
    now = time.time()
    for k in [k for k, v in _scans.items() if now - v["at"] > SCAN_TTL]:
        _scans.pop(k, None)
    tok = secrets.token_urlsafe(16)
    _scans[tok] = {**got, "at": now}
    return {"scan": tok, "last4": got["number"][-4:], "brand": brand(got["number"]), "exp": got["exp"], "name": got["name"]}


def take_scan(tok: str) -> dict | None:
    s = _scans.pop(tok, None) if tok else None
    return s if s and time.time() - s["at"] <= SCAN_TTL else None
