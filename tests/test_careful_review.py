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
