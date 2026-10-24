import pytest


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))


def test_phq9_scoring_bands_and_safety():
    from yolkee import mental
    r = mental.score("phq9", [0] * 9)
    assert r["score"] == 0 and r["level"] == "Minimal" and not r["safety"]
    assert mental.score("phq9", [1] * 9)["level"] == "Mild"            # 9
    assert mental.score("phq9", [2, 2, 2, 2, 2, 0, 0, 0, 0])["level"] == "Moderate"   # 10
    assert mental.score("phq9", [3] * 6 + [1, 0, 0])["level"] == "Moderately severe"  # 19
    assert mental.score("phq9", [3] * 9)["level"] == "Severe"
    assert mental.score("phq9", [0] * 8 + [1])["safety"] is True
    with pytest.raises(ValueError):
        mental.score("phq9", [0] * 8)
    with pytest.raises(ValueError):
        mental.score("phq9", [0] * 8 + [4])


def test_gad7_history_and_remove():
    from yolkee import mental
    assert mental.score("gad7", [3] * 7)["level"] == "Severe"
    r = mental.save("gad7", [1, 1, 1, 1, 1, 0, 0])
    assert r["score"] == 5 and r["level"] == "Mild"
    f = next(x for x in r["forms"] if x["key"] == "gad7")
    assert f["latest"]["score"] == 5 and len(f["history"]) == 1
    v = mental.remove(f["history"][0]["id"])
    assert not next(x for x in v["forms"] if x["key"] == "gad7")["history"]


def test_vaccines_and_procedures_edit():
    from yolkee import healthrecords as h
    p = h.dated_change("immunizations", {"name": "Flu", "date": "2026-10-01", "next_due": "2027-10-01"})
    assert p["immunizations"][0]["name"] == "Flu"
    p = h.dated_change("procedures", {"name": "Knee surgery", "date": "2024-03-02", "result": "Left knee"})
    assert p["procedures"][0]["result"] == "Left knee"
    p = h.dated_change("procedures", {"name": "Knee arthroscopy", "date": "2024-03-02"}, {"name": "Knee surgery", "date": "2024-03-02"})
    assert [x["name"] for x in p["procedures"]] == ["Knee arthroscopy"]
    with pytest.raises(h.RecordError):
        h.dated_change("conditions", {"name": "x"})


def test_records_refresh_keeps_vaccines_you_logged():
    from yolkee import healthrecords as h
    h.dated_change("immunizations", {"name": "Flu", "date": "2026-10-01"})
    p = h.save_profile(immunizations=[{"name": "Tdap", "date": "2020-05-01"}])
    assert {x["name"] for x in p["immunizations"]} == {"Flu", "Tdap"}
    p = h.save_profile(immunizations=[{"name": "Tdap", "date": "2020-05-01"}, {"name": "Flu", "date": "2026-10-01"}])
    assert [x["name"] for x in p["immunizations"]].count("Flu") == 1


def test_vaccines_are_read_from_reports():
    from yolkee import healthrecords as h
    t = ("Immunizations\nhuman papillomavirus vaccine\nLearn more about this\nDate Received:\nMar 05, 2024\n"
         "influenza virus vaccine, inactivated\nDate Received:\nNov 06, 2023\n"
         "SARS-CoV-2 (COVID-19) Pfizer-162b2 6, 7\nAuthor: Dr X Last Modified: 05/18/2023 10:15 AM\n  11/15/21\n  Given\n"
         "Coronavirus (COVID-19)\nNegative\nDate:\nJul 20, 2020\nTdap\nDate Received:\nAug 03, 2020\n"
         "Immunity to hepatitis B virus demonstrated by serologic test\nApr 11, 2022\n")
    got = {(v["name"], v["date"]) for v in h.vaccines_in_text(t)}
    assert got == {("HPV", "2024-03-05"), ("Flu", "2023-11-06"), ("COVID-19", "2021-11-15"), ("Tdap", "2020-08-03")}


def test_agent_vaccines_add_up_and_rules_teach_it():
    from yolkee import healthrecords as h
    h.save_profile(immunizations=[{"name": "Flu", "date": "2023-11-06"}])
    p = h.save_profile(immunizations=[{"name": "Tdap", "date": "2020-08-03"}])     # a later read with only Tdap
    assert {x["name"] for x in p["immunizations"]} == {"Flu", "Tdap"}
    h.dated_change("immunizations", remove={"name": "Flu", "date": "2023-11-06"})
    p = h.save_profile(immunizations=[{"name": "Flu", "date": "2023-11-06"}])        # removed by you: stays removed
    assert {x["name"] for x in p["immunizations"]} == {"Tdap"}
    assert "VACCINES:" in h.RULES and "date it was GIVEN" not in h.RULES and "the day it was GIVEN" in h.RULES


def test_inbox_counts_where_messages_came_from():
    from yolkee import mailindex, mailwatch
    k = mailindex.account_kind
    assert k("imap://me%40gmail.com@imap.gmail.com/INBOX") == "gmail"
    assert k("imap://me%40icloud.com@p42-imap.mail.me.com/INBOX") == "icloud"
    assert k("ews://AAMkAD.../Inbox") == "outlook" and k("imap://x@outlook.office365.com/INBOX") == "outlook"
    assert k("imap://me@imap.mail.yahoo.com/INBOX") == "yahoo" and k("imap://me@stateu.edu/INBOX") == "mail"
    st = {}
    mailwatch._stat(st, seen=2, src="gmail"); mailwatch._stat(st, seen=1, src="messages"); mailwatch._stat(st, kept=1)
    d = next(iter(st["stats"].values()))
    assert d["seen"] == 3 and d["kept"] == 1 and d["by"] == {"gmail": 2, "messages": 1}


def test_linkedin_and_x_messages_by_email_are_kept_and_counted():
    from yolkee import mailwatch as mw
    msg = {"from": "LinkedIn <messages-noreply@linkedin.com>", "subject": "Dana Lee sent you a new message"}
    promo = {"from": "LinkedIn <jobs-listings@linkedin.com>", "subject": "30 new jobs for Scientist"}
    xdm = {"from": "X <notify@x.com>", "subject": "Sam sent you a Direct Message"}
    body = "... Unsubscribe | Email preferences"
    assert mw.social_kind(msg) == "linkedin" and mw.social_kind(xdm) == "x" and mw.social_kind({"from": "a@gmail.com"}) == ""
    assert mw._bulk(msg, body) is False and mw._bulk(xdm, body) is False      # a person wrote to you
    assert mw._bulk(promo, body) is True                                     # LinkedIn's own promotions stay filtered


def test_inbox_groups_fill_from_todays_record():
    import time
    from yolkee import mailwatch as mw
    now = time.time()
    st = {"log": [{"id": "1", "ts": now, "src": "email"}, {"id": "2", "ts": now, "src": "email"},
                  {"id": "t3", "ts": now, "src": "text"}, {"id": "c4", "ts": now, "src": "call"},
                  {"id": "old", "ts": now - 3 * 86400, "src": "email"}]}
    st["stats"] = {time.strftime("%Y-%m-%d"): {"seen": 10, "kept": 1}}   # an old, inflated counter is ignored
    mw.save(st)
    t = mw.today_stats()
    assert t["groups"] == {"mail": 2, "messages": 1, "calls": 1} and t["seen"] == 4     # today's record, each once
