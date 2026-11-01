"""Drive: your cloud drives as one tab. Yolkee finds the ones syncing to this Mac by themselves (Google Drive,
iCloud Drive, Dropbox, OneDrive keep their folders in ~/Library/CloudStorage, or iCloud's own place), so it never
needs a password or a token, and nothing goes through anyone's server. The ones it finds light up; the others show
how to get them. Browse folders, see what changed lately, search by name or what's inside (Spotlight), and open a
file; ask about one and your AI reads it from here. Read-only: Yolkee never moves, renames or deletes anything.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import time
from pathlib import Path

from . import switches

log = logging.getLogger("yolkee.drive")

HIDDEN = (".", "~$", "Icon\r")
KINDS = {"doc": (".doc", ".docx", ".gdoc", ".pages", ".rtf", ".txt", ".md", ".odt"),
         "sheet": (".xls", ".xlsx", ".gsheet", ".numbers", ".csv", ".tsv"),
         "slides": (".ppt", ".pptx", ".gslides", ".key"), "pdf": (".pdf",),
         "image": (".png", ".jpg", ".jpeg", ".heic", ".gif", ".webp", ".tif", ".tiff", ".svg"),
         "video": (".mp4", ".mov", ".m4v", ".avi"), "audio": (".mp3", ".m4a", ".wav", ".aac"),
         "zip": (".zip", ".tar", ".gz", ".7z")}


HOME = Path.home
PROVIDERS = [("google", "Google Drive"), ("icloud", "iCloud Drive"), ("dropbox", "Dropbox"), ("onedrive", "OneDrive")]
GET = {"google": "Install Google Drive for desktop and sign in.",
       "icloud": "Turn on iCloud Drive in System Settings, under your name, then iCloud.",
       "dropbox": "Install the Dropbox app for Mac and sign in.",
       "onedrive": "Install OneDrive from the Mac App Store and sign in."}


def _found() -> list[tuple[str, str, Path]]:
    """(provider, account, folder) for every drive syncing to this Mac."""
    from . import accounts
    home = HOME()
    cs = home / "Library" / "CloudStorage"
    out: list[tuple[str, str, Path]] = []
    for p in accounts.drive_dirs():
        p = Path(p)
        out.append(("google", (p.parent.name if p.name == "My Drive" else p.name).replace("GoogleDrive-", ""), p))
    ic = home / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    if ic.is_dir():
        out.append(("icloud", "iCloud", ic))
    for prov, pat, old in (("dropbox", "Dropbox*", "Dropbox"), ("onedrive", "OneDrive*", "OneDrive")):
        try:
            got = sorted(d for d in cs.glob(pat) if d.is_dir())
        except OSError:
            got = []
        if not got and (home / old).is_dir() and not (home / old).is_symlink():
            got = [home / old]                         # an older app keeps it in your home folder
        for d in got:
            acct = d.name.split("-", 1)[1] if "-" in d.name else ""
            out.append((prov, acct.strip() or dict(PROVIDERS)[prov], d))
    return out


def roots() -> list[dict]:
    """Each drive on this Mac: [{"id", "provider", "label", "name" (the account), "path"}], Google first."""
    order = [p for p, _ in PROVIDERS]
    seen: dict[str, int] = {}
    out = []
    for prov, acct, p in sorted(_found(), key=lambda x: order.index(x[0])):
        n = seen[prov] = seen.get(prov, -1) + 1
        out.append({"id": f"{prov}-{n}", "provider": prov, "label": dict(PROVIDERS)[prov], "name": acct, "path": str(p)})
    return out


_MODEL: list[str] = []


def model() -> str:
    """'MacBook Air', 'iMac'…: what this Mac is called, for "the drive folders on your MacBook Air"."""
    if not _MODEL:
        try:
            out = subprocess.run(["system_profiler", "SPHardwareDataType"], capture_output=True, text=True, timeout=8).stdout
            m = re.search(r"Model Name:\s*(.+)", out)
            _MODEL.append(m.group(1).strip()[:30] if m else "Mac")
        except (OSError, subprocess.SubprocessError):
            _MODEL.append("Mac")
    return _MODEL[0]


def providers(rs: list[dict] | None = None) -> list[dict]:
    """The four, lit when found: [{"id", "name", "on", "root", "get"}]."""
    rs = roots() if rs is None else rs
    return [{"id": p, "name": n, "on": any(r["provider"] == p for r in rs),
             "root": next((r["id"] for r in rs if r["provider"] == p), ""), "get": GET[p]} for p, n in PROVIDERS]


def kind(name: str, is_dir: bool = False) -> str:
    if is_dir:
        return "folder"
    n = name.lower()
    return next((k for k, ext in KINDS.items() if n.endswith(ext)), "file")


def allow_cloud_downloads() -> bool:
    """Let this process bring a file down from iCloud Drive (or another cloud drive) when it reads one that's only in
    the cloud. macOS refuses that to background programs by default ("Resource deadlock avoided", errno 11), which
    is why Finder opens such a file and Yolkee couldn't. Apple's own switch, for this process only."""
    import ctypes
    import sys
    if sys.platform != "darwin":
        return False
    try:
        libc = ctypes.CDLL(None)
        # IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES = 3, IOPOL_SCOPE_PROCESS = 0, IOPOL_MATERIALIZE_DATALESS_FILES_ON = 2
        return libc.setiopolicy_np(3, 0, 2) == 0
    except (OSError, AttributeError):
        return False


def folders() -> list[Path]:
    """Every drive folder shown in Drive (with the switch on): files in them open from Drive, read-only."""
    try:
        return [Path(r["path"]) for r in roots()] if switches.get("drive") else []
    except Exception:
        return []


def _root(rid: str) -> Path:
    rs = roots()
    r = next((x for x in rs if x["id"] == str(rid)), None) if rid else (rs[0] if rs else None)
    if not r:
        raise LookupError("That drive isn't on this Mac.")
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


def listing(rid: str = "", rel: str = "", limit: int = 400) -> dict:
    """One folder: folders first, then files, newest first."""
    root = _root(rid)
    here = _inside(root, rel)
    if not here.is_dir():
        raise LookupError("That folder isn't there any more.")
    rows, missed = [], []
    try:
        for e in os.scandir(here):
            if e.name.startswith(".") and e.name.endswith(".icloud") and len(e.name) > 8:   # in iCloud, not on this Mac yet
                try:
                    rows.append({"name": e.name[1:-7], "path": str(Path(e.path).relative_to(root)), "kind": kind(e.name[1:-7]),
                                 "dir": False, "size": 0, "mtime": e.stat().st_mtime, "cloud": True})
                except OSError:
                    pass
                continue
            if e.name.startswith(HIDDEN):
                continue
            try:
                rows.append(_row(root, Path(e.path), e.stat()))
            except OSError as err:                  # macOS wouldn't say its size or date: still list it, never hide it
                missed.append(err.strerror or type(err).__name__)
                try:
                    d = e.is_dir()
                except OSError:
                    d = False
                rows.append({"name": e.name, "path": str(Path(e.path).relative_to(root)), "kind": kind(e.name, d), "dir": d,
                             "size": 0, "mtime": 0, **({} if d else {"link": ""})})
    except OSError as err:
        raise LookupError(f"Couldn't open that folder ({err.strerror}).") from err
    if missed:
        log.info("drive: %d item(s) without details in a folder (%s)", len(missed), ", ".join(sorted(set(missed))))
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


def recent(rid: str = "", days: int = 14, limit: int = 12) -> list[dict]:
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
            try:
                rows.append(_row(root, p, st))
            except OSError:
                continue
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


def view(rid: str = "", rel: str = "", q: str = "") -> dict:
    rs = roots()
    pv = providers(rs)
    if not rs:
        return {"installed": False, "on": bool(switches.get("drive")), "roots": [], "providers": pv}
    if not switches.get("drive"):
        return {"installed": True, "on": False, "roots": rs, "providers": pv}
    rid = rid if any(r["id"] == rid for r in rs) else rs[0]["id"]
    out = {"installed": True, "on": True, "roots": rs, "providers": pv, "mac": model()}
    if q:
        out.update(query=q, items=search(rid, q))
    else:
        out.update(listing(rid, rel))
        if not rel:
            out["recent"] = recent(rid)
    out["root"] = rid
    return out
