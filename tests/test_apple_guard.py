"""A stuck Calendar call must never pile up the whole server: callers wait a limited time, later ones fail fast."""
import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from yolkee import apple, watchdog


@pytest.fixture(autouse=True)
def fresh_gate(monkeypatch):
    monkeypatch.setattr(apple, "_ek_pool", ThreadPoolExecutor(max_workers=1, thread_name_prefix="eventkit-test"))
    monkeypatch.setattr(apple, "_stuck", {"fut": None, "since": 0.0})


def test_a_stuck_call_times_out_then_later_calls_fail_fast_and_recover():
    release = threading.Event()

    @apple.guarded(limit=0.2)
    def hangs():
        release.wait(10)
        return "late"

    @apple.guarded(limit=0.2)
    def fine():
        return "ok"

    with pytest.raises(apple.AppleError) as e:
        hangs()
    assert "isn't answering" in str(e.value)
    assert apple.wedged_for() > 0
    t0 = time.time()
    with pytest.raises(apple.AppleError):
        fine()                                    # does not queue behind the stuck call
    assert time.time() - t0 < 0.1
    release.set()
    for _ in range(50):                           # the stuck call ends: the gate opens again
        if apple.wedged_for() == 0.0:
            break
        time.sleep(0.05)
    assert fine() == "ok"


def test_one_calendar_function_can_use_another_without_deadlock():
    @apple.guarded(limit=2)
    def inner():
        return 7

    @apple.guarded(limit=2)
    def outer():
        return inner() + 1
    assert outer() == 8


def test_errors_inside_a_call_reach_the_caller():
    @apple.guarded(limit=2)
    def bad():
        raise apple.AppleError("no access")
    with pytest.raises(apple.AppleError, match="no access"):
        bad()


def test_watchdog_restarts_when_a_calendar_call_never_returns(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(apple, "wedged_for", lambda: 9999.0)
    monkeypatch.setattr(watchdog, "CALENDAR_LIMIT", 1.0)
    hit = threading.Event()

    async def go():
        watchdog.start(asyncio.get_running_loop(), every=0.05, limit=60, on_freeze=hit.set)
        await asyncio.sleep(0.5)
    asyncio.run(go())
    assert hit.is_set() and "Calendar call never came back" in (tmp_path / "freeze.log").read_text()


def test_watchdog_restarts_when_every_worker_thread_is_stuck(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    hit, free = threading.Event(), threading.Event()

    async def go():
        loop = asyncio.get_running_loop()
        loop.set_default_executor(ThreadPoolExecutor(max_workers=1))
        loop.run_in_executor(None, free.wait, 10)         # the only worker is stuck: pings still answer, nothing runs
        watchdog.start(loop, every=0.05, limit=0.2, on_freeze=hit.set)
        await asyncio.sleep(0.8)
        free.set()
    asyncio.run(go())
    assert hit.is_set()


def test_freeze_log_is_cut_down_instead_of_growing_forever(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(watchdog, "LOG_MAX", 1000)
    (tmp_path / "freeze.log").write_text("x" * 5000)
    watchdog.dump("test")
    text = (tmp_path / "freeze.log").read_text()
    assert "x" * 300 not in text and "older entries cut" in text and "=== test at" in text
