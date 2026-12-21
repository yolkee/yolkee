#!/usr/bin/env python3
"""Build Yolkee.app: a double-clickable Mac app. Runs on macOS or Linux; nothing is compiled.
    python3 packaging/build_mac_app.py            → dist/Yolkee-mac.zip

Yolkee.app/Contents:
  MacOS/Yolkee          launcher (packaging/launcher.sh). On first launch it downloads a private, standalone
                          Python (python-build-standalone) and the libraries in requirements.txt into
                          ~/Library/Application Support/Yolkee/runtime, then starts the background service.
  Resources/app           Yolkee itself + requirements.txt
  Resources/AppIcon.icns
"""
from __future__ import annotations

import io
import plistlib
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
VERSION = os.environ.get("YOLKEE_VERSION", "0.5.0")


def signing_key():
    """Release signing key (Ed25519 PEM) from YOLKEE_SIGNING_KEY. Keep it offline; never commit it."""
    path = os.environ.get("YOLKEE_SIGNING_KEY", "")
    if not path:
        return None
    from cryptography.hazmat.primitives import serialization
    return serialization.load_pem_private_key(Path(path).expanduser().read_bytes(), password=None)


def native_window(dest: Path) -> bool:
    """The Mac window app, for Apple silicon and Intel in one file. False when this machine can't build it."""
    import shutil as _sh
    if sys.platform != "darwin" or not _sh.which("swiftc") or not _sh.which("lipo"):
        return False
    src, parts = ROOT / "packaging" / "mac" / "main.swift", []
    try:
        for arch in ("arm64", "x86_64"):
            out = dest.with_name(f"Yolkee-{arch}")
            subprocess.run(["swiftc", "-O", "-target", f"{arch}-apple-macos12", str(src), "-o", str(out)],
                           check=True, capture_output=True, timeout=600)
            parts.append(out)
        subprocess.run(["lipo", "-create", *map(str, parts), "-output", str(dest)], check=True, capture_output=True)
        dest.chmod(0o755)
        return True
    except (subprocess.SubprocessError, OSError) as e:
        print("   (no native window, the launcher opens a browser window instead:", e, ")")
        return False
    finally:
        for p in parts:
            p.unlink(missing_ok=True)


def make_icns(png_1024: bytes, dest: Path) -> None:
    from PIL import Image
    src = Image.open(io.BytesIO(png_1024)).convert("RGBA")
    entries = [(b"ic11", 32), (b"ic12", 64), (b"ic07", 128), (b"ic13", 256), (b"ic08", 256),
               (b"ic14", 512), (b"ic09", 512), (b"ic10", 1024)]
    chunks = b""
    for ostype, px in entries:
        buf = io.BytesIO()
        src.resize((px, px), Image.LANCZOS).save(buf, "PNG")
        data = buf.getvalue()
        chunks += ostype + struct.pack(">I", len(data) + 8) + data
    dest.write_bytes(b"icns" + struct.pack(">I", len(chunks) + 8) + chunks)


