import asyncio, os, sys, tempfile
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.getcwd() + "/tests")
home = tempfile.mkdtemp(); os.environ["YOLKEE_HOME"] = home
from aiohttp import web
from test_core import make_cfg
from pathlib import Path
from yolkee.core import Core
from yolkee.web import WebFrontend
from yolkee import chrome, netguard
netguard.check = lambda u: u
cfg = make_cfg(Path(home)); cfg.web_port = 8799
w = WebFrontend(Core(cfg))
out = chrome.make_folder(8799)
open("/tmp/e2e/info", "w").write(f"{out}\n{w.internal}\n")
async def main():
    r = web.AppRunner(w.app); await r.setup(); await web.TCPSite(r, "127.0.0.1", 8799).start()
    while True: await asyncio.sleep(3600)
asyncio.run(main())
