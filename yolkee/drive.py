"""Drive: your Google Drive as a tab. Read from the Google Drive app's own folder on this Mac (Google Drive for
desktop keeps it in ~/Library/CloudStorage), so Yolkee never needs your Google password or a token, and nothing
goes through anyone's server. Browse folders, see what changed lately, search by name or what's inside
(Spotlight), and open a file; ask about one and your AI reads it from here. Read-only: Yolkee never moves,
renames or deletes anything in it.

Other drives that sync to the same place (Dropbox, OneDrive, Box) can follow the same way.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from . import switches

HIDDEN = (".", "~$", "Icon\r")
KINDS = {"doc": (".doc", ".docx", ".gdoc", ".pages", ".rtf", ".txt", ".md", ".odt"),
         "sheet": (".xls", ".xlsx", ".gsheet", ".numbers", ".csv", ".tsv"),
         "slides": (".ppt", ".pptx", ".gslides", ".key"), "pdf": (".pdf",),
         "image": (".png", ".jpg", ".jpeg", ".heic", ".gif", ".webp", ".tif", ".tiff", ".svg"),
         "video": (".mp4", ".mov", ".m4v", ".avi"), "audio": (".mp3", ".m4a", ".wav", ".aac"),
         "zip": (".zip", ".tar", ".gz", ".7z")}


def roots() -> list[dict]:
    """Each Google account's Drive on this Mac: [{"id", "name", "path"}] (My Drive, and Shared drives if there)."""
    from . import accounts
    out = []
    for p in accounts.drive_dirs():
        acct = Path(p).parent.name.replace("GoogleDrive-", "") if Path(p).name == "My Drive" else Path(p).name.replace("GoogleDrive-", "")
        out.append({"id": str(len(out)), "name": acct, "path": str(p)})
    return out


def kind(name: str, is_dir: bool = False) -> str:
    if is_dir:
        return "folder"
    n = name.lower()
    return next((k for k, ext in KINDS.items() if n.endswith(ext)), "file")


def _root(rid: str) -> Path:
    r = next((x for x in roots() if x["id"] == str(rid or "0")), None)
    if not r:
        raise LookupError("Google Drive isn't on this Mac.")
    return Path(r["path"]).resolve()


def _inside(root: Path, rel: str) -> Path:
    p = (root / (rel or "")).resolve()
    if p != root and root not in p.parents:
        raise LookupError("That isn't in your Drive.")
    return p


def _row(root: Path, p: Path, st: os.stat_result | None = None) -> dict:
    from . import finder
    st = st or p.stat()
    d = p.is_dir()
    return {"name": p.name, "path": str(p.relative_to(root)), "kind": kind(p.name, d), "dir": d,
            "size": 0 if d else st.st_size, "mtime": st.st_mtime, **({} if d else {"link": _gdoc(p) or finder.link_for(str(p))})}


def _gdoc(p: Path) -> str:
    """A Google Doc, Sheet or Slides in the Drive folder is a small file naming it: open it on Google's site."""
    if p.suffix.lower() not in (".gdoc", ".gsheet", ".gslides", ".gdraw", ".gform"):
        return ""
    try:
        import json
        d = json.loads(p.read_text()[:4000])
        doc = str(d.get("doc_id") or "")
        if doc and doc.replace("-", "").replace("_", "").isalnum():
            return "https://docs.google.com/open?id=" + doc
        url = str(d.get("url") or "")
        return url if url.startswith("https://docs.google.com/") else ""
    except (OSError, ValueError):
        return ""


def listing(rid: str = "0", rel: str = "", limit: int = 400) -> dict:
    """One folder: folders first, then files, newest first."""
    root = _root(rid)
    here = _inside(root, rel)
    if not here.is_dir():
        raise LookupError("That folder isn't there any more.")
    rows = []
    try:
        for e in os.scandir(here):
            if e.name.startswith(HIDDEN):
                continue
            try:
                rows.append(_row(root, Path(e.path), e.stat()))
            except OSError:
                continue
    except OSError as err:
        raise LookupError(f"Couldn't open that folder ({err.strerror}).") from err
    rows.sort(key=lambda r: (not r["dir"], -r["mtime"] if not r["dir"] else 0, r["name"].lower()))
    crumbs, acc = [], Path()
    for part in Path(rel).parts if rel else ():
        acc = acc / part
        crumbs.append({"name": part, "path": str(acc)})
    return {"root": rid, "path": str(here.relative_to(root)) if here != root else "", "crumbs": crumbs, "items": rows[:limit],
            "more": max(0, len(rows) - limit)}


def _mdfind(args: list[str], root: Path, limit: int) -> list[Path]:
    try:
        out = subprocess.run(["mdfind", "-onlyin", str(root), *args], capture_output=True, text=True, timeout=12).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    ps = []
    for line in out.splitlines():
        p = Path(line)
        try:
            rel = p.relative_to(root)
        except ValueError:
            continue
        if any(x.startswith(HIDDEN) for x in rel.parts):
            continue
        ps.append(p)
        if len(ps) >= limit * 3:
            break
    return ps


def recent(rid: str = "0", days: int = 14, limit: int = 12) -> list[dict]:
    """What changed lately, newest first (Spotlight; a short walk if Spotlight hasn't indexed the Drive)."""
    root = _root(rid)
    cut = time.time() - days * 86400
    ps = _mdfind([f"kMDItemFSContentChangeDate >= $time.now(-{days * 86400})"], root, limit)
    if not ps:
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if not d.startswith(HIDDEN)][:40]
            ps += [Path(dp) / f for f in fns if not f.startswith(HIDDEN)]
            if len(ps) > 3000:
                break
    rows = []
    for p in ps:
        try:
            st = p.stat()
        except OSError:
            continue
        if p.is_file() and st.st_mtime >= cut:
            rows.append(_row(root, p, st))
    return sorted(rows, key=lambda r: -r["mtime"])[:limit]


def search(rid: str, q: str, limit: int = 30) -> list[dict]:
    """By name or by what's inside (Spotlight reads Docs, PDFs, Sheets…), newest first."""
    root = _root(rid)
    q = " ".join(str(q or "").split())[:80]
    if not q:
        return []
    from . import finder
    rows = []
    for r in finder.find_files(q, [str(root)], "", limit):
        p = Path(r.get("path", ""))
        try:
            rows.append(_row(root, p))
        except (OSError, ValueError):
            continue
    return rows[:limit]


def view(rid: str = "0", rel: str = "", q: str = "") -> dict:
    rs = roots()
    if not rs:
        return {"installed": False, "on": bool(switches.get("drive")), "roots": []}
    if not switches.get("drive"):
        return {"installed": True, "on": False, "roots": rs}
    out = {"installed": True, "on": True, "roots": rs}
    if q:
        out.update(root=rid, query=q, items=search(rid, q))
    else:
        out.update(listing(rid, rel))
        if not rel:
            out["recent"] = recent(rid)
    return out
