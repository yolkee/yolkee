"""Notes tab: written notes and recorded meetings in one list, with the recording kept for listening back."""
import time

from yolkee import meetings, notebook, notes, switches


def test_notes_and_meetings_listed(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(notes.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stderr": ""})())
    notes.add("Groceries", "milk\neggs")                                   # saved to Apple Notes and here
    m = meetings.start("Lab meeting", ["Sam"])
    meetings.add_chunk(m["id"], 0, b"audio", ".m4a", lambda p: "We agreed to run the pilot.")
    assert switches.get("keep_audio")
    meetings.update(m["id"], lambda x: x.update(status="done", ended=x["started"] + 600,
                                                 notes={"title": "Lab meeting", "summary": ["Pilot next week"], "actions": []}))
    items = notebook.items()
    kinds = {i["kind"]: i for i in items}
    assert kinds["note"]["title"] == "Groceries" and kinds["note"]["preview"] == "milk eggs"
    assert kinds["meeting"]["preview"] == "Pilot next week" and kinds["meeting"]["audio"] and kinds["meeting"]["minutes"] == 10
    d = notebook.get(kinds["meeting"]["id"])
    assert d["audio"] == [{"name": "chunk-0000.m4a", "at": 0}] and "pilot" in d["transcript"] and d["segments"][0]["at"] == 0
    assert notebook.audio_path(kinds["meeting"]["id"], "chunk-0000.m4a").read_bytes() == b"audio"
    assert notebook.audio_path(kinds["meeting"]["id"], "../meta.json") is None
    assert notebook.get(kinds["note"]["id"])["text"] == "milk\neggs"
    assert notebook.delete(kinds["note"]["id"]) and notebook.delete(kinds["meeting"]["id"])
    assert notebook.items() == []


def test_recording_deleted_when_off(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("keep_audio", False)
    m = meetings.start("Call", [])
    meetings.add_chunk(m["id"], 0, b"audio", ".m4a", lambda p: "hello")
    assert notebook._audio(m["id"]) == []


def test_notes_are_written_in_english():
    from yolkee import apple_tools, meetings
    m = {"title": "组会", "attendees": [], "started": time.time(), "segments": [{"seq": 0, "text": "我们决定下周开始。"}]}
    assert "in English, whatever language" in meetings.summary_prompt(m, "Alex")
    assert "always in English" in " ".join(str(v) for v in vars(apple_tools).values() if isinstance(v, str))


def test_meeting_no_name_jots_marks_and_smart_notes(tmp_path, monkeypatch):
    """No name to type: the AI titles it. Your jots and starred moments shape the notes; topics carry their time."""
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    m = meetings.start("", [])
    assert m["title"] == "Meeting" and m["chunk_sec"] == 30
    meetings.add_chunk(m["id"], 0, b"a", ".m4a", lambda p: "Let's talk budget.")
    meetings.add_chunk(m["id"], 3, b"a", ".m4a", lambda p: "We will hire two people.")
    meetings.set_jots(m["id"], "budget ok? hiring")
    meetings.mark(m["id"], 95, "hiring decision")
    mm = meetings.meta(m["id"])
    assert "[1:30] We will hire" in meetings.transcript(mm)
    p = meetings.summary_prompt(mm, "Alex")
    assert "THEIR OWN NOTES" in p and "budget ok? hiring" in p and "[1:35] hiring decision" in p and '"tldr"' in p
    n = meetings.parse_notes('{"title": "Budget and hiring", "tldr": "Budget is fine; two hires.", '
                             '"topics": [{"title": "Hiring", "at": "1:30", "points": ["Two people"]}], "summary": [], '
                             '"decisions": ["Hire two"], "actions": [{"who": "me", "what": "Post the job", "due": ""}], "open_questions": []}')
    assert n["title"] == "Budget and hiring" and n["topics"][0]["at"] == 90 and n["tldr"].startswith("Budget")
    meetings.update(m["id"], lambda x: x.update(status="done", notes=n))
    iid = "m:" + m["id"]
    assert notebook.toggle_action(iid, 0, True) == [0] and notebook.get(iid)["done"] == [0]
    assert [a["at"] for a in notebook.get(iid)["audio"]] == [0, 90]
