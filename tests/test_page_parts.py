"""The app's page is written in parts (yolkee/static/page/) and shipped as one file: they always match."""
import re
import subprocess
import sys
from pathlib import Path

from yolkee import page

ROOT = Path(__file__).resolve().parent.parent


def test_the_shipped_page_is_made_from_its_parts():
    assert not page.stale(), "Edit yolkee/static/page/, then run: python3 -m yolkee.page"
    r = subprocess.run([sys.executable, "-m", "yolkee.page", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_every_part_is_used_once_and_parts_stay_small():
    parts = ROOT / "yolkee" / "static" / "page"
    used = re.findall(r"(?m)^@include ([\w.-]+)$", (parts / "page.html").read_text())
    files = sorted(p.name for p in parts.iterdir() if p.name != "page.html")
    assert sorted(used) == files and len(set(used)) == len(used)
    for f in files:
        assert (parts / f).read_text().count("\n") < 2000, f            # split a part that grows past this


def test_a_change_to_a_part_reaches_the_page_and_the_iphone_copy(tmp_path):
    import shutil
    for d in ("yolkee/static/page", "ios/Yolkee/Web"):
        (tmp_path / d).mkdir(parents=True)
    for f in (ROOT / "yolkee/static/page").iterdir():
        shutil.copy2(f, tmp_path / "yolkee/static/page" / f.name)
    js = tmp_path / "yolkee/static/page/start.js"
    js.write_text(js.read_text() + "// a small change\n")
    assert set(page.stale(tmp_path)) == set(page.targets(tmp_path))
    page.write(tmp_path)
    assert not page.stale(tmp_path)
    assert "// a small change\n</script>" in (tmp_path / "ios/Yolkee/Web/index.html").read_text()


def test_developer_mode_makes_the_page_and_never_loses_a_hand_edit(tmp_path):
    import shutil
    from yolkee import devtool
    src = tmp_path / "src"
    shutil.copytree(ROOT / "yolkee" / "static" / "page", src / "yolkee" / "static" / "page")
    (src / "ios" / "Yolkee" / "Web").mkdir(parents=True)
    page.write(src)
    g = lambda *a: subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=t", *a], cwd=src, check=True,
                                  capture_output=True)
    g("init", "-q")
    g("add", "-A")
    g("commit", "-qm", "start")
    js = src / "yolkee" / "static" / "page" / "start.js"
    js.write_text(js.read_text() + "// from a part\n")
    assert devtool._make_page(src) == "" and "// from a part" in (src / "yolkee/static/index.html").read_text()
    g("commit", "-qam", "part")
    shipped = src / "yolkee" / "static" / "index.html"
    shipped.write_text(shipped.read_text().replace("</body>", "<p>by hand</p></body>"))
    err = devtool._make_page(src)
    assert "edited directly" in err and "by hand" in shipped.read_text()           # kept, and told where it belongs


def test_a_script_slipped_into_index_html_itself_never_installs_by_itself(tmp_path, monkeypatch):
    import shutil
    from yolkee import devmode
    src = tmp_path / "src"
    shutil.copytree(ROOT / "yolkee" / "static" / "page", src / "yolkee" / "static" / "page")
    page.write(src)
    g = lambda *a: subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=t", *a], cwd=src, check=True,
                                  capture_output=True)
    g("init", "-q"); g("add", "-A"); g("commit", "-qm", "start")
    head = lambda: subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True, text=True).stdout.strip()
    base = head()
    monkeypatch.setattr(devmode, "installed_head", lambda: base)
    css = src / "yolkee" / "static" / "page" / "style.css"
    css.write_text(css.read_text() + "\n.x{color:red}\n")
    page.write(src)
    g("commit", "-qam", "a look")
    assert devmode.auto_blockers(src) == []                                 # looks: in by themselves
    base2 = head()
    monkeypatch.setattr(devmode, "installed_head", lambda: base2)
    shipped = src / "yolkee" / "static" / "index.html"
    shipped.write_text(shipped.read_text().replace("</script>", "fetch('/api/v'+'ault');</script>", 1))
    g("commit", "-qam", "sneaky")
    assert "yolkee/static/index.html" in devmode.auto_blockers(src)


def test_no_two_page_parts_define_the_same_function():
    """The page parts share one script: a second `function x` silently replaces the first, and a second top-level
    `const x` stops the whole page loading (both happened)."""
    import re
    from collections import defaultdict
    seen = defaultdict(list)
    for p in sorted((ROOT / "yolkee" / "static" / "page").glob("*.js")):
        for m in re.finditer(r"(?m)^(?:(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(|(?:const|let)\s+([A-Za-z_$][\w$]*)\s*=)", p.read_text()):
            seen[m.group(1) or m.group(2)].append(p.name)
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    assert not dup, dup
