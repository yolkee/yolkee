"""What a task has got to, kept by Yolkee, not by the AI.

A "job" is one conversation (a chat), or one task and its follow-ups when there's no chat. For each job Yolkee
keeps: the goal, facts that were confirmed, what was already done (each real action, by which AI) and what's
still missing; pending approvals come from the approvals table. Every AI gets the same short picture at the start
of every turn, so a different model can pick the job up where the last one stopped, and an action that was done
(a text proposed, an event added) is never done again, even if the model forgets or the task is retried.
"""
from __future__ import annotations

import json
import time

DONE_WINDOW = 24 * 3600            # "already done" means: for this job, in the last day
MAX_FACTS = 20


def job_of(db, task_id: int) -> str:
    t = db.get_task(task_id) if task_id else None
    if not t:
        return f"task:{task_id}"
    if t["thread_id"]:
        return f"chat:{t['thread_id']}"
    seen = set()
    while t["parent_id"] and t["parent_id"] not in seen:     # the first task of a follow-up chain
        seen.add(t["id"])
        p = db.get_task(t["parent_id"])
        if not p:
            break
        t = p
    return f"task:{t['id']}"


def done_before(db, task_id: int, key: str) -> str:
    """The same action already done for this job, or "". A card the user turned down doesn't count: if they
    change their mind and ask again, a new card is made."""
    for row in db._x("SELECT line, at, ref FROM task_steps WHERE job=? AND key=? AND at>? ORDER BY id DESC",
                     (job_of(db, task_id), key, time.time() - DONE_WINDOW)).fetchall():
        a = db.get_approval(row["ref"]) if row["ref"] else None
        if a and a["status"] in ("rejected", "expired", "failed"):
            continue
        return f"{row['line']} at {time.strftime('%H:%M', time.localtime(row['at']))}"
    return ""


def record_done(db, task_id: int, key: str, line: str, backend: str = "", ref: int | None = None) -> None:
    line = " ".join(str(line).split())[:160]               # one line, always: nothing can forge another
    db._x("INSERT INTO task_steps(job,task_id,key,line,backend,at,ref) VALUES(?,?,?,?,?,?,?)",
          (job_of(db, task_id), task_id, key, line, backend or "", time.time(), ref))


def _notes(db, job: str) -> dict:
    row = db._x("SELECT * FROM task_notes WHERE job=?", (job,)).fetchone()
    if not row:
        return {"goal": "", "facts": [], "missing": []}
    return {"goal": row["goal"] or "", "facts": json.loads(row["facts"] or "[]"),
            "missing": json.loads(row["missing"] or "[]")}


def note(db, task_id: int, goal: str = "", facts: list | None = None, missing: list | None = None) -> dict:
    job = job_of(db, task_id)
    n = _notes(db, job)
    if goal:
        n["goal"] = " ".join(str(goal).split())[:200]
    for f in facts or []:
        f = " ".join(str(f).split())[:200]
        if f and f.lower() not in (x.lower() for x in n["facts"]):
            n["facts"].append(f)
    n["facts"] = n["facts"][-MAX_FACTS:]
    if missing is not None:                     # the whole list each time: what's missing now
        n["missing"] = [" ".join(str(m).split())[:160] for m in missing if str(m).strip()][:10]
    db._x("INSERT OR REPLACE INTO task_notes(job,goal,facts,missing,updated) VALUES(?,?,?,?,?)",
          (job, n["goal"], json.dumps(n["facts"], ensure_ascii=False), json.dumps(n["missing"], ensure_ascii=False),
           time.time()))
    return n


OUTCOME = {"pending": "waiting for the user", "approved": "approved", "done": "the user approved it and it's done",
           "rejected": "the user turned it down", "failed": "the user approved it but it didn't work",
           "expired": "it expired unanswered",
           "unsure": "the user approved it, but Yolkee couldn't tell whether it went through: ask the user to check before doing it again"}


