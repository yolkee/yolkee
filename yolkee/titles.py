"""Short chat titles: a few words, never a whole prompt. Keeps the chat list, sidebar and drawer clean."""
from __future__ import annotations

import re

MAX = 30
_LEAD = re.compile(r"^(?:(?:hey|hi|ok(?:ay)?|so)\b[\s,]*)?(?:yolkee|yolkee)?[\s,:]*"
                   r"(?:(?:please|pls|can you|could you|would you|will you|i want you to|i'd like you to|i need you to|"
                   r"help me(?: to)?|i want to|i need to|let's|lets)\s+)*", re.I)
_SMALL = {"a", "an", "the", "my", "me", "for", "to", "of", "and", "or", "in", "on", "with", "at", "by", "from", "about",
          "near", "into", "over", "before", "after", "via", "like", "that", "which", "so", "but", "if", "is", "are", "good"}


def short(text: str, max_len: int = MAX) -> str:
    t = " ".join(str(text or "").split("\n")[0].split())
    if not t:
        return "New chat"
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", t):          # Chinese / Japanese: the first clause, a few characters
        t = re.split(r"[\u3002\uff01\uff1f\uff0c,.!?\uff1a:\uff1b;\uff08(]", t)[0].strip() or t
        return t[:12] + ("…" if len(t) > 12 else "")
    t = _LEAD.sub("", t).strip() or t
    t = re.sub(r"\s*\([^)]*\)?", "", t)                           # (details) never belong in a title
    first = re.split(r"(?<=[A-Za-z0-9)\"']{2})[.?!:;]\s|\s[-—–]\s|,\s", t)[0].strip(" .?!:;,")
    if len(first.split()) >= 2:
        t = first
    t = t.replace('"', "").replace("“", "").replace("”", "")
    if len(t) > max_len:
        words, out = t.split(), []
        for w in words:
            if len(" ".join(out + [w])) > max_len:
                break
            out.append(w)
        while out and out[-1].lower() in _SMALL:
            out.pop()
        t = " ".join(out) or t[:max_len]
    return t[:1].upper() + t[1:]
