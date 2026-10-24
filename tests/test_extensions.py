"""The contributed lists (yolkee/extensions) are well-formed and https-only."""
import json
import re
from pathlib import Path

EXT = Path(__file__).resolve().parent.parent / "yolkee" / "extensions"


def test_connectors_list():
    rows = json.loads((EXT / "connectors.json").read_text())
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    for r in rows:
        assert re.fullmatch(r"[a-z0-9-]{1,40}", r["id"]) and r["name"].strip()
        assert r["auth"] in ("oauth", "token", "none", "link")
        assert all(u.startswith("https://") for u in r.get("urls", []))
        for k in ("token_page", "help_page"):
            assert not r.get(k) or r[k].startswith("https://")
        assert r["auth"] == "link" or r.get("urls")


def test_sites_list():
    rows = json.loads((EXT / "sites.json").read_text())
    assert len({r["site"] for r in rows}) == len(rows)
    for r in rows:
        assert r["name"].strip() and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", r["site"]) and r["login"].startswith("https://")
