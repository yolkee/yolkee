"""Prove a phone number or email is yours before Yolkee treats it as yours.

Email: a 6-digit code sent from your own Mail. Phone: a code sent by iMessage/SMS from the Messages app on your Mac.
"""
from __future__ import annotations

import hashlib
import re
import secrets
import subprocess
import time

from . import mailer

EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]{2,}$")
_pending: dict[str, dict] = {}


class VerifyError(ValueError):
    pass


def clean_phone(v: str) -> str:
    v = v.strip()
    digits = re.sub(r"\D", "", v)
    if len(digits) < 8 or len(digits) > 15:
        raise VerifyError("That doesn't look like a phone number. Include the country code, like +1.")
    if v.startswith("+"):
        return "+" + digits
    return ("+" + digits) if len(digits) > 10 else ("+1" + digits)


def _send_imessage(phone: str, text: str) -> None:
    script = '''on run argv
  set theNumber to item 1 of argv
  set theText to item 2 of argv
  tell application "Messages"
    try
      set s to 1st account whose service type = iMessage
      send theText to participant theNumber of s
    on error
      set s to 1st account whose service type = SMS
      send theText to participant theNumber of s
    end try
  end tell
end run'''
    p = subprocess.run(["osascript", "-e", script, phone, text], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        err = p.stderr.strip()
        if "-1743" in err or "Not authorized" in err:
            raise VerifyError("Yolkee isn't allowed to use Messages yet. On your Mac, allow it in System Settings → "
                              "Privacy & Security → Automation, then try again.")
        raise VerifyError("Couldn't send the text. Make sure Messages on your Mac is signed in with your Apple ID, or verify your email instead.")


def start(kind: str, value: str, mail_from: str = "") -> str:
    code = f"{secrets.randbelow(1_000_000):06d}"
    text = f"Your Yolkee code is {code}. If you didn't ask for it, ignore this."
    if kind == "email":
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise VerifyError("That doesn't look like an email address.")
        try:
            mailer.send_email([value], "Your Yolkee code", text, None, mail_from)
        except mailer.MailError as e:
            raise VerifyError(f"Couldn't send the email. {e}")
    elif kind == "phone":
        value = clean_phone(value)
        _send_imessage(value, text)
    else:
        raise VerifyError("Unknown kind")
    _pending[kind] = {"value": value, "hash": hashlib.sha256(code.encode()).hexdigest(), "exp": time.time() + 600,
                      "tries": 0}
    return value


def check(kind: str, code: str) -> str:
    p = _pending.get(kind)
    if not p or p["exp"] < time.time():
        raise VerifyError("That code expired. Send a new one.")
    p["tries"] += 1
    if p["tries"] > 5:
        _pending.pop(kind, None)
        raise VerifyError("Too many tries. Send a new code.")
    if hashlib.sha256(re.sub(r"\D", "", code).encode()).hexdigest() != p["hash"]:
        raise VerifyError("That code isn't right.")
    _pending.pop(kind, None)
    return p["value"]
