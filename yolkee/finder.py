"""Finding your files and photos, and opening them on your phone.

Files: Spotlight on the Mac (names and contents), only in the folders Yolkee may use. Photos: your Photos library
by date, album (Screenshots, Favorites, Selfies…) or media type, through Apple's Photos framework.
A result opens through a private one-hour link that works only while you're signed in to Yolkee.
"""
from __future__ import annotations

import os
import secrets
import subprocess
import time
from datetime import datetime
from pathlib import Path

from . import switches

LINK_TTL = 3600
_links: dict[str, tuple[str, float]] = {}
KINDS = {"pdf": "kind:pdf", "image": "kind:image", "document": "kind:document", "spreadsheet": "kind:spreadsheet",
         "presentation": "kind:presentation", "text": "kind:text", "folder": "kind:folder"}


class FinderError(Exception):
    pass


def link_for(path: str) -> str:
    tok = secrets.token_urlsafe(18)
    now = time.time()
    for k in [k for k, (_, t) in _links.items() if now - t > LINK_TTL]:
        _links.pop(k, None)
    _links[tok] = (path, now)
    return f"/api/file/{tok}"


def path_for(tok: str) -> str | None:
    v = _links.get(tok)
    if not v or time.time() - v[1] > LINK_TTL:
        return None
    return v[0]


def _inside(p: Path, roots: list[Path]) -> bool:
    for r in roots:
        try:
            p.resolve().relative_to(r.expanduser().resolve())
            return True
        except ValueError:
            continue
    return False


def _size(n: int) -> str:
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return ""


def _by_name(root: Path, q: str, budget: int = 4000) -> list[str]:
    """Files whose name has every word of the query, a quick bounded walk (no hidden folders, a few levels deep)."""
    words = [w.lower() for w in q.split() if w]
    out, seen = [], 0
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        if Path(dirpath).relative_to(root).parts.__len__() >= 6:
            dirs[:] = []
        for n in files + dirs:
            seen += 1
            if all(w in n.lower() for w in words):
                out.append(str(Path(dirpath) / n))
        if seen > budget or len(out) > 50:
            break
    return out


def find_files(query: str, roots: list[Path], kind: str = "", limit: int = 12) -> list[dict]:
    q = " ".join(str(query).split())[:120]
    if not q and not kind:
        raise FinderError("What should I look for?")
    expr = " ".join(x for x in (q, KINDS.get(kind.lower(), "")) if x)
    seen, out = set(), []
    for r in roots:
        d = r.expanduser()
        if not d.is_dir():
            continue
        try:
            lines = subprocess.run(["mdfind", "-onlyin", str(d), expr], capture_output=True, text=True,
                                   timeout=15).stdout.splitlines()
        except (OSError, subprocess.TimeoutExpired):
            lines = []
        if not lines and q:                     # Spotlight hasn't indexed it (just downloaded, a new folder): look by name
            lines = _by_name(d, q)
        for line in lines:
            path = Path(line)
            if line in seen or any(part.startswith(".") for part in path.parts) or not _inside(path, roots):
                continue
            seen.add(line)
            try:
                stt = path.stat()
            except OSError:
                continue
            out.append({"name": path.name, "folder": str(path.parent).replace(str(Path.home()), "~"), "path": str(path),
                        "size": _size(stt.st_size) if path.is_file() else "", "modified": stt.st_mtime,
                        "date": datetime.fromtimestamp(stt.st_mtime).strftime("%b %-d, %Y")})
    out.sort(key=lambda x: -x["modified"])            # newest first: usually the one you mean
    for x in out[:limit]:
        x["link"] = link_for(x["path"])
    return out[:limit]


# ------------------------------------------------------------------------------------------------ photos
ALBUMS = {"screenshots": 211, "favorites": 203, "selfies": 210, "recents": 209, "videos": 202, "portrait": 212,
          "live photos": 213, "panoramas": 201, "bursts": 207}


def _cache() -> Path:
    d = switches.home() / "cache" / "photos"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def _jpeg(asset, px: int, dest: Path) -> bool:
    import Photos
    from AppKit import NSBitmapImageRep
    if dest.exists():
        return True
    opts = Photos.PHImageRequestOptions.alloc().init()
    opts.setSynchronous_(True)
    opts.setNetworkAccessAllowed_(True)               # iCloud photos come down if needed
    opts.setDeliveryMode_(1)                          # high quality
    got = {}

    def cb(img, info):
        got["img"] = img
    Photos.PHImageManager.defaultManager().requestImageForAsset_targetSize_contentMode_options_resultHandler_(
        asset, (px, px), 0, opts, cb)
    img = got.get("img")
    if img is None:
        return False
    rep = NSBitmapImageRep.imageRepWithData_(img.TIFFRepresentation())
    data = rep.representationUsingType_properties_(3, {"NSImageCompressionFactor": 0.82}) if rep else None
    if not data:
        return False
    dest.write_bytes(bytes(data))
    os.chmod(dest, 0o600)
    return True


