"""News: comes at the times you pick (or only when you ask); earlier editions are kept by day to go back to."""
import asyncio
import json
from datetime import date, datetime, timedelta

from yolkee import briefing, runners


def test_times_and_due(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = briefing.state()
    st["topics"] = [{"name": "AI", "weight": 1}]
    briefing.save(st)
    assert briefing.set_times(["7:00", "18:00", "25:00", "18:00", "x"]) == ["07:00", "18:00"]
    today = date.today()
    at = lambda h, m=0: datetime.combine(today, datetime.min.time()).replace(hour=h, minute=m)
    assert not briefing.due(at(6, 59))                        # before the first time
    assert briefing.due(at(7, 5))                             # 7:00 has passed, not made yet
    st = briefing.state()
    st["slots"] = {today.isoformat(): ["07:00"]}
    briefing.save(st)
    assert not briefing.due(at(12))                           # the 7:00 edition is made
    assert briefing.due(at(18, 1))                            # …and the evening one is due
    assert briefing.set_times([]) == [] and not briefing.due(at(23))   # only when you ask


def test_new_edition_archives_the_last(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = briefing.state()
    yday = (date.today() - timedelta(days=1)).isoformat()
    st.update(topics=[{"name": "AI", "weight": 1}], items=[{"id": "a", "title": "Old story", "topic": "AI"}], date=yday, ts=1)
    briefing.save(st)

    class Res:
        ok = True
        text = json.dumps({"items": [{"topic": "AI", "title": "New story", "summary": "s", "url": "https://x.org/n", "source": "X"}]})

    class Run:
        web_only = False

        async def run(self, *a):
            v = briefing.view()
            seen.append((v["running"], v["elapsed"]))
            return Res()
    seen = []
    monkeypatch.setattr(runners, "pick_background", lambda cfg, prefer_apple=False: "claude")
    monkeypatch.setattr(runners, "make", lambda *a: Run())
    monkeypatch.setattr(runners, "cleanup_gate", lambda *a: None)

    class Idt:
        def export(self):
            p = tmp_path / "me.md"
            p.write_text("")
            return p

    class Core:
        db = None
        identity = Idt()

        class cfg:
            work_root = tmp_path
    built = asyncio.run(briefing.build(Core))
    assert built, "the new edition was made"
    v = briefing.view()
    if built:
        assert [i["title"] for i in v["items"]] == ["New story"]
    assert v["archive"] == [{"date": yday, "count": 1}] or not built
    assert [i["title"] for i in briefing.archive_day(yday)] == (["Old story"] if built else [])
    assert seen and seen[0][0] and seen[0][1] >= 0, "while it researches, the page sees it running (for the progress bar)"
    assert not v["running"] and "took" in briefing.state() and v["took"] == (briefing.state()["took"] or 90),"…and how long it took, for next time"


def _fake_ai(tmp_path, monkeypatch, n, runs):
    class Res:
        ok = True

        def __init__(self, k):
            self.text = json.dumps({"items": [{"topic": "AI", "title": f"Story {k}-{i}", "summary": "s", "url": f"https://x.org/{k}/{i}",
                                               "source": "X"} for i in range(n)]})

    class Run:
        web_only = False

        async def run(self, *a):
            runs.append(briefing.view()["running"])
            return Res(len(runs))
    monkeypatch.setattr(runners, "pick_background", lambda cfg, prefer_apple=False: "claude")
    monkeypatch.setattr(runners, "make", lambda *a: Run())
    monkeypatch.setattr(runners, "cleanup_gate", lambda *a: None)

    class Idt:
        def export(self):
            p = tmp_path / "me.md"
            p.write_text("")
            return p

    class Core:
        db = None
        identity = Idt()

        class cfg:
            work_root = tmp_path
    return Core


def test_pull_down_shows_reserve_at_once(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = briefing.state()
    st["topics"] = [{"name": "AI", "weight": 1}]
    briefing.save(st)
    runs = []
    core = _fake_ai(tmp_path, monkeypatch, briefing.FIND, runs)
    assert asyncio.run(briefing.build(core))
    assert len(briefing.view()["items"]) == briefing.MAX_ITEMS, "you see one screenful…"
    assert len(briefing.reserve()) == briefing.FIND - briefing.MAX_ITEMS, "…and the rest wait for your next pull"
    assert not briefing.low()

    assert briefing.next_batch(), "pull down: the next stories, no search"
    v = briefing.view()
    assert v["items"][0]["title"] == f"Story 1-{briefing.MAX_ITEMS}" and not v["running"] and len(runs) == 1
    assert v["archive"], "the stories you had go to Earlier"
    assert briefing.low(), "fewer than a screenful left: time to find more"

    shown = [i["title"] for i in v["items"]]
    assert asyncio.run(briefing.build(core, top_up=True))
    assert runs[-1] is False, "refilling is quiet: no progress bar"
    assert [i["title"] for i in briefing.view()["items"]] == shown, "…and it doesn't change what you're reading"
    assert len(briefing.reserve()) == briefing.FIND - 2 * briefing.MAX_ITEMS + briefing.FIND
    assert "Story 1-0" in briefing.state()["history"] and "Story 2-0" in briefing.state()["history"], "nothing found twice"

    st = briefing.state()                                    # stale or unfollowed stories never come back
    st["reserve"] = [{**st["reserve"][0], "found": 1}, {**st["reserve"][1], "topic": "Cooking"}]
    briefing.save(st)
    assert briefing.reserve() == [] and not briefing.next_batch()


def test_opening_news_shows_the_newest(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = briefing.state()
    st["topics"] = [{"name": "AI", "weight": 1}]
    briefing.save(st)
    runs = []
    core = _fake_ai(tmp_path, monkeypatch, briefing.FIND, runs)
    assert asyncio.run(briefing.build(core))
    shown = [i["title"] for i in briefing.view()["items"]]
    assert not briefing.on_open(), "just made: what you see is already the newest"
    assert [i["title"] for i in briefing.view()["items"]] == shown

    assert asyncio.run(briefing.build(core, top_up=True))     # found quietly while you were away
    assert [i["title"] for i in briefing.view()["items"]] == shown
    assert briefing.on_open(), "open News: the stories found since show at once"
    v = briefing.view()
    assert v["items"][0]["title"] == "Story 2-0" and v["archive"], "the newest first; what you had goes to Earlier"
    assert not briefing.on_open(), "opening again doesn't move you on"

    st = briefing.state()                                     # yesterday's edition, stories waiting: today's show
    st["date"] = (date.today() - timedelta(days=1)).isoformat()
    briefing.save(st)
    assert briefing.on_open() and briefing.view()["date"] == date.today().isoformat()


def test_pull_while_refilling_waits_for_it(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = briefing.state()
    st["topics"] = [{"name": "AI", "weight": 1}]
    briefing.save(st)
    runs = []
    core = _fake_ai(tmp_path, monkeypatch, 3, runs)
    pulled = []
    real = runners.make

    def make(*a):
        r = real(*a)
        go = r.run

        async def run(*b):                                  # you pull down while it's quietly refilling
            assert briefing.busy() and not briefing.view()["running"]
            briefing.want_fill()
            pulled.append(briefing.view()["running"])
            return await go(*b)
        r.run = run
        return r
    monkeypatch.setattr(runners, "make", make)
    assert asyncio.run(briefing.build(core, top_up=True))
    assert pulled == [True], "you pulled with nothing left: the bar shows"
    v = briefing.view()
    assert [i["title"] for i in v["items"]] == ["Story 1-0", "Story 1-1", "Story 1-2"] and not v["running"], "its stories are yours when done"


def test_keeps_up_to_keep_stories_and_tops_up_quietly(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    st = briefing.state()
    st["topics"] = [{"name": "AI", "weight": 1}]
    briefing.save(st)
    assert briefing.want_more(), "nothing ready yet: time to find some"
    runs = []
    core = _fake_ai(tmp_path, monkeypatch, briefing.FIND, runs)
    for _ in range(6):
        st = briefing.state()
        st["filled"] = 0
        briefing.save(st)
        assert asyncio.run(briefing.build(core, top_up=True))
    assert len(briefing.reserve()) == briefing.KEEP, "up to a hundred stories wait, ready"
    assert not briefing.want_more()
    st = briefing.state()
    st["reserve"] = st["reserve"][:5]
    briefing.save(st)
    assert not briefing.want_more(), "it just looked: it waits a while before looking again"
    st["filled"] = 1
    briefing.save(st)
    assert briefing.want_more()
