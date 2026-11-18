"""Natural voices: a small open speech model (Kokoro, Apache-2.0) that runs on the Mac, free and offline.

The Mac's built-in voices sound robotic unless you download Apple's Premium ones; this sounds like a person. It's
an optional add-on (one tap in Voice & Sounds): the code goes into ~/Yolkee/addons, the model (about 120 MB) into
~/Yolkee/models/kokoro. After that, answers read aloud and the morning show use it for English and Mandarin Chinese;
other languages keep Apple's own voices. Nothing is sent anywhere.
"""
from __future__ import annotations

import io
import logging
import shutil
import threading
import urllib.request
import wave

from . import voice

log = logging.getLogger("yolkee.natural")
DIR = voice.MODELS / "kokoro"
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {"kokoro-v1.0.int8.onnx": 85_000_000, "voices-v1.0.bin": 25_000_000}   # name: smallest sane size
PACKAGES = ["kokoro-onnx", "phonemizer-fork", "espeakng-loader"]
ZH_PACKAGES = ["misaki", "pypinyin", "pypinyin-dict", "jieba", "cn2an", "ordered-set", "proces"]   # Mandarin spelled out properly
RATE = 24000
# who reads: a voice for each personality, and the two hosts of the morning show
PERSONA = {"calm": "af_heart", "sunny": "af_bella", "caring": "af_nicole", "playful": "am_puck",
           "direct": "am_michael", "thoughtful": "bm_george"}
HOSTS = ("af_heart", "am_michael")
CHOICES_ZH = [("zf_xiaoxiao", "Xiaoxiao"), ("zf_xiaoyi", "Xiaoyi"), ("zf_xiaobei", "Xiaobei"), ("zm_yunxi", "Yunxi"),
              ("zm_yunjian", "Yunjian")]                       # Mandarin: reads Chinese messages
CHOICES = [("af_heart", "Heart"), ("af_bella", "Bella"), ("af_nicole", "Nicole"), ("am_michael", "Michael"),
           ("am_puck", "Puck"), ("bf_emma", "Emma (British)"), ("bm_george", "George (British)")]
_k = None
_lock = threading.Lock()


def installed() -> bool:
    voice._ensure_path()
    try:
        import kokoro_onnx  # noqa: F401
        return True
    except Exception:
        return False


def files_ready() -> bool:
    return all((DIR / n).exists() and (DIR / n).stat().st_size >= size for n, size in FILES.items())


def ready() -> bool:
    return files_ready() and installed()


def download(progress=None) -> None:
    """The model, from the project's own release page (github.com), saved whole or not at all."""
    DIR.mkdir(parents=True, exist_ok=True)
    for i, (name, size) in enumerate(FILES.items()):
        dest = DIR / name
        if dest.exists() and dest.stat().st_size >= size:
            continue
        tmp = dest.with_suffix(".part")
        req = urllib.request.Request(BASE + name, headers={"User-Agent": "Yolkee"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            total, got = int(r.headers.get("Content-Length") or size), 0
            while chunk := r.read(1 << 20):
                f.write(chunk)
                got += len(chunk)
                if progress:
                    progress((i + got / max(total, 1)) / len(FILES))
        if tmp.stat().st_size < size:
            tmp.unlink(missing_ok=True)
            raise RuntimeError("The download was cut short. Try again.")
        tmp.replace(dest)


def _data_path() -> str:
    """espeak's word data. Its library can't read a long path, so a copy goes next to the model when needed."""
    import espeakng_loader
    p = espeakng_loader.get_data_path()
    if len(p) < 120:
        return p
    short = DIR / "espeak-ng-data"
    if not (short / "phontab").exists():
        shutil.copytree(p, short, dirs_exist_ok=True)
    return str(short)


def _load():
    global _k
    with _lock:
        if _k is None:
            voice._ensure_path()
            from kokoro_onnx import EspeakConfig, Kokoro
            _k = Kokoro(str(DIR / "kokoro-v1.0.int8.onnx"), str(DIR / "voices-v1.0.bin"),
                        espeak_config=EspeakConfig(data_path=_data_path()))
        return _k


_zh = None


def zh_installed() -> bool:
    voice._ensure_path()
    try:
        import misaki.zh  # noqa: F401
        import pypinyin  # noqa: F401
        return True
    except Exception:
        return False


def zh_phonemes(text: str) -> str:
    """Mandarin the way these voices were taught it (tones and all). Espeak's own Mandarin sounds like a machine.
    A word in English inside it is spelled out in English, so a name like Pumpkin isn't read as pinyin."""
    global _zh
    import re
    from misaki import espeak, zh
    if _zh is None:
        _zh = (zh.ZHG2P(), espeak.EspeakG2P(language="en-us"))
    g2p, en = _zh
    out = []
    for run in re.split(r"([A-Za-z][A-Za-z0-9'\- ]*[A-Za-z0-9]|[A-Za-z])", text):
        if not run.strip():
            out.append(run)
        elif re.match(r"[A-Za-z]", run):
            out.append(" " + en(run)[0] + " ")
        else:
            out.append(g2p(run)[0])
    return re.sub(r" {2,}", " ", "".join(out)).strip()


def pcm(text: str, who: str = "af_heart", speed: float = 1.0) -> bytes:
    """16-bit mono samples at 24 kHz."""
    import numpy as np
    k = _load()
    if who.startswith("z") and zh_installed():
        try:
            ph = zh_phonemes(text)
            with _lock:
                a, sr = k.create(ph, voice=who, speed=speed, lang="cmn", is_phonemes=True)
            return (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()
        except Exception:
            log.exception("Mandarin spelling failed; using the plain way")
    with _lock:                                   # one at a time: the model is shared
        a, sr = k.create(text, voice=who, speed=speed, lang="cmn" if who.startswith("z") else "en-gb" if who.startswith("b") else "en-us")
    return (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()


def wav(text: str, who: str = "af_heart", speed: float = 1.0) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm(text, who, speed))
    return buf.getvalue()
