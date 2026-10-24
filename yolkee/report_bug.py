"""Report a problem: a short, private-by-default report the person reads in full before sending anything.

Nothing is sent by Yolkee. The phone opens a pre-filled report on GitHub (or an email) and the person sends it
themselves. Technical details are optional, and scrubbed first: email addresses, phone numbers, names in folder
paths, web addresses and long codes are replaced, so a report never carries someone's private data.
"""
from __future__ import annotations

import platform
import re

from . import switches

REPO = "https://github.com/yolkee/yolkee"        # the public project; set "repo_url" in switches.json for a fork


def repo_url() -> str:
    u = str(switches.get("repo_url") or REPO).rstrip("/")
    return u if re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", u) else REPO


def scrub(text: str, extra: list[str] | None = None) -> str:
    """No emails, links, host names (your Tailscale name), folder paths, numbers or long codes; and the names you
    pass in `extra` (yours, your assistant's, people you know) are taken out too."""
    t = str(text or "")
    for w in sorted({x.strip() for x in (extra or []) if x and len(x.strip()) >= 3}, key=len, reverse=True):
        t = re.sub(re.escape(w), "[name]", t, flags=re.I)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", t)
    t = re.sub(r"\b[a-z][a-z0-9+.-]*://\S+", "[link]", t, flags=re.I)
    t = re.sub(r"\b[\w-]+(\.[\w-]+)*\.(ts\.net|local|lan|home|internal|localhost)\b", "[host]", t, flags=re.I)
    t = re.sub(r"\b(?:[\w-]+\.)+(?:com|org|net|edu|gov|io|co|me|app|dev|ai|us|uk|cn|de|fr|ca)\b", "[site]", t, flags=re.I)
    t = re.sub(r"(/Users/|~/|/Volumes/|/private/)\S*", "[path]", t)
    t = re.sub(r"(?<!\d)\+?\d[\d\s().-]{3,}\d(?!\d)", "[number]", t)
    t = re.sub(r"\b\d{5}(?:-\d{4})?\b", "[number]", t)
    t = re.sub(r"\b\w*\d\w*-\w*\d\w*\b", "[number]", t)              # building and room numbers like 46-3160
    t = re.sub(r"\b[A-Za-z0-9_-]{20,}\b", "[code]", t)
    return t


def _log_line(line: str) -> str:
    """A log line cut down to what helps fix a bug and can't name anyone: the level, the part of Yolkee, and the
    plain words of the message (capitalised words, quotes and anything odd become …; error class names stay)."""
    m = re.match(r"\S+(?: [\d:,.]+)? (WARNING|ERROR|CRITICAL|INFO) (.*)", line)
    if not m:
        return "Traceback" if "Traceback" in line else (re.findall(r"\b\w+(?:Error|Exception)\b", line) or ["…"])[0]
    lvl, msg = m.groups()
    msg = re.sub(r"(['\"]).*?\1", "…", scrub(msg))
    keep = [w if re.fullmatch(r"[a-z]+|[a-z]+[.,:;]?|\[\w+\]|\d{1,4}|[()=/-]|\w*(Error|Exception|Warning)", w) else "…"
            for w in msg.split()]
    return f"{lvl} " + re.sub(r"(… )+…", "…", " ".join(keep))[:160]


def recent_errors(n: int = 12) -> list[str]:
    try:
        lines = (switches.home() / "yolkee.log").read_text(errors="replace").splitlines()[-4000:]
    except OSError:
        return []
    keep = [l for l in lines if re.search(r" (WARNING|ERROR|CRITICAL) |Traceback|Error:", l)]
    return [_log_line(l) for l in keep[-n:]]


def details(version: str, ai: str) -> dict:
    mac = platform.mac_ver()[0] or platform.platform()
    return {"version": version, "macos": mac, "chip": platform.machine(), "ai": ai, "errors": recent_errors(),
            "repo": repo_url()}
