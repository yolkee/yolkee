"""Finance: banks share 2 years of spending (Plaid's default is only 90 days); connecting the same bank again
replaces the old 90-day link, nothing doubles."""
from yolkee import keychain, money


def test_two_years_and_replace(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(money, "home", lambda: tmp_path)
    sent = []

    def call(path, body):
        sent.append((path, body))
        if path == "/link/token/create":
            return {"link_token": "lt"}
        if path == "/item/public_token/exchange":
            return {"item_id": "new-item", "access_token": "tok-new"}
        return {}
    store = {}
    monkeypatch.setattr(money, "call", call)
    monkeypatch.setattr(keychain, "set", lambda svc, k, v, label="": store.__setitem__(k, v))
    monkeypatch.setattr(keychain, "get", lambda svc, k: store.get(k))
    monkeypatch.setattr(keychain, "delete", lambda svc, k: store.pop(k, None))
    money.link_token()
    assert sent[-1][1]["transactions"] == {"days_requested": 730}
    m = money._meta()
    m["items"]["old-item"] = {"institution": "Chase", "cursor": "", "status": "ok"}
    money._save_meta(m)
    store["item:old-item"] = "tok-old"
    con = money.db()
    with con:
        con.execute("INSERT INTO tx(id, item, date, amount) VALUES('t1', 'old-item', '2026-07-14', 5)")
    con.close()
    banks = {b["item"]: b for b in money.overview()["banks"]}
    assert banks["old-item"]["short"] and banks["old-item"]["since"] == "2026-07-14"
    money.connect("public", "Chase")
    items = money._meta()["items"]
    assert list(items) == ["new-item"] and items["new-item"]["days"] == 730
    assert ("/item/remove", {"access_token": "tok-old"}) in sent and "item:old-item" not in store
