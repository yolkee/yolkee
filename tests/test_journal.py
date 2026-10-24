"""Learning from you (hard rule): every interaction is written down as plain text (never secrets), and the AI turns it
into Memory facts and Soul lessons — without ever touching the parts of Soul you wrote."""
import asyncio
import json

from yolkee import journal, switches
from yolkee.identity import Identity


def test_what_gets_written_down():
    d = journal.describe
    assert d("POST", "/api/goals", {"title": "Read 20 minutes", "times": ["21:00"]}) == "Goals: goals — Read 20 minutes; times: 21:00"
    # an ask: only that it happened, never your words (in any language); what was done comes as a short English line
    assert d("POST", "/api/tasks", {"prompt": "Plan a weekend getaway for me", "new_chat": True}) == "Asked Yolkee"
    assert d("POST", "/api/tasks", {"prompt": "我可以从Uber eat上order吗", "label": "Order lunch"}) == "Asked Yolkee: Order lunch"
    assert journal.done_line(["Web search: 星巴克 near me", "Open https://snackwave.co/store", "Ask you to approve: $17.40",
                              "Read messages with Mom"]) == "Did: Web search · Open snackwave.co · Ask you to approve · Read messages"
    assert "aisle" in d("POST", "/api/prefs/travel", {"seat": "aisle", "quiz": True})
    assert d("POST", "/api/people/sam", {"note": "Allergic to nuts"}) == "People: people sam"   # your note itself isn't copied
    # never: secrets, sign-ins, the vault, wallet, health documents, devices, GETs
    for p, b in [("/api/logins", {"password": "x"}), ("/api/vault/add", {"value": "123"}), ("/api/wallet/card", {"number": "4111"}),
                 ("/api/health/records/upload", {"text": "lab"}), ("/api/login", {"code": "123456"}), ("/api/devices/x", {})]:
        assert d("POST", p, b) == "", p
    assert d("GET", "/api/goals", None) == ""
    line = d("POST", "/api/prefs/shopping", {"brands": ["Uniqlo"], "card_number": "4111", "pin": "1234", "otp_code": "9"})
    assert "Uniqlo" in line and "4111" not in line and "1234" not in line


def test_journal_keeps_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    journal.record("Goals: check — status: done")
    journal.record("")
    assert [e["line"] for e in journal.entries()] == ["Goals: check — status: done"]


def test_soul_learned_section_never_touches_your_words():
    mine = "# Soul\n\n## How to talk to me\n- Lead with the answer.\n\n## Boundaries\n- Never buy without asking.\n"
    s1 = journal.with_rules(mine, ["Keep drafts short", "Aisle seats"])
    assert s1.startswith(mine.rstrip()) and journal.learned_rules(s1) == ["Keep drafts short", "Aisle seats"]
    s2 = journal.with_rules(s1, ["Keep drafts short"])
    assert journal.learned_rules(s2) == ["Keep drafts short"] and "Lead with the answer." in s2 and "Never buy without asking." in s2
    assert s2.count(journal.LEARNED) == 1


def test_reflect_saves_memory_and_soul(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    from yolkee import runners

    class R:
        no_tools = False

        async def run(self, tid, prompt, cwd, ev):
            assert "Asked: Plan a weekend getaway" in prompt and "LESSONS" in prompt
            return type("Res", (), {"ok": True, "text": 'Sure. {"remember": ["Likes weekend getaways", "Prefers aisle seats"], '
                                                         '"lessons": ["Keep travel plans to 3 options"]}'})()
    monkeypatch.setattr(runners, "pick_background", lambda cfg, **k: "claude")
    monkeypatch.setattr(runners, "make", lambda cfg, b, db: R())
    monkeypatch.setattr(runners, "cleanup_gate", lambda cfg, t: None)
    idt = Identity(tmp_path)
    core = type("Core", (), {"identity": idt, "db": None, "cfg": type("Cfg", (), {"work_root": tmp_path})()})()
    for x in ["Asked: Plan a weekend getaway for me", "Travel: prefs — seat: aisle", "Decided: reject — kind: send_email",
              "Goals: check — status: done", "Food: meals", "People: note — Loves Thai food"]:
        journal.record(x)
    out = asyncio.run(journal.reflect(core))
    assert out["remembered"] == 2 and out["lessons"] == 1
    assert {"Likes weekend getaways", "Prefers aisle seats"} <= {f["text"] for f in idt.facts()}
    assert "Keep travel plans to 3 options" in idt.read("soul") and "Lead with the answer" in idt.read("soul")
    assert asyncio.run(journal.reflect(core))["skipped"]            # nothing new: nothing to learn


def test_every_ai_gets_the_rule(tmp_path):
    assert "LEARNING RULE" in Identity(tmp_path).prompt_block()


def test_every_ai_keeps_it_clean(tmp_path):
    p = Identity(tmp_path).prompt_block()
    assert "CLEAN RULE" in p and "One thing the user asks = one reply" in p


def test_old_lines_become_english(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps({"ts": 1, "line": x}, ensure_ascii=False) + "\n" for x in
        ["Asked: tasks — 近吗", "Asked: tasks — Search my email", "Shopping: buy — 星巴克咖啡", "People: people invite"]), encoding="utf-8")
    assert [e["line"] for e in journal.entries()] == ["Asked Yolkee", "Asked Yolkee", "Shopping: buy", "People: people invite"]
    assert "近" not in (tmp_path / "journal.jsonl").read_text(encoding="utf-8")
