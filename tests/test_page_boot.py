"""The page must always get past the loading egg."""
import re
from pathlib import Path

PAGE = (Path(__file__).parent.parent / "yolkee" / "static" / "index.html").read_text()


def test_splash_helpers_defined():
    for fn in ("hideSplash", "apiFast", "memDrop", "ping", "route"):
        assert re.search(rf"function {fn}\s*\(", PAGE), fn


def test_splash_has_independent_fallback():
    # the fallback lives in its own script right after the egg, so a bug in the main script can't keep it up
    i = PAGE.index('id="splash"')
    head = PAGE[i:i + 4000]
    assert "setTimeout(hideSplash" in head and 'addEventListener("error",hideSplash)' in head


def test_every_approval_card_says_what_it_is():
    """A card without data-kind made every button on it do nothing (the email card, Oct 2026)."""
    start, end = PAGE.index("function card(a,from){"), PAGE.index("function bindCards")
    cards = re.findall(r'<div class="card [^>]*>', PAGE[start:end])
    assert cards and all("data-kind=" in c for c in cards), [c for c in cards if "data-kind=" not in c]


def test_card_buttons_all_work_in_a_browser():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom (npm i jsdom)")
    out = subprocess.run([node, str(here / "ui" / "cards.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=90, cwd=here).stdout
    assert "ERRORS: 0" in out and "DEAD" not in out and "MISSING" not in out, out


def test_a_phone_with_an_older_page_catches_up():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "pagecatchup.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=60, cwd=here).stdout
    assert "all good" in out, out


def test_home_offers_to_get_to_know_you_in_right_now():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "knowinvite.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=120, cwd=here).stdout
    assert "all good" in out, out


def test_home_is_the_sky_where_you_are():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "todaysky.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=120, cwd=here).stdout
    assert "all good" in out, out


def test_typing_on_home_keeps_the_page_still():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "homekb.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=120, cwd=here).stdout
    assert "all good" in out, out


def test_chat_first_dock():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "chatdock.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=120, cwd=here).stdout
    assert "all good" in out, out


def test_never_a_blank_screen():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "bootguard.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=120, cwd=here).stdout
    assert "all good" in out, out


def test_offline_never_sticks_once_the_mac_answers():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "offlineback.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=120, cwd=here).stdout
    assert "all good" in out, out
