"""Turn AI tool failures into clear error codes with plain-English explanations."""
from __future__ import annotations

import re

_RULES: list[tuple[str, re.Pattern]] = [
    ("QUOTA_EXHAUSTED", re.compile(
        r"usage limit|hit your limit|limit reached|usage_limit|rate.?limit|out of (usage|credits)|"
        r"weekly limit|resets? (at|in)|quota", re.I)),
    ("AUTH_REQUIRED", re.compile(
        r"not logged in|please run /login|codex login|invalid api key|authenticat|unauthori[sz]ed|\b401\b|"
        r"oauth token|token (has )?expired|sign in again", re.I)),
    ("NETWORK", re.compile(
        r"ENOTFOUND|ECONNRESET|ETIMEDOUT|network error|connection (refused|error|reset)|overloaded|\b529\b|\b503\b|"
        r"stream disconnected", re.I)),
]

EXPLAIN = {
    "QUOTA_EXHAUSTED": "Your {ai} plan hit its limit. I never switch to paid API billing on my own. "
                       "Try again later, or use another AI.",
    "AUTH_REQUIRED": "{ai} is signed out on your Mac. Sign in again in Profile → AI, then try again.",
    "SIRI_LOCKED": "With Face ID Lock on, Siri can't use {ai}, because it can read files on your Mac. Open Yolkee to ask this, or choose Claude or Apple Intelligence.",
    "API_KEY_LOGIN": "{ai} is using an API key, which bills per use, so I didn't run it. Sign in with your plan in Profile → AI.",
    "API_AUTH": "{ai} didn't accept the API key. Check it in Profile → AI.",
    "API_QUOTA": "Your {ai} account is out of credit or busy. Try again in a minute, or use another AI.",
    "API_MODEL": "{ai} doesn't know that model. Pick another one in Settings.",
    "NETWORK": "The connection dropped. Try again in a minute.",
    "TIMEOUT": "This took too long, so I stopped. Try it in smaller steps.",
    "APPLE_AI": "Apple Intelligence didn't answer. Check that the “Yolkee AI” Shortcut runs on your Mac and Apple Intelligence is on.",
    "CANCELLED": "You stopped this.",
    "MAX_TURNS": "This needed more steps than allowed. Tap Keep Going.",
    "EMPTY_ANSWER": "This AI gave no answer. Try again, or pick a stronger AI.",
    "CLI_NOT_FOUND": "{ai} isn't installed on this Mac. Open Settings.",
    "NO_BACKEND": "Add an AI in Settings first.",
    "SERVICE_RESTARTED": "Yolkee restarted while this was running. Tap Continue to pick up where it stopped.",
    "AI_ERROR": "Something went wrong. Try again.",
    "HANDED_OVER": "{ai} couldn't finish this, so a stronger AI is picking it up from here.",
    "UNKNOWN": "Something went wrong. Try again.",
}

AI_NAMES = {"claude": "Claude", "codex": "ChatGPT", "apple": "Apple Intelligence"}


def ai_name(backend: str | None) -> str:
    if backend and backend.startswith("api:"):
        from .providers import PROVIDERS
        p = PROVIDERS.get(backend[4:])
        return p["name"] if p else "The AI"
    return AI_NAMES.get(backend or "", "The AI")


def explain(code: str | None, backend: str | None = None) -> str:
    if not code:
        return ""
    return EXPLAIN.get(code, code).replace("{ai}", ai_name(backend))


def classify(text: str, subtype: str | None = None) -> str:
    if subtype == "error_max_turns":
        return "MAX_TURNS"
    for code, pat in _RULES:
        if pat.search(text or ""):
            return code
    if subtype and subtype.startswith("error"):
        return "AI_ERROR"
    return "UNKNOWN"
