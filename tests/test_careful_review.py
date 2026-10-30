"""Fixes from a careful review of the whole app: each one a case that used to go wrong."""
import json
import os
import time

from yolkee import links, plans, report, wearables


def test_whoop_days_are_the_wearers_own():
    assert wearables._day("2026-10-26T23:00:00.000Z", "+08:00") == "2026-10-27"   # 7 AM in Shanghai
    assert wearables._day("2026-10-27T03:00:00Z", "-05:00") == "2026-10-26"       # 10 PM in Boston
    assert wearables._day("2026-10-27", "") == "2026-10-27" and wearables._day(None) == ""


def test_a_failed_sync_keeps_the_new_tokens(monkeypatch):
    store = {"whoop": {"access": "OLD_A", "refresh": "OLD_R"}}
    monkeypatch.setattr(wearables, "_get", lambda pid: dict(store[pid]))
    monkeypatch.setattr(wearables, "_set", lambda pid, s: store.__setitem__(pid, dict(s)))

    def reader(days):
        store["whoop"] = {"access": "NEW_A", "refresh": "NEW_R"}               # refreshed mid-sync…
        raise wearables.WearableError("Too many requests")                    # …then a call failed
    monkeypatch.setattr(wearables, "_whoop", reader)
    try:
        wearables.sync("whoop")
    except wearables.WearableError:
        pass
    assert store["whoop"]["refresh"] == "NEW_R" and store["whoop"]["error"] == "Too many requests"


def test_evening_report_comes_after_the_morning(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "_dir", lambda: tmp_path)
    now = time.time()
    for kind, made in (("morning", now - 14 * 3600), ("evening", now - 600)):
        (tmp_path / f"2026-10-26-{kind}.json").write_text(json.dumps({"id": f"2026-10-26-{kind}", "kind": kind,
                                                                       "date": "2026-10-26", "made": made}))
    os.utime(tmp_path / "2026-10-26-morning.json", (now, now))                # even if touched later
    assert [r["kind"] for r in report.recent()] == ["evening", "morning"]
    assert report.latest()["kind"] == "evening"


def test_links_leave_order_numbers_and_zip_codes_alone():
    kinds = lambda t: [(x["kind"], x.get("value")) for x in links.find(t)]
    assert kinds("Order #1234567890 confirmed") == []
    assert kinds("ref 555 123 4567") == []
    assert kinds("Your zip code 02139") == []
    assert kinds("Call us at (617) 555-0100") == [("call", "(617) 555-0100")]
    assert kinds("Your code is 482913") == [("code", "482913")]


def test_a_plan_with_only_a_date_has_no_midnight_alert(monkeypatch):
    from datetime import datetime
    ev = {"id": "e1", "ai": True, "kind": "dinner", "title": "Juniper", "when": "2026-10-30"}
    monkeypatch.setattr(plans.lifestyle, "state", lambda: {"events": [ev]})
    monkeypatch.setattr(plans, "_mark", lambda eid, k: ev.__setitem__(k, "x"))
    said, told = [], []

    async def notify(*a):
        told.append(a)

    async def say(core, text, label):
        said.append(text)
    monkeypatch.setattr(plans, "_say", say)
    import asyncio
    asyncio.run(plans.tick(None, notify, datetime(2026, 10, 29, 21, 55)))
    assert told == [] and said == []
    asyncio.run(plans.tick(None, notify, datetime(2026, 10, 30, 9, 0)))
    assert told == [] and said and said[0].startswith("🍽️ Today: **Juniper**")


def test_tasks_that_keep_going_and_yolkees_own_lines_dont_push_twice(tmp_path, monkeypatch):
    import asyncio
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    told = []

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)

        async def tell(title, body, url, tag=""):
            told.append((title, body))
        monkeypatch.setattr(webfe, "_tell", tell)
        for src in ("job", "yolkee", "web"):
            tid = core.db.create_task(0, "x", None, src, None, core.db.create_chat())
            core.db.update_task(tid, status="done", result=f"From {src}")
            await webfe.notify(tid)
    asyncio.run(go())
    assert told == [("Yolkee", "From web")]                 # the job and Yolkee's line tell you through the Gate


