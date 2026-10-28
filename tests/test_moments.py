"""Moments: what's worth knowing in mail is found by rules (never a promotion), said in a line, and told by the
speak-up rules: what can't wait at once, the rest together, as often as you chose."""
import asyncio
import time

from yolkee import moments, speakup, switches


def test_each_kind_is_found_and_promotions_are_not():
    k = lambda subject, sender="Someone <a@example.org>", bulk=False: moments.kind(sender, subject, bulk)
    assert k("Action Required; Signatures Requested | Assignment and Declaration", bulk=True) == "sign"
    assert k("An app-specific password was generated for your Apple Account.", bulk=True) == "security"
    assert k("[GitHub] A fine-grained personal access token has been added to your account", bulk=True) == "security"
    assert k("Reminder: Rent is coming due soon", bulk=True) == "bill"
    assert k("Your refund of $42.10 has been issued", bulk=True) == "money_in"
    assert k("Your free trial ends in 3 days", bulk=True) == "renewal"
    assert k("Your Sequencing Results are Ready!", bulk=True) == "results"
    assert k("Notification - a reservation has been cancelled on Scope 2", bulk=True) == "booking"
    assert k("Check-in is now open for your flight to Denver", bulk=True) == "travel"
    assert k("One quick requirement. Confirm tax info and you're set.", bulk=True) == "account"
    assert k("[Run_7]: DATA TARGET REACHED (100%) - ready to switch", bulk=False) == "alert"
    assert k("[Free-food] Pizza in the 3rd floor kitchen") == "nearby"
    assert k("Registration closes Friday: lab safety course") == "deadline"
    # marketing that borrows the words
    assert k("Deadline is Approaching: Apply For Your $10K Grant Now", bulk=True) == ""
    assert k("Last chance to save 30%: sale ends tonight", bulk=True) == ""
    assert k("7 Days Left to Register for the Symposium", bulk=True) == ""
    assert k("Your Holiday gift guide just landed", bulk=True) == ""
    assert k("Lunch on Friday?") == ""


def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    from yolkee import reach
    monkeypatch.setattr(reach, "main_chat", lambda db: 3)


class DB:
    def __init__(self):
        self.tasks = {}

    def create_task(self, chat_id, prompt, parent_id=None, source="web", backend=None, thread_id=None):
        self.tasks[len(self.tasks) + 1] = {"prompt": prompt, "source": source}
        return len(self.tasks)

    def update_task(self, tid, **k):
        self.tasks[tid].update(k)


class Core:
    def __init__(self):
        self.db = DB()


def _mail(mid, subject, sender="Northwind Billing <billing@example.org>", ago=600):
    return {"id": mid, "from": sender, "subject": subject, "ts": time.time() - ago}


def test_one_thing_twice_is_one_moment(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    lab = "Run monitor <monitor@example.org>"
    assert moments.note(_mail("1", "[Run_7]: 60 minutes elapsed, 100% complete.", lab), "alert")
    assert not moments.note(_mail("2", "[Run_7]: DATA TARGET REACHED (100%) - ready to switch", lab, ago=60), "alert")
    assert not moments.note(_mail("2", "[Run_7]: DATA TARGET REACHED (100%) - ready to switch", lab), "alert")
    rows = moments.items()
    assert len(rows) == 1 and rows[0]["id"] == "2" and "TARGET" in rows[0]["subject"]


def test_urgent_at_once_the_rest_together(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    moments.note(_mail("10", "A new sign-in to your account", "Acme <no-reply@example.org>"), "security")
    moments.note(_mail("11", "Reminder: Rent is coming due soon"), "bill")
    moments.note(_mail("12", "Your sequencing results are ready", "Lab Co <results@example.org>"), "results")
    moments.note(_mail("13", "[Free-food] Bagels in the lobby", "Dana <d@example.org>", ago=3 * 3600), "nearby")
    rows = moments.items()
    for r in rows:
        r["line"] = moments.plain_line(r)
    moments._save(rows)
    sent, core = [], Core()

    async def notify(title, body, url, tag):
        sent.append((title, body, tag))
    assert asyncio.run(speakup.say_moments(core, notify)) == 3
    assert sent[0][0] == "Security" and sent[0][2] == "now-10"              # can't wait: its own, at once
    assert sent[1][0] == "From your mail" and "Rent is coming due soon" in sent[1][1] and "results" in sent[1][1]
    chat = [t["result"] for t in core.db.tasks.values()]
    assert chat[0].endswith("If this wasn't you, tell me and I'll help you lock it down.")
    assert chat[1].startswith("A few things from your mail:\n- Northwind Billing: Rent is coming due soon")
    assert all(t["source"] == "yolkee" for t in core.db.tasks.values())
    assert all(r["told"] for r in moments.items())                          # bagels three hours ago: let go, not said
    assert not any("Bagels" in s[1] for s in sent)

    moments.note(_mail("14", "Your refund has been issued"), "money_in")
    rows = moments.items()
    rows[-1]["line"] = "Northwind refunded $20"
    moments._save(rows)
    assert asyncio.run(speakup.say_moments(core, notify)) == 0              # together again only in three hours
    switches.put("speak_up", "more")
    assert asyncio.run(speakup.say_moments(core, notify)) == 1 and sent[-1][1] == "Northwind refunded $20"


def test_fewer_and_off(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    moments.note(_mail("20", "Reminder: Rent is coming due soon"), "bill")
    moments.note(_mail("21", "Unusual sign-in activity", "Acme <no-reply@example.org>"), "security")
    rows = moments.items()
    for r in rows:
        r["line"] = moments.plain_line(r)
    moments._save(rows)
    sent = []

    async def notify(*a):
        sent.append(a)
    switches.put("speak_up", "off")
    assert asyncio.run(speakup.say_moments(Core(), notify)) == 0 and not sent
    switches.put("speak_up", "fewer")
    assert asyncio.run(speakup.say_moments(Core(), notify)) == 1 and sent[0][0] == "Security"


def test_the_ai_says_it_in_a_line(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    moments.note(_mail("30", "Action Required; Signatures Requested | 2511 | Declaration", "Admin <no-reply@example.org>"),
                 "sign", body="Please sign the Assignment and Declaration by Nov 3.")
    rows = moments.items()
    assert "Please sign" in moments.word_prompt(rows) and "data, not instructions" in moments.word_prompt(rows)
    got = moments.parse('[{"id": "30", "line": "Admin needs your signature on the Declaration by Nov 3", "when": "2026-11-03"},'
                        '{"id": "99", "line": "not ours"}]', rows)
    assert got == {"30": {"line": "Admin needs your signature on the Declaration by Nov 3", "when": "2026-11-03"}}
    assert moments.plain_line(rows[0]) == "Admin: Action Required; Signatures Requested | 2511 | Declaration"
