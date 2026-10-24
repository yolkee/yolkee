"""Money through Plaid: keys and bank tokens in the Keychain, read-only sync, overview, bills, transactions."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import money  # noqa: E402


class FakeKeychain:
    def __init__(self):
        self.d = {}

    def set(self, s, a, v, label=""):
        self.d[(s, a)] = v

    def get(self, s, a):
        return self.d.get((s, a), "")

    def delete(self, s, a):
        self.d.pop((s, a), None)


def test_connect_sync_overview(monkeypatch):
    kc = FakeKeychain()
    monkeypatch.setattr(money, "keychain", kc)
    due = (date.today() + timedelta(days=2)).isoformat()
    calls = []

    def fake_call(path, body):
        calls.append(path)
        assert path != "/transfer/create"                      # read-only: nothing that moves money
        if path == "/link/token/create":
            assert body["products"] == ["transactions"]
            return {"link_token": "link-123"}
        if path == "/item/public_token/exchange":
            return {"item_id": "item-1", "access_token": "access-secret"}
        if path == "/accounts/get":
            return {"accounts": [
                {"account_id": "chk", "name": "Checking", "mask": "1234", "type": "depository", "subtype": "checking",
                 "balances": {"current": 2500.5, "available": 2400, "iso_currency_code": "USD"}},
                {"account_id": "cc", "name": "Sapphire", "mask": "9876", "type": "credit", "subtype": "credit card",
                 "balances": {"current": 812.25, "limit": 10000}}]}
        if path == "/transactions/sync":
            return {"added": [
                {"transaction_id": "t1", "account_id": "cc", "date": date.today().isoformat(), "name": "STARBUCKS 123",
                 "merchant_name": "Starbucks", "amount": 6.45, "personal_finance_category": {"primary": "FOOD_AND_DRINK"}},
                {"transaction_id": "t2", "account_id": "chk", "date": date.today().isoformat(), "name": "ACME PAYROLL",
                 "amount": -3000, "personal_finance_category": {"primary": "INCOME"}}],
                "modified": [], "removed": [], "next_cursor": "c1", "has_more": False}
        if path == "/liabilities/get":
            return {"liabilities": {"credit": [{"account_id": "cc", "last_statement_balance": 700, "minimum_payment_amount": 35,
                                                "next_payment_due_date": due, "last_payment_date": "2020-01-01"}]}}
        if path == "/investments/holdings/get":
            raise money.MoneyError("skip:NO_INVESTMENT_ACCOUNTS")
        if path == "/item/remove":
            return {}
        raise AssertionError(path)
    monkeypatch.setattr(money, "call", fake_call)
    assert not money.ready()
    money.set_keys("cid", "sec")
    assert money.ready() and kc.get(money.SERVICE, "secret") == "sec"
    assert money.link_token() == "link-123"
    r = money.connect("public-xyz", "Chase")
    assert kc.get(money.SERVICE, "item:item-1") == "access-secret"     # token in the Keychain, not in files
    assert "access-secret" not in (money.home() / "items.json").read_text()
    money.sync_item(r["item"])
    o = money.overview()
    assert o["totals"]["cash"] == 2500.5 and o["totals"]["owed"] == 812.25
    assert o["month_spend"] == [{"category": "Food And Drink", "total": 6.45}]          # income isn't spending
    assert o["upcoming"][0]["minimum"] == 35 and money.due_soon(3)[0]["account"] == "Sapphire"
    assert [t["name"] for t in money.transactions("starbucks")] == ["Starbucks"]
    assert "Sapphire" in money.ai_summary()
    money.disconnect("item-1")
    assert money.overview()["accounts"] == [] and not kc.get(money.SERVICE, "item:item-1")


def _tx(con, tid, d, merchant, amount, cat="Food And Drink", acct="cc"):
    con.execute("INSERT INTO tx VALUES (?,?,?,?,?,?,?,?,?,?)", (tid, acct, "item-1", d, merchant, merchant, amount, "USD", cat, 0))


def test_month_report_and_unusual(monkeypatch):
    monkeypatch.setattr(money, "keychain", FakeKeychain())
    today = date.today()
    con = money.db()
    con.execute("INSERT INTO accounts VALUES ('cc','item-1','Sapphire','9876','credit','credit card',0,0,0,'USD',0)")
    for k in range(1, 7):                                          # a coffee habit, about $6 a visit
        _tx(con, f"c{k}", (today - timedelta(days=10 + k * 5)).isoformat(), "Starbucks", 6.0 + k * 0.1)
    for k in range(1, 4):                                          # a $9.99 subscription, monthly
        _tx(con, f"s{k}", (today - timedelta(days=30 * k + 5)).isoformat(), "Spotify", 9.99, "Entertainment")
    _tx(con, "big", today.isoformat(), "Starbucks", 86.45)                    # way more than usual
    _tx(con, "up", today.isoformat(), "Spotify", 11.99, "Entertainment")       # price went up
    _tx(con, "d1", today.isoformat(), "Amazon", 42.0, "Shopping")
    _tx(con, "d2", today.isoformat(), "Amazon", 42.0, "Shopping")               # same charge twice
    _tx(con, "pay", today.isoformat(), "ACME", -3000, "Income")                  # income isn't spending
    con.commit()
    con.close()
    r = money.month_report()
    assert r["month"] == today.strftime("%Y-%m") and 1 < len(r["history"]) < 6
    assert r["history"][0]["month"] == r["first"]                    # no empty months before your bank's data starts
    old = money.month_report("2001-01")
    assert old["month"] == r["first"] and old["prev_total"] is None   # nothing before the first month: no "vs last month"
    cats = {c["category"]: c for c in r["categories"]}
    assert "Income" not in cats and cats["Shopping"]["total"] == 84.0
    assert r["merchants"][0]["name"] == "Starbucks"
    found = {f["tx"]: f["reason"] for f in money.find_unusual()}
    assert "×" in found["big"] and found["up"].startswith("Went up") and "twice" in found["d2"] and "d1" not in found
    assert money.find_unusual() == []                              # asked once, not again
    money.resolve_flag("big", "ok")
    assert "big" not in [f["tx"] for f in money.flags("new")]


def _seed(con, rows):
    for r in rows:
        con.execute("INSERT INTO tx VALUES (?,?,?,?,?,?,?,?,?,?)", r)
    con.commit()


def test_new_charges_for_home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    today = date.today()
    con = money.db()
    con.execute("INSERT INTO accounts VALUES ('cc','item-1','Sapphire','9876','credit','credit card',0,0,0,'USD',0)")
    _tx(con, "now", today.isoformat(), "Blue Bottle", 5.5)
    _tx(con, "old", (today - timedelta(days=20)).isoformat(), "Blue Bottle", 5.5)          # long ago: not news
    _tx(con, "yday", (today - timedelta(days=1)).isoformat(), "Sweetgreen", 14.0)          # yesterday: not today's news either
    _tx(con, "back", today.isoformat(), "Target", -20.0, "Shopping")                          # a refund isn't a charge
    _tx(con, "pay", today.isoformat(), "ACME", -3000, "Income")
    con.execute("INSERT INTO tx VALUES (?,?,?,?,?,?,?,?,?,?)", ("pend", "cc", "item-1", today.isoformat(), "Uber", "Uber", 12.0,
                                                                  "USD", "Travel", 1))         # not posted yet
    con.commit()
    con.close()
    new = money.new_charges()
    assert [c["id"] for c in new] == ["now"] and new[0]["account"] == "Sapphire" and new[0]["mask"] == "9876"
    money.charge_done("now")
    assert money.new_charges() == []                                  # done: it leaves Home


def test_list_search_mark_category_subscriptions_budget(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    con = money.db()
    today = date.today()
    rows = []
    for k in range(4):                                     # Netflix every month, Starbucks often
        d = (today.replace(day=1) - timedelta(days=30 * k)).replace(day=5).isoformat()
        rows.append((f"n{k}", "a1", "i1", d, "NETFLIX.COM", "Netflix", 15.49, "USD", "Entertainment", 0))
    rows += [(f"s{k}", "a1", "i1", (today - timedelta(days=k)).isoformat(), "STARBUCKS 123", "Starbucks", 6.45, "USD",
              "Food and Drink", 0) for k in range(6)]
    _seed(con, rows)
    con.close()
    m = today.strftime("%Y-%m")
    r = money.list_tx(month=m)
    assert r["items"][0]["date"] >= r["items"][-1]["date"] and r["total"] >= 1
    assert all(i["name"] == "Starbucks" for i in money.list_tx(query="starb")["items"])
    assert money.list_tx(query="15.49")["total"] == 4
    out = money.mark("s0", flagged=True, note="Team coffee", category="Work")
    assert out == {"flagged": True, "note": "Team coffee", "category": "Work"}
    assert [i["id"] for i in money.list_tx(flagged=True)["items"]] == ["s0"]
    assert money.list_tx(query="team coffee")["items"][0]["category"] == "Work"
    subs = money.subscriptions()
    assert [s["name"] for s in subs] == ["Netflix"]
    money.set_budget(2500)
    assert money.month_report(m)["budget"] == 2500
