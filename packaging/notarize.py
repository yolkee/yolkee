"""Sign Yolkee with a Developer ID and have Apple notarize it, so a downloaded copy opens with one click.

    python3 packaging/build_mac_app.py && python3 packaging/make_dmg.py   (make_dmg calls this by itself)

Off until two things are set on the Mac that builds the release (nothing secret is stored in the repository):

    YOLKEE_SIGN_ID         the certificate's name, e.g. "Developer ID Application: Your Name (TEAMID1234)"
                           (security find-identity -v -p codesigning lists it once it's in your keychain)
    YOLKEE_NOTARY_KEYCHAIN (optional) the keychain file that holds that profile, if not the login keychain
    YOLKEE_NOTARY_PROFILE  a notarytool keychain profile, made once with
                           xcrun notarytool store-credentials yolkee-notary --apple-id you@example.com --team-id TEAMID1234
                           (it asks for an app-specific password from appleid.apple.com)

Without them the app stays ad-hoc signed, and the first open needs System Settings → Privacy & Security → Open Anyway.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTITLEMENTS = Path(__file__).resolve().parent / "mac" / "entitlements.plist"


def identity() -> str:
    return os.environ.get("YOLKEE_SIGN_ID", "").strip()


def profile() -> str:
    return os.environ.get("YOLKEE_NOTARY_PROFILE", "").strip()


def _kc() -> list[str]:
    """A separate keychain file for the notary profile (YOLKEE_NOTARY_KEYCHAIN), when the login keychain can't be
    written from where the build runs (a terminal session without a screen)."""
    kc = os.environ.get("YOLKEE_NOTARY_KEYCHAIN", "").strip()
    return ["--keychain", kc] if kc else []


def _run(cmd: list[str]) -> None:
    print("  $", " ".join(cmd[:4]), "…" if len(cmd) > 4 else "")
    subprocess.run(cmd, check=True)


def _macho(p: Path) -> bool:
    """A compiled program or library (scripts and data are sealed by signing the app)."""
    try:
        with open(p, "rb") as f:
            return f.read(4) in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca")
    except OSError:
        return False


def sign_app(app: Path) -> bool:
    """Every binary inside first, then the app, with the hardened runtime and a secure timestamp (Apple requires both)."""
    who = identity()
    if not who:
        print("not signing with a Developer ID (YOLKEE_SIGN_ID isn't set): the app stays ad-hoc signed")
        return False
    base = ["codesign", "--force", "--options", "runtime", "--sign", who] + (["--timestamp"] if who != "-" else [])   # "-": a dry run
    if ENTITLEMENTS.exists():
        base += ["--entitlements", str(ENTITLEMENTS)]
    main = app / "Contents" / "MacOS" / "Yolkee"                   # signed with the app, after everything inside it
    inner = [p for p in app.rglob("*") if p.is_file() and not p.is_symlink() and p != main
             and (_macho(p) or p.parent == main.parent)]               # programs, and the launcher script next to them
    for p in sorted(inner, key=lambda p: -len(p.parts)):           # deepest first, the app itself last
        _run(base + [str(p)])
    _run(base + [str(app)])
    _run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app)])
    return True


def _submit(dmg: Path, prof: str) -> None:
    """Send it and wait. notarytool exits 0 even when Apple says no, so read the answer, and Apple's reasons if no."""
    import json
    print("  $ xcrun notarytool submit", dmg.name, "(a few minutes)")
    r = subprocess.run(["xcrun", "notarytool", "submit", str(dmg), "--keychain-profile", prof, *_kc(), "--wait",
                        "--output-format", "json"], capture_output=True, text=True)
    try:
        ans = json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"notarytool: {r.stderr.strip() or r.stdout.strip()}")
    if ans.get("status") != "Accepted":
        log = subprocess.run(["xcrun", "notarytool", "log", ans.get("id", ""), "--keychain-profile", prof, *_kc()],
                             capture_output=True, text=True).stdout
        try:
            why = "; ".join(f"{i.get('path')}: {i.get('message')}" for i in json.loads(log).get("issues") or [])
        except ValueError:
            why = log[:500]
        raise RuntimeError(f"Apple didn't accept it ({ans.get('status')}): {why}")


def notarize_dmg(dmg: Path) -> bool:
    """Sign the disk image, send it to Apple, wait, and staple the ticket so it checks out even offline."""
    who, prof = identity(), profile()
    if not who:
        return False
    _run(["codesign", "--force", "--timestamp", "--sign", who, str(dmg)])
    if not prof:
        print("signed, not notarized (YOLKEE_NOTARY_PROFILE isn't set)")
        return False
    _run(["codesign", "--verify", "--deep", "--strict", str(dmg)])
    _submit(dmg, prof)
    _run(["xcrun", "stapler", "staple", str(dmg)])
    _run(["spctl", "--assess", "--type", "open", "--context", "context:primary-signature", "--verbose=2", str(dmg)])
    print("notarized and stapled: opens with one click on any Mac")
    return True


if __name__ == "__main__":
    dmg = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "Yolkee.dmg"
    sys.exit(0 if notarize_dmg(dmg) else 1)
