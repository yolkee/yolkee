"""Only a short, reviewed list of files may read secrets (saved passwords, keys, private details).
If new code starts reading them, this test fails, so the change gets a careful security review."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "yolkee"
READERS = re.compile(r"\b(logins\.password|keychain\.get|vault\.get|_secret_get)\s*\(")
ALLOWED = {"toolbox.py", "connectors.py", "feed.py", "friends.py", "logins.py",   # toolbox: the only AI-facing reader (use_private_info)
           "wallet.py", "money.py", "circle.py",   # circle: moves someone's private details when they're renamed
           "providers.py", "vault.py", "keychain.py", "web.py", "wearables.py"}   # yolkee/api/ (the web app's parts) reads none


def test_only_reviewed_files_read_secrets():
    readers = {str(p.relative_to(ROOT)) for p in ROOT.rglob("*.py") if READERS.search(p.read_text())}
    assert readers <= ALLOWED, f"New code reads secrets: {sorted(readers - ALLOWED)}"


def test_passwords_only_go_into_the_browser_sign_in():
    """In the web app, a saved password is only ever handed to the browser's sign-in (typed into the site)."""
    src = "".join(p.read_text() for p in [ROOT / "web.py", *sorted((ROOT / "api").glob("*.py"))])
    for m in re.finditer(r"pw = await asyncio\.to_thread\(logins\.password, [^)]*\)\n(.*\n){0,3}", src):
        assert "sign_in(" in m.group(0), m.group(0)
