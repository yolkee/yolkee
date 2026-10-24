#!/usr/bin/env python3
"""Fill in the project's own GitHub address everywhere, once, before publishing (or in your fork).

  python3 scripts/set_repo.py OWNER/NAME [CODE-OWNER]    e.g.  python3 scripts/set_repo.py sam/yolkee

CODE-OWNER is the GitHub user (or org/team) who approves changes; it defaults to OWNER, so pass your own username
when the repository lives in an organization (python3 scripts/set_repo.py yolkee/yolkee sam).

It writes .github/CODEOWNERS from security/sensitive-paths.txt (so the two lists never drift apart), and puts the
address into the issue template, the README's clone line and Report a Problem.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = re.compile(r"YOUR-GITHUB-USERNAME/yolkee|yolkee/yolkee")


def codeowners(owner: str) -> str:
    paths = [l.strip() for l in (ROOT / "security" / "sensitive-paths.txt").read_text().splitlines()
             if l.strip() and not l.startswith("#")]
    rows = [f"/{p:<40} @{owner}" for p in paths]
    return ("# Who must approve changes (GitHub enforces this when \"Require review from Code Owners\" is on).\n"
            "# Made by scripts/set_repo.py from security/sensitive-paths.txt: edit that list, then run it again.\n\n"
            f"*{' ' * 41}@{owner}\n\n"
            "# Sensitive: passwords, keys, approvals, money, what leaves the Mac, packaging and CI.\n"
            + "\n".join(rows) + "\n")


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3) or not re.fullmatch(r"[\w.-]+/[\w.-]+", argv[1]) or \
            (len(argv) == 3 and not re.fullmatch(r"[\w.-]+(/[\w.-]+)?", argv[2])):
        print(__doc__)
        return 2
    repo = argv[1]
    owner = argv[2] if len(argv) == 3 else repo.split("/")[0]
    (ROOT / ".github" / "CODEOWNERS").write_text(codeowners(owner))
    for rel in (".github/ISSUE_TEMPLATE/config.yml", "README.md", "yolkee/report_bug.py"):
        p = ROOT / rel
        p.write_text(PLACEHOLDER.sub(repo, p.read_text()))
    print(f"Set to https://github.com/{repo}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
