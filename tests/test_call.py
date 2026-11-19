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


def test_a_call_hears_you_in_your_usual_language_unless_you_plainly_switch(monkeypatch):
    np = pytest.importorskip("numpy")
    probs = [("en", .96), ("zh", .02)]

    class Model:
        def transcribe(self, audio, language=None, **k):
            return [SimpleNamespace(text="嗯")], SimpleNamespace(language=probs[0][0], all_language_probs=probs)
    monkeypatch.setattr(voice, "_load", lambda: Model())
    assert voice.hear(np.full(16000, .1, dtype=np.float32), prefer="zh")[1] == "zh"     # a second of hum isn't English
    assert voice.hear(np.full(48000, .1, dtype=np.float32), prefer="zh")[1] == "en"     # three clear seconds of it are
    assert voice.hear(np.full(48000, .1, dtype=np.float32), prefer="en")[1] == "en"


def test_the_usual_language_comes_from_what_you_write():
    assert call.usual_lang(["明天天气怎么样", "帮我订个餐厅", "ok"]) == "zh"
    assert call.usual_lang(["What's on today?", "Book a table"]) == "en"
    assert call.usual_lang([]) == "en"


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

        def recent_tasks(self, n):
            return [{"prompt": "What's on today?", "source": "web"}, {"prompt": "明天天气", "source": "yolkee"}]

    async def submit(prompt, source, uid, **k):
        submitted.append((prompt, k))
        return 41, 0

    async def think(core, prompt):
        said.append(prompt)
        return "Sure, one second.\nDO: Check tomorrow's weather" if "Me: What's" in prompt else "Okay, it's sunny and 18."
    monkeypatch.setattr(call, "think", think)
    monkeypatch.setattr(voice, "installed", lambda: True)
    monkeypatch.setattr(voice, "warm_up", lambda: None)
    monkeypatch.setattr(voice, "hear", lambda a, lang=None, hints="", prefer="zh": ("What's the weather tomorrow?", "en"))
    monkeypatch.setattr(call, "samples", lambda pcm: pcm)
    v = VoiceRoutes()
    v.core = SimpleNamespace(db=DB(), submit=submit, cfg=SimpleNamespace(work_root=tmp_path),
                             identity=SimpleNamespace(fields=lambda: {"name": "Yolkee"}, prompt_block=lambda w: "Lives in Boston.",
                                                      profile=lambda: {}, facts=lambda: []))
    v.cfg = SimpleNamespace(allowed_user_id=1)
    return v, made, submitted


def test_hearing_never_holds_up_the_call(monkeypatch, tmp_path):
    """Words are heard alongside, so the next piece of sound is never kept waiting; when you pause, what was already
    heard up to the pause is the answer, with no second pass over the whole turn."""
    import time
    v, _, _ = _routes(monkeypatch, tmp_path, [])
    passes = []

    def hear(a, lang=None, hints="", prefer="zh"):
        passes.append(len(a))
        time.sleep(.3)
        return "明天天气怎么样", "zh"
    monkeypatch.setattr(voice, "hear", hear)

    async def go():
        cid = json.loads((await v.call_start(Req({}))).text)["call"]
        piece = b"\x10\x00" * 16000
        t0 = time.monotonic()
        await v.call_audio(Req(query={"call": cid, "fresh": "1"}, raw=piece))
        await v.call_audio(Req(query={"call": cid}, raw=b"\x10\x00" * 2000))
        assert time.monotonic() - t0 < .2                               # neither piece waited for the words
        silence = b"\x00\x00" * 12000                                   # the pause that ends your turn
        end = json.loads((await v.call_audio(Req(query={"call": cid, "end": "1"}, raw=silence))).text)
        assert end["heard"] == "明天天气怎么样" and len(passes) == 1     # heard once, not again from the start
        await v.call_audio(Req(query={"call": cid, "fresh": "1"}, raw=piece))   # a new turn starts fresh
        assert call.get(cid)["said"] == ""
        await call.get(cid)["task"]
    asyncio.run(go())


def test_a_call_answers_with_the_fastest_model(tmp_path):
    from yolkee import runners
    src = open(runners.__file__, encoding="utf-8").read()
    assert '["--model", "haiku"] if getattr(self, "quick", False)' in src
    assert "r.quick = True" in open(call.__file__, encoding="utf-8").read()


def test_a_call_hears_answers_hands_off_work_and_reports_back(monkeypatch, tmp_path):
    said = []
    v, made, submitted = _routes(monkeypatch, tmp_path, said)

    async def go():
        st = json.loads((await v.call_start(Req({}))).text)
        cid = st["call"]
        assert st["lang"] == "en"                                       # the language you write in
        piece = b"\x10\x00" * 16000                                     # 1 s of sound
        await v.call_audio(Req(query={"call": cid, "fresh": "1"}, raw=piece))
        await call.get(cid)["task"]
        part = json.loads((await v.call_audio(Req(query={"call": cid}, raw=b""))).text)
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


def test_talking_over_yolkee_cuts_it_off():
    """On a call you can cut in: when you clearly start talking, Yolkee stops at once (not commented away)."""
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "yolkee/static/page/device.js").read_text()
    frame = src[src.index("function callFrame("):src.index("function callSend(")]
    code = "\n".join(line.split("//")[0] for line in frame.splitlines())
    assert 'if(CV.state==="speak"||CV.state==="think")callCut();' in code


def test_the_call_screen_always_has_a_solid_background():
    """A phone that can't read color-mix() drops the whole gradient line: without a solid colour first, the call
    screen turns see-through and the page shows behind it."""
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / "yolkee" / "static" / "page" / "style.css").read_text()
    rule = next(ln for ln in css.splitlines() if ln.startswith("#callView{"))
    assert "background:var(--bg);background:radial-gradient" in rule


def test_answers_do_not_open_with_okay_and_silence_is_not_a_sentence():
    from yolkee import voice
    assert call.unopen("好的好的，抱歉让您重复了一遍！之后我全程用简体中文。") == "抱歉让您重复了一遍！之后我全程用简体中文。"
    assert call.unopen("Okay, it's sunny and 18.") == "Okay, it's sunny and 18."     # English is left alone
    assert call.unopen("好的。") == "好的。"                     # nothing else to say: keep it
    assert call.unopen("明天有雨。") == "明天有雨。"
    assert voice.ghost("请使用简体中文。") == "" and voice.ghost("以下是普通话的句子。") == ""
    assert voice.ghost("请使用简体中文帮我订一张明天去纽约的机票") != ""   # you really said something
    assert voice.ghost("What's the weather tomorrow?") == "What's the weather tomorrow?"
