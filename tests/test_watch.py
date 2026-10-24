"""Watch a page: a price that falls, words that appear, a page that changes. Checked every few hours, one heads-up
when it happens, then it stops; never your network, never after a private read."""
import time

import pytest

from yolkee import toolbox, watch
from yolkee.identity import Identity

PAGE = ('<html><head><meta itemprop="price" content="129.99"><script>var x="$1.00"</script></head>'
        '<body><h1>Sony headphones</h1><p>$129.99</p><p>Sold out</p><p>Updated 10:42</p></body></html>')


@pytest.fixture
def pages(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    now = {"html": PAGE}
    monkeypatch.setattr(watch, "fetch", lambda url: now["html"])
    monkeypatch.setattr("yolkee.netguard.check", lambda url, **k: url)
    return now


def test_price_text_and_change(pages):
    assert watch.price_of(PAGE) == 129.99 and watch.price_of("<p>Now only $1,049.00!</p>") == 1049.0
    b = watch.add("https://shop.example.com/sony", "below", "$99", "Sony headphones")
    t = watch.add("https://shop.example.com/sony", "text", "In stock")
    c = watch.add("https://news.example.com/", "change")
    later = time.time() + watch.EVERY_H * 3600 + 1
    assert watch.check_due(time.time()) == []                          # not due yet
    pages["html"] = PAGE.replace("10:42", "11:07")
    assert watch.check_due(later) == []                                # only the clock moved: not a change
    pages["html"] = PAGE.replace("129.99", "94.50").replace("Sold out", "In stock").replace("<h1>", "<h1>New: ")
    hits = {w["id"]: w["hit"] for w in watch.check_due(later + watch.EVERY_H * 3600 + 1)}
    assert hits[b["id"]] == "Sony headphones is $94.50 now (you asked for $99.00 or less)"
    assert "“In stock” is on" in hits[t["id"]] and hits[c["id"]] == "news.example.com changed"
    assert watch.check_due(later * 2) == []                            # each tells you once, then stops


def test_the_ai_can_watch_but_not_your_network_or_after_a_private_read(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(watch, "fetch", lambda url: PAGE)
    c = toolbox.Ctx(db=None, task_id=0, identity=Identity(tmp_path))
    assert "BAD_ARGS" in toolbox.call("watch_page", {"url": "http://127.0.0.1:8787/api/state", "kind": "change"}, c)
    assert "BAD_ARGS" in toolbox.call("watch_page", {"url": "https://shop.example.com/x", "kind": "below", "value": "cheap"}, c)
    c.flag["on"] = True                                                  # this task read something private
    assert "doesn't set up a watch" in toolbox.call("watch_page", {"url": "https://shop.example.com/x", "kind": "change"}, c)
    assert watch.items() == []
