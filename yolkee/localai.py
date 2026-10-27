"""AI that runs on your own Mac: free, private, works offline.

Yolkee suggests a few models that fit your Mac's memory and installs one with a tap (Ollama, then the model).
If you already run local AI, it uses that instead: any model already in Ollama, LM Studio's local server, or any
other OpenAI-compatible server on this Mac. Bigger models work too; they just need more memory.
Everything here talks only to this Mac (127.0.0.1), except downloading Ollama and the model you picked.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

OLLAMA = "http://127.0.0.1:11434"
LMSTUDIO = "http://127.0.0.1:1234/v1"
OLLAMA_ZIP = "https://ollama.com/download/Ollama-darwin.zip"
APPS = (Path("/Applications/Ollama.app"), Path.home() / "Applications" / "Ollama.app")

# Open models that are good at what a personal agent does all day: calling tools in several steps, following
# instructions, and not being talked into things by what it reads. Three tiers by memory (October 2026, from the
# models' Ollama pages and their makers' published tests); each Yolkee update can bring a newer list, every entry
# is checked against Ollama's library once a week, and Yolkee's own tests on this Mac (evals.py, practice.py)
# decide what each one actually gets to do. Weakest first within each tier.
#   ram: the memory that runs it comfortably next to Mail, a browser and Yolkee itself.
TIERS = {"light": "Light · 8 GB", "everyday": "Everyday · 16 GB", "strong": "Strong · 32 GB+"}
CATALOG = [
    {"tag": "bonsai-2:4b", "mlx": "", "name": "Bonsai 2 4B", "tier": "light", "size_gb": 1.6, "ram": 8,
     "note": "Tiny and quick: sorting mail, short answers, simple lookups."},
    {"tag": "bonsai-2:9b", "mlx": "", "name": "Bonsai 2 9B", "tier": "light", "size_gb": 3.2, "ram": 12,
     "note": "More careful than the 4B, still light."},
    {"tag": "gemma4:12b", "mlx": "gemma4:12b-mlx", "name": "Gemma 4 12B", "tier": "everyday", "size_gb": 7.7, "ram": 16,
     "note": "Google's all-rounder: tools, pictures, long context."},
    {"tag": "bonsai-2:27b", "mlx": "", "name": "Bonsai 2 27B", "tier": "everyday", "size_gb": 8.3, "ram": 16,
     "note": "A 27B model in 8 GB (ternary weights): the strongest that fits 16 GB."},
    {"tag": "nemotron-3.5-lightning:30b", "mlx": "nemotron-3.5-lightning:30b-mlx", "name": "Nemotron 3.5 Lightning",
     "tier": "strong", "size_gb": 19, "ram": 32, "note": "The fastest here (3B active): built for personal agents."},
    {"tag": "qwen3.6:27b", "mlx": "qwen3.6:27b-mlx", "name": "Qwen 3.6 27B", "tier": "strong", "size_gb": 19, "ram": 32,
     "note": "Strongest at long multi-step work on a computer and at code."},
    {"tag": "muse-glimmer:30b", "mlx": "muse-glimmer:30b-mlx", "name": "Muse Glimmer 30B", "tier": "strong",
     "size_gb": 19, "ram": 32, "note": "Best at tool use and least fooled by tricks in mail, in its maker's tests."},
]


def ram_gb() -> int:
    try:
        out = subprocess.run(["/usr/sbin/sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=3).stdout
        return round(int(out.strip()) / 1024 ** 3)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0


def apple_chip() -> bool:
    """Apple silicon (M1 and later) runs the faster MLX builds; an Intel Mac runs the plain ones, slowly."""
    try:
        out = subprocess.run(["/usr/sbin/sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True, timeout=3).stdout
        return out.strip() == "1"
    except (OSError, subprocess.TimeoutExpired):
        return True


def free_gb() -> float:
    try:
        return round(shutil.disk_usage(Path.home()).free / 1024 ** 3, 1)
    except OSError:
        return 0.0


def mac() -> dict:
    """What matters on this Mac: memory, the chip, free disk."""
    return {"ram": ram_gb(), "apple": apple_chip(), "free_gb": free_gb()}


def tag_for(m: dict, apple: bool = True) -> str:
    return m["mlx"] if apple and m.get("mlx") else m["tag"]


def fit(m: dict, info: dict) -> str:
    """good: runs comfortably · tight: runs, but slows the Mac when much else is open · disk: not enough free space
    · no: needs more memory than this Mac has."""
    ram = info.get("ram") or 8
    if not info.get("apple", True) and m["ram"] > 16:
        return "no"                                        # an Intel Mac: big models are too slow to be useful
    if info.get("free_gb") and info["free_gb"] < m["size_gb"] + 2:
        return "disk"
    if ram >= m["ram"]:
        return "good"
    return "tight" if ram >= m["ram"] * 0.75 else "no"


def recommend(ram: int, apple: bool = True, free: float | None = None) -> str:
    """The strongest suggested model that runs comfortably on this Mac and fits in its free disk space (with room
    to spare). Short of space for any: the smallest, which setup says needs more room."""
    info = {"ram": max(ram, 8), "apple": apple, **({"free_gb": free} if free else {})}
    fits = [m for m in CATALOG if fit(m, info) == "good" and _listed(m)]
    return tag_for(fits[-1] if fits else min(CATALOG, key=lambda m: m["size_gb"]), apple)


# ------------------------------------------------------------------------------------------------ the weekly check
def _check_file() -> Path:
    from . import switches
    return switches.home() / "models" / "catalog-check.json"


def _checked() -> dict:
    try:
        return json.loads(_check_file().read_text())
    except (OSError, ValueError):
        return {}


def _listed(m: dict) -> bool:
    """Still in Ollama's library at the last weekly check (never checked: assumed so)."""
    c = _checked().get("tags", {})
    return c.get(m["tag"], True) is not False


