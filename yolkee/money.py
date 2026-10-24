"""Your money, read-only, through Plaid: balances, transactions, card bills and investments in one place.

You bring your own free Plaid keys (dashboard.plaid.com → Developers → Keys); new Plaid accounts get a free Trial
with real bank data for up to 10 connected banks or cards. You connect each bank in Plaid's own window; Yolkee never
sees your bank password. Keys and bank tokens live in the Mac's Keychain; transactions are kept on the Mac in
~/Yolkee/money/ (readable only by you). Yolkee can only read: Plaid's read products can't move money.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from . import keychain, switches

SERVICE = "yolkee-plaid"
HOSTS = {"production": "https://production.plaid.com", "sandbox": "https://sandbox.plaid.com"}
_lock = threading.Lock()


class MoneyError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ storage
def home() -> Path:
    d = switches.home() / "money"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def _meta() -> dict:
    try:
        return json.loads((home() / "items.json").read_text())
    except (OSError, ValueError):
        return {"items": {}, "env": "production"}


def _save_meta(m: dict) -> None:
    p = home() / "items.json"
    p.write_text(json.dumps(m, indent=1))
    os.chmod(p, 0o600)


def db() -> sqlite3.Connection:
    p = home() / "money.db"
    con = sqlite3.connect(p, timeout=10)
    con.executescript("""
      CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, item TEXT, name TEXT, mask TEXT, type TEXT, subtype TEXT,
        current REAL, available REAL, credit_limit REAL, currency TEXT, updated REAL);
      CREATE TABLE IF NOT EXISTS tx(id TEXT PRIMARY KEY, account TEXT, item TEXT, date TEXT, name TEXT, merchant TEXT,
        amount REAL, currency TEXT, category TEXT, pending INT);
      CREATE INDEX IF NOT EXISTS tx_date ON tx(date);
      CREATE TABLE IF NOT EXISTS bills(account TEXT PRIMARY KEY, statement REAL, minimum REAL, due TEXT,
        last_paid TEXT, last_paid_amount REAL, apr REAL);
      CREATE TABLE IF NOT EXISTS holdings(account TEXT, security TEXT, name TEXT, ticker TEXT, quantity REAL,
        value REAL, cost REAL, PRIMARY KEY(account, security));
      CREATE TABLE IF NOT EXISTS marks(tx TEXT PRIMARY KEY, flagged INT DEFAULT 0, note TEXT DEFAULT '',
        category TEXT DEFAULT '', updated REAL);""")
    os.chmod(p, 0o600)
    return con


# ------------------------------------------------------------------------------------------------ keys
def keys() -> tuple[str, str, str]:
    m = _meta()
    return keychain.get(SERVICE, "client_id") or "", keychain.get(SERVICE, "secret") or "", m.get("env", "production")


def set_keys(client_id: str, secret: str, env: str = "production") -> None:
    client_id, secret = client_id.strip(), secret.strip()
    if not client_id or not secret:
        raise MoneyError("Add both the client ID and the secret.")
    if env not in HOSTS:
        raise MoneyError("Unknown Plaid environment.")
    keychain.set(SERVICE, "client_id", client_id, "Yolkee: Plaid client ID")
    keychain.set(SERVICE, "secret", secret, "Yolkee: Plaid secret")
    m = _meta()
    m["env"] = env
    _save_meta(m)


def ready() -> bool:
    cid, sec, _ = keys()
    return bool(cid and sec)


# ------------------------------------------------------------------------------------------------ Plaid API
def call(path: str, body: dict) -> dict:
    import urllib.error
    import urllib.request
    cid, sec, env = keys()
    if not (cid and sec):
        raise MoneyError("Add your Plaid keys first.")
    data = json.dumps({"client_id": cid, "secret": sec, **body}).encode()
    req = urllib.request.Request(HOSTS[env] + path, data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())
        except Exception:
            err = {}
        code = err.get("error_code", "")
        msg = err.get("display_message") or err.get("error_message") or f"Plaid error {e.code}"
        if code in ("PRODUCTS_NOT_SUPPORTED", "NO_LIABILITY_ACCOUNTS", "NO_INVESTMENT_ACCOUNTS", "PRODUCT_NOT_READY"):
            raise MoneyError("skip:" + code)
        if code == "ITEM_LOGIN_REQUIRED":
            raise MoneyError("relink:" + msg)
        raise MoneyError(msg)
    except urllib.error.URLError as e:
        raise MoneyError(f"Couldn't reach Plaid: {e.reason}")


def link_token(redirect_uri: str = "") -> str:
    body = {"user": {"client_user_id": "yolkee-owner"}, "client_name": "Yolkee", "language": "en",
            "country_codes": ["US"], "products": ["transactions"],
            "optional_products": ["liabilities", "investments"],
            "transactions": {"days_requested": 730}}   # two years of history (the most banks share), not Plaid's 90 days
    if redirect_uri:
        body["redirect_uri"] = redirect_uri
    return call("/link/token/create", body)["link_token"]


def connect(public_token: str, institution: str = "") -> dict:
    r = call("/item/public_token/exchange", {"public_token": public_token})
    item, token = r["item_id"], r["access_token"]
    keychain.set(SERVICE, "item:" + item, token, f"Yolkee: bank {institution or item}")
    m = _meta()
    old = [k for k, v in m["items"].items() if institution and (v.get("institution") or "").lower() == institution.lower()]
    m["items"][item] = {"institution": institution[:80], "added": time.time(), "cursor": "", "status": "ok", "days": 730}
    _save_meta(m)
    for k in old:                                      # the same bank again (now with 2 years): the old link goes, no doubles
        disconnect(k)
    return {"item": item, "institution": institution}


def disconnect(item: str) -> None:
    token = keychain.get(SERVICE, "item:" + item)
    if token:
        try:
            call("/item/remove", {"access_token": token})
        except MoneyError:
            pass
        keychain.delete(SERVICE, "item:" + item)
    m = _meta()
    m["items"].pop(item, None)
    _save_meta(m)
    con = db()
    with con:
        ids = [r[0] for r in con.execute("SELECT id FROM accounts WHERE item=?", (item,))]
        con.execute("DELETE FROM accounts WHERE item=?", (item,))
        con.execute("DELETE FROM tx WHERE item=?", (item,))
        for a in ids:
            con.execute("DELETE FROM bills WHERE account=?", (a,))
            con.execute("DELETE FROM holdings WHERE account=?", (a,))
    con.close()


# ------------------------------------------------------------------------------------------------ sync
def _store_accounts(con, item: str, accounts: list[dict]) -> None:
    for a in accounts:
        b = a.get("balances") or {}
        con.execute("INSERT OR REPLACE INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (a["account_id"], item, (a.get("official_name") or a.get("name") or "")[:80], a.get("mask") or "",
                     a.get("type") or "", a.get("subtype") or "", b.get("current"), b.get("available"), b.get("limit"),
                     b.get("iso_currency_code") or "USD", time.time()))


def _category(t: dict) -> str:
    pfc = t.get("personal_finance_category") or {}
    detail = str(pfc.get("detailed") or "")
    if detail == "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT":       # paying a card: the purchases are already counted
        return "Credit Card Payment"
    if detail.startswith("LOAN_PAYMENTS_") and detail != "LOAN_PAYMENTS_OTHER_PAYMENT":
        return "Loans"                                       # car, mortgage, student, personal: real money going out
    c = pfc.get("primary") or (t.get("category") or [""])[0] or "OTHER"
    return c.replace("_", " ").title()


def sync_item(item: str) -> None:
    token = keychain.get(SERVICE, "item:" + item)
    if not token:
        return
    m = _meta()
    info = m["items"].get(item, {})
    con = db()
    try:
        with con:
            _store_accounts(con, item, call("/accounts/get", {"access_token": token})["accounts"])
            cursor, more = info.get("cursor", ""), True
            while more:
                r = call("/transactions/sync", {"access_token": token, "cursor": cursor, "count": 500} if cursor
                         else {"access_token": token, "count": 500})
                for t in r.get("added", []) + r.get("modified", []):
                    con.execute("INSERT OR REPLACE INTO tx VALUES (?,?,?,?,?,?,?,?,?,?)",
                                (t["transaction_id"], t["account_id"], item, t.get("date") or "", (t.get("name") or "")[:120],
                                 (t.get("merchant_name") or "")[:80], float(t.get("amount") or 0),
                                 t.get("iso_currency_code") or "USD", _category(t), int(bool(t.get("pending")))))
                for t in r.get("removed", []):
                    con.execute("DELETE FROM tx WHERE id=?", (t.get("transaction_id"),))
                cursor, more = r.get("next_cursor", cursor), bool(r.get("has_more"))
            info["cursor"] = cursor
            try:
                lib = call("/liabilities/get", {"access_token": token}).get("liabilities") or {}
                for c in lib.get("credit") or []:
                    aprs = c.get("aprs") or [{}]
                    con.execute("INSERT OR REPLACE INTO bills VALUES (?,?,?,?,?,?,?)",
                                (c.get("account_id"), c.get("last_statement_balance"), c.get("minimum_payment_amount"),
                                 c.get("next_payment_due_date") or "", c.get("last_payment_date") or "",
                                 c.get("last_payment_amount"), aprs[0].get("apr_percentage")))
            except MoneyError as e:
                if not str(e).startswith("skip:"):
                    raise
            try:
                inv = call("/investments/holdings/get", {"access_token": token})
                sec = {s["security_id"]: s for s in inv.get("securities", [])}
                for h in inv.get("holdings", []):
                    s = sec.get(h.get("security_id"), {})
                    con.execute("INSERT OR REPLACE INTO holdings VALUES (?,?,?,?,?,?,?)",
                                (h.get("account_id"), h.get("security_id"), (s.get("name") or "")[:80], s.get("ticker_symbol") or "",
                                 h.get("quantity"), h.get("institution_value"), h.get("cost_basis")))
            except MoneyError as e:
                if not str(e).startswith("skip:"):
                    raise
        info["status"], info["synced"] = "ok", time.time()
    except MoneyError as e:
        info["status"] = "relink" if str(e).startswith("relink:") else "error"
        info["error"] = str(e).split(":", 1)[-1][:200]
    finally:
        con.close()
        m = _meta()
        if item in m["items"]:
            m["items"][item].update(info)
            _save_meta(m)


def sync() -> None:
    with _lock:
        for item in list(_meta()["items"]):
            sync_item(item)
        _apply_categories()


def _apply_categories() -> None:
    """Categories you changed yourself win over the bank's, even after a new sync."""
    con = db()
    try:
        con.execute("UPDATE tx SET category = (SELECT category FROM marks WHERE marks.tx = tx.id) "
                    "WHERE id IN (SELECT tx FROM marks WHERE category != '')")
        con.commit()
    finally:
        con.close()


