#!/usr/bin/env python3
"""Security guard for pull requests: flags the changes a maintainer must look at with extra care.

  python3 scripts/guard.py BASE HEAD        (git revisions; CI passes the pull request's base and head)

It fails (exit 1) when a pull request:
  1. changes a sensitive file (security/sensitive-paths.txt): passwords, approvals, money, networking, packaging…
  2. adds a web address whose host isn't in security/allowed-hosts.txt (new places data could be sent)
  3. adds code patterns often used to hide or run things: eval/exec, shell=True, os.system, pickle, marshal,
     decoding long base64 blobs, dynamic imports, very long encoded strings
  4. adds an app to yolkee/extensions/*.json with a non-https address

A failure isn't an accusation: it means "a maintainer reads this part line by line". In CI the job passes once a
maintainer adds the "security-reviewed" label, which only people with write access can do.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# The rules (this script, security/*.txt) come from where this file is; CI runs the base branch's copy, so a pull
# request can't loosen the rules that judge it. The change itself is read from the repository in GUARD_REPO.
RULES = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("GUARD_REPO") or RULES).resolve()

RISKY = [
    (r"\beval\s*\(", "eval()"),
    (r"(?<![\w.])exec\s*\(", "exec()"),
    (r"shell\s*=\s*True", "shell=True"),
    (r"\bos\.system\s*\(", "os.system()"),
    (r"\bos\.popen\s*\(", "os.popen()"),
    (r"\bpickle\.loads?\s*\(", "pickle"),
    (r"\bmarshal\.loads?\s*\(", "marshal"),
    (r"\b__import__\s*\(", "__import__()"),
    (r"\bimportlib\.import_module\s*\(", "dynamic import"),
    (r"b64decode\s*\(", "base64 decoding"),
    (r"\bcompile\s*\([^)]*['\"]exec['\"]", "compile(..., 'exec')"),
    (r"new\s+Function\s*\(", "new Function()"),
    (r"\bdocument\.write\s*\(", "document.write()"),
    (r"['\"][A-Za-z0-9+/=]{180,}['\"]", "long encoded string"),
    (r"\\x[0-9a-fA-F]{2}(\\x[0-9a-fA-F]{2}){20,}", "long hex-escaped string"),
]
# The page can call every part of Yolkee: a new line in it that reaches approvals, passwords, payments or remote
# control is read with care too (the same list Developer mode uses before it installs a page change by itself).
UI = re.compile(r"(^|/)yolkee/static/(page/)?[^/]+\.(html|js|css)$|^ios/Yolkee/Web/")
UI_RISKY = re.compile(r"/api/(approvals|vault|logins|wallet|passkey|control|screen|dev|devices|update|mirror|"
                      r"connectors|accounts|purchases|privacy|perms|send|login|logout)\b|importScripts|"
                      r"document\.cookie|serviceWorker|credentials\.(get|create)")
URL = re.compile(r"(?:https?|wss?)://([A-Za-z0-9.-]+)")
SKIP_URL_CHECK = ("tests/", "docs/", "README", "SECURITY", "CONTRIBUTING", "LICENSING", "CLA", ".github/ISSUE_TEMPLATE/")


def _lines(path: str) -> list[str]:
    try:
        return [l.strip() for l in (RULES / path).read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]
    except OSError:
        return []


def sensitive_patterns() -> list[str]:
    return _lines("security/sensitive-paths.txt")


def allowed_hosts() -> set[str]:
    return {h.lower() for h in _lines("security/allowed-hosts.txt")}


def is_sensitive(path: str, patterns: list[str]) -> bool:
    return any(path.startswith(p) if p.endswith("/") else fnmatch.fnmatch(path, p) for p in patterns)


def host_ok(host: str, allowed: set[str]) -> bool:
    """Exactly a listed host; a `*.example.com` entry also covers example.com's own subdomains. (A plain entry
    never does: github.com must not let gist.github.com or a docs.google.com form through.)"""
    host = host.lower().rstrip(".")
    if host in allowed or host in ("localhost", "127.0.0.1"):
        return True
    return any(a.startswith("*.") and (host == a[2:] or host.endswith(a[1:])) for a in allowed)


def added_lines(diff: str) -> list[tuple[str, str]]:
    """(file, line) for every added line in a unified diff."""
    out, cur = [], ""
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            cur = raw[6:] if raw.startswith("+++ b/") else ("?unreadable name: " + raw[4:]) if raw[4:] != "/dev/null" else ""
        elif raw.startswith("+") and not raw.startswith("+++") and cur:
            out.append((cur, raw[1:]))
    return out


def check(changed: list[str], diff: str) -> list[str]:
    findings = []
    pats, allowed = sensitive_patterns(), allowed_hosts()
    for f in changed:
        if is_sensitive(f, pats):
            findings.append(f"sensitive file changed: {f}")
    for f, line in added_lines(diff):
        if f.startswith("?unreadable name"):
            findings.append(f"a file name the guard can't read: {f[18:][:120]}")
            continue
        if f.startswith("scripts/guard.py") or f.startswith("tests/test_guard.py"):
            continue                                    # the guard's own rules describe these patterns
        for rx, name in RISKY:
            if re.search(rx, line):
                findings.append(f"{name} added in {f}: {line.strip()[:120]}")
        if UI.search(f) and UI_RISKY.search(line):
            findings.append(f"the page reaches a guarded part in {f}: {line.strip()[:120]}")
        if not f.startswith(SKIP_URL_CHECK) and not f.startswith("yolkee/extensions/"):
            for host in URL.findall(line):
                if not host_ok(host, allowed):
                    findings.append(f"new web address {host} in {f}: {line.strip()[:120]}")
    for f in changed:
        if f.startswith("yolkee/extensions/") and f.endswith(".json") and (ROOT / f).exists():
            try:
                rows = json.loads((ROOT / f).read_text())
            except ValueError:
                findings.append(f"{f} isn't valid JSON")
                continue
            for r in rows if isinstance(rows, list) else []:
                for key in ("url", "urls", "login", "token_page", "help_page", "export"):
                    vals = r.get(key) if isinstance(r, dict) else None
                    for u in (vals if isinstance(vals, list) else [vals] if vals else []):
                        if not str(u).startswith("https://"):
                            findings.append(f"{f}: {r.get('id') or r.get('site')} uses a non-https address")
    return list(dict.fromkeys(findings))


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    base, head = argv[1], argv[2]
    # a .gitattributes in the PR can't mark files binary to hide them; names are never quoted (an odd or non-English
    # name would otherwise slip past the checks); a renamed file counts as both names (moving a sensitive file away
    # still touches it)
    plain = ("-c", "core.attributesFile=/dev/null", "-c", "core.quotePath=false")
    changed = [l for l in git(*plain, "diff", "--name-only", "--no-renames", f"{base}...{head}").splitlines() if l]
    diff = git(*plain, "diff", "--text", "--no-textconv", "--no-ext-diff", "--no-renames", "--unified=0", f"{base}...{head}")
    findings = check(changed, diff)
    if not findings:
        print("Guard: nothing sensitive in this change.")
        return 0
    print("Guard: a maintainer needs to review these parts line by line:\n")
    for f in findings:
        print(" -", f)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
