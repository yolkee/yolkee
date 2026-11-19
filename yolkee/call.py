"""A call with Yolkee: you talk, it answers in a moment, out loud, and you can cut in at any time.

- Your voice comes in as it's spoken (the page sends the sound every fraction of a second), and the Mac turns it
  into words as you go, so you see them while you talk. Nothing leaves the Mac for this.
- When you stop, a quick pass of your AI answers like a person on the phone: a sentence or two, no lists. It has no
  tools, so it can't do anything by itself.
- Real work (your mail, a search, a booking, writing or sending something) goes to Yolkee as a normal request in the
  same chat, with the usual approvals; the call goes on meanwhile, and when it's done Yolkee tells you on the call.
- What was said is kept in the chat, a line each, so you can read it back after hanging up.
"""
from __future__ import annotations

import logging
import re
import secrets
import time
from pathlib import Path

log = logging.getLogger("yolkee.call")

RATE = 16000
TURNS = 12                    # what the quick pass remembers of the call
MAX_UTTER = RATE * 2 * 60     # one turn: a minute of sound at most
TAIL = RATE * 2 * 1           # the pause that ends a turn: words heard up to it are the whole turn
CALLS: dict[str, dict] = {}


def usual_lang(prompts: list[str]) -> str:
    """The language you usually write to Yolkee in: what a call hears you in first."""
    from .tts import language
    langs = [language(t) for t in prompts if t and t.strip()]
    return "zh" if langs.count("zh") * 2 >= max(1, len(langs)) else "en"


def start(thread: int, lang: str = "zh") -> dict:
    for k in [k for k, c in CALLS.items() if time.time() - c["at"] > 3600]:
        CALLS.pop(k, None)
    cid = secrets.token_urlsafe(9)
    CALLS[cid] = {"id": cid, "thread": thread, "pcm": bytearray(), "said": "", "lang": lang, "turns": [],
                  "jobs": {}, "at": time.time(), "busy": False, "heard_len": 0, "ulang": "",
                  "base": lang}
    return CALLS[cid]


def get(cid: str) -> dict | None:
    c = CALLS.get(cid or "")
    if c:
        c["at"] = time.time()
    return c


def samples(pcm: bytes):
    import numpy as np
    return np.frombuffer(bytes(pcm[: len(pcm) // 2 * 2]), dtype="<i2").astype(np.float32) / 32768.0


def clean(text: str) -> str:
    """Words to say out loud: no markdown, links or emoji."""
    t = re.sub(r"https?://\S+", "", text or "")
    t = re.sub(r"[*_#`>|~\[\]]", "", t)
    t = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]", "", t)
    return re.sub(r"\s+", " ", t).strip()


_OPEN = re.compile(r"^\s*(?:(?:好的好的|好的呢|好的|好嘞|好吧|好滴|嗯嗯|嗯好的|没问题|行嘞|收到|明白了|了解)[,，。.!！、…\s]+)+", re.I)


def unopen(say: str) -> str:
    """No "好的, 好的," at the start of every answer: it sounds like a machine. The rest says it."""
    rest = _OPEN.sub("", say or "", count=1).strip()
    return rest if len(rest) >= 2 else say


def parse(reply: str) -> tuple[str, str]:
    """The quick pass's answer: what to say, and the work to hand to Yolkee (after DO:), if any."""
    say, do = [], ""
    for ln in (reply or "").splitlines():
        m = re.match(r"\s*DO\s*[:：]\s*(.+)", ln)
        if m:
            do = m.group(1).strip()
        elif ln.strip():
            say.append(ln.strip())
    return unopen(clean(" ".join(say))), do


def brain_prompt(c: dict, heard: str, who: str, name: str) -> str:
    talk = "\n".join(f"{'Me' if w == 'me' else name}: {t}" for w, t in c["turns"][-TURNS:])
    jobs = "\n".join(f"- {j['title']} ({j['state']})" for j in c["jobs"].values()) or "- nothing"
    return (f"You are {name}, my personal assistant, on a live voice call with me. Talk the way a friend who works "
            "for me would on the phone: warm, quick, natural. Reply with 1 to 3 short spoken sentences, never a list, "
            "markdown, link or emoji, in the language I just spoke (Chinese → 简体中文 spoken style).\n"
            "You have no tools on this call. If what I ask needs real work (looking something up, the news, weather, "
            "my mail, calendar, messages, health, files, booking, buying, writing or sending anything), don't guess or "
            "pretend: say in a few words that you're on it, and end with one more line: `DO: <the whole request as a "
            "clear instruction for my assistant, in my language>`. Never send again what's already in progress below. "
            "We keep talking while it works; never say it's done before it is. Small talk, quick opinions and what you already know about me need no DO line.\n\n"
            f"About me:\n{who[:2500]}\n\nWork in progress on this call:\n{jobs}\n\n"
            f"The call so far:\n{talk or '(just started)'}\n\nMe: {heard}\n{name}:")


def report_prompt(c: dict, title: str, result: str, waiting: bool, name: str) -> str:
    lang = "简体中文" if c.get("lang") == "zh" else "English"
    return (f"You are {name}, on a live voice call with me. Earlier on the call I asked: “{title}”. It's now done, "
            f"and here is the result:\n{result[:3500]}\n\n"
            + ("It is waiting for my OK on an approval card on my screen; say so.\n" if waiting else "")
            + f"Tell me in 1 to 3 short spoken sentences, in {lang}, what came of it: the key facts or numbers, "
            "nothing else. No list, markdown, link or emoji. Go straight to the answer. Never open with “好的”, “Okay”, “Sure” or “Got it”; just say it, like a friend would.")


async def think(core, prompt: str) -> str:
    """One quick pass of your AI, words only."""
    from . import runners
    backend = runners.pick_background(core.cfg, prefer_apple=False)
    if not backend:
        return ""
    r = runners.make(core.cfg, backend, core.db)
    r.no_tools = True
    r.quick = True                # a call can't wait: the fastest model

    async def quiet(k, t):
        return None
    wd = Path(core.cfg.work_root) / "tasks" / "call"
    try:
        res = await r.run(0, prompt, wd, quiet)
    finally:
        runners.cleanup_gate(core.cfg, 0)
    return (res.text or "").strip() if res.ok else ""
