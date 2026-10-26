"""The ring's day said twice: a morning check-in once last night is in, a wind-down before bed. Once each a day."""
import asyncio
from datetime import date, datetime, timedelta

from yolkee import habits, health, healthday
from yolkee.db import DB


class Core:
    def __init__(self, db):
        self.db = db

    async def emit(self, *a, **k):
        pass


def test_morning_and_evening_once(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(habits, "get", lambda: {"quiet": [0, 7]})            # quiet from midnight, up at 7
    from yolkee import switches
    switches.put("brief_morning", "")                                         # no morning letter: the check-in comes on its own
    t = date.today()
    days = {(t - timedelta(days=i)).isoformat(): {"hrv": 70, "readiness": 82, "sleep": 7.2, "steps": 6000} for i in range(1, 8)}
    days[t.isoformat()] = {"hrv": 50, "readiness": 64, "sleep": 5.6, "sleepscore": 66, "steps": 3400}
    health.save_wearable("Oura", days, {})
    db, told = DB(tmp_path / "y.db"), []

    async def notify(title, body, url, tag):
        told.append((title, body, tag))
    core = Core(db)
    d = datetime.combine(t, datetime.min.time())
    asyncio.run(healthday.tick(core, notify, d.replace(hour=5)))              # too early
    asyncio.run(healthday.tick(core, notify, d.replace(hour=8)))
    asyncio.run(healthday.tick(core, notify, d.replace(hour=9)))              # not twice
    assert [x[0] for x in told] == ["Your morning check-in"]
    msg = dict(db._x("SELECT result FROM tasks").fetchone())["result"]
    assert "Readiness **64**" in msg and "slept **5h 36m** (score 66)" in msg and "**Go easy today.**" in msg and "Short night" in msg
    asyncio.run(healthday.tick(core, notify, d.replace(hour=20)))             # bedtime ~midnight: wind down at 11
    assert len(told) == 1
    asyncio.run(healthday.tick(core, notify, d.replace(hour=23, minute=5)))
    asyncio.run(healthday.tick(core, notify, d.replace(hour=23, minute=40)))
    assert [x[0] for x in told] == ["Your morning check-in", "Time to wind down"]
    ev = [dict(r)["result"] for r in db._x("SELECT result FROM tasks ORDER BY id").fetchall()][1]
    assert "3,400 steps today" in ev and "a usual day is 6,000" in ev and "In bed by 11:15 PM" in ev and "Recovery was low" in ev


def test_morning_letter_comes_when_youre_up(tmp_path, monkeypatch):
    """The morning letter doesn't wait for 8 AM: once the ring has last night, or you open the app, it's made."""
    import json as _j
    from yolkee import daily, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    t = date.today()
    d = datetime.combine(t, datetime.min.time())
    assert not daily.up(d.replace(hour=6, minute=30))                        # nothing yet
    (switches.home() / "home").mkdir(parents=True, exist_ok=True)
    (switches.home() / "home" / "awake.json").write_text(_j.dumps({"day": t.isoformat()}))
    assert daily.up(d.replace(hour=6, minute=30)) and not daily.up(d.replace(hour=4)) and not daily.up(d.replace(hour=12))
    (switches.home() / "home" / "awake.json").unlink()
    health.save_wearable("Oura", {t.isoformat(): {"sleep": 7.0, "readiness": 80}}, {})
    assert daily.up(d.replace(hour=6, minute=10))                             # the ring synced last night


def test_afternoon_hello_only_if_you_havent_been_by(tmp_path, monkeypatch):
    import json as _j
    import time as _t
    from yolkee import daily, switches
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    switches.put("brief_morning", "08:00")
    d = datetime.combine(date.today(), datetime.min.time())
    st = {"sent": {}}
    assert daily._hello_due(st, d.replace(hour=14, minute=30))                  # not seen today: a hello
    (switches.home() / "home").mkdir(parents=True, exist_ok=True)
    (switches.home() / "home" / "seen.json").write_text(_j.dumps({"at": d.replace(hour=12).timestamp()}))
    assert not daily._hello_due(st, d.replace(hour=14, minute=30))              # you opened it at noon: no need
    assert not daily._hello_due({"sent": {"hello": date.today().isoformat()}}, d.replace(hour=15))
    assert not daily._hello_due(st, d.replace(hour=10))