def check_catalog(fetch=None) -> dict:
    """Once a week: is every suggested model still in Ollama's library, and how big is it now? Only ollama.com is
    asked, only for these names; nothing about this Mac is sent."""
    import re
    f = _check_file()
    old = _checked()
    if old.get("at", 0) > time.time() - 7 * 86400 and fetch is None:
        return old
    fetch = fetch or (lambda url: urllib.request.urlopen(url, timeout=15).read().decode("utf-8", "replace"))
    tags, sizes = {}, {}
    for fam in sorted({m["tag"].split(":")[0] for m in CATALOG}):
        try:
            page = fetch(f"https://ollama.com/library/{fam}")
        except Exception:
            continue                                       # offline: keep what we knew
        text = " ".join(re.sub(r"<[^>]+>", " ", page).split())
        for m in [x for x in CATALOG if x["tag"].startswith(fam + ":")]:
            for t in filter(None, (m["tag"], m.get("mlx"))):
                tags[t] = f"/library/{t}\"" in page or f"library/{t})" in page or f" {t} " in f" {text} "
                g = re.search(rf"(?<![\w.:-]){re.escape(t)}\s+(?:MLX\s+)?(?:latest\s+)?(\d+(?:\.\d+)?)\s*GB", text)
                if g:
                    sizes[t] = float(g.group(1))
    out = {"at": time.time(), "tags": {**old.get("tags", {}), **tags}, "sizes": {**old.get("sizes", {}), **sizes}}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out))
    return out


def suggestions(info: dict | None = None) -> list[dict]:
    """Every suggested model, for this Mac: which build, its size, whether it fits, the one to pick."""
    info = info or mac()
    checked = _checked()
    rec = recommend(info.get("ram") or 0, info.get("apple", True), info.get("free_gb"))
    out = []
    for m in CATALOG:
        t = tag_for(m, info.get("apple", True))
        if checked.get("tags", {}).get(t) is False:
            continue                                       # gone from Ollama's library
        size = checked.get("sizes", {}).get(t, m["size_gb"])
        row = {**m, "tag": t, "size_gb": size}
        out.append({**row, "fit": fit(row, info), "fits": fit(row, info) == "good", "recommended": t == rec,
                    "tier_name": TIERS[m["tier"]]})
    return out


