"""Yolkee's speaking voice, made on the Mac and played on your phone.

Free and private: always a voice built into your Mac. You can pick one of the English voices (Profile → Voice &
Sounds); Chinese and other languages are read with Apple's own voice for that language. "Premium"/"Enhanced"
voices sound far more natural; you can download them in System Settings → Accessibility → Spoken Content.
Each personality gets its own voice and pace unless you pick one.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from . import providers, switches

CJK = re.compile(r"[\u4e00-\u9fff]")
SCRIPTS = [("ja", re.compile(r"[\u3041-\u309f\u30a0-\u30ff]")), ("zh", CJK), ("ko", re.compile(r"[\uac00-\ud7af]")), ("ru", re.compile(r"[Ѐ-ӿ]")),
           ("ar", re.compile(r"[؀-ۿ]")), ("he", re.compile(r"[֐-׿]")), ("th", re.compile(r"[฀-๿]")),
           ("hi", re.compile(r"[ऀ-ॿ]")), ("el", re.compile(r"[Ͱ-Ͽ]"))]


def language(text: str) -> str:
    """The language to read in, from its script. Latin text is read as English."""
    latin = len(re.findall(r"[A-Za-z]", text)) / 4             # ~4 letters to a word; one CJK character is about a word
    for code, rx in SCRIPTS:
        n = len(rx.findall(text))
        if n >= 2 and n > latin:
            return code
    return "en"

# personality → (unused, how it sounds, preferred Mac voices EN, preferred Mac voices ZH, Mac rate wpm)
STYLE = {
    "calm": ("sage", "Calm, warm and unhurried, like a thoughtful friend. Natural pauses.",
             ["Ava", "Zoe", "Samantha"], ["Tingting", "Lili", "Yu-shu"], 165),
    "sunny": ("coral", "Bright, upbeat and smiling. Light energy, friendly and natural, never shouty.",
              ["Zoe", "Ava", "Karen"], ["Lili", "Tingting", "Meijia"], 178),
    "playful": ("ballad", "Playful and a little witty, with a smile in the voice. Relaxed timing.",
                ["Evan", "Nathan", "Daniel"], ["Yu-shu", "Tingting", "Lili"], 172),
    "caring": ("shimmer", "Soft, gentle and caring. Reassuring, slightly slower, close and warm.",
               ["Ava", "Samantha", "Zoe"], ["Tingting", "Lili"], 158),
    "direct": ("onyx", "Clear, confident and efficient. Crisp delivery, no fluff.",
               ["Nathan", "Evan", "Alex"], ["Yu-shu", "Tingting"], 182),
    "thoughtful": ("ash", "Measured and wise. Calm, low and reflective, with gentle emphasis.",
                   ["Evan", "Alex", "Daniel"], ["Yu-shu", "Tingting"], 170),
}


def _cache_dir() -> Path:
    d = switches.home() / "cache" / "voice"
    d.mkdir(parents=True, exist_ok=True)
    return d


def clean(text: str) -> str:
    text = re.sub(r"\n+\s*(\*\*|#+\s*)?(sources?|references?|\u6765\u6e90|\u53c2\u8003(\u8d44\u6599|\u94fe\u63a5)?)\s*(\*\*)?\s*[:\uff1a]?\s*\n.*?(?=\n```cards|$)",
                  "", text, flags=re.S | re.I)
    m = re.search(r"```cards\s*(\[.*?\])\s*```", text, re.S)
    if m:                                              # read the names of the places, not the raw data
        try:
            cards = [c for c in json.loads(m.group(1)) if isinstance(c, dict)]
            names = [c.get("name") or c.get("title") for c in cards if c.get("type") != "choices"]
            for c in cards:
                if c.get("type") == "choices" and c.get("options"):
                    opts = [str(o) for o in c["options"]][:5]
                    names.append((c.get("question", "") + " " + ", ".join(opts[:-1]) + (" or " + opts[-1] if len(opts) > 1 else opts[0])).strip())
            names = [n for n in names if n][:4]
        except ValueError:
            names = []
        text = text[:m.start()] + (" " + ", ".join(names) + "." if names else "") + text[m.end():]
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*_#`>|]", "", text)
    text = re.sub(r"\s*\n+\s*", ". ", text)
    text = re.sub(r"([.!?\u3002\uff01\uff1f])(\s*\.)+", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()[:1500]


# ---- Mac voices -------------------------------------------------------------------------------
def mac_voices() -> list[dict]:
    try:
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = []
    for line in out.splitlines():
        m = re.match(r"^(.+?)\s{2,}([a-z]{2,3}[_-][A-Za-z]{2,4})\s+#", line)
        if m:
            name = m.group(1).strip()
            rows.append({"name": name, "lang": m.group(2).replace("_", "-"),
                         "quality": 2 if "Premium" in name else 1 if "Enhanced" in name else 0})
    return rows


def pick_mac(lang: str, persona: str) -> str | None:
    voices = [v for v in mac_voices() if v["lang"].lower().startswith(lang)]
    if not voices:
        return None
    chosen = str(switches.get("voice_name") or "")
    if lang == "en" and chosen.startswith("mac:") and any(v["name"] == chosen[4:] for v in voices):
        return chosen[4:]                                   # the English voice you picked
    prefs = STYLE.get(persona, STYLE["calm"])[3 if lang == "zh" else 2]
    def score(v):
        base = v["name"].split(" (")[0]
        pref = len(prefs) - prefs.index(base) if base in prefs else 0
        return (v["quality"], pref)
    return max(voices, key=score)["name"]


def english_voices(limit: int = 8) -> list[dict]:
    """English voices you can pick: the best ones on this Mac (all free)."""
    mac = sorted((v for v in mac_voices() if v["lang"].startswith("en-")), key=lambda v: (-v["quality"], v["name"]))
    seen, out = set(), []
    for v in mac:
        base = v["name"].split(" (")[0]
        if base in seen or base in ("Albert", "Bad News", "Bahh", "Bells", "Boing", "Bubbles", "Cellos", "Good News", "Jester",
                                    "Organ", "Superstar", "Trinoids", "Whisper", "Wobble", "Zarvox", "Junior", "Ralph", "Fred"):
            continue
        seen.add(base)
        out.append({"id": "mac:" + v["name"], "name": v["name"], "kind": "mac", "lang": v["lang"]})
        if len(out) >= limit:
            break
    return out


def best_mac_quality() -> int:
    return max((v["quality"] for v in mac_voices() if v["lang"].startswith(("en", "zh"))), default=0)


def synth_mac(text: str, lang: str, persona: str) -> tuple[bytes, str]:
    voice = pick_mac(lang, persona)
    rate = STYLE.get(persona, STYLE["calm"])[4]
    with tempfile.TemporaryDirectory() as d:
        aiff, m4a = Path(d) / "v.aiff", Path(d) / "v.m4a"
        cmd = ["say", "-r", str(rate), "-o", str(aiff)] + (["-v", voice] if voice else []) + ["--", text]
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", str(aiff), str(m4a)], check=True,
                       capture_output=True, timeout=60)
        return m4a.read_bytes(), "audio/mp4"


# ---- entry point ------------------------------------------------------------------------------
def engine() -> str:
    """"natural" once the free on-Mac model is added (natural.py), else the Mac's own voices."""
    from . import natural
    return "natural" if switches.get("voice_natural") is not False and natural.ready() else "mac"


