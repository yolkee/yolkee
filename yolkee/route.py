"""Which AI takes a request, when the user picked "Auto": decided by measured results, not by what a model says.

The answer the user reads comes from the best AI they have; the model on this Mac works behind it. It sorts
requests and mail, condenses private notes so only what a task needs reaches a cloud AI (privacy.minimal), and
turns identifiers into stand-ins (masks.py). It answers the user itself only for a kind of request it has passed
the tests for (evals.py) or keeps getting right in practice on the user's real requests (practice.py), or when it
is the only AI there is.

  triage   sorting, yes/no, "anything I should know"     → Apple's model, else the user's plan
  lookup   a simple "when / what / who"                    → the user's plan (it needs tools and judgment)
  rewrite  summarize, reword, translate, shorten           → Apple's model, else the user's plan
  draft · action · plan  writing a reply, booking, buying, comparing, several steps → the user's plan (Claude…)

A model that failed a kind doesn't get it. Each kind still needs the abilities it needs (models.Caps.can). If the
AI fails the task or gives no answer, the next stronger one picks it up; Yolkee's task state means nothing done
is done again.

Never a pay-per-use API the user didn't choose for this: only their plan, Apple's model, local models, and an
API key only if they turned on "use API keys in the background". The permission checks don't change with the
model: every AI goes through the same toolbox and gate.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

KINDS = ("triage", "lookup", "rewrite", "draft", "action", "plan")
NEEDS = {"triage": (), "lookup": ("tools",), "rewrite": (), "draft": ("tools",), "action": ("tools",),
         "plan": ("tools", "long")}
HOMES = {"triage": ("apple", "plan"), "lookup": ("plan",), "rewrite": ("apple", "plan"),
         "draft": ("plan",), "action": ("plan",), "plan": ("plan",)}
PASS = 0.8

_RULES = [
    ("rewrite", r"\b(summari[sz]e|summary|tl;?dr|reword|rewrite|rephrase|translate|shorten|polish|proofread)\b|总结|翻译|润色|改写|缩短"),
    ("plan", r"\b(plan|itinerary|compare|research|figure out|organi[sz]e|budget for|strategy)\b|计划|比较|研究"),
    ("action", r"\b(send|text|email|reply|book|order|buy|pay|cancel|delete|add|schedule|remind|move|call)\b|发|订|买|删|提醒"),
    ("draft", r"\b(draft|write|word it|compose)\b|写"),
    ("lookup", r"\b(when|what|where|who|which|find|show|did|how much|how many|my)\b|什么|哪|谁|几|多少|找"),
]


def kind_of(prompt: str) -> str:
    p = str(prompt or "").lower()
    for k, rx in _RULES:
        if re.search(rx, p):
            return k
    return "triage" if len(p) < 400 else "plan"


ASK = ("Sort this request into one word. triage: sorting or a quick yes/no or \"anything I should know\". "
       "lookup: find or check one thing. rewrite: summarize, reword or translate text. draft: write a message. "
       "action: send, book, buy, pay, add, delete or change something. plan: compare, research or several steps. "
       "Answer with the word only.")


def classify(cfg, prompt: str, timeout: float = 4.0) -> str:
    """The kind of a request, judged by the model on this Mac (it reads the request, nothing leaves the Mac). If
    there's none, or it's slow or unsure, the word rules above decide."""
    import urllib.request
    from . import models, providers
    try:
        pid = next((p for p in providers.configured() if models.is_local(providers.base_url(p))), None)
    except Exception:
        pid = None
    if not pid or not str(prompt or "").strip():
        return kind_of(prompt)
    msgs = [{"role": "system", "content": ASK}, {"role": "user", "content": str(prompt)[:1500]}]
    base, model = providers.base_url(pid), providers.model(pid)
    if pid == "ollama":                                    # Ollama's own API can switch thinking off: one word, fast
        url = base[:-3] + "/api/chat" if base.endswith("/v1") else base + "/api/chat"
        body = {"model": model, "messages": msgs, "stream": False, "think": False, "keep_alive": "30m",
                "options": {"num_predict": 6, "temperature": 0}}
    else:
        url, body = base + "/chat/completions", {"model": model, "messages": msgs, "max_tokens": 6, "temperature": 0}
    try:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            j = json.loads(r.read())
        text = (j.get("message") or ((j.get("choices") or [{}])[0].get("message")) or {}).get("content", "")
    except Exception:
        return kind_of(prompt)
    word = re.findall(r"[a-z]+", str(text).lower())
    return word[0] if word and word[0] in KINDS else kind_of(prompt)


def results(cfg) -> dict:
    """backend → {kind: share of cases passed}, from the last test run of each (evals.py)."""
    from . import providers
    out = {}
    for f in (Path(cfg.work_root) / "evals").glob("*.json"):
        try:
            j = json.loads(f.read_text())
            b = j["backend"]
            if j.get("model") and b.startswith("api:") and j["model"] != providers.model(b[4:]):
                continue                                   # a different model now: its old results don't count
            out[b] = j.get("by_kind", {})
        except (OSError, ValueError, KeyError):
            continue
    try:                                                   # practice on the user's real requests counts more
        from . import models, practice, runners
        from .db import DB
        db = DB(cfg.db_path)
        for b in runners.available(cfg):
            if b.startswith("api:") and models.caps_for(b).where == "local":
                real = practice.scores(db, b, providers.model(b[4:]))
                if real:
                    out[b] = {**out.get(b, {}), **real}
    except Exception:
        pass
    return out


def _rank(backend: str) -> int:
    """Cheapest and most private first: Apple's model, local models, the user's plans, and pay-per-use keys last."""
    from . import models
    if backend == "apple":
        return 0
    if models.caps_for(backend).where == "local":
        return 1
    return 3 if backend.startswith("api:") else 2


def candidates(cfg) -> list[str]:
    """The AIs Auto may use. A pay-per-use key only if the user turned on "Auto may use my API keys"."""
    from . import models, runners, switches
    have = runners.available(cfg)
    ok = [b for b in have if not b.startswith("api:") or models.caps_for(b).where == "local" or switches.get("auto_api")]
    return sorted(ok, key=_rank)


def home_of(backend: str) -> str:
    from . import models
    return "apple" if backend == "apple" else "local" if models.caps_for(backend).where == "local" else "plan"


def choose(cfg, prompt: str, kind: str = "") -> str | None:
    from . import models
    kind = kind if kind in KINDS else kind_of(prompt)
    needs = NEEDS[kind]
    if kind == "rewrite" and len(prompt) < 300 and re.search(r"mail|message|text from|file|document|note|邮件|短信|文件", prompt, re.I):
        needs = ("tools",)                             # "summarize Dana's email": it has to fetch it first
    scores = results(cfg)
    have = candidates(cfg)
    homes = list(HOMES[kind])
    if "local" not in homes and any(home_of(b) == "local" and scores.get(b, {}).get(kind, 0) >= PASS for b in have):
        homes.insert(0, "local")                       # a model on this Mac that passed this kind: it may do it
    for home in homes:
        for b in have:
            if home_of(b) != home or not all(models.caps_for(b).can(n) for n in needs):
                continue
            if scores.get(b, {}).get(kind, 1.0) < PASS:    # tested and failed this kind
                continue
            return b
    return have[-1] if have else None


def escalate(cfg, failed: str, kind: str = "") -> str | None:
    """The next AI to try after one that failed: as strong or stronger, able to do this kind of request, and not
    one that failed its tests for it. None if there's no such AI."""
    from . import models
    have = candidates(cfg)
    if failed not in have:
        return None
    scores = results(cfg)
    needs = NEEDS.get(kind, ())
    for b in have:
        if b == failed or _rank(b) < _rank(failed):
            continue
        if not all(models.caps_for(b).can(n) for n in needs) or scores.get(b, {}).get(kind, 1.0) < PASS:
            continue
        if _rank(b) == _rank(failed) and home_of(b) != "plan":     # one plan can stand in for another
            continue
        return b
    return None