def find_photos(start: str = "", end: str = "", album: str = "", limit: int = 18) -> list[dict]:
    try:
        import Photos
        from Foundation import NSDate, NSPredicate, NSSortDescriptor
    except Exception as e:
        raise FinderError("Photos isn't available on this Mac.") from e
    status = int(Photos.PHPhotoLibrary.authorizationStatusForAccessLevel_(2))
    if status == 0:
        import threading
        ev = threading.Event()
        Photos.PHPhotoLibrary.requestAuthorizationForAccessLevel_handler_(2, lambda s: ev.set())
        ev.wait(60)
        status = int(Photos.PHPhotoLibrary.authorizationStatusForAccessLevel_(2))
    if status not in (3, 4):
        raise FinderError("Yolkee isn't allowed to see Photos yet. On your Mac: System Settings → Privacy & Security → "
                          "Photos → Yolkee → Full Access.")
    opts = Photos.PHFetchOptions.alloc().init()
    opts.setSortDescriptors_([NSSortDescriptor.sortDescriptorWithKey_ascending_("creationDate", False)])
    preds = []
    args = []
    if start:
        preds.append("creationDate >= %@")
        args.append(NSDate.dateWithTimeIntervalSince1970_(datetime.fromisoformat(start[:19]).timestamp()))
    if end:
        preds.append("creationDate < %@")
        args.append(NSDate.dateWithTimeIntervalSince1970_(datetime.fromisoformat(end[:19]).timestamp()))
    if preds:
        opts.setPredicate_(NSPredicate.predicateWithFormat_argumentArray_(" AND ".join(preds), args))
    opts.setFetchLimit_(max(1, min(limit, 60)))
    sub = ALBUMS.get(album.strip().lower()) if album else None
    if sub:
        cols = Photos.PHAssetCollection.fetchAssetCollectionsWithType_subtype_options_(2, sub, None)
        if cols.count() == 0:
            return []
        res = Photos.PHAsset.fetchAssetsInAssetCollection_options_(cols.firstObject(), opts)
    elif album:
        cols = Photos.PHAssetCollection.fetchAssetCollectionsWithType_subtype_options_(1, 2, None)   # your albums
        match = next((cols.objectAtIndex_(i) for i in range(cols.count())
                      if album.lower() in str(cols.objectAtIndex_(i).localizedTitle() or "").lower()), None)
        if match is None:
            raise FinderError(f"No album called {album}.")
        res = Photos.PHAsset.fetchAssetsInAssetCollection_options_(match, opts)
    else:
        res = Photos.PHAsset.fetchAssetsWithOptions_(opts)
    out = []
    cache = _cache()
    for i in range(min(res.count(), limit)):
        a = res.objectAtIndex_(i)
        aid = str(a.localIdentifier()).replace("/", "_")
        thumb, full = cache / f"{aid}-t.jpg", cache / f"{aid}-f.jpg"
        if not _jpeg(a, 360, thumb):
            continue
        made = a.creationDate()
        out.append({"date": datetime.fromtimestamp(made.timeIntervalSince1970()).strftime("%b %-d, %Y %-I:%M %p") if made else "",
                    "video": int(a.mediaType()) == 2, "thumb": link_for(str(thumb)), "_asset": aid, "_full": str(full)})
    return out


def full_photo(entry: dict) -> str:
    """Make the big version on demand (when you tap a thumbnail)."""
    import Photos
    full = Path(entry["_full"])
    if not full.exists():
        res = Photos.PHAsset.fetchAssetsWithLocalIdentifiers_options_([entry["_asset"].replace("_", "/")], None)
        if res.count():
            _jpeg(res.firstObject(), 2048, full)
    return link_for(str(full)) if full.exists() else ""


def photo_cards(items: list[dict]) -> list[dict]:
    """What the AI and the phone see: thumbnails plus a link that makes the full picture when opened."""
    out = []
    for p in items:
        full_tok = secrets.token_urlsafe(18)
        _links[full_tok] = ("photo:" + p["_asset"] + "|" + p["_full"], time.time())
        out.append({"date": p["date"], "video": p["video"], "thumb": p["thumb"], "full": f"/api/file/{full_tok}"})
    return out