# ------------------------------------------------------------------------------------------------ reading
def overview() -> dict:
    con = db()
    try:
        con.row_factory = sqlite3.Row
        accts = [dict(r) for r in con.execute("SELECT * FROM accounts ORDER BY type, name")]
        bills = {r["account"]: dict(r) for r in con.execute("SELECT * FROM bills")}
        month = date.today().replace(day=1).isoformat()
        sp = spending(month, "9999-12-31", con)
        spend = [{"category": c, "total": t} for c, t in sorted(sp["categories"].items(), key=lambda x: -x[1])]
        recent = [dict(r) for r in con.execute(
            "SELECT t.date, COALESCE(NULLIF(t.merchant,''), t.name) name, t.amount, t.category, t.pending, a.name account "
            "FROM tx t LEFT JOIN accounts a ON a.id=t.account ORDER BY t.date DESC, t.rowid DESC LIMIT 25")]
        holdings = [dict(r) for r in con.execute(
            "SELECT h.name, h.ticker, h.quantity, h.value, h.cost, a.name account FROM holdings h "
            "LEFT JOIN accounts a ON a.id=h.account ORDER BY h.value DESC LIMIT 30")]
    finally:
        con.close()
    for a in accts:
        b = bills.get(a["id"])
        if b:
            a["bill"] = b
    upcoming = sorted(
        [{**a["bill"], "account": a["name"], "mask": a["mask"]} for a in accts if a.get("bill") and a["bill"].get("due")],
        key=lambda b: b["due"])
    cash = sum(a["current"] or 0 for a in accts if a["type"] == "depository")
    owed = sum(a["current"] or 0 for a in accts if a["type"] in ("credit", "loan"))
    invest = sum(a["current"] or 0 for a in accts if a["type"] == "investment")
    m = _meta()
    con0 = db()
    first = dict(con0.execute("SELECT item, MIN(date) FROM tx GROUP BY item").fetchall())
    con0.close()
    banks = [{"item": k, "institution": v.get("institution") or "Bank", "status": v.get("status", "ok"),
              "error": v.get("error", ""), "synced": v.get("synced", 0), "since": first.get(k, ""),
              "short": v.get("days", 90) < 730} for k, v in m["items"].items()]   # linked before we asked for 2 years
    try:
        open_flags = flags("new")
    except Exception:
        open_flags = []
    return {"ready": ready(), "env": m.get("env", "production"), "banks": banks, "accounts": accts, "flags": open_flags,
            "totals": {"cash": round(cash, 2), "owed": round(owed, 2), "invest": round(invest, 2)},
            "month_spend": spend, "month_total": sp["total"],
            "recent": recent, "upcoming": upcoming, "holdings": holdings}


