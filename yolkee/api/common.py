"""What every part of the web app shares: imports, constants and small helpers (web.py and yolkee/api/*.py)."""
from __future__ import annotations

import asyncio
from html import escape as html_escape
import json
import logging
import mimetypes
import os
import re
import secrets
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote, urlencode

from aiohttp import web

from .. import agent, macicons, mailer, providers, runners, setup_check, switches, voice
from ..actions import Actions
from ..core import Core
from ..pair import qr_svg

log = logging.getLogger("yolkee")
STATIC = Path(__file__).resolve().parent.parent / "static"
COOKIE = "yolkee_session"
SESSION_MAX_AGE = 90 * 24 * 3600
INLINE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp", "image/heic", "application/pdf",
                "text/plain", "text/csv"}
LOCK_IDLE = 60 * 60          # with Face ID on, ask again after an hour away (the phone has its own lock too)
LOCK_OK = {"/api/passkey/challenge", "/api/passkey/unlock", "/api/passkey/faceunlock", "/api/logout", "/api/ping", "/api/device/prefs"}
PUBLIC = {"/", "/login", "/setup", "/manifest.webmanifest", "/sw.js", "/icon-192.png", "/icon-512.png",
          "/apple-touch-icon.png", "/api/login", "/api/ping"}


def device_name(ua: str) -> str:
    """A friendly name for a signed-in device, from its browser's User-Agent."""
    if "iPhone" in ua:
        return "iPhone"
    if "iPad" in ua:
        return "iPad"
    if "Android" in ua:
        return "Android phone"
    if "Macintosh" in ua:
        app = "Chrome" if "Chrome/" in ua else "Safari" if "Safari/" in ua else "browser"
        return f"Mac · {app}"
    if "Windows" in ua:
        return "Windows PC"
    return "Browser"


def _log_path(p: str) -> str:
    """A request path for the log, without the people, mail, files or tokens in it."""
    return re.sub(r"/(people|mail|messages|file|files|uploads|ctabs|hook/ask|chats)/[^/]+", r"/\1/…", p)




__all__ = ['Actions', 'COOKIE', 'Core', 'INLINE_TYPES', 'LOCK_IDLE', 'LOCK_OK', 'PUBLIC', 'Path', 'SESSION_MAX_AGE', 'STATIC', '_log_path', 'agent', 'asyncio', 'datetime', 'device_name', 'html_escape', 'json', 'log', 'logging', 'macicons', 'mailer', 'mimetypes', 'os', 'providers', 'qr_svg', 'quote', 're', 'runners', 'secrets', 'setup_check', 'subprocess', 'switches', 'time', 'timedelta', 'urlencode', 'voice', 'web']
