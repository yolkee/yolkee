"""The freeze guard restarts Yolkee only when it's really stuck, never because the Mac slept."""
import asyncio
import threading
import time

from yolkee import watchdog


def test_healthy_loop_is_left_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    hit = []

    async def go():
        watchdog.start(asyncio.get_running_loop(), every=0.05, limit=0.2, on_freeze=lambda: hit.append(1))
        real = time.time
        monkeypatch.setattr(time, "time", lambda: real() + 3600)     # the clock jumps an hour (the Mac slept)
        await asyncio.sleep(0.6)
    asyncio.run(go())
    assert not hit


def test_stuck_loop_is_caught(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    hit = threading.Event()

    async def go():
        watchdog.start(asyncio.get_running_loop(), every=0.05, limit=0.2, on_freeze=hit.set)
        time.sleep(1.5)                                               # blocks the loop (long enough on a busy Mac)
    asyncio.run(go())
    assert hit.wait(5) and "froze" in (tmp_path / "freeze.log").read_text()
