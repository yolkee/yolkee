"""SQLite storage for tasks, steps, approvals, settings and web sign-ins.
The service and the approval gate (a separate process per task) share one database in WAL mode."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chat_id INTEGER NOT NULL,
  prompt TEXT NOT NULL,
  status TEXT NOT NULL,            -- queued / running / awaiting_approval / done / failed / cancelled
  backend TEXT,                    -- claude / codex
  source TEXT NOT NULL DEFAULT 'web',
  session_id TEXT,
  workdir TEXT,
  result TEXT,
  error_code TEXT,
  error_detail TEXT,
  parent_id INTEGER,
  thread_id INTEGER,              -- which chat (conversation) this message belongs to
  files TEXT,                     -- JSON list of files this message created
  attachments TEXT,               -- JSON list of files the user attached (photos, PDFs)
  location TEXT,                  -- JSON {lat, lon, acc} from the phone, only when the user turned Location on
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER NOT NULL, ts REAL NOT NULL, kind TEXT NOT NULL, text TEXT
);
CREATE TABLE IF NOT EXISTS approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL,
  kind TEXT NOT NULL,              -- send_email
  payload TEXT NOT NULL,           -- JSON, executed exactly as stored
  hash TEXT NOT NULL,              -- sha256 of payload; Approve buttons carry this value
  status TEXT NOT NULL,            -- pending / approved / sent / rejected / failed / superseded
  result TEXT,
  created_at REAL NOT NULL,
  decided_at REAL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS chats (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS web_sessions (
  token_hash TEXT PRIMARY KEY, created_at REAL NOT NULL, last_seen REAL NOT NULL, user_agent TEXT,
  name TEXT, passkey TEXT, unlocked_until REAL
);
CREATE TABLE IF NOT EXISTS login_codes (
  code_hash TEXT PRIMARY KEY, expires_at REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS task_steps (     -- what was already done for a job, whichever AI did it (taskstate.py)
  id INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT NOT NULL, task_id INTEGER NOT NULL, key TEXT NOT NULL,
  line TEXT NOT NULL, backend TEXT, at REAL NOT NULL, ref INTEGER   -- ref: the approval card it made, if any
);
CREATE INDEX IF NOT EXISTS task_steps_job ON task_steps(job, key);
CREATE TABLE IF NOT EXISTS masks (          -- stand-ins a cloud model sees instead of identifiers (masks.py)
  job TEXT NOT NULL, token TEXT NOT NULL, value TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY (job, token)
);
CREATE TABLE IF NOT EXISTS tool_log (       -- which tools a task used and for whom (practice.py compares steps)
  task_id INTEGER NOT NULL, name TEXT NOT NULL, at REAL NOT NULL, target TEXT
);
CREATE INDEX IF NOT EXISTS tool_log_task ON tool_log(task_id);
CREATE TABLE IF NOT EXISTS practice (       -- the model on this Mac tries a request again, doing nothing (practice.py)
  task_id INTEGER PRIMARY KEY, kind TEXT NOT NULL, state TEXT NOT NULL, agree INTEGER, backend TEXT, model TEXT,
  at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS task_notes (     -- the job's goal, confirmed facts and what's missing (taskstate.py)
  job TEXT PRIMARY KEY, goal TEXT, facts TEXT, missing TEXT, updated REAL NOT NULL
);
"""