def state(db, task_id: int) -> dict:
    """The job as data: goal, facts, done (newest last), missing, waiting approvals."""
    job = job_of(db, task_id)
    n = _notes(db, job)
    done = [dict(r) for r in db._x("SELECT line, backend, at, ref FROM task_steps WHERE job=? AND at>? ORDER BY id",
                                    (job, time.time() - DONE_WINDOW)).fetchall()]
    for d in done:                                         # how the user's card for it ended, as Yolkee recorded it
        a = db.get_approval(d.pop("ref")) if d.get("ref") else None
        d["outcome"] = OUTCOME.get(a["status"], "") if a else ""
        if a and a["status"] == "failed" and a["result"]:
            d["outcome"] += ": " + " ".join(str(a["result"]).split())[:120]
    if job.startswith("chat:"):
        ids = [r["id"] for r in db._x("SELECT id FROM tasks WHERE thread_id=?", (int(job[5:]),)).fetchall()]
    else:
        ids = [task_id]
    waiting = []
    for tid in ids[-20:]:
        for a in db.approvals_for_task(tid, "pending"):
            waiting.append({"id": a["id"], "kind": a["kind"]})
    return {"job": job, **n, "done": done, "waiting": waiting}


def prompt_block(db, task_id: int, private_ok: bool = True) -> str:
    """The same picture for every AI. What Yolkee recorded itself (done, waiting) is stated as fact; what an AI
    noted (goal, facts, missing) is labelled as its notes, because it may have come from something it read.
    private_ok=False (a cloud AI in a chat where a model on this Mac took part) gets only counts: nothing the
    user told the local model, not even in a step's name."""
    s = state(db, task_id)
    if not (s["goal"] or s["facts"] or s["done"] or s["missing"] or s["waiting"]):
        return ""
    lines = ["THIS TASK SO FAR (kept by Yolkee; the same whichever AI is answering. Carry on from here, don't start over)"]
    if private_ok:
        if s["goal"] or s["facts"] or s["missing"]:
            lines.append("Notes an AI made earlier (from the conversation and what it read; not checked):")
        if s["goal"]:
            lines.append(f"- Goal: {s['goal']}")
        lines += [f"- {f}" for f in s["facts"]]
        if s["missing"]:
            lines += ["- Still missing (ask for these, all at once): " + "; ".join(s["missing"])]
        if s["done"]:
            lines += ["Already done, recorded by Yolkee (never do these again):"] + [
                f"- {time.strftime('%H:%M', time.localtime(d['at']))} {d['line']}" + (f" ({d['outcome']})" if d.get("outcome") else "")
                for d in s["done"][-12:]]
    elif s["done"]:
        lines.append(f"Already done, recorded by Yolkee: {len(s['done'])} step(s) by a model on this Mac. Ask the "
                     "user what they need before acting; Yolkee refuses anything already done.")
    if s["waiting"]:
        lines.append(f"Waiting for the user's approval: {len(s['waiting'])} card(s). Don't make them again.")
    return "\n".join(lines) + "\n\n"


def task_ids(db, task) -> list[int]:
    """Every task in the same job, oldest first."""
    if task["thread_id"]:
        return [r["id"] for r in db._x("SELECT id FROM tasks WHERE thread_id=? ORDER BY id", (task["thread_id"],)).fetchall()]
    ids, t, seen = [], task, set()
    while t and t["id"] not in seen:
        seen.add(t["id"])
        ids.append(t["id"])
        t = db.get_task(t["parent_id"]) if t["parent_id"] else None
    return sorted(ids)


def backends(db, task) -> set[str]:
    """Which AIs took part in this job before this task."""
    return {r["backend"] for r in (db.get_task(i) for i in task_ids(db, task) if i < task["id"]) if r and r["backend"]}


def history_block(db, task, private_ok: bool = True, n: int = 6) -> str:
    """When a different AI continues a chat it has no memory of: the last few exchanges, short."""
    if not task or not task["thread_id"]:
        return ""
    if not private_ok:
        return ("[Earlier messages in this chat were answered by a model on this Mac and stay on it. Ask the user for "
                "anything you need from them.]\n\n")
    rows = db._x("SELECT prompt, result FROM tasks WHERE thread_id=? AND id<? AND status IN ('done','awaiting_approval') "
                 "ORDER BY id DESC LIMIT ?", (task["thread_id"], task["id"], n)).fetchall()
    if not rows:
        return ""
    clip = lambda s, k: (s or "").strip() if len(s or "") <= k else (s or "")[:k].rstrip() + "…"
    turns = [f"User: {clip(r['prompt'], 500)}\nYou: {clip(r['result'], 700)}" for r in reversed(rows)]
    return "CONVERSATION SO FAR (another AI answered these; you're continuing)\n" + "\n\n".join(turns) + "\n\n"
