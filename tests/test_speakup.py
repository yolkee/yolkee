"""Yolkee speaks up: a delivery it found is said to you once per stage, in Chat and as a notification."""
import asyncio
import time
from datetime import date, timedelta

from yolkee import packages, speakup


class DB:
    def __init__(self):
        self.tasks = {}

    def create_task(self, chat_id, prompt, parent_id=None, source="web", backend=None, thread_id=None):
        tid = len(self.tasks) + 1
        self.tasks[tid] = {"prompt": prompt, "source": source, "thread": thread_id}
        return tid

    def update_task(self, tid, **k):
        self.tasks[tid].update(k)


class Core:
    def __init__(self):
        self.db = DB()


def _pkg(pid, status, **k):
    return {"id": pid, "status": status, "what": k.pop("what", "Desk lamp"), "from": k.pop("frm", "Northwind"),
            "eta": k.pop("eta", ""), "ts": time.time(), "where": "", "code": "", "pickup_by": "", "delivered_at": "", **k}


def test_each_stage_is_said_once(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import reach
    monkeypatch.setattr(reach, "main_chat", lambda db: 7)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    items = [_pkg("pk-1", "shipped", eta=tomorrow), _pkg("pk-2", "ready_for_pickup", what="Running shoes", frm="Acme",
                                                         where="the locker on Main St", code="4821")]
    monkeypatch.setattr(packages, "visible", lambda: items)
    sent, core = [], Core()

    async def notify(title, body, url, tag):
        sent.append((title, body, url, tag))
    assert asyncio.run(speakup.say_packages(core, notify)) == 2
    title, body, url, _ = sent[0]
    assert title == "2 deliveries" and url == "/#/chat"
    assert "Desk lamp from Northwind is on its way, arriving tomorrow" in body
    assert "Running shoes from Acme is ready to pick up at the locker on Main St, code 4821" in body
    msg = core.db.tasks[1]
    assert msg["source"] == "yolkee" and msg["thread"] == 7 and msg["status"] == "done"
    assert "Want a reminder to pick it up?" in msg["result"]

    assert asyncio.run(speakup.say_packages(core, notify)) == 0          # nothing new: nothing said
    items[0]["status"] = "out_for_delivery"
    assert asyncio.run(speakup.say_packages(core, notify)) == 1
    assert sent[-1][0] == "Arriving today" and core.db.tasks[2]["result"].endswith("I'll tell you when it's there.")


def test_two_of_the_same_are_one_line(tmp_path, monkeypatch):
    today = date.today().isoformat()
    items = [_pkg("pk-5", "shipped", what="Oral care", frm="Amazon", eta=today), _pkg("pk-6", "shipped", what="Oral care", frm="Amazon", eta=today)]
    news = speakup.packages_news(items, {})
    assert news == [("pk-5", "today"), ("pk-6", "today")]
    title, body, chat = speakup.packages_message(items, news)
    assert title == "Arriving today" and body == "Oral care from Amazon (2 packages) arrive today."


def test_old_deliveries_are_not_news(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    items = [_pkg("pk-3", "delivered", ts=time.time() - 2 * 86400)]
    said = {}
    assert speakup.packages_news(items, said) == [] and said == {"pkg:pk-3": "here"}


def test_off_means_quiet(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import switches
    switches.put("packages", False)
    monkeypatch.setattr(packages, "visible", lambda: [_pkg("pk-4", "shipped")])

    async def notify(*a):
        raise AssertionError("said while off")
    assert asyncio.run(speakup.say_packages(Core(), notify)) == 0
