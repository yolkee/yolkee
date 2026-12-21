"""The on/off switches in Settings, remembered in ~/Yolkee/switches.json.

Every switch works the same way: flip it once, it stays that way until you flip it back.
  cloud_ai    the one cloud AI everything goes to; local_ai the one on this Mac ("" Off). See whichai.py
  ai_off      AIs that were turned off before there was one pick (read once, to make the first picks)
  ai_added    subscriptions you added (shown even before you sign in)
  ai_hidden   subscriptions you removed from the list
  mail        Yolkee may read Mail and draft emails for your OK (off until you turn it on once)
  voice       use voice input (on by default once installed)
  keep_awake  stop the Mac from sleeping while Yolkee runs (on by default; needs power)
  learn       get to know you from Calendar, Mail subjects and chats, about once a week
  drive       let tasks read your Google Drive folder (when the Google Drive app is installed)
  preset_off  stores and travel apps that came connected and you removed (they never come back by themselves)
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
from pathlib import Path

DEFAULTS = {"meal_photos": False, "cloud_ai": None, "local_ai": None, "ai_off": [], "ai_added": [], "ai_hidden": [], "mail": False, "voice": True, "keep_awake": True, "screen": False, "voice_tried": False,
            "perm_mail": False, "perm_messages": False, "voice_engine": "mac", "browser": False,
            "perm_contacts": False, "perm_calendar": False, "mail_from": "", "text_from": "", "perm_reminders": False, "learn": True, "drive": True, "perm_notes": False, "cal_tidy": True, "auto_cal_add": True, "auto_cal_dedupe": True, "auto_cal_links": True, "auto_world": True, "night_tidy": True, "on_you": True, "text_me": False, "memory_private_cloud": False, "auto_api": False, "mask_ids": True, "context": True, "learn_examples": True, "private_share": {}, "cal_main": "", "browser_window": False, "use_chrome": True, "chrome_seen": False, "health_ai": False, "window_sites": [], "health_folder": "", "fast_ai": True, "watch_mail": True, "home_brief": True,
            "weather_city": "", "brief_morning": "08:00", "brief_morning_was": "", "brief_evening": "21:00", "weekly_money": True, "leave_alerts": True,
            "travel_mode": "driving", "followups": True, "packages": True, "speak_up": "normal", "update_mode": "notify", "update_delay_days": 0, "tailscale_lock": False, "meet_place": "", "meet_links": {}, "temp_unit": "auto", "briefing": True, "meeting_prep": True, "my_style": True, "friends": False, "pay_prefer": "applepay", "bg_apple": True, "bg_api": False, "keep_audio": True, "keep_mail": True, "book_email": "", "book_page": "", "repo_url": "", "voice_name": "", "voice_model": "", "voice_zh": "", "voice_natural": True, "skills_off": [], "preset_off": [], "preset_done": []}
MAIL_OFF = "Mail is turned off in Yolkee's Settings. Tell the user they can turn on Mail in Settings → Permissions."


def home() -> Path:
    return Path(os.environ.get("YOLKEE_HOME") or os.environ.get("WORK_ROOT") or str(Path.home() / "Yolkee")).expanduser()


def _file() -> Path:
    return home() / "switches.json"


def load() -> dict:
    data = copy.deepcopy(DEFAULTS)                 # a copy all the way down: changing a value never changes a default
    try:
        saved = json.loads(_file().read_text())
        if isinstance(saved, dict):
            data.update({k: v for k, v in saved.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    return data


def get(name: str):
    return load().get(name)                       # a switch that doesn't exist yet is simply off, never a crash


def put(name: str, value) -> dict:
    data = load()
    data[name] = value
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(f)
    return data


def _toggle_in(name: str, item: str, present: bool) -> None:
    cur = [x for x in load()[name] if x != item]
    if present:
        cur.append(item)
    put(name, cur)


def set_ai(ai: str, on: bool) -> None:
    _toggle_in("ai_off", ai, not on)


def add_sub(ai: str) -> None:
    _toggle_in("ai_hidden", ai, False)
    _toggle_in("ai_added", ai, True)
    set_ai(ai, True)


def remove_sub(ai: str) -> None:
    _toggle_in("ai_added", ai, False)
    _toggle_in("ai_hidden", ai, True)


# ---- keep the Mac awake ------------------------------------------------------------------------
_awake: subprocess.Popen | None = None


def apply_keep_awake() -> bool:
    """Hold a `caffeinate -s` (system sleep blocked while on power) for as long as this process lives."""
    global _awake
    want = bool(get("keep_awake"))
    running = _awake is not None and _awake.poll() is None
    if want and not running and os.path.exists("/usr/bin/caffeinate"):
        try:
            _awake = subprocess.Popen(["/usr/bin/caffeinate", "-s", "-w", str(os.getpid())],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            _awake = None
    elif not want and running:
        _awake.terminate()
        _awake = None
    return want
