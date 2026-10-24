"""If Yolkee ever freezes, it notices, writes down where it was stuck, and restarts itself.

A small thread asks the main loop to answer every 15 seconds. If the loop hasn't answered for 90 seconds, the
stack of every thread goes to ~/Yolkee/freeze.log (so the cause can be fixed) and the service exits; macOS starts
it again within seconds. Your phone just sees a short blip instead of "Mac offline" forever.
"""
from __future__ import annotations

import faulthandler
import logging
import os
import threading
import time

from . import switches

log = logging.getLogger("yolkee.watchdog")
LIMIT = 90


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
            if answered.wait(every):
                misses["n"] = 0
                time.sleep(every)
                continue
            misses["n"] += 1
            if misses["n"] * every >= limit:
                try:
                    with open(switches.home() / "freeze.log", "a") as fh:
                        fh.write(f"\n=== Yolkee froze at {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
                        faulthandler.dump_traceback(file=fh, all_threads=True)
                except Exception:
                    pass
                log.error("the service stopped answering for %ss; restarting", int(limit))
                if on_freeze:
                    on_freeze()
                    return
                os._exit(3)                # launchd brings it right back
    t = threading.Thread(target=watch, name="watchdog", daemon=True)
    t.start()
    return t