def _get(url: str, timeout: float = 2.5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def ollama_app() -> Path | None:
    return next((p for p in APPS if p.exists()), None)


def ollama_broken() -> bool:
    """An Ollama.app whose programs can't run (an earlier unpack lost their permissions): it must be replaced."""
    app = ollama_app()
    if not app:
        return False
    macos = app / "Contents" / "MacOS"
    progs = [p for p in macos.iterdir() if p.is_file()] if macos.is_dir() else []
    return not any(os.access(p, os.X_OK) for p in progs)


def ollama_running() -> bool:
    try:
        _get(OLLAMA + "/api/version", 1.5)
        return True
    except Exception:
        return False


MANIFESTS = Path.home() / ".ollama" / "models" / "manifests" / "registry.ollama.ai" / "library"


def _on_disk() -> list[dict]:
    """Models Ollama has downloaded, read from its folder: works even while Ollama itself isn't running."""
    out = []
    try:
        for f in MANIFESTS.glob("*/*"):
            if f.is_file():
                try:
                    size = sum(l.get("size", 0) for l in json.loads(f.read_text()).get("layers", []))
                except (OSError, ValueError):
                    size = 0
                out.append({"tag": f"{f.parent.name}:{f.name}", "size_gb": round(size / 1e9, 1)})
    except OSError:
        pass
    return out


def ollama_models() -> list[dict]:
    """Models already downloaded in Ollama, biggest last."""
    try:
        d = _get(OLLAMA + "/api/tags")
        out = [{"tag": m["name"], "size_gb": round(m.get("size", 0) / 1e9, 1)} for m in d.get("models", [])]
    except Exception:
        out = _on_disk()
    return sorted(out, key=lambda m: m["size_gb"])


def lmstudio_models() -> list[str]:
    """LM Studio's local server (Developer → Start Server), if it's on."""
    try:
        d = _get(LMSTUDIO + "/models")
    except Exception:
        return []
    return [m["id"] for m in d.get("data", []) if "embed" not in m.get("id", "").lower()]


def in_use() -> str:
    """The Ollama model Yolkee is set to use, or ""."""
    from . import providers
    s = providers.settings("ollama")
    return s.get("model", "") if s.get("enabled") else ""


def status() -> dict:
    info = mac()
    have = ollama_models()
    have_tags = {m["tag"] for m in have}
    using = in_use()
    got = lambda tag: tag in have_tags or f"{tag}:latest" in have_tags
    return {"ram": info["ram"], "apple": info["apple"], "free_gb": info["free_gb"], "tiers": TIERS,
            "ollama_installed": bool(ollama_app() or shutil.which("ollama")), "ollama_running": ollama_running(),
            "installed": have, "lmstudio": lmstudio_models(), "in_use": using if got(using) else "",
            "tested": _tested(), "suggested": [{**m, "installed": got(m["tag"]), "in_use": m["tag"] == using and got(m["tag"])}
                                               for m in suggestions(info)]}


def _tested() -> dict:
    """How the model on this Mac did in Yolkee's own tests, if it has been tested (evals.py)."""
    try:
        from . import switches
        j = json.loads((switches.home() / "evals" / "api_ollama.json").read_text())
        return {"model": j.get("model", ""), "passed": j.get("passed", 0), "total": j.get("total", 0), "at": j.get("at", "")}
    except (OSError, ValueError):
        return {}


def hint() -> dict | None:
    """What to suggest to someone without a local AI yet: the best model for this Mac."""
    if in_use():
        return None
    info = mac()
    tag = recommend(info["ram"], info["apple"])
    m = next(x for x in suggestions(info) if x["tag"] == tag)
    return {"ram": info["ram"], "tag": m["tag"], "name": m["name"], "size_gb": m["size_gb"]}


# ------------------------------------------------------------------------------------------------ install
def _server(app: Path | None) -> str | None:
    """The `ollama` program itself: inside the app, or one installed on its own."""
    if app:
        for p in (app / "Contents" / "Resources" / "ollama", app / "Contents" / "MacOS" / "ollama"):
            if p.exists() and os.access(p, os.X_OK):
                return str(p)
    return shutil.which("ollama")


def start_ollama(wait: float = 90) -> bool:
    """Opens the Ollama app (it runs its server in the background), then waits for it to answer. The first launch
    can take a while on an older Mac, and the app may show a welcome window; if the app itself won't come up,
    Yolkee starts Ollama's server directly."""
    if ollama_running():
        return True
    app = ollama_app()
    if app:
        subprocess.run(["open", "-a", str(app)], capture_output=True)      # in front: its first-run window is seen
    t0, tried_server = time.time(), False
    while time.time() - t0 < wait:
        if ollama_running():
            return True
        if not tried_server and time.time() - t0 > 20:                   # the app didn't bring its server up
            srv = _server(app)
            if srv:
                subprocess.Popen([srv, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
            tried_server = True
        time.sleep(0.5)
    return False


def install_ollama(progress) -> None:
    """Downloads the official Ollama app into ~/Applications (no password needed) and opens it."""
    import tempfile
    import zipfile
    dest_dir = Path.home() / "Applications"
    dest_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        z = Path(d) / "Ollama.zip"

        def hook(blocks, bs, total):
            if total > 0:
                progress(f"Downloading Ollama… {min(100, blocks * bs * 100 // total)}%")
        urllib.request.urlretrieve(OLLAMA_ZIP, z, hook)
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
            if not names or not all(n.startswith("Ollama.app/") for n in names):
                raise RuntimeError("Unexpected download from ollama.com")
        # ditto, not zipfile: an app needs its programs to stay runnable and its links to stay links
        r = subprocess.run(["/usr/bin/ditto", "-x", "-k", str(z), d], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"Couldn't unpack Ollama: {r.stderr.strip()[:200]}")
        target = dest_dir / "Ollama.app"
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(Path(d) / "Ollama.app"), target)
    subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(target)], capture_output=True)


def pull(tag: str, progress) -> None:
    """Downloads one model through Ollama, reporting progress."""
    req = urllib.request.Request(OLLAMA + "/api/pull", data=json.dumps({"model": tag, "stream": True}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60 * 60) as r:
        last = 0.0
        for raw in r:
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            if d.get("error"):
                raise RuntimeError(d["error"])
            tot, done = d.get("total") or 0, d.get("completed") or 0
            if tot and time.time() - last > 0.5:
                last = time.time()
                progress(f"Downloading {tag}… {done * 100 // tot}% of {tot / 1e9:.1f} GB")
            elif d.get("status") and not tot:
                progress(str(d["status"]).capitalize())


def valid_tag(tag: str) -> bool:
    import re
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9._/-]{0,80}(:[a-z0-9._-]{1,40})?", tag or ""))