def transactions(query: str = "", days: int = 30, category: str = "", limit: int = 50) -> list[dict]:
    con = db()
    try:
        con.row_factory = sqlite3.Row
        since = (date.today() - timedelta(days=max(1, min(days, 730)))).isoformat()
        sql = ("SELECT t.date, COALESCE(NULLIF(t.merchant,''), t.name) name, t.amount, t.category, t.pending, "
               "a.name account FROM tx t LEFT JOIN accounts a ON a.id=t.account WHERE t.date >= ?")
        args: list = [since]
        if query:
            sql += " AND (t.name LIKE ? OR t.merchant LIKE ?)"
            args += [f"%{query}%", f"%{query}%"]
        if category:
            sql += " AND t.category LIKE ?"
            args.append(f"%{category}%")
        sql += " ORDER BY t.date DESC LIMIT ?"
        args.append(max(1, min(limit, 200)))
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def due_soon(days: int = 3) -> list[dict]:
    """Card bills due within `days` that don't look paid since the last statement."""
    out = []
    today = date.today()
    for b in overview()["upcoming"]:
        try:
            due = date.fromisoformat(b["due"])
        except ValueError:
            continue
        paid_recently = b.get("last_paid") and b["last_paid"] >= (due - timedelta(days=25)).isoformat()
        if 0 <= (due - today).days <= days and not paid_recently and (b.get("minimum") or 0) > 0:
            out.append(b)
    return out


