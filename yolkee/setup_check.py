"""Live checks behind the Setup page. Each item says what's ready and offers buttons to fix what isn't."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import runners, switches, voice
from .config import Config

LAUNCH_AGENT = Path.home() / "Library/LaunchAgents/com.yolkee.agent.plist"
TS_APP = "/Applications/Tailscale.app/Contents/MacOS/Tailscale"


def _run(cmd: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=runners.clean_env())
        return p.returncode, (p.stdout + p.stderr).strip()
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "timed out"


def item(cid: str, group: str, status: str, title: str, detail: str, actions: list[dict] | None = None,
         test: bool = False) -> dict:
    return {"id": cid, "group": group, "status": status, "title": title, "detail": detail,
            "actions": actions or [], "test": test}


def act(action: str, label: str, primary: bool = True, arg: str = "") -> dict:
    return {"action": action, "label": label, "primary": primary, "arg": arg}


def claude_signed_in(claude_bin: str) -> str:
    """'yes', 'no' or 'unknown' from `claude auth status`."""
    code, out = _run([claude_bin, "auth", "status"], timeout=15)
    low = out.lower()
    flat = low.replace(" ", "")
    if "not logged in" in low or "not signed in" in low or "please run /login" in low or '"loggedin":false' in flat:
        return "no"
    if code == 0 and ('"loggedin":true' in flat or "logged in" in low or "signed in" in low or "@" in low):
        return "yes"
    return "unknown"


def tailscale_bin() -> str | None:
    return shutil.which("tailscale") or (TS_APP if os.path.exists(TS_APP) else None)


def tailscale_state(port: int) -> dict:
    ts = tailscale_bin()
    if not ts:
        return {"installed": False}
    info = {"installed": True, "running": False, "dns": "", "serving": False, "bin": ts, "state": "", "error": ""}
    code, out = _run([ts, "status", "--json"])
    try:
        st = json.loads(out[out.index("{"):] if "{" in out else out)
        info["state"] = st.get("BackendState", "")
        info["running"] = info["state"] == "Running"
        info["dns"] = (st.get("Self") or {}).get("DNSName", "").rstrip(".")
    except (json.JSONDecodeError, TypeError, ValueError):
        info["error"] = (out or f"exit code {code}").strip().splitlines()[-1][:200] if (out or code) else ""
        return info
    code, out = _run([ts, "serve", "status", "--json"])
    info["serving"] = f":{port}" in out
    return info


def saved_phone_url(cfg: Config) -> str:
    try:
        return (cfg.work_root / "phone_url.txt").read_text().strip().rstrip("/")
    except OSError:
        return ""


def save_phone_url(cfg: Config, url: str) -> None:
    try:
        (cfg.work_root / "phone_url.txt").write_text(url.rstrip("/") + "\n")
    except OSError:
        pass


def link_works(url: str) -> bool:
    """Visit Yolkee's own phone link. If our own ping answers through Tailscale, the link is on.
    This works even when the Tailscale command-line tool can't be used from the background."""
    if not url.startswith("https://"):
        return False
    import urllib.request
    try:
        with urllib.request.urlopen(url + "/api/ping", timeout=5) as r:
            return r.status == 200 and b'"ok"' in r.read(200)
    except Exception:
        return False


