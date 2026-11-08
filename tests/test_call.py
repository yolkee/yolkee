"""A call with Yolkee: words as you speak, a quick spoken answer, real work handed to Yolkee in the same chat."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from yolkee import call, voice
from yolkee.api.voice import VoiceRoutes


class Req:
    def __init__(self, body=None, query=None, raw=b""):
        self.body, self.query, self.raw = body or {}, query or {}, raw

    async def json(self):
        return self.body

    async def read(self):
        return self.raw


def test_a_short_piece_is_heard_as_chinese_or_english_never_japanese(monkeypatch):
    np = pytest.importorskip("numpy")      # the voice add-on's; not in every test setup
    langs = []

    class Model:
        def transcribe(self, audio, language=None, **k):
            langs.append(language)
            info = SimpleNamespace(language="ja", all_language_probs=[("ja", .5), ("zh", .3), ("en", .1)])
            return [SimpleNamespace(text="明天天氣怎麼樣")], info
    monkeypatch.setattr(voice, "_load", lambda: Model())
    text, lang = voice.hear(np.full(16000, .1, dtype=np.float32))
    assert lang == "zh" and langs == [None, "zh"]           # detected once, then heard as Chinese
    assert text in ("明天天气怎么样", "明天天氣怎麼樣")          # simplified when OpenCC is there
    assert voice.hear(np.zeros(100, dtype=np.float32), "en") == ("", "en")


def test_the_answer_is_spoken_words_and_real_work_is_split_off():
    say, do = call.parse("**Sure**, I'll check that. 🙂 https://example.org\nDO: Check tomorrow's weather in Boston")
    assert say == "Sure, I'll check that." and do == "Check tomorrow's weather in Boston"
    assert call.parse("好的，马上。\nDO：查一下明天的航班")[1] == "查一下明天的航班"


def _routes(monkeypatch, tmp_path, said):
    made, submitted = [], []

    class DB:
        def create_chat(self, title=""):
            return 7

        def create_task(self, *a):
            made.append(a)
            return 99

        def update_task(self, tid, **k):
            made.append(k)

        def get_task(self, tid):
            return {"status": "done", "result": "Sunny, 18°C."}

    async def submit(prompt, source, uid, **k):
        submitted.append((prompt, k))
        return 41, 0

    async def think(core, prompt):
        said.append(prompt)
        return "Sure, one second.\nDO: Check tomorrow's weather" if "Me: What's" in prompt else "Okay, it's sunny and 18."
    monkeypatch.setattr(call, "think", think)
    monkeypatch.setattr(voice, "installed", lambda: True)
    monkeypatch.setattr(voice, "warm_up", lambda: None)
    monkeypatch.setattr(voice, "hear", lambda a, lang=None, hints="": ("What's the weather tomorrow?", "en"))
    monkeypatch.setattr(call, "samples", lambda pcm: pcm)
    v = VoiceRoutes()
    v.core = SimpleNamespace(db=DB(), submit=submit, cfg=SimpleNamespace(work_root=tmp_path),
                             identity=SimpleNamespace(fields=lambda: {"name": "Yolkee"}, prompt_block=lambda w: "Lives in Boston.",
                                                      profile=lambda: {}, facts=lambda: []))
    v.cfg = SimpleNamespace(allowed_user_id=1)
    return v, made, submitted


def test_a_call_hears_answers_hands_off_work_and_reports_back(monkeypatch, tmp_path):
    said = []
    v, made, submitted = _routes(monkeypatch, tmp_path, said)

    async def go():
        st = json.loads((await v.call_start(Req({}))).text)
        cid = st["call"]
        piece = b"\x10\x00" * 16000                                     # 1 s of sound
        part = json.loads((await v.call_audio(Req(query={"call": cid, "fresh": "1"}, raw=piece))).text)
        assert part["partial"] == "What's the weather tomorrow?"       # words while you talk
        end = json.loads((await v.call_audio(Req(query={"call": cid, "end": "1"}, raw=piece))).text)
        assert end == {"heard": "What's the weather tomorrow?", "lang": "en"}
        assert call.get(cid)["pcm"] == bytearray()                     # the next turn starts empty
        r = json.loads((await v.call_reply(Req({"call": cid, "text": end["heard"]}))).text)
        assert r["say"] == "Sure, one second." and r["job"] == {"id": 41, "title": "Check tomorrow's weather"}
        assert submitted[0][0] == "Check tomorrow's weather" and submitted[0][1]["thread_id"] == 7
        assert made[0][1] == "What's the weather tomorrow?" and made[1]["result"] == "Sure, one second."   # kept in the chat
        assert "Lives in Boston." in said[0] and "no tools" in said[0]
        rep = json.loads((await v.call_report(Req({"call": cid, "job": 41}))).text)
        assert rep == {"say": "Okay, it's sunny and 18.", "state": "done"} and "Sunny, 18°C." in said[1]
        await v.call_end(Req({"call": cid}))
        assert (await v.call_reply(Req({"call": cid, "text": "hi"}))).status == 404
    asyncio.run(go())