def ai_summary() -> str:
    o = overview()
    if not o["accounts"]:
        return "No bank accounts connected yet. The user can connect them in the Money tab."
    lines = [f"Cash ${o['totals']['cash']:,.2f} · card/loan balances ${o['totals']['owed']:,.2f} · "
             f"investments ${o['totals']['invest']:,.2f}"]
    for a in o["accounts"]:
        lines.append(f"- {a['name']} ({a['subtype'] or a['type']} ••{a['mask']}): current {a['current']}, available {a['available']}")
    for b in o["upcoming"]:
        lines.append(f"- Bill: {b['account']} ••{b['mask']} due {b['due']}, minimum {b.get('minimum')}, statement {b.get('statement')}")
    lines.append(f"Spent this month ${o['month_total']:,.2f}: " + ", ".join(f"{s['category']} ${s['total']:,.0f}" for s in o["month_spend"][:8]))
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------ what counts as spending
# One definition, used everywhere (the Money page, Home, briefs, reports, unusual charges, subscriptions, the AI):
#   counted      purchases, bills, fees, loan payments (car, mortgage, student) — money that left you
#   netted       refunds and returns: taken off their category, so a returned $80 jacket isn't $80 spent
#   not counted  paying a card you've linked (each purchase on it is already counted), money moved between your own
#                accounts, income, and anything inside an investment or loan account
#   once         a pending charge that also shows as posted counts once
import re as _re

LOAN_SURE = _re.compile(r"auto ?loan|car ?loan|auto ?financ|mortgage|student|home ?loan|lending|navient|sallie|"
                        r"nelnet|mohela|aidvantage|edfinancial", _re.I)
CARD_SURE = _re.compile(r"credit ?c(ar)?d|\bcrd\b|card|\bamex\b|american express|discover|capital ?one|\bciti|"
                        r"\bbilt\b", _re.I)
LOAN_MAYBE = _re.compile(r"\bloan\b|\bauto\b(?! ?pay)|\bcar\b|toyota|honda|ford credit|\bally\b|santander|carmax|"
                         r"\bsofi\b|upstart|lendingclub|\bpymt\b.*\bln\b", _re.I)
TRANSFER = ("Transfer In", "Transfer Out")
NOT_SPENT = ("Income",) + TRANSFER + ("Credit Card Payment",)


def _accounts(con) -> dict:
    try:
        return {r[0]: (r[1] or "", r[2] or "") for r in con.execute("SELECT id, type, name FROM accounts")}
    except sqlite3.Error:
        return {}