def run_checks(cfg: Config) -> dict:
    items: list[dict] = []

    # ---- 1. AI --------------------------------------------------------------------------------
    # Two kinds: your subscription (Claude, ChatGPT) or an API key. Each one listed has an on/off switch.
    sw = switches.load()
    subs = []
    claude = runners.ClaudeRunner(cfg)
    if not claude.installed():
        st, detail, actions = "missing", "Pro or Max plan", [act("install_claude", "Install")]
    elif (signed := claude_signed_in(cfg.claude_bin)) != "yes":
        st, detail, actions = "signin", "Not signed in" if signed == "no" else "Sign in to check", [act("login_claude", "Sign In")]
    else:
        st, detail, actions = "ok", "Your plan", [act("login_claude", "Switch Account", primary=False)]
    subs.append(("claude", st, detail, actions))
    codex = runners.CodexRunner(cfg)
    if not codex.installed():
        st, detail, actions = "missing", "Plus or Pro plan", [act("install_codex", "Install")]
    else:
        kind = codex.login_kind()
        if kind == "chatgpt":
            st, detail, actions = "ok", "Your plan", [act("login_codex", "Switch Account", primary=False)]
        elif kind == "apikey":
            st, detail, actions = "signin", "Using an API key. Sign in with ChatGPT instead.", [act("login_codex", "Sign In")]
        else:
            st, detail, actions = "signin", "Not signed in", [act("login_codex", "Sign In")]
    subs.append(("codex", st, detail, actions))
    apple = runners.AppleRunner(cfg)
    if apple.installed():
        st, detail, actions = "ok", "On this Mac · free", []
    elif not apple.mac_ok():
        st, detail, actions = "missing", "Needs macOS 26 with Apple Intelligence", [act("apple_guide", "How")]
    else:
        st, detail, actions = "missing", "Free, on this Mac · one Shortcut to add", [act("apple_guide", "Set Up")]
    subs.append(("apple", st, detail, actions))
    try:
        from . import localai
        using = localai.in_use()
        if using and any(m["tag"] in (using, f"{using}:latest") for m in localai.ollama_models()):
            items.append(item("local", "local", "ok", "Private model on this Mac", f"{using} · free"))
        else:
            info = localai.mac()
            rec = next((m for m in localai.suggestions(info) if m["recommended"]), None)
            if rec and rec["fit"] == "disk":                   # not even the smallest fits: say what it needs
                items.append(item("local", "local", "todo", "Private model on this Mac",
                                  f"Needs {rec['size_gb'] + 2:.0f} GB free; this Mac has {info['free_gb']:.0f} GB", []))
            elif rec:
                why = f"{info['ram']} GB memory, {info['free_gb']:.0f} GB free" if info.get("ram") and info.get("free_gb") else ""
                items.append(item("local", "local", "todo", "Private model on this Mac",
                                  f"Free · {rec['name']}, {rec['size_gb']:g} GB" + (f" · right for this Mac ({why})" if why else ""),
                                  [act("local_ai", "Install", arg=rec["tag"])]))
    except Exception:
        pass
    names = {"claude": "Claude", "codex": "ChatGPT", "apple": "Apple Intelligence"}
    for cid, st, detail, actions in subs:
        it = item(cid, "ai", st, names[cid], detail, actions)
        # listed when it works or you added it; never when you removed it
        it["listed"] = cid not in sw["ai_hidden"] and (st == "ok" or cid in sw["ai_added"])
        it["on"] = st == "ok" and cid in runners.available(cfg)     # the one in use (whichai.py)
        items.append(it)

    # ---- 2. phone -----------------------------------------------------------------------------
    ts = tailscale_state(cfg.web_port)
    phone_url = cfg.web_url or saved_phone_url(cfg)
    if ts.get("serving") and ts.get("dns"):
        phone_url = f"https://{ts['dns']}"
        save_phone_url(cfg, phone_url)
    elif ts["installed"] and phone_url and link_works(phone_url):
        ts["running"] = ts["serving"] = True        # the CLI couldn't tell us, but the link answers
    if not ts["installed"]:
        items.append(item("tailscale", "phone", "todo", "Get Tailscale (free)",
                          "Free. Install on your Mac and iPhone.", [act("tailscale_store", "Download")]))
    elif not ts["running"]:
        state, err = ts.get("state"), ts.get("error")
        if state == "Stopped":
            items.append(item("tailscale", "phone", "todo", "Tailscale is turned off",
                              "Turned off", [act("tailscale_up", "Turn On")]))
        elif state in ("NeedsLogin", "NeedsMachineAuth"):
            items.append(item("tailscale", "phone", "todo", "Sign in to Tailscale",
                              "Sign in from the menu bar", [act("tailscale_open", "Open Tailscale")]))
        else:
            why = f" ({err})" if err else (f" (state: {state})" if state else "")
            items.append(item("tailscale", "phone", "todo", "Tailscale isn't running",
                              "Not connected" + why,
                              [act("tailscale_open", "Open Tailscale"), act("tailscale_up", "Connect", primary=False)]))
    elif not ts["serving"]:
        items.append(item("tailscale", "phone", "todo", "Turn on your private link",
                          "Off", [act("serve_on", "Turn on")]))
    else:
        phone_url = phone_url or f"https://{ts['dns']}"
        save_phone_url(cfg, phone_url)
        items.append(item("tailscale", "phone", "ok", "Your phone link is on",
                          "Works on any device signed in to your Tailscale."))

    # ---- 3. Mac: every row is a switch that stays the way you leave it ---------------------------
    items.append(item("mail", "mac", "ok" if sw["mail"] else "off", "Mail",
                      "Read and draft emails"))
    items.append(item("screen", "mac", "ok" if sw["screen"] else "off", "Screen View", "Watch your Mac from your phone"))
    items.append(item("browser", "mac", "ok" if sw.get("browser") else "off", "Web Browser",
                      "Order and book on websites for you"))
    vi = voice.installed()
    items.append(item("voice", "mac", "ok" if (vi and sw["voice"]) else "off", "Voice input",
                      "Talk instead of typing" if vi else "Talk instead of typing · 200 MB download"))
    on = LAUNCH_AGENT.exists() and bool(re.search(r"<key>RunAtLoad</key>\s*<true/>", LAUNCH_AGENT.read_text()))
    items.append(item("autostart", "mac", "ok" if on else "off", "Open at login", ""))
    items.append(item("power", "mac", "ok" if sw["keep_awake"] else "off", "Keep Mac awake",
                      "While plugged in"))

    ais = runners.available(cfg)
    ready = bool(ais)
    return {"items": items, "phone_url": phone_url, "ais": ais, "default_ai": cfg.default_backend,
            "ready": ready, "phone_ready": bool(phone_url and ts.get("serving"))}
