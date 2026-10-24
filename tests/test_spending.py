"""One definition of spending, used everywhere: purchases and loan payments count, card payments and transfers
don't (the purchases are already counted), refunds are taken off, a pending charge that posted counts once."""
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import daily, money, report  # noqa: E402


def _seed(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    con = money.db()
    con.execute("INSERT INTO accounts VALUES ('chk','i','Checking','1111','depository','checking',0,0,0,'USD',0)")
    con.execute("INSERT INTO accounts VALUES ('cc','i','Gold Card','2222','credit','credit card',0,0,0,'USD',0)")
    con.execute("INSERT INTO accounts VALUES ('inv','i','Brokerage','3333','investment','brokerage',0,0,0,'USD',0)")
    d = date.today().replace(day=1)
    day = lambda n: (d + timedelta(days=n)).isoformat()            # noqa: E731
    rows = [
        ("p1", "cc", day(0), "CAFE", "Corner Cafe", 40.0, "Food And Drink", 0),
        ("p2", "cc", day(1), "JACKET", "Outfitters", 100.0, "General Merchandise", 0),
        ("r1", "cc", day(2), "JACKET RETURN", "Outfitters", -30.0, "General Merchandise", 0),     # a return
        ("c1", "chk", day(2), "EXAMPLE BANK CREDIT CRD AUTOPAY", "", 110.0, "Loan Payments", 0),   # paying the card
        ("c2", "cc", day(2), "AUTOPAY PAYMENT - THANK YOU", "", -110.0, "Loan Payments", 0),       # the card's side
        ("l1", "chk", day(3), "EXAMPLE LENDING LOAN PYMT", "", 300.0, "Loan Payments", 0),         # a car loan
        ("t1", "chk", day(3), "TRANSFER TO SAVINGS", "", 500.0, "Transfer Out", 0),
        ("i1", "chk", day(4), "ACME PAYROLL", "", -2000.0, "Income", 0),
        ("v1", "inv", day(4), "BUY INDEX FUND", "", 250.0, "Other", 0),                            # inside investments
        ("d1", "cc", day(4), "BOOKS", "Bookshop", 20.0, "Shopping", 1),                           # pending...
        ("d2", "cc", day(5), "BOOKS", "Bookshop", 20.0, "Shopping", 0),                           # ...and posted
    ]
    for r in rows:
        con.execute("INSERT INTO tx VALUES (?,?,?,?,?,?,?,?,?,?)", (r[0], r[1], "i", r[2], r[3], r[4], r[5], "USD", r[6], r[7]))
    con.commit()
    con.close()
    return d


def test_one_spending_number_everywhere(tmp_path, monkeypatch):
    d = _seed(tmp_path, monkeypatch)
    m = d.strftime("%Y-%m")
    r = money.month_report(m)
    assert r["total"] == 40 + 70 + 300 + 20                           # cafe + jacket less its return + loan + books once
    cats = {c["category"]: c["total"] for c in r["categories"]}
    assert cats == {"Food And Drink": 40, "General Merchandise": 70, "Loans": 300, "Shopping": 20}
    assert r["left_out"] == {"card_payments": 110, "transfers": 500, "income": 2000}
    assert r["refunds"] == 30
    assert money.overview()["month_total"] == r["total"]               # Home and the Money page agree
    assert sum(r["daily"].values()) >= r["total"] and r["history"][-1]["total"] == r["total"]
    monkeypatch.setattr(money, "ready", lambda: True)
    monkeypatch.setattr(money, "due_soon", lambda d=3: [])
    rep = report._money(min(date.today(), d + timedelta(days=27)))
    if date.today() < d + timedelta(days=6):
        pytest.skip("the month is too young for the rest")
    assert rep["month"] == r["total"]                                  # the evening report agrees too
    wk = daily.week_money()
    assert wk is not None and wk["week"] >= 0


def test_card_payments_and_loans_told_apart():
    accts = {"chk": ("depository", ""), "cc": ("credit", "")}
    k = lambda n, amt=100.0, a="chk", cat="Loan Payments": money.kind(   # noqa: E731
        {"account": a, "category": cat, "amount": amt, "name": n}, accts)
    assert k("AMERICAN EXPRESS ACH PMT") == "card_payment"
    assert k("EXAMPLE CREDIT CRD AUTOPAY") == "card_payment"
    assert k("EXAMPLE LENDING LOAN PYMT") == "loan"
    assert k("EXAMPLE AUTO LOAN") == "loan" and k("STUDENT LOAN SERVICER") == "loan"
    assert k("PAYMENT THANK YOU", -100, "cc") == "card_payment"
    assert k("STORE", -20, "cc", "Shopping") == "refund"
    assert k("APPLE PAY STORE", 6, "cc", "Transfer Out") == "spend"     # a card can't move money: it paid someone
    assert money.kind({"account": "chk", "category": "Loan Payments", "amount": 50, "name": "AUTOPAY 1234"},
                      {"chk": ("depository", "")}) == "loan"           # no card linked: that payment is real spending
    assert money._category({"personal_finance_category": {"primary": "LOAN_PAYMENTS",
                                                          "detailed": "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT"}}) == "Credit Card Payment"
    assert money._category({"personal_finance_category": {"primary": "LOAN_PAYMENTS",
                                                          "detailed": "LOAN_PAYMENTS_CAR_PAYMENT"}}) == "Loans"


def test_the_page_says_what_is_left_out():
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "spendnote.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=60, cwd=here).stdout
    assert "all good" in out, out

