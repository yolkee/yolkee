import asyncio, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, "."); sys.path.insert(0, "tests")
# the same walls as the Python tests: no real Contacts, Keychain, Mail or macOS tools, only made-up data
import conftest, pytest
_mp = pytest.MonkeyPatch(); conftest.no_mac_tools(_mp); conftest.no_real_keychain(_mp)
home = Path(tempfile.mkdtemp())
os.environ.update(YOLKEE_HOME=str(home), WORK_ROOT=str(home), HOME=str(home), FAKE_MODE="ok")
from test_core import make_cfg
from yolkee.core import Core
from yolkee.web import WebFrontend
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8801
def seed_friends():
    from yolkee import messages, friends, switches
    messages.send = lambda p: None
    messages.resolve = lambda to: {"to": "+15555550002", "name": to.title(), "chat": ""}
    switches.put("friends", True)
    st = friends.state()
    import time as _t
    for h, n, tags in (("+15555550002", "Bob Lee", ["Climbing", "Sushi", "Jazz"]), ("+15555550003", "Ana Ruiz", ["Running"])):
        f = friends._add(st, h, n, friends.my_public())
        f["perms"]["board"] = True
        f["interests"] = tags
    st["my_interests"] = ["climbing", "sushi", "chess"]
    st["board"] = {"p1": {"pid": "p1", "kind": "offer", "title": "IKEA desk", "note": "White, pick up this week", "when": "", "price": "",
                          "ts": _t.time() - 7200, "mine": False, "open": True, "from": "+15555550002", "name": "Bob Lee"},
                   "p2": {"pid": "p2", "kind": "plan", "title": "Hike Saturday", "note": "", "when": "2026-10-24", "price": "",
                          "ts": _t.time() - 600, "mine": True, "open": True, "to": ["+15555550002"],
                          "replies": [{"name": "Bob Lee", "handle": "+15555550002", "text": "I'm in!", "ts": _t.time()}]}}
    friends.save(st)


async def main():
    cfg = make_cfg(home); cfg.web_port = PORT
    core = Core(cfg); w = WebFrontend(core)
    seed_friends()
    core.db.set_setting('onboarded','1')
    from yolkee import start; start.finish(core.db)
    for i in range(50): core.db.add_login_code(f"sweep{i}", ttl=3600)
    asyncio.create_task(core.worker())
    await w.start(); print("up", home, flush=True)
    while not os.path.exists(f"/tmp/live/stop{PORT}"):
        await asyncio.sleep(1)
asyncio.run(main())
