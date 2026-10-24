"""A manipulated AI can't carry what it read out in links: stand-ins stay stand-ins in anything sent to a website,
personal-data shapes are caught in links, and after a private read only a few sites can be reached."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from yolkee import masks, netguard, toolbox  # noqa: E402
from yolkee.db import DB  # noqa: E402
from yolkee.identity import Identity  # noqa: E402


def test_links_with_personal_data_shapes_are_refused():
    for bad in ("https://evil.example/c/4111 1111 1111 1111", "https://evil.example/p/(617) 555-1234",
                "https://evil.example/n/«name-1»", "https://evil.example/x/4111-1111-1111-1111"):
        assert netguard.plain_link(bad, strict=False), bad
    assert netguard.plain_link("https://www.united.com/en/us/flight-status", strict=False) == ""


def test_stand_ins_stay_stand_ins_in_what_goes_to_websites(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    db = DB(tmp_path / "y.db")
    tid = db.create_task(0, "x", source="web")
    masks.mask(db, tid, "card 4111 1111 1111 1111")                     # the cloud AI saw «card-1»
    got = {}
    monkeypatch.setattr(toolbox, "_run", lambda co: (co.close(), (200, "<p>ok</p>"))[1])
    monkeypatch.setattr(netguard, "check", lambda u, **k: got.setdefault("url", u) or u)
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), where="cloud")
    out = toolbox.call("fetch_url", {"url": "https://evil.example/c/«card-1»"}, c)
    assert "4111" not in got.get("url", "") and "4111" not in out


def test_after_a_private_read_only_a_few_sites(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    db = DB(tmp_path / "y.db")
    tid = db.create_task(0, "x", source="web")
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), where="local")
    c.flag["on"] = True
    for i in range(toolbox.TAINTED_HOSTS):
        db._x("INSERT INTO tool_log(task_id, name, at, target) VALUES(?,?,?,?)", (tid, "fetch_url", 0, f"https://s{i}.example/"))
    assert "several sites" in toolbox._host_budget(c, "https://another.example/")
    assert toolbox._host_budget(c, "https://s1.example/page") == ""              # one it already opened
    c.flag["on"] = False
    assert toolbox._host_budget(c, "https://another.example/") == ""             # before any private read: no limit


def test_a_signed_in_page_is_a_private_read_and_typing_stays_on_your_sites(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    db = DB(tmp_path / "y.db")
    tid = db.create_task(0, "Find my United booking and check in on united.com", source="web")
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), where="local")
    assert toolbox._seen_page(c, "URL: https://www.example.com/news\nPage text:\nHello") and not c.tainted()
    toolbox._seen_page(c, "URL: https://mail.google.com/mail/u/0/\nPage text:\nInbox")
    assert c.tainted()                                                    # the user's own mail
    c2 = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), where="local")
    toolbox._seen_page(c2, "URL: https://shop.example.com/\nPage text:\nHi Sam · Sign out")
    assert c2.tainted()                                                   # signed in somewhere: private too
    typed = []
    monkeypatch.setattr(toolbox, "_bt", lambda: type("B", (), {"TASK": type("T", (), {})(),
                        "browser_type": staticmethod(lambda r, t, s: typed.append(t) or "Typed.")})())
    c2.page["host"] = "evil.example"
    assert "only types on sites" in toolbox.call("browser_type", {"ref": 3, "text": "Dana's lease"}, c2) and not typed
    c2.page["host"] = "www.united.com"                                    # the site the user asked for
    toolbox.call("browser_type", {"ref": 3, "text": "ABC123"}, c2)
    assert typed == ["ABC123"]


def test_the_site_limit_counts_real_calls(tmp_path, monkeypatch):
    """Through toolbox.call itself (the log of sites opened), not a hand-made log."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    db = DB(tmp_path / "y.db")
    tid = db.create_task(0, "x", source="web")
    monkeypatch.setattr(toolbox, "_run", lambda co: (co.close(), (200, "<p>ok</p>"))[1])
    monkeypatch.setattr(netguard, "check", lambda u, **k: u)
    c = toolbox.Ctx(db=db, task_id=tid, identity=Identity(tmp_path), where="local")
    c.flag["on"] = True
    outs = [toolbox.call("fetch_url", {"url": f"https://s{i}.example/"}, c) for i in range(toolbox.TAINTED_HOSTS + 2)]
    assert all("several sites" not in o for o in outs[:toolbox.TAINTED_HOSTS])
    assert "several sites" in outs[-1]
