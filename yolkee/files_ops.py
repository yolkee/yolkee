"""Moving, renaming and tidying your files, after you approve one card.

The AI proposes the whole set of changes at once (e.g. "these 19 screenshots → Desktop/Screenshots"); you see the
list on your phone and tap Approve; then Yolkee on the Mac does it. Only inside the folders Yolkee may use
(Desktop, Documents, Downloads by default). Nothing is ever overwritten: a name that's taken gets " 2". "Delete"
means the Trash, so it can be put back. Every run is logged in ~/Yolkee/files/ so it can be undone.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from . import switches

MAX = 300


class FilesError(Exception):
    pass


def _inside(p: Path, roots: list[Path]) -> bool:
    for r in roots:
        try:
            p.relative_to(r.expanduser().resolve())
            return True
        except ValueError:
            continue
    return False


def _free(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suf = dest.stem, dest.suffix
    for i in range(2, 1000):
        cand = dest.with_name(f"{stem} {i}{suf}")
        if not cand.exists():
            return cand
    raise FilesError(f"Too many files named {dest.name}")


def describe(changes: list, roots: list[Path]) -> list[dict]:
    """Check every change before asking: the file exists, stays inside allowed folders, nothing gets overwritten."""
    out = []
    for c in (changes or [])[:MAX]:
        if not isinstance(c, dict):
            continue
        action = "trash" if str(c.get("action", "move")).lower() in ("trash", "delete", "remove") else "move"
        src = Path(os.path.expanduser(str(c.get("from", "")).strip())).resolve()
        if not src.exists():
            raise FilesError(f"Couldn't find {src}.")
        if not _inside(src, roots):
            raise FilesError(f"{src} is outside the folders Yolkee may use.")
        if src in [r.expanduser().resolve() for r in roots]:
            raise FilesError(f"Won't move the whole {src.name} folder.")
        item = {"action": action, "from": str(src), "name": src.name, "dir": src.is_dir()}
        if action == "move":
            to = str(c.get("to", "")).strip()
            if not to:
                raise FilesError(f"Say where {src.name} should go.")
            dest = Path(os.path.expanduser(to))
            if not dest.is_absolute():
                dest = src.parent / dest
            dest = dest.resolve()
            if to.endswith("/") or (dest.exists() and dest.is_dir()):
                dest = dest / src.name               # "into this folder"
            if not _inside(dest, roots):
                raise FilesError(f"{dest} is outside the folders Yolkee may use.")
            if dest == src:
                continue
            if src.is_dir() and str(dest).startswith(str(src) + os.sep):
                raise FilesError(f"Can't move {src.name} into itself.")
            item["to"] = str(dest)
        out.append(item)
    if not out:
        raise FilesError("Nothing to change.")
    return out


def _trash(src: Path) -> Path:
    t = Path.home() / ".Trash"
    t.mkdir(exist_ok=True)
    dest = _free(t / src.name)
    shutil.move(str(src), str(dest))
    return dest


def apply(changes: list, roots: list[Path]) -> str:
    moved = trashed = 0
    skipped, log = [], []
    for c in changes:
        src = Path(c["from"])
        try:
            if not src.exists() or not _inside(src.resolve(), roots):
                skipped.append(src.name)
                continue
            if c["action"] == "trash":
                dest = _trash(src)
                trashed += 1
            else:
                dest = Path(c["to"])
                if not _inside(dest.parent.resolve() if dest.parent.exists() else dest.parent, roots):
                    skipped.append(src.name)
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest = _free(dest)
                shutil.move(str(src), str(dest))
                moved += 1
            log.append({"from": str(src), "to": str(dest)})
        except OSError:
            skipped.append(src.name)
    if log:
        d = switches.home() / "files"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"moves-{int(time.time())}.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    parts = ([f"moved {moved} item{'s' if moved != 1 else ''}"] if moved else []) + \
            ([f"put {trashed} in the Trash"] if trashed else [])
    msg = ("Done: " + " and ".join(parts) + ".") if parts else "Nothing was changed."
    if skipped:
        msg += f" Skipped {len(skipped)}: {', '.join(skipped[:3])}{'…' if len(skipped) > 3 else ''}."
    return msg


def undo_last() -> str:
    d = switches.home() / "files"
    logs = sorted(d.glob("moves-*.json")) if d.exists() else []
    if not logs:
        return "Nothing to undo."
    back = 0
    for m in reversed(json.loads(logs[-1].read_text())):
        cur, orig = Path(m["to"]), Path(m["from"])
        if cur.exists() and not orig.exists():
            orig.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(cur), str(orig))
            back += 1
    logs[-1].rename(logs[-1].with_suffix(".undone"))
    return f"Put {back} item{'s' if back != 1 else ''} back where they were."
