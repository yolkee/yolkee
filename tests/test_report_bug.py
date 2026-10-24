"""Report a problem: what can be included is scrubbed of anything private."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yolkee import report_bug, switches  # noqa: E402


def test_scrub_and_details(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    (tmp_path / "yolkee.log").write_text(
        "2026-10-17 INFO fine\n"
        "2026-10-17 WARNING mail from sam.lee@example.org at +1 (617) 555-0134 failed in /Users/sam/Documents/x.pdf\n"
        "2026-10-17 ERROR fetch https://bank.example.com/acct?id=998877 token abcdefghijklmnopqrstuvwxyz123456\n")
    errs = report_bug.recent_errors()
    assert len(errs) == 2
    joined = " ".join(errs)
    for private in ("sam.lee", "555-0134", "/Users/sam", "998877", "abcdefghijklmnop"):
        assert private not in joined
    assert "[email]" in joined and "[link]" in joined and "[path]" in joined and "bank.example" not in joined
    d = report_bug.details("1.2.3", "claude")
    assert d["version"] == "1.2.3" and d["repo"].startswith("https://github.com/")
    monkeypatch.setattr(switches, "get", lambda k: "javascript:alert(1)" if k == "repo_url" else None)
    assert report_bug.repo_url() == report_bug.REPO