def kind(row: dict, accounts: dict, has_cards: bool | None = None) -> str:
    """spend, refund, card_payment, transfer, income or skip, for one transaction (amount > 0 is money out)."""
    if has_cards is None:
        has_cards = any(t == "credit" for t, _ in accounts.values())
    typ = accounts.get(row.get("account"), ("", ""))[0]
    cat, amt = row.get("category") or "", float(row.get("amount") or 0)
    name = f"{row.get('name') or ''} {row.get('merchant') or ''}"
    if typ in ("investment", "loan", "brokerage"):
        return "skip"                                       # the payment from checking is what counts, not its echo
    if cat == "Income":
        return "income"
    if cat == "Credit Card Payment":
        return "card_payment"
    if typ == "credit" and amt < 0 and (cat in TRANSFER or cat == "Loan Payments" or _re.search(r"payment|autopay|thank", name, _re.I)):
        return "card_payment"                               # the card's side of a payment you made
    if cat in TRANSFER:
        return "spend" if typ == "credit" and amt > 0 else "transfer"   # a card can't move money; it paid someone
    if cat == "Loan Payments":                              # Plaid puts card payments and real loans together
        if amt < 0:
            return "transfer"
        if LOAN_SURE.search(name):
            return "loan"
        if CARD_SURE.search(name):
            return "card_payment"
        if LOAN_MAYBE.search(name):
            return "loan"
        return "card_payment" if has_cards else "loan"     # "AUTOPAY 1234": a card, if you've linked one
    return "spend" if amt > 0 else "refund"


def _rows(con, start: str = "", end: str = "") -> list[dict]:
    """Every transaction in [start, end), each with its kind and the category it counts under."""
    accounts = _accounts(con)
    has_cards = any(t == "credit" for t, _ in accounts.values())
    q, args = "SELECT id, account, date, name, merchant, amount, category, pending FROM tx WHERE 1=1", []
    if start:                                              # a few days either side: a charge pending on the 30th and
        q, args = q + " AND date >= ?", args + [_plus(start, -6)]    # posted on the 1st still counts once
    if end:
        q, args = q + " AND date < ?", args + [_plus(end, 6)]
    cols = ("id", "account", "date", "name", "merchant", "amount", "category", "pending")
    rows = [dict(zip(cols, r)) for r in con.execute(q + " ORDER BY date", args) if _day(r[2])]
    posted: dict = {}
    for r in rows:
        if not r["pending"]:
            posted.setdefault((r["account"], round(r["amount"], 2)), []).append(r)
    out = []
    for r in rows:
        if r["pending"]:                                    # the same charge, already posted: once
            twin = [p for p in posted.get((r["account"], round(r["amount"], 2)), [])
                    if abs((_day(p["date"]) - _day(r["date"])).days) <= 5 and _first_word(p) == _first_word(r)]
            if twin:
                continue
        if (start and r["date"] < start) or (end and r["date"] >= end):
            continue
        k = kind(r, accounts, has_cards)
        r["kind"] = "spend" if k == "loan" else k
        r["category"] = "Loans" if k == "loan" else (r["category"] or "Other")
        r["what"] = r["merchant"] or r["name"] or "Purchase"
        out.append(r)
    return out


def _day(v) -> date | None:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def _plus(d: str, n: int) -> str:
    x = _day(d)
    try:
        return (x + timedelta(days=n)).isoformat() if x else d
    except OverflowError:                                  # "9999-12-31": open-ended
        return d


def _first_word(r: dict) -> str:
    w = _re.findall(r"[a-z]{3,}", (r.get("merchant") or r.get("name") or "").lower())
    return w[0] if w else ""


def counted(con, start: str = "", end: str = "") -> list[dict]:
    """What counts toward spending: purchases (amount > 0) and refunds (amount < 0, taken off)."""
    return [r for r in _rows(con, start, end) if r["kind"] in ("spend", "refund")]


def purchases(con, start: str = "", end: str = "") -> list[dict]:
    """Purchases only, no refunds: for unusual charges and subscriptions."""
    return [r for r in _rows(con, start, end) if r["kind"] == "spend"]


def spending(start: str, end: str, con=None) -> dict:
    """The one answer to "how much did I spend": total, by category, and what was left out and why."""
    own = con is None
    con = con or db()
    try:
        rows = _rows(con, start, end)
    finally:
        if own:
            con.close()
    cats: dict[str, float] = {}
    left = {"card_payments": 0.0, "transfers": 0.0, "income": 0.0}
    gross = 0.0
    for r in rows:
        if r["kind"] in ("spend", "refund"):
            cats[r["category"]] = cats.get(r["category"], 0) + r["amount"]
            gross += max(0.0, r["amount"])
        elif r["kind"] == "card_payment" and r["amount"] > 0:
            left["card_payments"] += r["amount"]
        elif r["kind"] == "transfer" and r["amount"] > 0:
            left["transfers"] += r["amount"]
        elif r["kind"] == "income":
            left["income"] -= r["amount"]
    cats = {c: round(t, 2) for c, t in cats.items() if round(t, 2) > 0}   # a refund only takes off what was spent there
    total = round(sum(cats.values()), 2)
    return {"total": total, "categories": cats, "refunds": round(gross - total, 2),
            "left_out": {k: round(v, 2) for k, v in left.items()}}


