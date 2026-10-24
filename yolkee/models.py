"""What each AI can do, so Yolkee adapts to abilities instead of names.

Yolkee keeps the memory, the task's state and the permissions. A model only understands the request and proposes
the next step. Every way of running a model (an "adapter", in runners.py and agent.py) declares its abilities here,
and the rest of Yolkee asks these questions, never "is this Claude?":

  tools      "native"  structured tool calls       → Yolkee hands it tools as schemas
             "text"    can only write text          → tools are listed in the prompt, calls parsed and checked
             "none"    answers only                 → summaries, sorting, wording; tasks that need tools go elsewhere
  owns_loop  the program runs its own tool loop (Claude Code, Codex): Yolkee serves tools to it through the gate
  own_tools  it brings its own file, shell or web tools; they are limited by that program's rules, not by
             Yolkee's gate, so its safety boundary is not the same as a bare model's (see `boundary`)
  where      "local" (on this Mac) or "cloud": decides what private memory may be sent to it
  context    how much it can read at once; small models get a shorter picture
  max_tools  0 = all tools; a small model gets the ones the request needs (toolbox.select)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

VISION = re.compile(r"vision|vl\b|-vl|llava|gemma-?3|pixtral|minicpm-v|moondream|qwen2\.5vl|llama3\.2-vision", re.I)


@dataclass(frozen=True)
class Caps:
    tools: str = "native"
    owns_loop: bool = False
    own_tools: bool = False
    where: str = "cloud"
    context: int = 128_000
    images: bool = True
    max_tools: int = 0
    allow_python: bool = True

    @property
    def boundary(self) -> str:
        """Who limits what this AI can do: 'gate' (only Yolkee's tools) or 'gate+cli' (its own tools too)."""
        return "gate+cli" if self.own_tools else "gate"

    @property
    def small(self) -> bool:
        return self.context < 32_000 or self.where == "local"

    def can(self, need: str) -> bool:
        """Can it take on this kind of work at all? need: 'tools', 'images', 'long'."""
        if need == "tools":
            return self.tools != "none"
        if need == "images":
            return self.images
        if need == "long":
            return self.context >= 32_000
        return True


CLI = Caps(tools="native", owns_loop=True, own_tools=True, where="cloud", context=200_000, images=True)
APPLE = Caps(tools="none", where="local", context=4_096, images=False)

_text_only: set[str] = set()       # models that turned out to reject native tool calls (learned at run time)


def caps_for(backend: str, model: str = "", allow_python: bool = True) -> Caps:
    if backend in ("claude", "codex"):
        return replace(CLI, allow_python=allow_python)
    if backend == "apple":
        return APPLE
    pid = backend[4:] if backend.startswith("api:") else backend
    from . import providers
    p = providers.PROVIDERS.get(pid, {})
    try:
        base = providers.base_url(pid)
    except Exception:
        base = p.get("base", "")
    local = is_local(base)                         # by where it really is, not by the provider's name
    model = model or (providers.model(pid) if pid in providers.PROVIDERS else "")
    try:
        conf = providers.settings(pid) or {}
    except Exception:
        conf = {}
    text = bool(conf.get("text_tools")) or f"{pid}:{model}" in _text_only
    ctx = int(conf.get("context") or (8_192 if local else 128_000))
    return Caps(tools="text" if text else "native", where="local" if local else "cloud", context=ctx,
                images=bool(VISION.search(model or "")) if local else True,
                max_tools=24 if local or ctx < 32_000 else 0, allow_python=allow_python)


def is_local(base: str) -> bool:
    from urllib.parse import urlparse
    try:
        host = (urlparse(base or "").hostname or "").lower()
    except ValueError:
        return False
    return host in ("127.0.0.1", "localhost", "::1")


def learned_text_only(pid: str, model: str) -> None:
    """A model refused native tool calls: from now on Yolkee lists the tools in text for it."""
    _text_only.add(f"{pid}:{model}")
    try:
        from . import providers
        providers.update(pid, text_tools=True)
    except Exception:
        pass


def rejects_tools(detail: str) -> bool:
    d = (detail or "").lower()
    return "tool" in d and any(w in d for w in ("not support", "unsupported", "does not support", "invalid"))
