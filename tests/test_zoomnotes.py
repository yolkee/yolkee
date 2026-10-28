"""Zoom's meeting summaries from your mail go into Notes, once each; nothing else from Zoom does."""
import json

from yolkee import notebook, switches, zoomnotes

SUMMARY = """Meeting summary for Lab sync (10/28/2026)

Quick recap
The team reviewed the imaging results and agreed to rerun sample B.

Next steps
- Sam: rerun sample B by Friday
- Alex: book the scope for Monday

Summary
Imaging results looked good except sample B.

AI-generated content may be inaccurate or misleading. Always check for accuracy.
Was this summary helpful? Yes / No
Zoom Video Communications, Inc.
"""


def test_zoom_notes_go_into_notes_once(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    row = {"id": "m1", "from": "Zoom <no-reply@zoom.us>", "subject": "Meeting summary for Lab sync"}
    assert zoomnotes.topic(row["from"], row["subject"]) == "Lab sync"
    nid = zoomnotes.save(row, SUMMARY)
    note = json.loads((tmp_path / "notes" / f"{nid}.json").read_text())
    assert note["title"] == "Lab sync · Zoom notes" and "rerun sample B by Friday" in note["text"]
    assert "Was this summary helpful" not in note["text"] and "inaccurate" not in note["text"]
    assert zoomnotes.save(row, SUMMARY) is None                                  # once
    assert zoomnotes.topic("Zoom <no-reply@zoom.us>", "Meeting summary with Zoom AI Companion: Budget review") == "Budget review"
    assert not zoomnotes.topic("Zoom <no-reply@zoom.us>", "Your Zoom invoice is ready")
    assert not zoomnotes.topic("Pat <pat@example.org>", "Meeting summary for Lab sync")    # only from Zoom itself