def _month_bounds(month: str) -> tuple[str, str]:
    y, m = int(month[:4]), int(month[5:7])
    start = date(y, m, 1)
    end = date(y + (m == 12), m % 12 + 1, 1)
    return start.isoformat(), end.isoformat()


def _shift(month: str, n: int) -> str:
    y, m = int(month[:4]), int(month[5:7]) - 1 + n
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def month_report(month: str = "") -> dict:
    """One month, broken down: by category (vs last month and the 3-month average), top merchants, each day,
    the last six months' totals, and what wasn't counted and why."""
    month = month if _re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(month or "")) else date.today().strftime("%Y-%m")
    con = db()
    try:
        all_rows = counted(con)
    finally:
        con.close()
    first = min((r["date"] for r in all_rows if r["kind"] == "spend"), default="")[:7]   # nothing before your bank's data
    if first and month < first:
        month = first

    def has(m: str) -> bool:
        return not first or m >= first

    def in_month(m: str) -> list[dict]:
        return [r for r in all_rows if r["date"][:7] == m]

    def cats(m: str) -> dict:
        out: dict[str, float] = {}
        for r in in_month(m):
            out[r["category"]] = out.get(r["category"], 0) + r["amount"]
        return {c: t for c, t in out.items() if round(t, 2) > 0}
    now, prev = cats(month), cats(_shift(month, -1))
    avg3: dict[str, float] = {}
    back = [_shift(month, -k) for k in (1, 2, 3) if has(_shift(month, -k))]
    for m in back:
        for c, t in cats(m).items():
            avg3[c] = avg3.get(c, 0) + t / len(back)
    places: dict[str, list] = {}
    days: dict[str, float] = {}
    for r in in_month(month):
        p = places.setdefault(r["what"], [0.0, 0])
        p[0] += r["amount"]
        p[1] += r["kind"] == "spend"
        days[r["date"]] = days.get(r["date"], 0) + r["amount"]
    merchants = sorted(({"name": n, "total": round(t, 2), "count": c} for n, (t, c) in places.items() if round(t, 2) > 0),
                       key=lambda x: -x["total"])[:10]
    daily = {d: round(t, 2) for d, t in days.items() if round(t, 2) > 0}
    history = [{"month": m, "total": round(sum(cats(m).values()), 2)}
               for m in (_shift(month, -k) for k in range(5, -1, -1)) if has(m)]
    a, b = _month_bounds(month)
    sp = spending(a, b)
    had_prev = has(_shift(month, -1))
    categories = sorted(({"category": c, "total": round(t, 2), "prev": round(prev.get(c, 0), 2) if had_prev else None,
                          "avg3": round(avg3.get(c, 0), 2)} for c, t in now.items()), key=lambda x: -x["total"])
    return {"month": month, "total": round(sum(now.values()), 2), "prev_total": round(sum(prev.values()), 2) if had_prev else None,
            "first": first, "budget": budget(), "categories": categories, "merchants": merchants, "daily": daily,
            "history": history, "refunds": sp["refunds"], "left_out": sp["left_out"]}


# ------------------------------------------------------------------------------------------------ unusual charges
def _flags_table(con) -> None:
    con.execute("CREATE TABLE IF NOT EXISTS flags(tx TEXT PRIMARY KEY, reason TEXT, status TEXT, created REAL)")


