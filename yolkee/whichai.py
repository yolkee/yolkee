"""Which AI Yolkee uses: one cloud AI and at most one AI on this Mac, both picked in Profile → AI.

Everything the person asks goes to the cloud AI (Claude, ChatGPT, or an API key). The local one (an Ollama or
LM Studio model, or Apple's) does only what Yolkee keeps on this Mac anyway: private background passes such as
sorting mail. Nothing switches by itself: when the cloud AI can't run a task, the failure offers the other AI for
that one task (chat.js "Use … This Time"), and the person taps it.

Other AIs found on this Mac stay found (runners.detected): they're listed in the picker, nothing is deleted.

Saved in switches.json:
  cloud_ai   a backend id ("claude", "codex", "api:openai"…); None until picked
  local_ai   a backend id ("api:ollama", "apple"…), "" for Off; None until picked
The first time, the picks are made from what was there before: the default AI if one was set, else the first in the
old order that wasn't switched off (for the Mac, a local model before Apple's: it's the one that sorts mail).
"""
from __future__ import annotations

NAMES = {"claude": "Claude", "codex": "ChatGPT", "apple": "Apple Intelligence"}


def where(backend: str) -> str:
    from . import models
    try:
        return models.caps_for(backend).where
    except Exception:
        return "cloud"


def name(backend: str) -> str:
    """What the person calls it: Claude, ChatGPT, OpenAI, the local model's name."""
    from . import providers
    if not backend:
        return ""
    if backend in NAMES:
        return NAMES[backend]
    pid = backend[4:] if backend.startswith("api:") else backend
    if pid not in providers.PROVIDERS:
        return backend
    if where(backend) == "local":
        return providers.model(pid) or providers.PROVIDERS[pid]["name"]
    return providers.PROVIDERS[pid]["name"]


def fact(backend: str) -> str:
    """One short fact for the picker row."""
    from . import providers
    if backend in ("claude", "codex"):
        return "Your plan"
    if backend == "apple":
        return "Free and private"
    pid = backend[4:]
    if where(backend) == "local":
        return providers.PROVIDERS.get(pid, {}).get("name", "")
    m = providers.model(pid) if pid in providers.PROVIDERS else ""
    return " · ".join(x for x in (m, "Pay per use") if x)


def _first(found: list[str], off: set, default: str) -> str:
    if default in found:
        return default
    return next((b for b in found if b not in off), "")


def chosen(cfg) -> tuple[str, str]:
    """(cloud AI, local AI) in use right now; "" for none. Makes the first picks once (see above), and keeps
    cfg.default_backend the cloud AI, so every reader of it agrees."""
    from . import runners, switches
    found = runners.detected(cfg)
    clouds = [b for b in found if where(b) == "cloud"]
    locs = [b for b in found if where(b) == "local"]
    locs = [b for b in locs if b != "apple"] + [b for b in locs if b == "apple"]   # a local model first, then Apple's
    sw = switches.load()
    off, default = set(sw.get("ai_off") or []), cfg.default_backend
    cloud, local = sw.get("cloud_ai"), sw.get("local_ai")
    if cloud is None and clouds:                          # first time: from the old default and switches
        cloud = _first(clouds, off, default) or clouds[0]
        switches.put("cloud_ai", cloud)
    if local is None and locs:
        local = _first(locs, off, default)                # every one was off before: Off
        switches.put("local_ai", local)
    if cloud not in clouds:                               # gone from this Mac (removed, uninstalled): the next one
        cloud = clouds[0] if clouds else ""               # there, until it comes back
    if local and local not in locs:
        local = locs[0] if locs else ""
    cfg.default_backend = cloud or local or "auto"
    return cloud or "", local or ""


def in_use(cfg) -> list[str]:
    """The chosen cloud AI, then the chosen local one."""
    return [b for b in chosen(cfg) if b]


def choose(cfg, backend: str) -> None:
    """Use this AI: it becomes the cloud AI or the local one, by where it runs. "local:off" turns local off."""
    from . import runners, switches
    if backend == "local:off":
        switches.put("local_ai", "")
    elif runners.is_known(backend):
        switches.put("local_ai" if where(backend) == "local" else "cloud_ai", backend)
    else:
        raise ValueError("Unknown AI")
    chosen(cfg)


def forget(cfg, backend: str) -> None:
    """It was removed: if it was the pick, the next one found takes its place."""
    from . import switches
    for k in ("cloud_ai", "local_ai"):
        if switches.get(k) == backend:
            switches.put(k, None)
    chosen(cfg)


def local_model() -> str | None:
    """The provider id of the local model for passes that must stay on this Mac (privacy.minimal), or None when
    Local AI is Off or is Apple's (which isn't a model server). Needs no cfg: providers only."""
    from . import models, providers, switches
    local = switches.get("local_ai")
    try:
        mine = [p for p in providers.configured() if models.is_local(providers.base_url(p))]
    except Exception:
        return None
    if local is None:                                    # not picked yet: the first one, as before
        return mine[0] if mine else None
    pid = local[4:] if str(local).startswith("api:") else ""
    return pid if pid in mine else (mine[0] if local and local != "apple" and mine else None)


def summary(cfg) -> dict:
    """For the page: the two picks and everything found, each with its name and one fact."""
    from . import runners
    cloud, local = chosen(cfg)
    return {"cloud": cloud, "local": local,
            "found": [{"id": b, "name": name(b), "fact": fact(b), "where": where(b)} for b in runners.detected(cfg)]}
