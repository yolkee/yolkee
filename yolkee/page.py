"""The app's page is written in parts and shipped as one file.

    yolkee/static/page/page.html     the page's frame; each `@include name` line is replaced by that part
    yolkee/static/page/style.css     how it looks
    yolkee/static/page/*.js          what it does, one file per area (chat, home, health, money…), in page.html's order

    python3 -m yolkee.page            make yolkee/static/index.html (and the iPhone app's copy) from the parts
    python3 -m yolkee.page --check    only say whether they match (the tests run this)

Why one file is shipped: the phone keeps the page for when the Mac is off (sw.js, the iPhone app's copy), and one
file can never be half new, half old. Why parts: so a change is a small diff in the file it belongs to. Edit the parts,
never index.html; Developer mode's save makes the page for you. No build tools: this file is the whole step.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCLUDE = re.compile(r"^@include ([\w.-]+)\n?$")


def build(static: Path) -> str:
    parts = static / "page"
    out = []
    for line in (parts / "page.html").read_text(encoding="utf-8").splitlines(keepends=True):
        m = INCLUDE.match(line)
        if m:
            text = (parts / m.group(1)).read_text(encoding="utf-8")
            out.append(text if text.endswith("\n") or not text else text + "\n")
        else:
            out.append(line)
    return "".join(out)


def targets(root: Path) -> list[Path]:
    page = root / "yolkee" / "static" / "index.html"
    ios = root / "ios" / "Yolkee" / "Web" / "index.html"
    return [page] + ([ios] if ios.parent.is_dir() else [])


def stale(root: Path = ROOT) -> list[Path]:
    """The shipped copies that don't match the parts."""
    want = build(root / "yolkee" / "static")
    return [t for t in targets(root) if not t.is_file() or t.read_text(encoding="utf-8") != want]


def write(root: Path = ROOT) -> list[Path]:
    """Make the shipped page from the parts. Returns what changed."""
    want = build(root / "yolkee" / "static")
    changed = []
    for t in targets(root):
        if not t.is_file() or t.read_text(encoding="utf-8") != want:
            t.write_text(want, encoding="utf-8")
            changed.append(t)
    return changed


def main(argv: list[str]) -> int:
    if "--check" in argv:
        bad = stale()
        for b in bad:
            print(f"{b.relative_to(ROOT)} doesn't match yolkee/static/page/. Edit the parts, then run: python3 -m yolkee.page")
        return 1 if bad else 0
    for t in write():
        print("Made", t.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