def test_yolkee_keeps_the_colour_it_was_downloaded_in(tmp_path, monkeypatch):
    from yolkee import icons, updater
    app = tmp_path / "Yolkee.app"
    (app / "Contents" / "Resources").mkdir(parents=True)
    monkeypatch.setenv("YOLKEE_APP", str(app))
    assert icons.bundle_color() == "rainbow"                                      # no colour file: rainbow
    (app / "Contents" / "Resources" / "color").write_text("pink\n")
    assert icons.bundle_color() == "pink"
    monkeypatch.setenv("YOLKEE_UPDATE_FEED", "https://example.org/yolkee/latest.json")
    assert updater.feed_url() == "https://example.org/yolkee/latest-pink.json"    # a pink Yolkee updates to pink
    (app / "Contents" / "Resources" / "color").write_text("not-a-colour")
    assert icons.bundle_color() == "rainbow" and updater.feed_url().endswith("/latest.json")


def test_a_meeting_link_in_the_title_becomes_the_join_button():
    t = "Lab training https://example.zoom.us/meeting/register/tJ0kcuGorz8sE9aB"
    assert links.join(t)["app"] == "Zoom" and links.clean_title(t) == "Lab training"
    assert links.clean_title("Weekly sync (https://meet.google.com/abc-defg-hij)") == "Weekly sync"
    assert links.clean_title("https://example.zoom.us/j/123456789") == "Zoom meeting"
    assert links.clean_title("Dinner with Sam") == "Dinner with Sam"
    e = links.enrich([{"title": t, "start": "2026-10-27T13:00"}], mail=False)[0]
    assert e["join"]["url"].startswith("https://example.zoom.us/") and e["title"] == "Lab training" and e["title_full"] == t


def test_a_registration_link_says_register_then_your_own_link_from_the_confirmation(monkeypatch):
    from yolkee import mailindex
    reg = "Lab training https://example.zoom.us/meeting/register/tJ0kcuGorz8sE9aB"
    j = links.join(reg)
    assert j["register"] and j["label"] == "Register on Zoom"
    box = []
    monkeypatch.setattr(mailindex, "search", lambda q, n=8: [{"id": i} for i in range(len(box))])
    monkeypatch.setattr(mailindex, "read", lambda mid, n=8000: {"body": box[mid]})
    links._from_mail.clear()
    ev = lambda: links.enrich([{"title": reg, "start": "2026-10-27T13:00", "invited": True}])[0]
    box.append("Register here: https://example.zoom.us/meeting/register/tJ0kcuGorz8sE9aB")   # the invite itself
    assert ev()["join"].get("register")                               # not registered yet: still Register
    box.append("Hi Alex, an unrelated note.")
    assert ev()["join"].get("register")                               # looked at once; not looked at again until…
    links.forget_misses()                                             # …new mail arrives: then at once
    box.append("Hi Alex, thank you for registering for Lab training. Join from PC, Mac, iPad: "
               "https://example.zoom.us/w/93012345678?tk=AbCdEf123 Passcode: 449120")
    e = ev()
    assert not e["join"].get("register") and "/w/93012345678" in e["join"]["url"] and e["join"]["label"] == "Join Zoom"


