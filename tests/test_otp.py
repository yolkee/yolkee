"""Sign-in codes are picked out of new mail and texts (not years, prices or phone numbers)."""
from yolkee import otp


def test_pick():
    assert otp.pick("Your Oura verification code is 352804. It expires in 10 minutes.") == "352804"
    assert otp.pick("352804 is your login code") == "352804"
    assert otp.pick("Your WHOOP code: 4821") == "4821"
    assert otp.pick("验证码：582913，5分钟内有效") == "582913"
    assert otp.pick("See you in 2026! Total $1234.50") == ""
    assert otp.pick("Call me at 617-555-0100 tomorrow") == ""
    assert otp.pick("Meeting moved to 3pm, room 4120") == ""


def test_find_prefers_the_site(monkeypatch):
    from yolkee import mailindex, messages
    monkeypatch.setattr(mailindex, "_rows", lambda w, a, n: [
        {"id": "1", "ts": 100, "from": "Bank <no-reply@bank.com>", "subject": "Your code is 111111"},
        {"id": "2", "ts": 90, "from": "Oura <hello@ouraring.com>", "subject": "Your Oura sign-in code is 352804"}])
    monkeypatch.setattr(messages, "incoming_since", lambda ts, n: [])
    assert otp.find("cloud.ouraring.com", 0) == {"code": "352804", "source": "email", "from": "Oura"}
