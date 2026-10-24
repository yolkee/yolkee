from pathlib import Path

from yolkee import config


def test_moves_old_ollie_data(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("WORK_ROOT", raising=False)
    old = tmp_path / "Ollie"
    (old / "identity").mkdir(parents=True)
    (old / "ollie.db").write_text("x")
    (old / "ollie.db-wal").write_text("w")
    (old / "identity" / "IDENTITY.md").write_text("name: Ollie\n")
    config.migrate_from_ollie()
    new = tmp_path / "Yolkee"
    assert not old.exists()
    assert (new / "yolkee.db").read_text() == "x" and (new / "yolkee.db-wal").exists()
    assert (new / "identity" / "IDENTITY.md").read_text() == "name: Yolkee\n"


def test_keychain_brings_old_items_over(monkeypatch):
    from yolkee import keychain
    store = {("ollie-plaid", "secret"): "s3"}
    monkeypatch.setattr(keychain, "_get", lambda s, a: store.get((s, a), ""))
    monkeypatch.setattr(keychain, "set", lambda s, a, v, l="": store.__setitem__((s, a), v))
    monkeypatch.setattr(keychain, "delete", lambda s, a: store.pop((s, a), None))
    assert keychain.get("yolkee-plaid", "secret") == "s3"
    assert store == {("yolkee-plaid", "secret"): "s3"}


def test_site_snapshots_not_kept_and_tidied(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import logins, sites, vault
    monkeypatch.setattr(vault, "_mac", lambda: False)
    monkeypatch.setattr(logins, "items", lambda site=None: [{"site": "starbucks.com"}])

    class Ident:
        def __init__(self): self.saved = []
        def remember(self, f, **provenance): self.saved.append(f); return (True,)
    ident = Ident()
    sites.save(ident, "starbucks.com", ["Stars balance is 120", "Usually orders cold brew"],
               {"Stars balance (Jan 15, 2026)": "120", "Rewards status": "Gold", "Member ID": "A1234567"})
    assert [r["label"] for r in vault.items()] == ["Starbucks Member ID"]
    assert ident.saved == ["starbucks.com: Usually orders cold brew"]
    vault.put("Starbucks Card balances (Jan 15, 2026)", "$12.00")
    vault.put("Passport expiry", "2031-01-01")
    assert sites.tidy_private() == 1
    assert sorted(r["label"] for r in vault.items()) == ["Passport expiry", "Starbucks Member ID"]
