"""The model on this Mac gets better on the user's real requests, without doing anything and without training.

Two things happen after a stronger AI finishes a request the user asked:

  steps     the tools it used, in order ("search mail → read mail → add to calendar"), are kept as an example
            (experience.py) for requests like it. Only the steps and the kind of request: never what the tools
            returned. Shown only to the model on this Mac.
  practice  when Yolkee is idle, the model on this Mac tries the same request. Only reading tools run; anything
            that would send, add, buy or change something is noted, not done (toolbox.Ctx.dry). Its result is
            compared with what the stronger AI did: the same cards for the same people, or an answer with the same
            names, numbers and dates. route.py lets it answer a kind of request itself once it agrees on at least
            80% of its last runs of that kind (5 runs or more, the last 10 counted).

All of it stays on this Mac. Nothing here sends anything to a cloud AI.
"""
from __future__ import annotations

import asyncio
import logging
import re
import tempfile
import time
from pathlib import Path

log = logging.getLogger("yolkee")

PER_DAY = 12             # practice runs a day: the Mac stays cool
NEED = 5                 # results of a kind before they count
LAST = 10                # judged on the last ten
QUIET = {"task_note", "more_tools", "remember", "private_notes"}
_STOP = set("the you your and for are was with this that have has not but all can will from they them their there "
            "here what when where which who how yes no okay sure done today tomorrow".split())


def local_backend(cfg) -> str | None:
    from . import models, runners
    for b in runners.available(cfg):
        if b.startswith("api:") and models.caps_for(b).where == "local":
            return b
    return None


def targets(db, task_id: int) -> set:
    """What a task proposed or added, and for whom: {(tool, person or thing)}."""
    return {(r["name"], r["target"] or "") for r in db._x(
        "SELECT name, target FROM tool_log WHERE task_id=? AND target IS NOT NULL AND target != ''", (task_id,)).fetchall()}


def steps(db, task_id: int) -> list[str]:
    """The tools a task used, in order, each once."""
    out: list[str] = []
    for r in db._x("SELECT name FROM tool_log WHERE task_id=? ORDER BY at", (task_id,)).fetchall():
        if r["name"] not in QUIET and r["name"] not in out:
            out.append(r["name"])
    return out


def _declined(db, task_id: int) -> bool:
    return any(a["status"] == "rejected" for a in db.approvals_for_task(task_id))


def after(core, task: dict, kind: str) -> None:
    """A stronger AI finished one of the user's own requests: keep its steps, and queue a practice run."""
    from . import experience, models
    try:
        task = dict(task)
        if task.get("parent_id") or task.get("source") in ("yolkee", "plugin", "plugin-web", "practice", "siri-locked"):
            return                                       # a follow-up needs its conversation; not the user's own ask
        from . import devmode
        if devmode.is_dev_chat(task.get("thread_id")):
            return
        if models.caps_for(task.get("backend") or "").where == "local" or not local_backend(core.cfg):
            return
        if _declined(core.db, task["id"]):
            return
        got = steps(core.db, task["id"])
        if 1 <= len(got) <= 8:
            experience.add(task["prompt"], "solved", " → ".join(s.replace("_", " ") for s in got), kind)
        core.db._x("INSERT OR IGNORE INTO practice(task_id, kind, state, at) VALUES(?,?,?,?)",
                   (task["id"], kind, "todo", time.time()))
    except Exception:
        log.exception("practice: after")


def _facts(text: str) -> set[str]:
    """What an answer has to get right: numbers, times, dates and names."""
    words = re.findall(r"\d[\d:.,/$%-]*\d|\d|[A-Z][a-zA-Z'-]{2,}", str(text or ""))
    return {w.lower().strip(".,") for w in words if w.lower() not in _STOP}


