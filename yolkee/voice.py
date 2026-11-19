"""Voice input: your phone records audio, your Mac turns it into text, locally and for free.

Uses faster-whisper (an open-source Whisper speech model) running on the Mac's CPU. It's an optional add-on,
installed with one tap on the Setup page into ~/Yolkee/addons, with the model saved in ~/Yolkee/models.
Nothing is sent to any server.
"""
from __future__ import annotations

import logging
import os
import platform
import shutil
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


# The speech models you can pick from, like a list in Settings: bigger hears more, smaller answers sooner. All run on
# this Mac (Whisper through faster-whisper); each one is a download you start, use or delete.
CATALOG = [
    {"id": "tiny", "label": "Tiny", "note": "Fastest. Misses names and quiet speech", "size_mb": 75, "repo": "Systran/faster-whisper-tiny"},
    {"id": "base", "label": "Base", "note": "Fast, good for short sentences", "size_mb": 145, "repo": "Systran/faster-whisper-base"},
    {"id": "small", "label": "Small", "note": "Balanced: hears Chinese names and brands well", "size_mb": 480, "repo": "Systran/faster-whisper-small", "recommended": True},
    {"id": "medium", "label": "Medium", "note": "More accurate, a little slower", "size_mb": 1500, "repo": "Systran/faster-whisper-medium"},
    {"id": "large-v3-turbo", "label": "Large v3 Turbo", "note": "Most accurate. Wants a recent Mac", "size_mb": 1600, "repo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"},
]
DOWNLOADS: dict[str, dict] = {}                   # id → {"error": ""} while it downloads (or after it failed)


def _entry(mid: str) -> dict | None:
    return next((m for m in CATALOG if m["id"] == mid), None)


def selected() -> str:
    try:
        from . import switches
        pick = str(switches.get("voice_model") or "")
    except Exception:
        pick = ""
    return pick if _entry(pick) else (MODEL_SIZE if _entry(MODEL_SIZE) else "small")


def _repo_dir(mid: str) -> Path:
    return MODELS / ("models--" + _entry(mid)["repo"].replace("/", "--"))


def ready(mid: str) -> bool:
    """The model's own files are all here (a half-finished download has no model.bin yet)."""
    if not _entry(mid):
        return False
    return any((snap / "model.bin").exists() for snap in (_repo_dir(mid) / "snapshots").glob("*"))


def model_ready() -> bool:
    return ready(selected())


def _got_mb(mid: str) -> float:
    """How much of a download has arrived: the unfinished pieces being written, plus what's already finished."""
    if not MODELS.exists():
        return 0.0
    done = sum(f.stat().st_size for f in (_repo_dir(mid) / "snapshots").glob("*/*") if f.exists()) if _repo_dir(mid).exists() else 0
    part = sum(f.stat().st_size for f in (MODELS / "blobs").glob("*.incomplete")) if (MODELS / "blobs").exists() else 0
    return (done + part) / 1e6


def models() -> list[dict]:
    """The list for Settings: each model with its size and whether it's downloading, ready, or not here yet."""
    out = []
    for m in CATALOG:
        d = DOWNLOADS.get(m["id"])
        state = "ready" if ready(m["id"]) else "downloading" if d is not None and not d.get("error") else "none"
        row = {k: m[k] for k in ("id", "label", "note", "size_mb")} | {"recommended": bool(m.get("recommended")),
                                                                      "state": state, "in_use": m["id"] == selected()}
        if state == "downloading":
            row["pct"] = max(1, min(99, round(_got_mb(m["id"]) / m["size_mb"] * 100)))
        if d and d.get("error") and state != "ready":
            row["error"] = d["error"]
        out.append(row)
    return out


def download(mid: str) -> None:
    """Start fetching a model in the background (one at a time per model); models() shows how far along it is."""
    if not _entry(mid) or ready(mid) or (mid in DOWNLOADS and not DOWNLOADS[mid].get("error")):
        return
    DOWNLOADS[mid] = {}

    def run():
        try:
            _ensure_path()
            from faster_whisper.utils import download_model
            MODELS.mkdir(parents=True, exist_ok=True)
            download_model(mid, cache_dir=str(MODELS))
            DOWNLOADS.pop(mid, None)
        except Exception as e:
            log.warning("voice model %s: %s", mid, e)
            DOWNLOADS[mid] = {"error": "Couldn't download it. Check the internet and try again."}
    threading.Thread(target=run, daemon=True, name=f"voice-model-{mid}").start()


def use(mid: str) -> None:
    """Hear you with this model from now on (calls and dictation); it has to be downloaded first."""
    global _model
    if not ready(mid):
        raise ValueError("Download it first.")
    from . import switches
    switches.put("voice_model", mid)
    with _lock:
        _model = None                                   # the next thing you say loads the new one


def delete(mid: str) -> None:
    """Remove a downloaded model and the files it alone held. The one in use stays."""
    if not _entry(mid):
        raise ValueError("That model isn't in the list.")
    if mid == selected():
        raise ValueError("That's the one in use. Pick another first.")
    if mid in DOWNLOADS and not DOWNLOADS[mid].get("error"):
        raise ValueError("It's still downloading.")
    d = _repo_dir(mid)
    blobs = {f.resolve() for f in (d / "snapshots").glob("*/*") if f.is_symlink()} if d.exists() else set()
    shutil.rmtree(d, ignore_errors=True)
    for f in blobs:                                     # the shared blobs folder keeps what other models still point to
        if f.exists() and not any(f == o.resolve() for other in CATALOG if other["id"] != mid and _repo_dir(other["id"]).exists()
                                  for o in (_repo_dir(other["id"]) / "snapshots").glob("*/*") if o.is_symlink()):
            f.unlink(missing_ok=True)
    DOWNLOADS.pop(mid, None)


def _load():
    global _model
    with _lock:
        if _model is None:
            _ensure_path()
            from faster_whisper import WhisperModel
            MODELS.mkdir(parents=True, exist_ok=True)
            _model = WhisperModel(selected(), device="cpu", compute_type="int8", download_root=str(MODELS),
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
    prompt = (f"\u4ee5\u4e0b\u662f\u666e\u901a\u8bdd\u7684\u53e5\u5b50\u3002{hints}" if language == "zh"
              else f"{COMMON_EN}. {hints}")[:300]
    segments, _ = model.transcribe(audio, language=language, vad_filter=True, beam_size=1, initial_prompt=prompt,
                                   without_timestamps=True, condition_on_previous_text=False)
    text = ghost(("" if language == "zh" else " ").join(s.text.strip() for s in segments).strip())
    return (to_simplified(text) if language == "zh" else text), language


_GHOSTS = ("请使用简体中文", "以下是普通话的句子", "謝謝觀看", "谢谢观看", "感谢观看", "请订阅", "字幕由", "thankyouforwatching",
           "thanksforwatching", "pleasesubscribe")


def ghost(text: str) -> str:
    """Silence or a hum makes the model read its own hint back, or say what it heard at the end of videos. That was
    never you: it comes out as nothing."""
    import re
    norm = re.sub(r"[\s，。,.!！?？、:：]", "", text or "").lower()
    if any(g in norm and len(norm) <= len(g) + 8 for g in _GHOSTS):
        return ""
    if norm.startswith("starbuckswholefoods"):
        return ""
    return text


def model_ready_now() -> bool:
    return model_ready()


def to_simplified(text: str) -> str:
    try:
        from opencc import OpenCC
        return OpenCC("t2s").convert(text)
    except Exception:
        return text
