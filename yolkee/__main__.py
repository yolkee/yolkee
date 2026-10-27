"""Start Yolkee: the task core, the web app and (optionally) Telegram, in one process."""
from __future__ import annotations

import asyncio
import logging
import signal

from . import config as config_mod
from .core import Core
from .web import WebFrontend

log = logging.getLogger("yolkee")


async def amain() -> None:
    cfg = config_mod.load()
    cfg.work_root.mkdir(parents=True, exist_ok=True)
    core = Core(cfg)

    # Claim the port BEFORE touching task state. If another copy of Yolkee is already running,
    # exit quietly instead of marking that copy's running tasks as interrupted.
    webfe = WebFrontend(core)
    try:
        await webfe.start()
    except OSError:
        log.error("Port %s is already in use: another copy of Yolkee is running. This copy will exit.", cfg.web_port)
        await webfe.stop()
        await asyncio.sleep(30)   # keep launchd from restarting us in a tight loop
        return
    interrupted = core.db.mark_interrupted()
    if await core.requeue():                 # requests still waiting when Yolkee stopped run now
        log.info("Picked up requests that were waiting before the restart.")
    core.identity._export_quietly()          # ~/Yolkee/Memory/Me.md, the portable "about me" file
    from . import icons
    if "color:" not in core.identity.read("identity").lower():   # never picked: the colour chosen on the website
        core.identity.set_fields(color=icons.bundle_color())
    from . import switches
    switches.apply_keep_awake()
    # Talking is the main way to use Yolkee: fetch the private speech model once, in the background.
    from . import voice
    if switches.get("voice") and not switches.get("voice_tried") and not voice.installed():
        switches.put("voice_tried", True)
        webfe.actions.start("install_voice", "", here=True)
    elif voice.installed() and not voice.model_ready():       # better speech model: fetch it quietly
        asyncio.get_running_loop().run_in_executor(None, voice.warm_up)

    tg = None
    if cfg.bot_token:
        from .bot import TelegramFrontend
        tg = TelegramFrontend(core)
        await tg.start(interrupted)
    else:
        log.info("Telegram not configured; web app only.")

    worker = asyncio.create_task(core.worker())
    from . import cal_tidy, learn, night, start

    async def after_setup(make):                           # nothing reads Mail or Calendar before setup is done
        while not start.done(core.db):
            await asyncio.sleep(3)
        await make()
    learner = asyncio.create_task(after_setup(lambda: learn.loop(core)))
    tidier = asyncio.create_task(after_setup(lambda: cal_tidy.loop(core)))
    sleeper = asyncio.create_task(after_setup(lambda: night.loop(core)))   # overnight: memory tidied, all filed
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await stop.wait()

    log.info("shutting down")
    await core.cancel()
    worker.cancel()
    learner.cancel()
    tidier.cancel()
    sleeper.cancel()
    if tg:
        await tg.stop()
    await webfe.stop()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(amain())


if __name__ == "__main__":
    main()
