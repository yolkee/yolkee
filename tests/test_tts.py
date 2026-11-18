import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import tts  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402

H = {"X-Yolkee": "1"}


def test_voice(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(tts, "synth_mac", lambda t, l, p: calls.append(("mac", t, l, p)) or (b"m4a", "audio/mp4"))
    monkeypatch.setattr(tts.providers, "get_key", lambda pid: "")
    monkeypatch.setattr(tts, "mac_voices", lambda: [{"name": "Ava (Premium)", "lang": "en-US", "quality": 2},
                                                   {"name": "Samantha", "lang": "en-US", "quality": 0},
                                                   {"name": "Tingting", "lang": "zh-CN", "quality": 0}])
    assert tts.pick_mac("en", "calm") == "Ava (Premium)" and tts.pick_mac("zh", "sunny") == "Tingting"

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("tt1")
            await c.post("/api/login", json={"code": "tt1"})
            r = await c.post("/api/speak", headers=H, json={"text": "你好，**今天**去哪里？ https://x.com"})
            assert r.status == 200 and r.content_type == "audio/mp4"
            assert calls[-1][0] == "mac" and calls[-1][2] == "zh" and "https" not in calls[-1][1] and "*" not in calls[-1][1]
            await c.post("/api/speak", headers=H, json={"text": "你好，**今天**去哪里？ https://x.com"})
            assert len(calls) == 1                                                   # cached
            # only free Mac voices: an OpenAI key changes nothing
            monkeypatch.setattr(tts.providers, "get_key", lambda pid: "sk-test")
            r = await c.post("/api/speak", headers=H, json={"text": "Hello there", "persona": "sunny"})
            assert r.content_type == "audio/mp4" and calls[-1][0] == "mac" and calls[-1][2] == "en"
            v = await (await c.get("/api/voice/settings")).json()
            assert all(x["kind"] == "mac" for x in v["voices"]) and "natural_ready" not in v
            assert (await c.post("/api/voice/settings", headers=H, json={"voice": "openai:coral"})).status == 400
    asyncio.run(go())


def test_cards_spoken_and_ics(tmp_path):
    t = 'Two good picks.\n```cards\n[{"type":"place","name":"Juniper","address":"12 Oak St"},{"type":"place","name":"Shy Bird"}]\n```'
    assert tts.clean(t) == "Two good picks. Juniper, Shy Bird."

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("ic1")
            await c.post("/api/login", json={"code": "ic1"})
            r = await c.get("/api/ics", params={"title": "Dinner, Juniper", "start": "2026-10-17T19:00",
                                               "location": "12 Oak St; Springfield"})
            body = await r.text()
            assert r.content_type == "text/calendar" and "DTSTART:20261017T190000" in body and "DTEND:20261017T200000" in body
            assert "SUMMARY:Dinner\\, Juniper" in body and "LOCATION:12 Oak St\\; Springfield" in body
    asyncio.run(go())


def test_mandarin_is_spelled_out_properly_and_falls_back_without_the_add_on(monkeypatch):
    from yolkee import natural
    seen = []

    class K:
        def create(self, text, voice, speed=1.0, lang="en-us", is_phonemes=False):
            seen.append((text, is_phonemes))
            return object(), 24000

    class Out:
        def __mul__(self, o):
            return self

        def astype(self, t):
            return self

        def tobytes(self):
            return b""
    import sys
    import types
    monkeypatch.setitem(sys.modules, "numpy", types.SimpleNamespace(clip=lambda a, lo, hi: Out()))
    monkeypatch.setattr(natural, "_load", lambda: K())
    monkeypatch.setattr(natural, "zh_installed", lambda: False)
    natural.pcm("你好", "zf_xiaoxiao")
    assert seen[-1] == ("你好", False)                          # no add-on: the plain way, as before
    monkeypatch.setattr(natural, "zh_installed", lambda: True)
    monkeypatch.setattr(natural, "zh_phonemes", lambda t: "ni↓xau↓")
    natural.pcm("你好", "zf_xiaoxiao")
    assert seen[-1] == ("ni↓xau↓", True)                        # with it: the tones go in
    natural.pcm("Hello", "af_heart")
    assert seen[-1] == ("Hello", False)                         # English is untouched
