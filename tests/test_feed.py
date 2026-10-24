"""The feed learns from reading time; icons follow the chosen colour; notes go to Apple Notes."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import feed  # noqa: E402

def g(i, title, section="Science", hours=1):
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - hours * 3600))
    return {"id": f"science/2026/oct/11/story-{i}", "type": "article", "sectionName": section, "webTitle": title,
            "webUrl": f"https://www.theguardian.com/story-{i}", "webPublicationDate": ts,
            "fields": {"trailText": "<strong>Short</strong> summary &amp; more", "thumbnail": "https://media.guim.co.uk/x.jpg",
                       "body": "<p>First paragraph of the story, long enough to keep.</p><p>Second one, also long enough to keep here.</p>",
                       "byline": "A Writer"}}


def test_parse_and_learning():
    data = {"response": {"results": [g(1, "New gene therapy restores hearing in mice"),
                                      g(2, "Stock market rallies on rate hopes", "Business"),
                                      g(3, "Gene therapy trial for blindness shows promise"),
                                      g(4, "Football team wins again", "Sport"),
                                      {**g(5, "bad"), "webUrl": "javascript:alert(1)"}]}}
    items = feed.parse(data, "Science")
    assert len(items) == 4 and items[0]["summary"] == "Short summary & more"
    assert items[0]["body"][0].startswith("First paragraph") and items[0]["image"].startswith("https://")
    feed._save("items.json", {"at": time.time(), "items": items})
    assert feed.story(items[0]["id"])["paragraphs"][1].startswith("Second")
    a = next(i for i in items if "hearing" in i["title"])
    b = next(i for i in items if "Stock" in i["title"])
    feed.record(a["id"], "open")
    feed.record(a["id"], "read", 95)          # read for a minute and a half
    feed.record(b["id"], "open")
    feed.record(b["id"], "read", 2)           # bounced
    titles = [i["title"] for i in feed.ranked(items, limit=4)]
    assert titles.index("Gene therapy trial for blindness shows promise") < titles.index("Stock market rallies on rate hopes")
    feed.record(next(i for i in items if "Football" in i["title"])["id"], "hide")
    assert all("Football" not in i["title"] for i in feed.ranked(items))
    assert "gene therapy" in feed.interests()


def test_icon_recolor():
    from yolkee import icons
    blue = icons.recolor("icon-192.png", "blue")
    yellow = icons.recolor("icon-192.png", "yellow")
    assert blue != yellow and yellow[:8] == b"\x89PNG\r\n\x1a\n"


def test_notes_escape(monkeypatch):
    from yolkee import notes
    seen = {}

    class P:
        returncode, stderr = 0, ""

    def run(cmd, **kw):
        seen["cmd"] = cmd
        return P()
    monkeypatch.setattr(notes.subprocess, "run", run)
    assert "Saved" in notes.add("Groceries <b>", "milk\neggs & bread")
    title, body = seen["cmd"][-2:]
    assert title == "Groceries <b>" and "&lt;b&gt;" in body and "eggs &amp; bread" in body
