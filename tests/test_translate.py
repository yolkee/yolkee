"""The story you're reading, in another language, with one tap."""
import asyncio
import json
from types import SimpleNamespace

from yolkee import feed, runners
from yolkee.api.news import NewsRoutes


class Req:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


def test_a_story_comes_back_translated_and_is_kept(tmp_path, monkeypatch):
    asked = []

    class AI:
        no_tools = False

        async def run(self, tid, prompt, wd, on_event):
            asked.append((prompt, self.no_tools))
            return SimpleNamespace(ok=True, text='Sure: {"title": "新疗法", "paragraphs": ["第一段", "第二段"]}')
    monkeypatch.setattr(feed, "story", lambda i: {"title": "New therapy", "url": "https://news.example.org/a",
                                                  "paragraphs": ["One.", "Two."]})
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    monkeypatch.setattr(runners, "make", lambda cfg, b, db: AI())
    monkeypatch.setattr(runners, "cleanup_gate", lambda cfg, t: None)
    n = NewsRoutes()
    n.core = SimpleNamespace(cfg=SimpleNamespace(work_root=tmp_path), db=None)
    body = {"id": "s1", "url": "https://news.example.org/a", "lang": "zh"}
    got = json.loads(asyncio.run(n.feed_translate(Req(body))).text)
    assert got == {"lang": "zh", "title": "新疗法", "paragraphs": ["第一段", "第二段"]}
    assert "Simplified Chinese" in asked[0][0] and "One." in asked[0][0] and asked[0][1] is True   # words only, no tools
    asyncio.run(n.feed_translate(Req(body)))
    assert len(asked) == 1                                    # the second time it's kept
    bad = asyncio.run(n.feed_translate(Req({**body, "lang": "xx"})))
    assert bad.status == 400