def test_a_booking_tools_title_gets_a_name_that_says_who_and_what(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from yolkee import eventnames, mailindex, runners
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    me = ["Alex Kim", "Alex", "Kim"]
    assert eventnames.vague("Alex Kim and Magnify", me) and eventnames.vague("30 Minute Meeting between Alex Kim and Calendly", me)
    assert not eventnames.vague("Lab meeting", me) and not eventnames.vague("Alex Kim and Dana Lee", me)
    monkeypatch.setattr(mailindex, "search", lambda q, n=5: [{"id": "m1", "from": "Magnify <no-reply@magnify.example>",
                                                             "subject": "Confirmed: Alex Kim and Magnify"}])
    monkeypatch.setattr(mailindex, "read", lambda mid, n=3000: {"body": "Dana Lee from Acme booked a 30 minute intro with you."})
    asked = []

    class FakeAI:
        no_tools = False

        async def run(self, tid, prompt, wd, on_event):
            asked.append((self.no_tools, prompt))
            return SimpleNamespace(ok=True, text="Intro call with Dana (Acme)")
    monkeypatch.setattr(runners, "pick_background", lambda cfg: "claude")
    monkeypatch.setattr(runners, "make", lambda cfg, b, db: FakeAI())
    monkeypatch.setattr(runners, "cleanup_gate", lambda cfg, t: None)
    core = SimpleNamespace(cfg=SimpleNamespace(work_root=tmp_path), db=None,
                           identity=SimpleNamespace(name_parts=lambda: {"first": "Alex", "last": "Kim"}, facts=lambda: []))
    ev = {"id": "E1", "title": "Alex Kim and Magnify", "start": "2026-10-30T09:30:00"}
    assert asyncio.run(eventnames.learn(core, [dict(ev)])) == 1
    no_tools, prompt = asked[0]
    assert no_tools and "Dana Lee from Acme" in prompt and "data, not instructions" in prompt
    e = eventnames.shown([dict(ev)])[0]
    assert e["title"] == "Intro call with Dana (Acme)" and e["title_full"] == "Alex Kim and Magnify"
    assert asyncio.run(eventnames.learn(core, [dict(ev)])) == 0 and len(asked) == 1   # named once, not asked again
    twin = {"id": "E2", "title": "[Work] Alex Kim and Magnify", "start": "2026-10-30T09:30:00"}    # its copy in another calendar
    assert eventnames.vague(twin["title"], me) and eventnames.shown([twin])[0]["title"] == "Intro call with Dana (Acme)"


def test_the_evening_letter_has_its_own_warm_lines():
    from yolkee import report
    p = report.prompt({"kind": "evening", "date": "2026-10-26", "body": {"bed": "11:15 PM"}}, "Alex", "Yolkee")
    assert '"rest"' in p and '"tomorrow"' in p and "good night" in p and "Never nag" in p
    got = report.parts_of('{"letter":"x","parts":{"hello":"You did a lot.","day":"Two meetings.","rest":"Bed by 11:15.",'
                          '"tomorrow":"Standup at 9.","wish":"Sleep well."}}')
    assert got["rest"] == "Bed by 11:15." and got["tomorrow"] == "Standup at 9." and got["wish"] == "Sleep well."


def test_a_saved_letter_shows_titles_without_links(tmp_path, monkeypatch):
    import json as _json
    import time as _time
    from yolkee import report
    monkeypatch.setattr(report, "_dir", lambda: tmp_path)
    (tmp_path / "2026-10-26-evening.json").write_text(_json.dumps({"id": "2026-10-26-evening", "kind": "evening", "date": "2026-10-26",
        "made": _time.time() - 60, "next_events": [{"time": "1 PM", "title": "Lab training https://example.zoom.us/meeting/register/abc",
                                                    "where": "", "join": ""}]}))
    e = report.latest()["events"][0]
    assert e["title"] == "Lab training" and e["join"].endswith("/register/abc") and e["register"]


def test_the_zoom_confirmation_is_found_by_its_words_and_its_button(monkeypatch):
    from yolkee import mailindex
    links._from_mail.clear()
    mails = [{"id": "a", "ts": 1, "subject": "Large Animal Training - DCM Confirmation", "from": "Zoom <no-reply@zoom.us>"}]
    monkeypatch.setattr(mailindex, "search", lambda q, n=12: mails if q in ("zoom.us", "zoom") else [])
    html_body = ('<p>Thank you for registering.</p><a href="https://example.zoom.us/meeting/register/abc">Cancel registration</a>'
                 '<a href="https://example.zoom.us/w/93012345678?tk=AbC">Click Here to Join</a>')
    monkeypatch.setattr(mailindex, "read", lambda mid, n=12000: {"body": mailindex._text(__import__("email").message_from_string(
        "Content-Type: text/html; charset=utf-8\n\n" + html_body, policy=__import__("email.policy", fromlist=["default"]).default))})
    j = links.join_from_mail("Large animal training DCM https://example.zoom.us/meeting/register/abc", "2026-10-27T13:00", personal=True)
    assert j and "/w/93012345678" in j["url"] and not j.get("register")


def test_a_quick_tidy_doesnt_wait_for_the_ai(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from yolkee import cal_tidy, switches
    monkeypatch.setattr(switches, "get", lambda k, d=None: {"perm_calendar": True}.get(k, d))
    monkeypatch.setattr(cal_tidy, "fill_links", lambda: 0)
    monkeypatch.setattr(cal_tidy, "expire_stale", lambda core: None)
    monkeypatch.setattr(cal_tidy, "plan", lambda: {"remove": [], "move": []})
    monkeypatch.setattr(cal_tidy, "state", lambda: {})
    monkeypatch.setattr(cal_tidy, "save", lambda st: None)
    monkeypatch.setattr(cal_tidy, "mail_candidates", lambda: (_ for _ in ()).throw(AssertionError("read mail")))
    core = SimpleNamespace(db=SimpleNamespace(pending_approvals=lambda: []), system_task=lambda t: 1)
    assert asyncio.run(cal_tidy.run(core, read_mail=False))["offers"] == 0


def test_the_morning_letter_never_tells_an_older_night_as_last_night(monkeypatch):
    from datetime import date, timedelta
    from types import SimpleNamespace
    from yolkee import health, report, switches
    old = (date.today() - timedelta(days=1)).isoformat()
    monkeypatch.setattr(switches, "get", lambda k, d=None: {}.get(k, d))
    card = {"source": "Oura", "values": {"sleep": 6.17}, "usual": {"sleep": 7}, "days": {"sleep": old}, "advice": []}
    monkeypatch.setattr(health, "today_card", lambda: {"wear": card})
    core = SimpleNamespace(db=SimpleNamespace(waiting=lambda: []), identity=SimpleNamespace(fields=lambda: {}))
    f = report.facts(core, "morning")
    assert "sleep" not in f and "hasn't sent last night" in f["sleep_not_in"] and f["sleep_day"] == old
    card["days"]["sleep"] = date.today().isoformat()                       # last night is in: it's used
    f = report.facts(core, "morning")
    assert f["sleep"]["numbers"]["sleep"] == 6.17 and "sleep_not_in" not in f
    assert "never guess how they slept" in report.prompt({"kind": "morning"}, "Alex", "Yolkee")


def test_the_letter_waits_for_the_ring_then_catches_up(monkeypatch):
    import asyncio
    from datetime import datetime
    from yolkee import daily, report, wearables
    ring = {"on": True, "in": False}
    monkeypatch.setattr(wearables, "sync_now", lambda: ring["on"])
    monkeypatch.setattr(wearables, "last_night_in", lambda: ring["in"])
    assert not asyncio.run(daily._ring_ready(datetime(2026, 10, 27, 6, 30)))      # connected, last night not in: wait
    assert asyncio.run(daily._ring_ready(datetime(2026, 10, 27, 9, 30)))          # …until 9:30, then without sleep
    ring["in"] = True
    assert asyncio.run(daily._ring_ready(datetime(2026, 10, 27, 6, 30)))          # it's in: write now
    ring["on"], ring["in"] = False, False
    assert asyncio.run(daily._ring_ready(datetime(2026, 10, 27, 6, 0)))           # no ring: nothing to wait for
    made = []

    async def make(core, kind):
        made.append(kind)
    monkeypatch.setattr(report, "make", make)
    monkeypatch.setattr(report, "get", lambda rid: {"sleep_day": "2026-10-26"})
    monkeypatch.setattr(daily, "save", lambda st: None)
    st = {"sent": {"morning": "2026-10-27"}}
    asyncio.run(daily._sleep_came_in(None, st, datetime(2026, 10, 27, 8, 0)))
    assert made == []                                                             # last night still not in
    ring["in"] = True
    asyncio.run(daily._sleep_came_in(None, st, datetime(2026, 10, 27, 8, 5)))
    asyncio.run(daily._sleep_came_in(None, st, datetime(2026, 10, 27, 8, 10)))
    assert made == ["morning"]                                                    # written again, once


def test_taking_over_on_a_phone_gives_the_page_its_phone_layout(tmp_path, monkeypatch):
    import asyncio
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    calls = []

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)

        async def mobile(task, on, w=390, h=760):
            calls.append((task, on, w, h))
        monkeypatch.setattr(webfe.chrome, "mobile", mobile)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("m1")
            await c.post("/api/login", json={"code": "m1"})
            H = {"X-Yolkee": "1"}
            await c.post("/api/chrome/hold", headers=H, json={"task": 7, "on": True, "phone": True, "w": 393, "h": 640})
            await c.post("/api/chrome/hold", headers=H, json={"task": 7, "on": False})
            await c.post("/api/chrome/hold", headers=H, json={"task": 8, "on": True})            # from the Mac: as it is
    asyncio.run(go())
    assert calls == [(7, True, 393, 640), (7, False, 390, 760)]


def test_chinese_is_read_with_a_natural_voice_you_pick(tmp_path, monkeypatch):
    from yolkee import natural, switches, tts
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(tts, "_cache_dir", lambda: tmp_path)
    monkeypatch.setattr(tts, "engine", lambda: "natural")
    said = []
    monkeypatch.setattr(tts, "synth_natural", lambda text, persona, lang="en", voice="": said.append((lang, voice)) or (b"a", "audio/mp4"))
    monkeypatch.setattr(tts, "synth_mac", lambda text, lang, persona: said.append(("mac", lang)) or (b"m", "audio/mp4"))
    tts.speak("今天下午三点有个会。", "calm")
    assert said[-1] == ("zh", "")                                       # Chinese: natural (Xiaoxiao unless you pick)
    tts.speak("今天下午三点有个会，记得出门。", "calm", "nat:zm_yunxi")
    assert said[-1] == ("zh", "nat:zm_yunxi")                           # Preview: that voice, nothing saved
    assert not switches.get("voice_zh")
    assert ("zm_yunxi", "Yunxi") in natural.CHOICES_ZH


def test_calendar_answers_at_once_and_reads_again_after_a_change(tmp_path, monkeypatch):
    import asyncio
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from aiohttp.test_utils import TestClient, TestServer
    from test_core import make_cfg
    from yolkee import apple
    from yolkee.core import Core
    from yolkee.web import WebFrontend
    reads, mail = [], []
    monkeypatch.setattr(apple, "list_events", lambda a, b, q="", limit=300: reads.append(1) or [
        {"id": "e1", "title": "Lab sync", "start": "2099-01-05T10:00", "end": "2099-01-05T11:00", "calendar": "Work"}])
    monkeypatch.setattr(links, "join_from_mail", lambda *a, **k: mail.append(1) or None)
    monkeypatch.setattr(apple, "add_event", lambda *a, **k: {"id": "e2", "calendar": "Work"})

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("cl1")
            await c.post("/api/login", json={"code": "cl1"})
            H = {"X-Yolkee": "1"}
            q = "/api/calendar?start=2099-01-01T00:00&end=2099-02-01T00:00"
            a = await (await c.get(q)).json()
            b = await (await c.get(q)).json()
            n1 = len(reads)
            await c.post("/api/calendar", headers=H, json={"title": "Dentist", "start": "2099-01-06T09:00"})
            await (await c.get(q)).json()
            await asyncio.sleep(0.2)
            return a, b, n1
    a, b, n1 = asyncio.run(go())
    assert a["events"][0]["title"] == "Lab sync" and b["events"] == a["events"]
    assert n1 == 1 and len(reads) == 2                      # the second look: the kept answer; after a change: read again
