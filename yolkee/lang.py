"""Which language Yolkee writes in.

Everything Yolkee writes on its own (the Home line, briefs, notifications, reports, memory) is in English, like the
buttons and menus. The one exception is the conversation: a reply is in the language the message was written in, so
if you write in Chinese (or anything else), the answer comes back in it (prompts.py, identity.py). News can be in
Chinese if you picked that in the News quiz.
"""
from __future__ import annotations


def rule(db=None) -> str:
    """The line every prompt for something Yolkee writes on its own carries."""
    return "Write in English; translate any name or title that isn't in English."
