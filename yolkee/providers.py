"""Cloud AI you can connect with your own API key (pay per use), plus free local models via Ollama.

Keys are stored in the macOS Keychain (service "yolkee-api"), never in plain files on a Mac and never sent to
the web page. Which model you picked lives in ~/Yolkee/ai.json.

All providers here speak the OpenAI-compatible chat API, so one tool-using agent (agent.py) works with all of them.
Model lists are fetched live from each provider when possible, so new models show up without an update.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

HOME = Path(os.environ.get("WORK_ROOT", str(Path.home() / "Yolkee"))).expanduser()
CONFIG = HOME / "ai.json"
KEYFILE = HOME / ".keys.json"          # only used where there is no Keychain (Linux tests)
SERVICE = "yolkee-api"
_lock = threading.Lock()

# Recommended models as of October 2026. The live list from each provider is shown when available.
PROVIDERS: dict[str, dict] = {
    "openai": {
        "name": "OpenAI", "short": "GPT", "base": "https://api.openai.com/v1",
        "models": ["gpt-6.1-sol", "gpt-6-astra", "gpt-6-luna"], "default": "gpt-6.1-sol",
        "key_url": "https://platform.openai.com/api-keys", "blurb": "GPT-6.1 Sol: strong all-rounder.",
    },
    "anthropic": {
        "name": "Anthropic", "short": "Claude", "base": "https://api.anthropic.com/v1",
        "models": ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"], "default": "claude-sonnet-5-5",
        "key_url": "https://console.anthropic.com/settings/keys", "blurb": "Claude Sonnet 5.5: careful, great at tasks.",
    },
    "gemini": {
        "name": "Google Gemini", "short": "Gemini", "base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "models": ["gemini-3.8-flash"], "default": "gemini-3.8-flash",
        "key_url": "https://aistudio.google.com/apikey", "blurb": "Gemini 3.8 Flash: fast, generous free tier.",
    },
    "deepseek": {
        "name": "DeepSeek", "short": "DeepSeek", "base": "https://api.deepseek.com/v1",
        "models": ["deepseek-v4-pro", "deepseek-v4-flash"], "default": "deepseek-v4-pro",
        "key_url": "https://platform.deepseek.com/api_keys", "blurb": "DeepSeek V4: very low cost.",
    },
    "kimi": {
        "name": "Kimi (Moonshot)", "short": "Kimi", "base": "https://api.moonshot.ai/v1",
        "models": ["kimi-k2.6"], "default": "kimi-k2.6",
        "key_url": "https://platform.moonshot.ai/console/api-keys", "blurb": "Kimi K2.6: good at long tasks.",
    },
    "openrouter": {
        "name": "OpenRouter", "short": "OpenRouter", "base": "https://openrouter.ai/api/v1",
        "models": ["openrouter/auto"], "default": "openrouter/auto",
        "key_url": "https://openrouter.ai/keys", "blurb": "One key for hundreds of models, including Qwen and Grok.",
    },
    "ollama": {
        "name": "Ollama", "short": "Local", "base": "http://127.0.0.1:11434/v1",
        "models": [], "default": "", "key_url": "https://ollama.com/download", "no_key": True, "free": True,
        "blurb": "Runs models on this Mac. Free and private, but slower and less capable.",
    },
    "lmstudio": {
        "name": "LM Studio", "short": "Local", "base": "http://127.0.0.1:1234/v1",
        "models": [], "default": "", "key_url": "https://lmstudio.ai", "no_key": True, "free": True,
        "blurb": "Uses the model you loaded in LM Studio (Developer → Start Server).",
    },
    "custom": {
        "name": "Other (OpenAI-compatible)", "short": "Custom", "base": "", "models": [], "default": "",
        "key_url": "", "custom": True, "blurb": "Any OpenAI-compatible endpoint: a local server (llama.cpp, vLLM, Jan) or a company gateway.",
    },
}

NON_CHAT = ("embed", "tts", "whisper", "dall-e", "image", "audio", "moderation", "transcribe", "realtime", "search-preview")


# ------------------------------------------------------------------ settings file
def _load() -> dict:
    try:
        return json.loads(CONFIG.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save(data: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    with _lock:
        CONFIG.write_text(json.dumps(data, indent=1))


def settings(pid: str) -> dict:
    return _load().get(pid, {})


def update(pid: str, **fields) -> dict:
    data = _load()
    cur = data.get(pid, {})
    cur.update({k: v for k, v in fields.items() if v is not None})
    data[pid] = cur
    _save(data)
    return cur


def remove(pid: str) -> None:
    data = _load()
    data.pop(pid, None)
    _save(data)
    delete_key(pid)


# ------------------------------------------------------------------ keys
def _mac() -> bool:
    return bool(shutil.which("security")) and os.uname().sysname == "Darwin"


def set_key(pid: str, key: str) -> None:
    key = key.strip()
    if _mac():
        from . import keychain
        keychain.set(SERVICE, pid, key, f"Yolkee: {pid} API key")
        return
    with _lock:
        HOME.mkdir(parents=True, exist_ok=True)
        try:
            data = json.loads(KEYFILE.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            data = {}
        data[pid] = key
        KEYFILE.write_text(json.dumps(data))
        KEYFILE.chmod(0o600)


def get_key(pid: str) -> str:
    if PROVIDERS.get(pid, {}).get("no_key"):
        return ""
    if _mac():
        from . import keychain
        return keychain.get(SERVICE, pid).strip()
    try:
        return json.loads(KEYFILE.read_text()).get(pid, "")
    except (FileNotFoundError, json.JSONDecodeError):
        return ""


def delete_key(pid: str) -> None:
    if _mac():
        from . import keychain
        keychain.delete(SERVICE, pid)
        return
    try:
        data = json.loads(KEYFILE.read_text())
        data.pop(pid, None)
        KEYFILE.write_text(json.dumps(data))
    except (FileNotFoundError, json.JSONDecodeError):
        pass


# ------------------------------------------------------------------ queries
def base_url(pid: str) -> str:
    return (settings(pid).get("base") or PROVIDERS[pid]["base"]).rstrip("/")


def model(pid: str) -> str:
    return settings(pid).get("model") or PROVIDERS[pid]["default"]


def is_configured(pid: str) -> bool:
    if pid not in PROVIDERS:
        return False
    s = settings(pid)
    if not s.get("enabled"):
        return False
    if PROVIDERS[pid].get("custom") and not s.get("base"):
        return False
    return bool(PROVIDERS[pid].get("no_key") or get_key(pid)) and bool(model(pid))


def configured() -> list[str]:
    return [pid for pid in PROVIDERS if is_configured(pid)]


def label(pid: str) -> str:
    m = model(pid)
    return f"{PROVIDERS[pid]['short']} · {m}" if m else PROVIDERS[pid]["name"]


def key_hint(pid: str) -> str:
    k = get_key(pid)
    return f"…{k[-4:]}" if len(k) >= 8 else ("set" if k else "")


def filter_models(ids: list[str]) -> list[str]:
    out = []
    for i in ids:
        i = i.removeprefix("models/")
        if not any(x in i.lower() for x in NON_CHAT):
            out.append(i)
    return sorted(set(out))