STATUS_LABEL = {
    "queued": "Queued", "running": "Running", "awaiting_approval": "Needs approval",
    "done": "Done", "failed": "Failed", "cancelled": "Cancelled",
}


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def payload_hash(payload: dict) -> str:
    return _sha(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")))



def _replace_key(kind: str, p: dict) -> str:
    """Who a draft is for: a newer one for the same people replaces it (see DB.replace_older)."""
    if kind == "send_email":
        return "reply:" + str(p["reply_to"]) if p.get("reply_to") else \
            "to:" + ",".join(sorted(str(x).strip().lower() for x in p.get("to") or []))
    if kind in ("send_message", "call"):
        return "to:" + str(p.get("to") or p.get("number") or "").strip().lower()
    return ""

class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
        try:                                              # only you can read your history
            os.chmod(path, 0o600)
            os.chmod(path.parent, 0o700)
        except OSError:
            pass
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        cols = {r[1] for r in self.conn.execute("PRAGMA table_info(tasks)")}
        for col in ("thread_id INTEGER", "files TEXT", "attachments TEXT", "location TEXT", "voice INTEGER", "label TEXT"):   # upgrade older databases
            if col.split()[0] not in cols:
                self.conn.execute(f"ALTER TABLE tasks ADD COLUMN {col}")
        ccols = {r[1] for r in self.conn.execute("PRAGMA table_info(chats)")}
        if "seen_at" not in ccols:                        # unread: answers that came after you last looked
            self.conn.execute("ALTER TABLE chats ADD COLUMN seen_at REAL")
            self.conn.execute("UPDATE chats SET seen_at = updated_at")
        scols = {r[1] for r in self.conn.execute("PRAGMA table_info(web_sessions)")}
        for col in ("name TEXT", "passkey TEXT", "unlocked_until REAL"):   # device name, Face ID lock
            if col.split()[0] not in scols:
                self.conn.execute(f"ALTER TABLE web_sessions ADD COLUMN {col}")
        if "target" not in {r[1] for r in self.conn.execute("PRAGMA table_info(tool_log)")}:
            self.conn.execute("ALTER TABLE tool_log ADD COLUMN target TEXT")
        self.conn.commit()
        self.lock = threading.Lock()

    def _x(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur

    # ---- settings ----
    def get_setting(self, key: str, default: str = "") -> str:
        row = self._x("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        self._x("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, value))

    # ---- tasks ----
    def create_task(self, chat_id: int, prompt: str, parent_id: int | None = None, source: str = "web",
                    backend: str | None = None, thread_id: int | None = None) -> int:
        """chat_id = Telegram chat to notify; thread_id = the Yolkee chat (conversation) it belongs to."""
        now = time.time()
        cur = self._x(
            "INSERT INTO tasks(chat_id,prompt,status,parent_id,source,backend,created_at,updated_at,thread_id) "
            "VALUES(?,?,?,?,?,?,?,?,?)", (chat_id or 0, prompt, "queued", parent_id, source, backend, now, now, thread_id))
        if thread_id:
            self._x("UPDATE chats SET updated_at=? WHERE id=?", (now, thread_id))
        return int(cur.lastrowid)

    def update_task(self, task_id: int, **fields) -> None:
        if not fields:
            return
        fields["updated_at"] = time.time()
        cols = ",".join(f"{k}=?" for k in fields)
        self._x(f"UPDATE tasks SET {cols} WHERE id=?", (*fields.values(), task_id))

    def get_task(self, task_id: int) -> sqlite3.Row | None:
        return self._x("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()

    def recent_tasks(self, limit: int = 10) -> list[sqlite3.Row]:
        return self._x("SELECT * FROM tasks ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def last_failed(self) -> sqlite3.Row | None:
        return self._x("SELECT * FROM tasks WHERE status IN ('failed','cancelled') ORDER BY id DESC LIMIT 1").fetchone()

    QUEUE_KEEP = 12 * 3600          # a request still waiting after a restart runs then, unless it's older than this

    def mark_interrupted(self) -> int:
        """On start-up: tasks a previous run left running stop (the user can Continue them: the task so far and
        what was already done are kept, so nothing is sent twice). Requests that never started stay queued
        (requeue_ids) unless they're stale."""
        now = time.time()
        cur = self._x("UPDATE tasks SET status='failed', error_code='SERVICE_RESTARTED', "
                      "error_detail='Yolkee restarted', updated_at=? "
                      "WHERE status='running' OR (status='queued' AND created_at<?)", (now, now - self.QUEUE_KEEP))
        return cur.rowcount

    def requeue_ids(self) -> list[int]:
        """Requests that were waiting their turn when Yolkee stopped, oldest first."""
        return [r["id"] for r in self._x("SELECT id FROM tasks WHERE status='queued' ORDER BY id").fetchall()]

    # ---- chats ----
    def create_chat(self, title: str = "New chat") -> int:
        now = time.time()
        return int(self._x("INSERT INTO chats(title,created_at,updated_at) VALUES(?,?,?)", (title[:80] or "New chat", now, now)).lastrowid)

    def get_chat(self, cid: int) -> sqlite3.Row | None:
        return self._x("SELECT * FROM chats WHERE id=?", (cid,)).fetchone()

    def rename_chat(self, cid: int, title: str) -> None:
        self._x("UPDATE chats SET title=? WHERE id=?", (" ".join(title.split())[:80] or "Chat", cid))

    def mark_chat_seen(self, cid: int) -> None:
        self._x("UPDATE chats SET seen_at=? WHERE id=?", (time.time() + 1, cid))

    def list_chats(self) -> list[dict]:
        rows = self._x("""
          SELECT c.*, (SELECT COUNT(*) FROM tasks t WHERE t.thread_id=c.id) AS n,
                 (SELECT COALESCE(NULLIF(t.label,''), t.prompt) FROM tasks t WHERE t.thread_id=c.id ORDER BY id DESC LIMIT 1) AS last_prompt,
                 (SELECT COUNT(*) FROM approvals a JOIN tasks t ON a.task_id=t.id WHERE t.thread_id=c.id AND a.status='pending') AS pending,
                 (SELECT COUNT(*) FROM tasks t WHERE t.thread_id=c.id AND t.status IN ('queued','running')) AS active,
                 (SELECT CASE WHEN EXISTS(SELECT 1 FROM tasks t WHERE t.thread_id=c.id AND t.status IN ('done','failed','awaiting_approval')
                    AND t.updated_at > COALESCE(c.seen_at, 0)) THEN 1 ELSE 0 END) AS unread   -- one +1 per chat, however many updates
          FROM chats c ORDER BY c.updated_at DESC""").fetchall()
        from . import titles
        out = []
        for r in rows:
            d = dict(r)
            if len(d.get("title") or "") > titles.MAX:            # an old long title: shorten it once, for good
                d["title"] = titles.short(d["title"])
                self._x("UPDATE chats SET title=? WHERE id=?", (d["title"], d["id"]))
            out.append(d)
        return out

    def last_user_chat(self) -> int | None:
        """The conversation you last wrote in yourself (not one Yolkee writes on its own, like Briefs)."""
        r = self._x("""SELECT t.thread_id FROM tasks t JOIN chats c ON c.id=t.thread_id
                       WHERE t.source <> 'yolkee' ORDER BY t.id DESC LIMIT 1""").fetchone()
        return r["thread_id"] if r else None

    def chat_tasks(self, cid: int) -> list[sqlite3.Row]:
        return self._x("SELECT * FROM tasks WHERE thread_id=? ORDER BY id", (cid,)).fetchall()

    def last_chat_task(self, cid: int) -> sqlite3.Row | None:
        return self._x("SELECT * FROM tasks WHERE thread_id=? AND session_id IS NOT NULL ORDER BY id DESC LIMIT 1", (cid,)).fetchone()

    def delete_tasks(self, ids: list[int]) -> list[str]:
        """Delete tasks with their steps and approvals. Returns their folders so the caller can remove files."""
        if not ids:
            return []
        q = ",".join("?" * len(ids))
        dirs = [r["workdir"] for r in self._x(f"SELECT workdir FROM tasks WHERE id IN ({q})", tuple(ids)).fetchall() if r["workdir"]]
        jobs = set()                                       # what Yolkee kept for these tasks goes with them
        for r in self._x(f"SELECT id, thread_id FROM tasks WHERE id IN ({q})", tuple(ids)).fetchall():
            jobs |= {f"task:{r['id']}"} | ({f"chat:{r['thread_id']}"} if r["thread_id"] else set())
        self._x(f"DELETE FROM events WHERE task_id IN ({q})", tuple(ids))
        self._x(f"DELETE FROM approvals WHERE task_id IN ({q})", tuple(ids))
        for t in ("tool_log", "practice", "task_steps"):
            self._x(f"DELETE FROM {t} WHERE task_id IN ({q})", tuple(ids))
        self._x(f"DELETE FROM tasks WHERE id IN ({q})", tuple(ids))
        for j in jobs:                                     # stand-ins (real values) and notes of a job no task is left in
            if j.startswith("task:") or not self._x("SELECT 1 FROM tasks WHERE thread_id=? LIMIT 1",
                                                    (int(j[5:]),)).fetchone():
                self._x("DELETE FROM masks WHERE job=?", (j,))
                self._x("DELETE FROM task_notes WHERE job=?", (j,))
        return dirs

    def delete_chat(self, cid: int) -> list[str]:
        ids = [r["id"] for r in self.chat_tasks(cid)]
        dirs = self.delete_tasks(ids)
        self._x("DELETE FROM chats WHERE id=?", (cid,))
        return dirs

    def workdir_in_use(self, workdir: str) -> bool:
        return bool(self._x("SELECT 1 FROM tasks WHERE workdir=? LIMIT 1", (workdir,)).fetchone())

    def pending_approvals(self) -> list[sqlite3.Row]:
        return self._x("SELECT * FROM approvals WHERE status='pending' ORDER BY id DESC").fetchall()

    # ---- events ----
    def add_event(self, task_id: int, kind: str, text: str) -> None:
        self._x("INSERT INTO events(task_id,ts,kind,text) VALUES(?,?,?,?)", (task_id, time.time(), kind, text))

    def events_for_task(self, task_id: int) -> list[sqlite3.Row]:
        return self._x("SELECT * FROM events WHERE task_id=? ORDER BY id", (task_id,)).fetchall()

    # ---- approvals ----
    def create_approval(self, task_id: int, kind: str, payload: dict) -> tuple[int, str]:
        h = payload_hash(payload)
        cur = self._x("INSERT INTO approvals(task_id,kind,payload,hash,status,created_at) VALUES(?,?,?,?,?,?)",
                      (task_id, kind, json.dumps(payload, ensure_ascii=False), h, "pending", time.time()))
        aid = int(cur.lastrowid)
        self.replace_older(aid, task_id, kind, payload)
        return aid, h

    def replace_older(self, aid: int, task_id: int, kind: str, payload: dict) -> list[int]:
        """A new draft to the same people in the same chat ("make it 10:30 instead") replaces the one still
        waiting, so there's one card to approve, not one per change. Returns the ids it replaced."""
        key = _replace_key(kind, payload)
        t = self._x("SELECT thread_id FROM tasks WHERE id=?", (task_id,)).fetchone() if key else None
        if not key or not t:
            return []
        rows = self._x("SELECT a.id, a.payload FROM approvals a JOIN tasks t ON a.task_id=t.id WHERE a.kind=? AND "
                       "a.status='pending' AND a.id<? AND (a.task_id=? OR (t.thread_id IS NOT NULL AND t.thread_id=?))",
                       (kind, aid, task_id, t["thread_id"])).fetchall()
        old = []
        for r in rows:
            try:
                same = _replace_key(kind, json.loads(r["payload"])) == key
            except ValueError:
                same = False
            if same:
                old.append(r["id"])
        tasks = set()
        for i in old:
            self._x("UPDATE approvals SET status='superseded', decided_at=?, result=? WHERE id=? AND status='pending'",
                    (time.time(), f"Replaced by #{aid}", i))
            tasks.add(self._x("SELECT task_id FROM approvals WHERE id=?", (i,)).fetchone()["task_id"])
        for tid in tasks - {task_id}:                          # an older request with nothing left to approve is done
            if not self._x("SELECT 1 FROM approvals WHERE task_id=? AND status='pending'", (tid,)).fetchone():
                self._x("UPDATE tasks SET status='done' WHERE id=? AND status='awaiting_approval'", (tid,))
        return old

    def get_approval(self, aid: int) -> sqlite3.Row | None:
        return self._x("SELECT * FROM approvals WHERE id=?", (aid,)).fetchone()

    def approvals_for_task(self, task_id: int, status: str | None = None) -> list[sqlite3.Row]:
        if status:
            return self._x("SELECT * FROM approvals WHERE task_id=? AND status=? ORDER BY id", (task_id, status)).fetchall()
        return self._x("SELECT * FROM approvals WHERE task_id=? ORDER BY id", (task_id,)).fetchall()

    def claim_approval(self, aid: int, expected_hash: str, new_status: str) -> sqlite3.Row | None:
        """Atomically move a pending approval to a new status. Returns None if the hash doesn't match or it was
        already handled, so a double tap can never send twice."""
        if len(expected_hash or "") < 16 or not all(c in "0123456789abcdef" for c in expected_hash):
            return None
        with self.lock:
            cur = self.conn.execute(
                "UPDATE approvals SET status=?, decided_at=? WHERE id=? AND status='pending' AND hash LIKE ?",
                (new_status, time.time(), aid, expected_hash + "%"))
            self.conn.commit()
            if cur.rowcount != 1:
                return None
            return self.conn.execute("SELECT * FROM approvals WHERE id=?", (aid,)).fetchone()

    def expire_private_requests(self, task_id: int) -> None:
        self._x("UPDATE approvals SET status='expired' WHERE task_id=? AND kind IN ('private_info','signin','purchase','card','app_share') "
                "AND status='pending'", (task_id,))

    def waiting(self) -> list[dict]:
        """What's waiting for your OK, by conversation: one line each on the home screen."""
        rows = self._x("SELECT a.kind, t.thread_id, c.title FROM approvals a JOIN tasks t ON t.id=a.task_id "
                       "LEFT JOIN chats c ON c.id=t.thread_id WHERE a.status='pending' ORDER BY a.id DESC").fetchall()
        out: dict = {}
        for r in rows:
            k = r["thread_id"] or 0
            g = out.setdefault(k, {"chat_id": k, "title": r["title"] or "", "n": 0, "kinds": []})
            g["n"] += 1
            if r["kind"] not in g["kinds"]:
                g["kinds"].append(r["kind"])
        return list(out.values())

    def expire_approval(self, aid: int) -> None:
        self._x("UPDATE approvals SET status='expired', decided_at=? WHERE id=? AND status='pending'", (time.time(), aid))

    def update_approval_payload(self, aid: int, expected_hash: str, payload: dict) -> str | None:
        """Change a waiting draft in place (you edited it): same card, new text, new hash. None if it was handled."""
        if len(expected_hash or "") < 16:
            return None
        h = payload_hash(payload)
        with self.lock:
            cur = self.conn.execute("UPDATE approvals SET payload=?, hash=? WHERE id=? AND status='pending' AND hash LIKE ?",
                                    (json.dumps(payload, ensure_ascii=False), h, aid, expected_hash + "%"))
            self.conn.commit()
        return h if cur.rowcount == 1 else None

    def finish_approval(self, aid: int, status: str, result: str) -> None:
        self._x("UPDATE approvals SET status=?, result=? WHERE id=?", (status, result, aid))

    # ---- web sign-in ----
    def add_login_code(self, code: str, ttl: int = 600) -> None:
        self._x("INSERT OR REPLACE INTO login_codes(code_hash,expires_at,used) VALUES(?,?,0)", (_sha(code), time.time() + ttl))

    def use_login_code(self, code: str) -> bool:
        with self.lock:
            cur = self.conn.execute("UPDATE login_codes SET used=1 WHERE code_hash=? AND used=0 AND expires_at>?",
                                    (_sha(code), time.time()))
            self.conn.commit()
            return cur.rowcount == 1

    def add_session(self, token: str, ua: str, name: str = "") -> None:
        now = time.time()
        self._x("INSERT INTO web_sessions(token_hash,created_at,last_seen,user_agent,name) VALUES(?,?,?,?,?)",
                (_sha(token), now, now, ua[:200], name[:40]))

    def session(self, token: str) -> sqlite3.Row | None:
        return self._x("SELECT * FROM web_sessions WHERE token_hash=?", (_sha(token),)).fetchone() if token else None

    def list_sessions(self) -> list[sqlite3.Row]:
        return self._x("SELECT * FROM web_sessions ORDER BY last_seen DESC").fetchall()

    def drop_session_hash(self, prefix: str) -> int:
        if len(prefix) < 12:
            return 0
        return self._x("DELETE FROM web_sessions WHERE substr(token_hash,1,16)=?", (prefix[:16],)).rowcount

    def drop_sessions_named(self, name: str) -> None:
        self._x("DELETE FROM web_sessions WHERE name=?", (name,))

    def update_session(self, token: str, **fields) -> None:
        cols = ", ".join(f"{k}=?" for k in fields)
        self._x(f"UPDATE web_sessions SET {cols} WHERE token_hash=?", (*fields.values(), _sha(token)))

    def check_session(self, token: str, max_age: float) -> bool:
        row = self._x("SELECT created_at FROM web_sessions WHERE token_hash=?", (_sha(token),)).fetchone()
        if not row or time.time() - row["created_at"] > max_age:
            return False
        self._x("UPDATE web_sessions SET last_seen=? WHERE token_hash=?", (time.time(), _sha(token)))
        return True

    def drop_session(self, token: str) -> None:
        self._x("DELETE FROM web_sessions WHERE token_hash=?", (_sha(token),))