def agrees(cloud_keys: set, cloud_text: str, local_keys: set, local_text: str, local_ok: bool) -> bool | None:
    """True / False, or None when there's too little to judge."""
    if cloud_keys or local_keys:
        return cloud_keys == local_keys
    want = _facts(cloud_text)
    if len(want) < 2:
        return None
    return bool(local_ok) and len(want & _facts(local_text)) / len(want) >= 0.6


def _mark(db, task_id: int, state: str, agree=None, backend: str = "", model: str = "") -> None:
    db._x("UPDATE practice SET state=?, agree=?, backend=?, model=?, at=? WHERE task_id=?",
          (state, agree, backend, model, time.time(), task_id))


async def practise(core, task_id: int) -> bool | None:
    """One practice run, when nothing else is running; stopped the moment the user asks for something."""
    from . import experience, providers, runners, toolbox
    from .agent import ApiRunner
    db = core.db
    row = db.get_task(task_id)
    task = dict(row) if row else None
    b = local_backend(core.cfg)
    if not task or not b or _declined(db, task_id):
        _mark(db, task_id, "skip")
        return None
    runner = ApiRunner(core.cfg, b[4:], db)
    runner.practice = True

    async def quiet(*a):
        pass
    async with runners.bg_lock():                        # one background pass at a time on this Mac
        with tempfile.TemporaryDirectory() as d:
            job = asyncio.create_task(runner.run(task_id, experience.prompt_block(task["prompt"]) + task["prompt"],
                                                 Path(d), quiet))
            while not job.done():
                await asyncio.wait({job}, timeout=1)
                if core.running and not job.done():      # the user needs the Mac's model: practice waits
                    await runner.cancel()
                    try:
                        await job
                    except BaseException:
                        pass
                    return None                          # still 'todo': tried again when it's quiet
            res = job.result()
    local = {(n, toolbox.target_of(toolbox.get(n), a)) for n, a in (runner.ctx.seen if getattr(runner, "ctx", None) else [])
             if toolbox.get(n) and toolbox.get(n).once}
    verdict = agrees(targets(db, task_id), task.get("result") or "", local, res.text or "", res.ok)
    _mark(db, task_id, "skip" if verdict is None else "done", None if verdict is None else int(verdict), b,
          providers.model(b[4:]))
    return verdict


def scores(db, backend: str, model: str) -> dict:
    """kind → share of the last practice runs the model on this Mac got right (kinds with enough runs only)."""
    out = {}
    rows = db._x("SELECT kind, agree FROM practice WHERE state='done' AND backend=? AND model=? ORDER BY at DESC",
                 (backend, model)).fetchall()
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["kind"], []).append(r["agree"])
    for k, v in by.items():
        v = v[:LAST]
        if len(v) >= NEED:
            out[k] = round(sum(v) / len(v), 2)
    return out


def summary(db) -> dict:
    rows = db._x("SELECT kind, agree FROM practice WHERE state='done'").fetchall()
    return {"tried": len(rows), "right": sum(r["agree"] or 0 for r in rows),
            "waiting": db._x("SELECT COUNT(*) AS n FROM practice WHERE state='todo'").fetchone()["n"]}


async def loop(core) -> None:
    while True:
        await asyncio.sleep(300)
        try:
            if core.running or not local_backend(core.cfg):
                continue
            day = time.time() - 86400
            n = core.db._x("SELECT COUNT(*) AS n FROM practice WHERE state!='todo' AND at > ?", (day,)).fetchone()["n"]
            if n >= PER_DAY:
                continue
            core.db._x("DELETE FROM practice WHERE state='todo' AND at < ?", (time.time() - 7 * 86400,))
            row = core.db._x("SELECT task_id FROM practice WHERE state='todo' ORDER BY at LIMIT 1").fetchone()
            if row:
                try:
                    await practise(core, row["task_id"])
                except Exception as e:                   # never stuck on one: the next one gets its turn
                    _mark(core.db, row["task_id"], "skip")
                    log.info("practice skipped: %s", e)
        except Exception as e:
            log.info("practice skipped: %s", e)
