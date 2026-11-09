"""Voice input: your phone records audio, your Mac turns it into text, locally and for free.

Uses faster-whisper (an open-source Whisper speech model) running on the Mac's CPU. It's an optional add-on,
installed with one tap on the Setup page into ~/Yolkee/addons, with the model saved in ~/Yolkee/models.
Nothing is sent to any server.
"""
from __future__ import annotations

import logging
import os
import platform
import sys
import threading
from pathlib import Path

HOME = Path(os.environ.get("WORK_ROOT", str(Path.home() / "Yolkee"))).expanduser()
ADDONS = HOME / f"addons-{platform.machine()}"   # native libraries differ per chip
log = logging.getLogger("yolkee.voice")
MODELS = HOME / "models"
MODEL_SIZE = os.environ.get("VOICE_MODEL", "small")  # "small" hears Chinese names and brands far better than "base"
COMMON_WORDS = ("\u661f\u5df4\u514b, \u9ea6\u5f53\u52b3, \u80af\u5fb7\u57fa, \u745e\u5e78, \u559c\u8336, \u6d77\u5e95\u635e, \u5168\u5bb6, 7-Eleven, \u4e9a\u9a6c\u900a, \u6dd8\u5b9d, \u4eac\u4e1c, \u7f8e\u56e2, \u643a\u7a0b, \u6ef4\u6ef4, Uber, Lyft, "
                "Airbnb, \u4e07\u8c6a, \u5e0c\u5c14\u987f, \u82f9\u679c\u5730\u56fe, \u65e5\u5386, \u63d0\u9192\u4e8b\u9879, \u90ae\u4ef6, \u673a\u7968, \u9152\u5e97, \u9910\u5385, \u5916\u5356, \u81ea\u53d6")
COMMON_EN = "Starbucks, Whole Foods, Trader Joe's, Uber, Lyft, Airbnb, Marriott, Hilton, Delta, United, Apple Maps, iMessage"
_model = None
_lock = threading.Lock()


def _ensure_path() -> None:
    if ADDONS.exists() and str(ADDONS) not in sys.path:
        sys.path.insert(0, str(ADDONS))


def installed() -> bool:
    _ensure_path()
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def model_ready() -> bool:
    return any(MODELS.glob(f"**/*{MODEL_SIZE}*")) if MODELS.exists() else False


def _load():
    global _model
    with _lock:
        if _model is None:
            _ensure_path()
            from faster_whisper import WhisperModel
            MODELS.mkdir(parents=True, exist_ok=True)
            _model = WhisperModel(MODEL_SIZE, device="cpu", compute_type="int8", download_root=str(MODELS),
                                  cpu_threads=max(2, (os.cpu_count() or 4) - 1))   # all but one core: answers sooner
        return _model


def warm_up() -> None:
    """Download the model now (called by the Setup page's 'Turn on voice' button)."""
    _load()


