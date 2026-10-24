"""Your notebook: notes you wrote or dictated, and meetings you recorded, in one list on the phone.

Notes are also saved to Apple Notes (folder Yolkee); this keeps Yolkee's own copy in ~/Yolkee/notes so the Notes tab
works on its own. Meetings come from ~/Yolkee/meetings: summary, decisions, to-dos, transcript, and the recording
(unless you turned off "Keep recordings"). Everything stays on your Mac, readable only by you.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

from . import switches


def _dir() -> Path:
    d = switches.home() / "notes"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def save_note(title: str, text: str) -> str:
    nid = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)
    p = _dir() / f"{nid}.json"
    p.write_text(json.dumps({"id": nid, "title": title, "text": text, "ts": time.time()}, ensure_ascii=False))
    os.chmod(p, 0o600)
    return nid


def _audio(mid: str) -> list[str]:
    from . import meetings
    try:
        d = meetings._dir(mid)
    except ValueError:
        return []
    return sorted(p.name for p in d.glob("chunk-*") if p.suffix.lower() in (".m4a", ".mp4", ".webm", ".ogg", ".wav", ".aac", ".caf"))


def items(limit: int = 100) -> list[dict]:
    out = []
    for p in sorted(_dir().glob("*.json"), reverse=True)[:limit]:
        try:
            n = json.loads(p.read_text())
            out.append({"id": "n:" + n["id"], "kind": "note", "title": n["title"], "ts": n["ts"],
                        "preview": " ".join(n["text"].split())[:120]})
        except (OSError, ValueError, KeyError):
            continue
    try:
        from . import meetings
        for m in meetings.recent(limit):
            full = meetings.meta(m["id"])
            notes = full.get("notes") or {}
            mins = max(1, int((full.get("ended") or time.time()) - full["started"]) // 60)
            out.append({"id": "m:" + m["id"], "kind": "meeting", "title": m["title"], "ts": m["started"],
                        "preview": (notes.get("summary") or [""])[0][:120] if notes.get("summary") else
                        {"recording": "Recording…", "writing": "Writing the notes…", "empty": "Nothing was heard"}.get(m["status"], ""),
                        "minutes": mins, "status": m["status"], "audio": bool(_audio(m["id"]))})
    except Exception:
        pass
    return sorted(out, key=lambda x: -x["ts"])[:limit]


def get(iid: str) -> dict | None:
    kind, _, key = (iid or "").partition(":")
    if kind == "n" and re.fullmatch(r"[\w-]{6,40}", key):
        try:
            n = json.loads((_dir() / f"{key}.json").read_text())
            return {"id": iid, "kind": "note", **{k: n[k] for k in ("title", "text", "ts")}}
        except (OSError, ValueError):
            return None
    if kind == "m":
        from . import meetings
        try:
            m = meetings.meta(key)
        except ValueError:
            return None
        audio = [{"name": a, "at": meetings.at(m, int(re.search(r"chunk-(\d+)", a).group(1)))} for a in _audio(key)]
        return {"id": iid, "kind": "meeting", "title": (m.get("notes") or {}).get("title") or m["title"], "ts": m["started"],
                "status": m["status"], "notes": m.get("notes") or {}, "attendees": m.get("attendees", []),
                "transcript": meetings.transcript(m), "audio": audio, "chunk_sec": int(m.get("chunk_sec", 60)),
                "segments": [{"at": meetings.at(m, x["seq"]), "text": x["text"]} for x in m["segments"]],
                "jots": m.get("jots", ""), "marks": m.get("marks", []), "done": m.get("done_actions", []),
                "minutes": max(1, int((m.get("ended") or time.time()) - m["started"]) // 60)}
    return None


def toggle_action(iid: str, i: int, done: bool) -> list[int]:
    """Tick off a to-do from the meeting (kept with the meeting)."""
    kind, _, key = (iid or "").partition(":")
    if kind != "m":
        return []
    from . import meetings

    def f(m):
        s = set(m.get("done_actions", []))
        (s.add if done else s.discard)(int(i))
        m["done_actions"] = sorted(s)
    return meetings.update(key, f).get("done_actions", [])


def audio_path(iid: str, name: str) -> Path | None:
    kind, _, key = (iid or "").partition(":")
    if kind != "m" or name not in _audio(key):
        return None
    from . import meetings
    return meetings._dir(key) / name


def delete(iid: str) -> bool:
    kind, _, key = (iid or "").partition(":")
    if kind == "n" and re.fullmatch(r"[\w-]{6,40}", key):
        p = _dir() / f"{key}.json"
        if p.exists():
            p.unlink()
            return True
    if kind == "m":
        from . import meetings
        try:
            d = meetings._dir(key)
        except ValueError:
            return False
        if d.exists():
            shutil.rmtree(d)
            return True
    return False


def search(query: str, limit: int = 20) -> list[dict]:
    """Notes and meeting notes whose words (title, text, summary, transcript) contain the query."""
    q = (query or "").strip().lower()
    if len(q) < 2:
        return []
    out = []
    for it in items(300):
        hay = f"{it['title']} {it.get('preview', '')}"
        if q not in hay.lower():
            try:
                full = get(it["id"]) or {}
                hay += " " + json.dumps({k: full.get(k) for k in ("text", "notes", "segments", "jots")}, ensure_ascii=False)
            except Exception:
                pass
        low = hay.lower()
        i = low.find(q)
        if i >= 0:
            snip = " ".join(hay[max(0, i - 50):i + 90].split())
            out.append({**it, "snippet": snip})
        if len(out) >= limit:
            break
    return out
