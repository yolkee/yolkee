"""Reading aloud: English uses the voice you picked; Chinese and other languages use Apple's own voices."""
from yolkee import switches, tts


def test_language_detection():
    assert tts.language("Your meeting is at 3 PM.") == "en"
    assert tts.language("明天下午三点开会") == "zh"
    assert tts.language("明日の会議は三時です") == "ja"
    assert tts.language("내일 회의는 세 시입니다") == "ko"
    assert tts.language("Встреча завтра в три") == "ru"
    assert tts.language("Meeting with 张伟 at 3") == "en"          # a name in Chinese doesn't switch the language


def test_every_language_uses_a_free_mac_voice(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    used = []
    monkeypatch.setattr(tts, "synth_mac", lambda t, l, p: used.append(l) or (b"x", "audio/mp4"))
    tts.speak("Good morning, here is your day.", "calm")
    tts.speak("早上好，今天有三个会议。", "calm")
    assert used == ["en", "zh"] and not hasattr(tts, "synth_openai")


def test_pick_english_voice(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(tts, "mac_voices", lambda: [{"name": "Ava (Premium)", "lang": "en-US", "quality": 2},
                                                    {"name": "Daniel", "lang": "en-GB", "quality": 0},
                                                    {"name": "Bubbles", "lang": "en-US", "quality": 0},
                                                    {"name": "Tingting", "lang": "zh-CN", "quality": 0}])
    assert [v["name"] for v in tts.english_voices()] == ["Ava (Premium)", "Daniel"]      # novelty voices left out
    switches.put("voice_name", "mac:Daniel")
    assert tts.pick_mac("en", "calm") == "Daniel" and tts.pick_mac("zh", "calm") == "Tingting"