def decode(path: str):
    """Turn any recording (iPhone .mp4/.m4a, Chrome .webm, Telegram .ogg) into 16 kHz mono float samples.
    Done here, not inside faster-whisper, so PyAV version changes can't break voice input."""
    _ensure_path()
    import av
    import numpy as np
    chunks = []
    with av.open(path) as container:
        stream = next(s for s in container.streams if s.type == "audio")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for packet in container.demux(stream):           # a damaged piece is skipped, the rest is still heard
            try:
                frames = packet.decode()
            except Exception:
                continue
            for frame in frames:
                for out in resampler.resample(frame) or []:
                    chunks.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None) or []:
            chunks.append(out.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def transcribe(path: str, language: str | None = None, hints: str = "") -> str:
    """language=None means detect automatically. `hints` are words you're likely to say (your places, names,
    recent topics): Whisper spells them right instead of guessing sound-alikes (\u661f\u5df4\u514b, not \u65b0\u516b\u8bfe)."""
    model = _load()
    audio = decode(path)
    if audio.size < 1600:          # under 0.1 s
        return ""
    peak = float(abs(audio).max()) if audio.size else 0.0
    if 0.003 < peak < 0.25:        # a quiet phone mic: bring it up so the model (and its voice detector) can hear it
        audio = audio * (0.5 / peak)
    text = _run(model, audio, language, hints, vad=True)
    if not text:                   # the voice detector can drop soft speech: listen again to everything
        text = _run(model, audio, language, hints, vad=False)
    log.info("voice: %.1fs audio, peak %.3f, %d chars heard", audio.size / 16000, peak, len(text))
    return text


def _run(model, audio, language, hints, vad: bool) -> str:
    segments, info = model.transcribe(audio, language=language or None, vad_filter=vad, beam_size=1,
                                      initial_prompt=f"{COMMON_EN}. {hints}"[:400])   # greedy: ~2× faster, same words for short messages
    if getattr(info, "language", "") == "zh":
        # Simplified characters, with the words you're likely to use, then convert any Traditional leftovers.
        prompt = f"\u4ee5\u4e0b\u662f\u666e\u901a\u8bdd\u7684\u53e5\u5b50\uff0c\u8bf7\u4f7f\u7528\u7b80\u4f53\u4e2d\u6587\u3002\u53ef\u80fd\u63d0\u5230\uff1a{COMMON_WORDS}\u3002{hints}"[:400]
        segments, info = model.transcribe(audio, language="zh", vad_filter=vad, beam_size=1, initial_prompt=prompt)
        text = "".join(s.text.strip() for s in segments).strip()
        return to_simplified(text)
    return " ".join(s.text.strip() for s in segments).strip()


def hear(audio, language: str | None = None, hints: str = "", prefer: str = "zh") -> tuple[str, str]:
    """A call's words so far: 16 kHz mono samples in, (text, language) out, in one pass. Each turn's language is
    told once and kept for the rest of it; a short piece is only ever Chinese or English, never a guess at Japanese or Korean (that showed
    as garbled text). You're heard in the language you usually write in (prefer) unless a clear stretch of speech
    is plainly the other one: a breath or a room's hum came out as "English" and Chinese was lost."""
    model = _load()
    if audio.size < 4800:          # under 0.3 s
        return "", language or ""
    peak = float(abs(audio).max())
    if 0.003 < peak < 0.25:
        audio = audio * (0.5 / peak)
    if not language:
        _, info = model.transcribe(audio[:16000 * 8], vad_filter=False, beam_size=1, without_timestamps=True)
        probs = dict(getattr(info, "all_language_probs", None) or [(getattr(info, "language", "en"), 1.0)])
        zh = probs.get("zh", 0) + probs.get("yue", 0) + probs.get("ja", 0)
        other, p_other, p_mine = ("en", probs.get("en", 0), zh) if prefer == "zh" else ("zh", zh, probs.get("en", 0))
        language = other if audio.size >= 16000 * 2 and p_other > 0.8 and p_other > 4 * p_mine else prefer
    prompt = (f"\u4ee5\u4e0b\u662f\u666e\u901a\u8bdd\u7684\u53e5\u5b50\uff0c\u8bf7\u4f7f\u7528\u7b80\u4f53\u4e2d\u6587\u3002{hints}" if language == "zh"
              else f"{COMMON_EN}. {hints}")[:300]
    segments, _ = model.transcribe(audio, language=language, vad_filter=True, beam_size=1, initial_prompt=prompt,
                                   without_timestamps=True, condition_on_previous_text=False)
    text = ("" if language == "zh" else " ").join(s.text.strip() for s in segments).strip()
    return (to_simplified(text) if language == "zh" else text), language


def model_ready_now() -> bool:
    return model_ready()


def to_simplified(text: str) -> str:
    try:
        from opencc import OpenCC
        return OpenCC("t2s").convert(text)
    except Exception:
        return text
