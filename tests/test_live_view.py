"""The live picture of a page on the phone: never stuck waiting behind the AI's step, looked at again when the
stream stalls, and the Mac's display kept awake while someone watches a visible window."""
import asyncio
import time

from yolkee.browser import Browser


class Page:
    def __init__(self, shots, slow=0.0):
        self.shots, self.slow = list(shots), slow

    def is_closed(self):
        return False

    async def screenshot(self, **k):
        await asyncio.sleep(self.slow)
        return self.shots.pop(0) if self.shots else b"same"


def make(page):
    b = Browser.__new__(Browser)
    b._frame, b._seq, b._fev, b.page = b"", 0, asyncio.Event(), page

    async def ensure():
        return page

    async def cast():
        return None
    b.ensure, b._cast = ensure, cast
    return b


def test_the_first_picture_never_waits_behind_the_ai():
    async def go():
        b = make(Page([b"x"], slow=10))                  # the page is busy (the AI's step)
        t0 = time.time()
        seq, data = await b.next_frame(0)
        assert data == b"" and time.time() - t0 < 3.5    # answers, and asks again on the next look
        b2 = make(Page([b"first"]))
        assert (await b2.next_frame(0))[1] == b"first"
    asyncio.run(go())


def test_a_stalled_stream_is_looked_at_again():
    async def go():
        b = make(Page([b"changed"]))
        b._frame, b._seq, b._frame_at = b"old", 3, time.time() - 10
        seq, data = await b.next_frame(3, wait=0.2)
        assert seq == 4 and data == b"changed"
        seq, data = await b.next_frame(4, wait=0.2)      # nothing new: no picture sent again
        assert data == b""
    asyncio.run(go())