def find_unusual(days: int = 10) -> list[dict]:
    """Recent charges that don't look like you: much bigger than usual at that place, a big first-time charge,
    the same charge twice, or a subscription that went up. New ones are saved for you to confirm."""
    import statistics
    con = db()
    try:
        _flags_table(con)
        seen = {r[0] for r in con.execute("SELECT tx FROM flags")}
        since = (date.today() - timedelta(days=days)).isoformat()
        names = {r[0]: (r[1], r[2]) for r in con.execute("SELECT id, name, mask FROM accounts")}
        bought = purchases(con, (date.today() - timedelta(days=120)).isoformat())
        recent = [(r["id"], r["date"], r["what"], r["amount"], *names.get(r["account"], ("", "")))
                  for r in bought if r["date"] >= since and not r["pending"]]
        all_amounts = [r["amount"] for r in bought]
        big = sorted(all_amounts)[int(len(all_amounts) * 0.95)] if len(all_amounts) >= 20 else 300.0
        out = []
        for tid, d, m, amt, acct, mask in recent:
            if tid in seen:
                continue
            hist = [r[0] for r in con.execute(
                "SELECT amount FROM tx WHERE (merchant = ? OR name = ?) AND date < ? AND amount > 0 AND pending = 0 "
                "ORDER BY date DESC LIMIT 24",
                (m, m, d))]
            reason = ""
            if hist and len(hist) >= 3:
                med = statistics.median(hist)
                if amt > max(3 * med, med + 50):
                    reason = f"About {amt / med:.0f}× what you usually spend here"
                if not reason and len(set(round(h, 2) for h in hist[:3])) == 1 and amt > hist[0] * 1.1 and amt - hist[0] >= 2:
                    reason = f"Went up from ${hist[0]:,.2f}"
            elif not hist and amt >= max(75.0, big):
                reason = "First charge from here, and larger than usual"
            dup = con.execute(
                "SELECT COUNT(*) FROM tx WHERE id != ? AND (merchant = ? OR name = ?) AND amount = ? AND pending = 0 AND "
                "ABS(julianday(date) - julianday(?)) <= 1 AND rowid < (SELECT rowid FROM tx WHERE id = ?)",
                (tid, m, m, amt, d, tid)).fetchone()[0]                    # only the second one of a pair
            if not reason and dup and amt >= 10:
                reason = "Same amount charged twice"
            if reason:
                con.execute("INSERT OR IGNORE INTO flags VALUES (?,?,?,?)", (tid, reason, "new", time.time()))
                out.append({"tx": tid, "date": d, "merchant": m, "amount": amt, "account": acct or "", "mask": mask or "",
                            "reason": reason})
        con.commit()
        return out
    finally:
        con.close()


def flags(status: str = "new") -> list[dict]:
    con = db()
    try:
        _flags_table(con)
        return [{"tx": t, "reason": r, "date": d, "merchant": m, "amount": a, "account": n or "", "mask": k or ""}
                for t, r, d, m, a, n, k in con.execute(
                    "SELECT f.tx, f.reason, x.date, COALESCE(NULLIF(x.merchant,''), x.name), x.amount, a.name, a.mask "
                    "FROM flags f JOIN tx x ON x.id = f.tx LEFT JOIN accounts a ON a.id = x.account "
                    "WHERE f.status = ? ORDER BY x.date DESC", (status,))]
    finally:
        con.close()


def resolve_flag(tx: str, status: str) -> None:
    if status not in ("ok", "not_me"):
        raise MoneyError("Unknown answer.")
    con = db()
    try:
        _flags_table(con)
        con.execute("UPDATE flags SET status = ? WHERE tx = ?", (status, tx))
        con.commit()
    finally:
        con.close()



# ------------------------------------------------------------------------------------------------ managing your spending
def list_tx(month: str = "", query: str = "", category: str = "", flagged: bool = False, offset: int = 0,
            limit: int = 100) -> dict:
    """Transactions, newest first: one month, or a search across everything; with your flags and notes."""
    con = db()
    try:
        con.row_factory = sqlite3.Row
        sql = ("SELECT t.id, t.date, COALESCE(NULLIF(t.merchant,''), t.name) name, t.name raw, t.amount, t.category, "
               "t.pending, a.name account, a.mask, COALESCE(k.flagged,0) flagged, COALESCE(k.note,'') note "
               "FROM tx t LEFT JOIN accounts a ON a.id=t.account LEFT JOIN marks k ON k.tx=t.id WHERE 1=1")
        args: list = []
        if query:
            q = f"%{query.strip()}%"
            sql += " AND (t.name LIKE ? OR t.merchant LIKE ? OR t.category LIKE ? OR k.note LIKE ? OR CAST(t.amount AS TEXT) LIKE ?)"
            args += [q, q, q, q, f"{query.strip().lstrip('$')}%"]
        elif month and len(month) == 7:
            a, b = _month_bounds(month)
            sql += " AND t.date >= ? AND t.date < ?"
            args += [a, b]
        if category:
            sql += " AND t.category = ?"
            args.append(category)
        if flagged:
            sql += " AND k.flagged = 1"
        total = con.execute(f"SELECT COUNT(*) FROM ({sql})", args).fetchone()[0]
        sql += " ORDER BY t.date DESC, t.rowid DESC LIMIT ? OFFSET ?"
        rows = [dict(r) for r in con.execute(sql, [*args, max(1, min(limit, 300)), max(0, offset)])]
        cats = [c for (c,) in con.execute("SELECT DISTINCT category FROM tx WHERE category != '' ORDER BY category")]
    finally:
        con.close()
    return {"items": rows, "total": total, "categories": cats}


