"""One cloud AI, at most one local (whichai.py): the first picks come from the old setup, everything goes to the
cloud AI, a failure never moves to another AI by itself, and private passes stay on the Mac's model."""
import asyncio
import json

from yolkee import providers, runners, switches, whichai
from yolkee.core import Core
from test_core import make_cfg


def setup(tmp_path, monkeypatch, local=("ollama",)):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setenv("FAKE_MODE", "ok")
    monkeypatch.setenv("FAKE_CODEX_MODE", "ok")
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    for pid in local:
        providers.update(pid, enabled=True, model="tiny-" + pid)
    return make_cfg(tmp_path)


def test_first_picks_come_from_the_old_default(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch)
    cfg.default_backend = "codex"                          # the old "Default" row said ChatGPT
    assert whichai.chosen(cfg) == ("codex", "api:ollama")
    assert runners.available(cfg) == ["codex", "api:ollama"]
    assert runners.detected(cfg) == ["claude", "codex", "api:ollama"]          # Claude is kept, just not in use
    assert switches.get("cloud_ai") == "codex" and switches.get("local_ai") == "api:ollama"
    cfg.default_backend = "claude"                          # picked once: later changes elsewhere don't re-pick
    assert whichai.chosen(cfg)[0] == "codex" and cfg.default_backend == "codex"


def test_first_picks_without_a_default_follow_the_old_order(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch, local=("ollama", "lmstudio"))
    switches.put("ai_off", ["claude", "api:ollama"])       # what was switched off doesn't get picked
    assert whichai.chosen(cfg) == ("codex", "api:lmstudio")


def test_every_local_off_before_means_local_off(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch)
    switches.put("ai_off", ["api:ollama"])
    assert whichai.chosen(cfg) == ("claude", "")
    assert runners.available(cfg) == ["claude"]
    assert whichai.local_model() is None                   # Off: no local AI answers anything
    from yolkee import privacy
    seen = []

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"choices":[{"message":{"content":"Allergic to peanuts."}}]}'
    monkeypatch.setattr(privacy.urllib.request, "urlopen", lambda req, timeout=0: seen.append(req.full_url) or R())
    out = privacy.minimal(["Allergic to peanuts", "Sees Dr. Example for asthma"], "a restaurant booking")
    assert out.startswith("Allergic to peanuts.") and seen and "127.0.0.1" in seen[0]   # still trimmed on this Mac first


def test_everything_goes_to_the_one_cloud_ai(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch)
    core = Core(cfg)

    async def go():
        out = []
        for p in ("ok thanks", "Translate: see you at five", "Plan a weekend in Maine"):   # Auto sent these to the Mac
            tid, _ = await core.submit(p, "web")
            out.append(core.db.get_task(tid)["backend"])
        whichai.choose(cfg, "codex")
        tid, _ = await core.submit("What did Dana say?", "web")
        out.append(core.db.get_task(tid)["backend"])
        return out
    assert asyncio.run(go()) == ["claude", "claude", "claude", "codex"]


def test_a_failure_is_never_moved_to_another_ai_by_itself(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch)
    monkeypatch.setenv("FAKE_MODE", "quota")
    core = Core(cfg)

    async def go():
        chat = core.db.create_chat()
        tid, _ = await core.submit("Find the lease email", "web", thread_id=chat)
        res = await core.execute(tid)
        return chat, tid, res
    chat, tid, res = asyncio.run(go())
    t = core.db.get_task(tid)
    assert not res.ok and t["status"] == "failed" and t["error_code"] == "QUOTA_EXHAUSTED" and t["backend"] == "claude"
    assert [x["id"] for x in core.db.chat_tasks(chat)] == [tid]                 # no second try on another AI
    assert core.queue.qsize() == 1                                               # only the one you asked


def test_use_the_other_ai_this_time_is_one_task(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch)
    core = Core(cfg)

    async def go():
        chat = core.db.create_chat()
        t1, _ = await core.submit("Find the lease email", "web", thread_id=chat)
        core.db.update_task(t1, status="failed", error_code="QUOTA_EXHAUSTED")
        t2, _ = await core.retry(t1, "web", backend="codex")                   # "Use ChatGPT This Time"
        core.db.update_task(t2, status="done", result="Found it.")
        t3, _ = await core.submit("Thanks, and the deposit?", "web", thread_id=chat)
        return [core.db.get_task(t)["backend"] for t in (t1, t2, t3)]
    assert asyncio.run(go()) == ["claude", "codex", "claude"]                  # then back to the AI you picked


def test_private_passes_stay_on_the_local_ai(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch, local=("ollama", "lmstudio"))
    whichai.choose(cfg, "api:lmstudio")
    assert runners.pick_background(cfg, prefer_local=True) == "api:lmstudio"     # sorting mail: the Mac's model
    assert whichai.local_model() == "lmstudio"                                    # condensing private notes too
    assert runners.pick_background(cfg) == "claude"                               # other background work: the cloud AI
    whichai.choose(cfg, "local:off")
    assert runners.available(cfg) == ["claude"] and whichai.local_model() is None
    assert runners.pick_background(cfg, prefer_local=True) == "claude"


def test_removing_the_cloud_ai_moves_to_the_next_found(tmp_path, monkeypatch):
    cfg = setup(tmp_path, monkeypatch, local=())
    assert whichai.chosen(cfg) == ("claude", "")
    switches.remove_sub("claude")
    whichai.forget(cfg, "claude")
    assert whichai.chosen(cfg) == ("codex", "") and runners.detected(cfg) == ["codex"]
    s = whichai.summary(cfg)
    assert s["cloud"] == "codex" and s["found"] == [{"id": "codex", "name": "ChatGPT", "fact": "Your plan", "where": "cloud"}]
    assert json.loads(json.dumps(s)) == s
