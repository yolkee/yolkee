"""If Yolkee ever freezes, it notices, writes down where it was stuck, and restarts itself.

A small thread asks the main loop to answer every 15 seconds, and also asks it to run one tiny job on the worker
threads (a server whose workers are all stuck answers pings yet does nothing). If either goes unanswered for 90
seconds, or a Calendar call has been stuck for 3 minutes, the stack of every thread goes to ~/Yolkee/freeze.log (so
the cause can be fixed) and the service exits; macOS starts it again within seconds. Your phone just sees a short
blip instead of "Mac offline" forever.
"""
from __future__ import annotations

import asyncio
import faulthandler
import logging
import os
import threading
import time

from . import switches

log = logging.getLogger("yolkee.watchdog")
LIMIT = 90
CALENDAR_LIMIT = 180        # a Calendar call stuck this long never comes back on its own
LOG_MAX = 2_000_000         # freeze.log is cut to its newest part past this size


def dump(header: str) -> None:
    """Write where every thread is to freeze.log, keeping the file small (the old half is dropped, not the new)."""
    try:
        path = switches.home() / "freeze.log"
        if path.exists() and path.stat().st_size > LOG_MAX:
            keep = path.read_bytes()[-LOG_MAX // 4:]
            path.write_bytes(b"... older entries cut ...\n" + keep)
        with open(path, "a") as fh:
            fh.write(f"\n=== {header} at {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
            faulthandler.dump_traceback(file=fh, all_threads=True)
    except Exception:
        pass


async def _workers_alive(loop) -> None:
    await loop.run_in_executor(None, lambda: None)


def _pool_answers(loop, wait: float) -> bool:
    try:
        fut = asyncio.run_coroutine_threadsafe(_workers_alive(loop), loop)
        fut.result(wait)
        return True
    except Exception:
        return False


def _calendar_stuck() -> float:
    try:
        from . import apple
        return apple.wedged_for()
    except Exception:
        return 0.0


def start(loop, every: float = 15.0, limit: float = LIMIT, on_freeze=None) -> threading.Thread:
    """Counts answers, not clock time: a Mac that slept for an hour isn't a frozen Yolkee. Only when the loop
    misses enough asks in a row (each given `every` seconds to answer) does it count as stuck."""
    misses = {"n": 0}

    def watch():
        while True:
            answered = threading.Event()
            try:
                loop.call_soon_threadsafe(answered.set)
            except RuntimeError:          # the loop is closed: we're shutting down
                return
            alive = answered.wait(every) and _pool_answers(loop, every)
            stuck = _calendar_stuck()
            if alive and stuck < CALENDAR_LIMIT:
                misses["n"] = 0
                time.sleep(every)
                continue
            misses["n"] += 1
            if stuck >= CALENDAR_LIMIT or misses["n"] * every >= limit:
                why = "a Calendar call never came back" if stuck >= CALENDAR_LIMIT else "the service stopped answering"
                dump(f"Yolkee froze ({why})")
                log.error("%s (%ss); restarting", why, int(stuck or limit))
                if on_freeze:
                    on_freeze()
                    return
                os._exit(3)                # launchd brings it right back
    t = threading.Thread(target=watch, name="watchdog", daemon=True)
    t.start()
    return t
