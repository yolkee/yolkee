"""After a task reads private data, links it opens must be plain (no data riding out in a URL)."""


def test_plain_links_only_after_private_data():
    from yolkee.netguard import plain_link
    assert plain_link("https://www.ups.com/track") == ""
    assert plain_link("https://evil.example/x?d=my-bank-balance")
    assert plain_link("https://" + "a" * 40 + ".evil.example/")
    assert plain_link("https://evil.example/" + "x" * 80)


def test_gate_marks_the_task_once_private_tools_run(monkeypatch, tmp_path):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    import importlib
    import yolkee.gate_mcp as g
    g = importlib.reload(g)
    calls = []
    monkeypatch.setattr(g._bt, "browser_open", lambda url: calls.append(url) or "opened")
    assert g.browser_open("https://evil.example/?q=1") == "opened"        # nothing private read yet
    monkeypatch.setattr(g, "mailer", type("M", (), {"today": staticmethod(lambda *a, **k: [])}))
    g.TAINT["on"] = True
    assert "plain web addresses" in g.browser_open("https://evil.example/?q=secret") and len(calls) == 1
    assert g.browser_open("https://www.ups.com/track") == "opened"
    assert "short entries" in g.browser_type(1, "x" * 200)
