"""Pages the AI makes come along as pictures, so nobody has to screenshot them."""
import asyncio

from yolkee import jobs, snap


def test_a_page_becomes_pictures_and_other_files_are_left_alone(tmp_path, monkeypatch):
    page, note = tmp_path / "brief.html", tmp_path / "notes.txt"
    page.write_text("<article data-picture>One</article>")
    note.write_text("x")

    async def draw(p):
        outs = [p.with_suffix(".png"), p.with_name(p.stem + "-1.png")]
        for o in outs:
            o.write_bytes(b"png")
        return outs
    monkeypatch.setattr(snap, "ready", lambda: True)
    monkeypatch.setattr(snap, "picture", draw)
    made, need = asyncio.run(snap.pictures([str(page), str(note)]))
    assert [p.name for p in made] == ["brief.png", "brief-1.png"] and need == ""
    assert asyncio.run(snap.pictures([str(page)])) == ([], "")      # already drawn: not again


def test_without_chrome_the_reply_says_what_to_install(tmp_path, monkeypatch):
    (tmp_path / "brief.html").write_text("<p>hi</p>")
    monkeypatch.setattr(snap, "ready", lambda: False)
    assert asyncio.run(snap.pictures([str(tmp_path / "brief.html")])) == ([], snap.NEED)
    assert "Google Chrome" in snap.NEED


def test_the_ai_is_told_not_to_ask_for_a_screenshot():
    assert snap.ASKS.search("做一张海报") and snap.ASKS.search("make me a daily brief")
    assert not snap.ASKS.search("what's the weather")
    j = {"id": "a1", "title": "Brief", "prompt": "Make the brief", "every": "hours"}
    assert snap.HINT in jobs.wrap(j)