def mark(tx: str, flagged: bool | None = None, note: str | None = None, category: str | None = None) -> dict:
    con = db()
    try:
        if not con.execute("SELECT 1 FROM tx WHERE id = ?", (tx,)).fetchone():
            raise MoneyError("That transaction isn't here anymore.")
        con.execute("INSERT OR IGNORE INTO marks(tx, updated) VALUES (?, ?)", (tx, time.time()))
        if flagged is not None:
            con.execute("UPDATE marks SET flagged = ?, updated = ? WHERE tx = ?", (int(bool(flagged)), time.time(), tx))
        if note is not None:
            con.execute("UPDATE marks SET note = ?, updated = ? WHERE tx = ?", (str(note).strip()[:500], time.time(), tx))
        if category is not None and str(category).strip():
            c = str(category).strip()[:40]
            con.execute("UPDATE marks SET category = ?, updated = ? WHERE tx = ?", (c, time.time(), tx))
            con.execute("UPDATE tx SET category = ? WHERE id = ?", (c, tx))
        con.commit()
        r = con.execute("SELECT flagged, note, category FROM marks WHERE tx = ?", (tx,)).fetchone()
    finally:
        con.close()
    return {"flagged": bool(r[0]), "note": r[1], "category": r[2]}


def new_charges(days: int = 0) -> list[dict]:
    """Purchases that posted today, newest first, for Home; once you're done with one it stays off."""
    con = db()
    try:
        con.execute("CREATE TABLE IF NOT EXISTS seen_home(tx TEXT PRIMARY KEY, at REAL)")
        done = {r[0] for r in con.execute("SELECT tx FROM seen_home")}
        names = {r[0]: (r[1] or "", r[2] or "") for r in con.execute("SELECT id, name, mask FROM accounts")}
        rows = [r for r in purchases(con, (date.today() - timedelta(days=days)).isoformat())
                if not r["pending"] and r["id"] not in done]
    finally:
        con.close()
    return [{"id": r["id"], "date": r["date"], "name": r["what"], "amount": round(r["amount"], 2), "category": r["category"],
             "account": names.get(r["account"], ("", ""))[0], "mask": names.get(r["account"], ("", ""))[1]}
            for r in sorted(rows, key=lambda r: r["date"], reverse=True)]


def charge_done(tx: str) -> None:
    con = db()
    try:
        con.execute("CREATE TABLE IF NOT EXISTS seen_home(tx TEXT PRIMARY KEY, at REAL)")
        con.execute("INSERT OR IGNORE INTO seen_home VALUES (?, ?)", (tx, time.time()))
        con.commit()
    finally:
        con.close()


def subscriptions() -> list[dict]:
    """Charges that come back every month at about the same amount: streaming, phone, gym, apps."""
    import statistics
    con = db()
    try:
        since = (date.today() - timedelta(days=130)).isoformat()
        rows = [(r["what"], r["date"], r["amount"]) for r in purchases(con, since) if not r["pending"]]
    finally:
        con.close()
    by: dict[str, list] = {}
    for m, d, a in rows:
        by.setdefault(m, []).append((d, a))
    out = []
    for m, xs in by.items():
        months = {d[:7] for d, _ in xs}
        if len(months) < 3 or len(xs) > len(months) + 1:         # once a month, not a coffee shop
            continue
        amts = [a for _, a in xs]
        med = statistics.median(amts)
        if med < 1 or any(abs(a - med) > max(2.0, med * 0.2) for a in amts[-3:]):
            continue
        last = max(d for d, _ in xs)
        nxt = (date.fromisoformat(last) + timedelta(days=30)).isoformat()
        out.append({"name": m, "amount": round(amts[-1], 2), "last": last, "next": nxt, "months": len(months),
                    "active": last >= (date.today() - timedelta(days=40)).isoformat()})
    out.sort(key=lambda x: (not x["active"], -x["amount"]))
    return out


def budget() -> float:
    return float(_meta().get("budget") or 0)


def set_budget(amount: float) -> None:
    m = _meta()
    m["budget"] = max(0.0, round(float(amount), 2))
    _save_meta(m)
