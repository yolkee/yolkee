#!/usr/bin/env python3
"""Build Yolkee once per colour, so the download is the colour picked on the website.

    python3 packaging/release_colors.py                 every colour
    python3 packaging/release_colors.py pink green      just these
    python3 packaging/release_colors.py --unsigned      a local test build (never publish it)

Each colour gets its own app icon, disk image (Yolkee-pink.dmg; Yellow, the default, is plain Yolkee.dmg), update package
(Yolkee-mac-pink.zip) and update feed (latest-pink.json), so a pink Yolkee also updates to a pink Yolkee. With a
Developer ID set up (packaging/notarize.py), every image is signed and notarized. Upload everything in dist-release/.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist-release"                             # every colour's download, side by side
COLORS = ["yellow", "blue", "purple", "pink", "orange", "green", "rainbow", "gray"]   # Profile → Color, in its order


def main(picked: list[str]) -> int:
    if "--unsigned" in picked:
        picked = [c for c in picked if c != "--unsigned"]
    elif not os.environ.get("YOLKEE_SIGN_ID"):           # an unsigned download asks people for their Mac password again
        print("A release must be signed: set YOLKEE_SIGN_ID to your Developer ID (packaging/notarize.py), "
              "or pass --unsigned for a test build that won't be published.")
        return 2
    bad = [c for c in picked if c not in COLORS]
    if bad:
        print(f"Unknown colour: {', '.join(bad)}. Pick from: {', '.join(COLORS)}")
        return 2
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    for c in picked or COLORS:
        print(f"\n=== {c} ===")
        r = subprocess.run([sys.executable, str(ROOT / "packaging" / "build_mac_app.py")], env={**os.environ, "YOLKEE_COLOR": c})
        if r.returncode:
            return r.returncode
        for f in (ROOT / "dist").iterdir():              # each build clears dist/, so keep every colour's files here
            if f.suffix in (".dmg", ".zip", ".json"):
                shutil.copy2(f, OUT / f.name)
    print("\ndone, upload everything in dist-release/:", ", ".join(sorted(p.name for p in OUT.iterdir())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