def build() -> Path:
    app = DIST / "Yolkee.app"
    shutil.rmtree(DIST, ignore_errors=True)
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    res = contents / "Resources"
    res.mkdir()

    print("1/3 app code")
    shutil.copytree(ROOT / "yolkee", res / "app" / "yolkee", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copy(ROOT / "requirements.txt", res / "app" / "requirements.txt")
    if (ROOT / "requirements.lock").exists():
        shutil.copy(ROOT / "requirements.lock", res / "app" / "requirements.lock")
    if os.environ.get("YOLKEE_FRESH_START", "0") == "1":     # test builds only: every new version starts like a new user
        (res / "app" / "FRESH_START").write_text("Remove this file to keep chats and memory across updates.\n")
    import time
    (res / "app" / "BUILD").write_text(f"{VERSION}-{int(time.time())}\n")
    (res / "app" / "VERSION").write_text(VERSION + "\n")
    head = os.environ.get("YOLKEE_SOURCE_HEAD", "")     # which source commit this is (Developer mode: what's new since)
    if not head:
        try:
            head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        except OSError:
            head = ""
    if head:
        (res / "app" / "SOURCE_HEAD").write_text(head + "\n")
    feed = os.environ.get("YOLKEE_UPDATE_FEED", "")       # e.g. https://yoursite.com/yolkee/latest.json
    key = signing_key()
    if feed and not key:                                 # a feed without a key ships an app that can never update
        raise SystemExit("YOLKEE_UPDATE_FEED is set but YOLKEE_SIGNING_KEY isn't: updates must be signed (packaging/make_signing_key.py).")
    if feed:
        (res / "app" / "UPDATE_FEED").write_text(feed + "\n")
    if key:                                              # updates are accepted only when signed with this key
        import base64
        from cryptography.hazmat.primitives import serialization
        pub = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        (res / "app" / "UPDATE_PUBKEY").write_text(base64.b64encode(pub).decode() + "\n")
    print("2/3 launcher, window, icon, Info.plist")
    # The app opens as its own Mac window (packaging/mac/main.swift, built with Apple's swiftc), which runs the
    # launcher and shows Yolkee. Without swiftc (Linux, CI) the launcher itself is the app and opens a browser window.
    window = native_window(contents / "MacOS" / "Yolkee")
    launcher = contents / "MacOS" / ("yolkee-launcher" if window else "Yolkee")
    shutil.copy(ROOT / "packaging" / "launcher.sh", launcher)
    for f in ("setup_window.js", "setup_window.html"):       # the friendly first-launch window
        shutil.copy(ROOT / "packaging" / f, res / f)
    launcher.chmod(0o755)
    sys.path.insert(0, str(ROOT / "packaging"))
    from make_icons import draw_yolkee, png_bytes
    sys.path.insert(0, str(ROOT))
    from yolkee.icons import TARGET, recolor_bytes
    color = os.environ.get("YOLKEE_COLOR", "yellow")      # the colour picked on the website (one download each)
    if color not in TARGET:
        raise SystemExit(f"YOLKEE_COLOR must be one of: {', '.join(TARGET)}")
    make_icns(recolor_bytes(png_bytes(draw_yolkee(1024, "mac", 1.0)), color), res / "AppIcon.icns")
    (res / "color").write_text(color + "\n")               # Yolkee starts in it (icons.bundle_color)
    with open(contents / "Info.plist", "wb") as f:
        plistlib.dump({
            "CFBundleName": "Yolkee", "CFBundleDisplayName": "Yolkee", "CFBundleIdentifier": "app.yolkee.mac",
            "CFBundleVersion": VERSION, "CFBundleShortVersionString": VERSION, "CFBundleExecutable": "Yolkee",
            "CFBundleIconFile": "AppIcon", "CFBundlePackageType": "APPL", "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True, "LSApplicationCategoryType": "public.app-category.productivity",
            "NSAppleEventsUsageDescription": "Yolkee uses Mail to read emails and send the ones you approve.",
            "NSMicrophoneUsageDescription": "Yolkee listens when you talk to it or record a meeting.",
            "NSCameraUsageDescription": "Yolkee uses the camera when you take a photo for a chat.",
            "NSHumanReadableCopyright": "Yolkee · personal project",
        }, f)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import notarize                                      # a Developer ID, when there is one: before zipping
    signed = sys.platform == "darwin" and notarize.sign_app(app)
    (DIST / "How to install.txt").write_text(
        "Yolkee for Mac\n\n"
        "1. Drag Yolkee into your Applications folder.\n"
        + ("2. Open it. Yolkee sets itself up (about a minute, once).\n" if signed else
           "2. Open it. The first time, macOS says it can't verify the developer: click Done, open\n"
           "   System Settings → Privacy & Security, scroll down and click “Open Anyway” next to Yolkee.\n"
           "   Yolkee then sets itself up (about a minute, once).\n") +
        "3. The Setup screen opens. Tap the buttons from top to bottom.\n\n"
        "Yolkee keeps running in the background. Open the app any time to see your chats.\n")
    print("3/3 zip")
    out = DIST / ("Yolkee-mac.zip" if color == "yellow" else f"Yolkee-mac-{color}.zip")
    out.unlink(missing_ok=True)
    if sys.platform == "darwin":                         # ditto keeps the signatures (a script's lives in its attributes)
        stage = DIST / ".zip"
        shutil.rmtree(stage, ignore_errors=True)
        stage.mkdir()
        subprocess.run(["/usr/bin/ditto", str(app), str(stage / "Yolkee.app")], check=True)
        shutil.copy2(DIST / "How to install.txt", stage)
        subprocess.run(["/usr/bin/ditto", "-c", "-k", "--sequesterRsrc", str(stage), str(out)], check=True)
        shutil.rmtree(stage, ignore_errors=True)
    else:
        subprocess.run(["zip", "-qry", out.name, "Yolkee.app", "How to install.txt"], cwd=DIST, check=True)
    # The update feed: upload latest.json next to Yolkee-mac.zip. Every copy of Yolkee checks it.
    import hashlib
    import json
    dl = os.environ.get("YOLKEE_DOWNLOAD_URL", "https://example.com/yolkee/Yolkee-mac.zip").replace("Yolkee-mac.zip", out.name)
    info = {"version": VERSION, "url": dl, "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            "notes": os.environ.get("YOLKEE_NOTES", ""),
            "released": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "min_macos": "12.0", "channel": os.environ.get("YOLKEE_CHANNEL", "stable")}   # all signed with the rest
    if os.environ.get("YOLKEE_MIN_VERSION"):             # older builds must update (security fix): skips the waiting period
        info["min_version"] = os.environ["YOLKEE_MIN_VERSION"]
    key = signing_key()
    if key:
        import base64
        sys.path.insert(0, str(ROOT))
        from yolkee.updater import payload_bytes
        info["sig"] = base64.b64encode(key.sign(payload_bytes(info))).decode()
    (DIST / ("latest.json" if color == "yellow" else f"latest-{color}.json")).write_text(json.dumps(info, indent=1) + "\n")
    return out


if __name__ == "__main__":
    z = build()
    print(f"done: {z} ({z.stat().st_size / 1e6:.1f} MB)")
    try:                                                 # the website download: open, drag to Applications
        import make_dmg
        d = make_dmg.build()
        print(f"done: {d} ({d.stat().st_size / 1e6:.1f} MB)")
    except (SystemExit, Exception) as e:
        print(f"skipped Yolkee.dmg: {e}")