def synth_natural(text: str, persona: str, lang: str = "en", voice: str = "") -> tuple[bytes, str]:
    from . import natural
    if lang == "zh":
        chosen = voice or str(switches.get("voice_zh") or "")
        who = chosen[4:] if chosen.startswith("nat:") else "zf_xiaoxiao"
    else:
        chosen = voice or str(switches.get("voice_name") or "")
        who = chosen[4:] if chosen.startswith("nat:") else natural.PERSONA.get(persona, "af_heart")
    with tempfile.TemporaryDirectory() as d:
        w, m4a = Path(d) / "v.wav", Path(d) / "v.m4a"
        w.write_bytes(natural.wav(text, who, 0.94))            # a touch slower than the model's own pace
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", str(w), str(m4a)], check=True, capture_output=True, timeout=60)
        return m4a.read_bytes(), "audio/mp4"


def speak(text: str, persona: str, voice: str = "") -> tuple[bytes, str]:
    """voice: try one voice ("nat:…" or "mac:…") instead of the chosen one (Preview in Voice & Sounds)."""
    text = clean(text)
    if not text:
        raise RuntimeError("Nothing to read.")
    lang = language(text)
    eng = engine()
    key = hashlib.sha256(f"{eng}|{switches.get('voice_name') or ''}|{switches.get('voice_zh') or ''}|{voice}|{persona}|{text}".encode()).hexdigest()[:24]
    for ext, mime in (("mp3", "audio/mpeg"), ("m4a", "audio/mp4")):
        f = _cache_dir() / f"{key}.{ext}"
        if f.exists():
            return f.read_bytes(), mime
    chosen = voice or str(switches.get("voice_zh" if lang == "zh" else "voice_name") or "")
    if eng == "natural" and lang in ("en", "zh") and not chosen.startswith("mac:"):   # English and Mandarin: natural
        try:
            data, mime = synth_natural(text, persona, lang, voice)
        except Exception:
            data, mime = synth_mac(text, lang, persona)
    else:
        data, mime = synth_mac(text, lang, persona)
    (_cache_dir() / f"{key}.{'mp3' if mime == 'audio/mpeg' else 'm4a'}").write_bytes(data)
    files = sorted(_cache_dir().iterdir(), key=lambda p: p.stat().st_mtime)
    for old in files[:-200]:                        # keep the cache small
        old.unlink(missing_ok=True)
    return data, mime
