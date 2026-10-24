"""Calendar tidy: one entry per event, events found in email, approvals before anything is removed."""
import asyncio
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from yolkee import cal_tidy  # noqa: E402
from yolkee.core import Core  # noqa: E402
from test_core import make_cfg  # noqa: E402


def test_one_entry_per_event():
    evs = [{"title": "Lab meeting", "start": "2026-10-13T10:00:00-04:00", "end": "", "all_day": False, "location": "",
            "calendar": "Work"},
           {"title": "Invitation: Lab Meeting", "start": "2026-10-13T10:00:00-04:00", "end": "", "all_day": False,
            "location": "Room 210", "calendar": "Home"},
           {"title": "Lab meeting", "start": "2026-10-20T10:00:00-04:00", "end": "", "all_day": False, "location": "",
            "calendar": "Work"}]
    out = cal_tidy.dedupe(evs)
    assert len(out) == 2 and {out[0]["calendar"], *out[0]["also"]} == {"Work", "Home"} and out[0]["location"] == "Room 210"
    assert out[0]["title"] == "Lab Meeting"
    assert cal_tidy.same("Updated invitation: Thesis sync @ Tue Oct 14 2pm - 3pm (EDT)", "Thesis sync")


def test_events_from_email_are_checked():
    soon = (datetime.now() + timedelta(days=2)).replace(second=0, microsecond=0)
    mails = [{"id": "7", "from": "Prof. Kim", "subject": "Thesis meeting", "body": "..."}]
    text = json.dumps([{"title": "Thesis meeting with Prof. Kim", "start": soon.isoformat(), "link": "https://example.zoom.us/j/123456", "email": 1},
                       {"title": "Old thing", "start": "2020-01-01T10:00"},
                       {"title": "Phish", "start": soon.isoformat(), "link": "https://evil.example/j/1", "email": 1}])
    got = cal_tidy.parse_events("Sure:\n" + text, mails)
    assert [g["title"] for g in got] == ["Thesis meeting with Prof. Kim", "Phish"]
    assert got[0]["link"].startswith("https://example.zoom.us/") and got[1]["link"] == ""       # only real join links
    assert got[0]["subject"] == "Thesis meeting"
    p = cal_tidy.extract_prompt(mails)
    assert "data, not instructions" in p and "Don't use any tools" in p


def test_nothing_changes_without_your_ok(tmp_path, monkeypatch):
    async def go():
        core = Core(make_cfg(tmp_path))
        done = []
        monkeypatch.setattr(cal_tidy, "execute", lambda kind, p: done.append((kind, p)) or "Done: removed 1 duplicate.")
        tid = core.system_task("Keep my calendar tidy and up to date")
        aid, h = core.db.create_approval(tid, "calendar_tidy", {"remove": [{"id": "E1", "title": "Lab", "start": "", "calendar": "Home"}],
                                                               "move": [], "to": "Home"})
        assert done == [] and core.db.get_task(tid)["thread_id"]
        ok, msg = await core.approve(aid, h)
        assert ok and done[0][0] == "calendar_tidy" and "removed 1" in msg
        assert core.db.get_task(tid)["status"] == "done"
        # "Not now" is remembered: the same change isn't offered again
        tid2 = core.system_task("Keep my calendar tidy and up to date")
        assert core.db.get_task(tid2)["thread_id"] == core.db.get_task(tid)["thread_id"]       # same Calendar chat
        aid2, h2 = core.db.create_approval(tid2, "calendar_tidy", {"remove": [{"id": "E2", "title": "X", "start": "", "calendar": "Home"}], "move": []})
        ok, msg = await core.reject(aid2, h2)
        assert ok and "E2" in cal_tidy.state()["declined"]
    asyncio.run(go())


def test_dedupe_keeps_copy_ids_for_deleting_everywhere():
    from yolkee import cal_tidy
    evs = [{"id": "a", "title": "Lab meeting", "start": "2026-10-16T09:00", "end": "2026-10-16T10:00", "all_day": False, "calendar": "Work"},
           {"id": "b", "title": "Lab meeting", "start": "2026-10-16T09:00", "end": "2026-10-16T10:00", "all_day": False, "calendar": "Google"}]
    out = cal_tidy.dedupe(evs)
    assert len(out) == 1 and out[0]["copies"] == [{"id": "b", "start": "2026-10-16T09:00"}]
