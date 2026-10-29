"""The speak-up evaluation stays at 100%: every made-up case of explicit, implicit and changing intent, and when to
speak, comes out as it should (yolkee/proactive_eval.py; add a case whenever a real miss shows up)."""
from yolkee import proactive_eval


def test_every_case_comes_out_right():
    res = proactive_eval.run()
    print(proactive_eval.report(res))
    assert {r["cat"] for r in res} == {"explicit", "implicit", "dynamic"} and sum(r["timing"] for r in res) >= 12
    assert all(r["ok"] for r in res), proactive_eval.report(res)
