"""A page can rewrite what Yolkee's reader script returns: the Simple view gets only plain types, so a page's
"ref" can never be HTML on Yolkee's own (signed-in) page."""
from pathlib import Path

from yolkee.browser import clean_reader

EVIL = '0"><img src=x onerror="fetch(`/api/tasks`)">'


def test_a_rewritten_ref_is_dropped_and_the_rest_are_plain():
    raw = {"title": "Hi", "url": "https://x.example", "text": "t", "evil": "<script>",
           "elements": [{"ref": EVIL, "tag": "button", "label": "Go"},
                        {"ref": "7", "tag": "input", "kind": "text", "label": "<b>Name</b>", "password": "yes",
                         "filled": 0, "checked": None, "onclick": "x"}, "junk"]}
    out = clean_reader(raw)
    assert [e["ref"] for e in out["elements"]] == [7] and "evil" not in out
    e = out["elements"][0]
    assert e["password"] is True and e["filled"] is False and "onclick" not in e
    assert clean_reader("not a dict") == {"elements": []}


def test_the_simple_view_never_puts_a_ref_into_the_page_as_text():
    js = (Path(__file__).resolve().parent.parent / "yolkee/static/page/browser-wallet.js").read_text()
    assert '="${e.ref}"' not in js and js.count("${+e.ref|0}") >= 4
