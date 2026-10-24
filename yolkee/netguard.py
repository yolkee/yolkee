"""Where the AI may send a web request. Blocks your Mac's own services, your home network and your other Tailscale
devices (so a malicious page can't make Yolkee poke at them), and very long query strings (a common way to smuggle
data out inside a link)."""
from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

MAX_QUERY = 400


class Blocked(Exception):
    pass


def _private(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    return (a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast or a.is_unspecified
            or (a.version == 4 and a in ipaddress.ip_network("100.64.0.0/10")))     # Tailscale / CGNAT


def check(url: str, resolve: bool = True, page_load: bool = False) -> str:
    if len(url) > 2048 and not page_load:
        raise Blocked("That link is too long, so Yolkee won't open it.")
    first = urlparse(url)
    if first.scheme and first.scheme not in ("http", "https") and "://" not in url[:12] and not url[:1].isdigit():
        raise Blocked("Only normal web addresses (http/https) can be opened.")
    u = urlparse(url if "://" in url else "https://" + url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise Blocked("Only normal web addresses (http/https) can be opened.")
    host = u.hostname.lower()
    if host in ("localhost",) or host.endswith((".local", ".internal", ".ts.net", ".lan", ".home")):
        raise Blocked("That address is on your own network; Yolkee doesn't open those.")
    if not page_load and len(u.query) + len(u.fragment) + max(0, len(u.path) - 200) > MAX_QUERY:
        raise Blocked("That link carries too much data in it, so Yolkee won't open it.")
    try:
        ipaddress.ip_address(host)
        if _private(host):
            raise Blocked("That address is on your own network; Yolkee doesn't open those.")
    except ValueError:
        if resolve:
            try:
                for info in socket.getaddrinfo(host, None):
                    if _private(info[4][0]):
                        raise Blocked("That address points into your own network; Yolkee doesn't open it.")
            except socket.gaierror:
                pass
    return u.geturl()


def plain_link(url: str, strict: bool = True) -> str:
    """'' if this link is fine for the AI to open; otherwise why not. Every task's instructions hold a little about you
    (your name, city, contacts), so a link may never carry an email, a phone-like number or a long code. After the
    task read private data (strict), only plain addresses: no ?parameters and a short path."""
    from urllib.parse import unquote, urlparse
    u = urlparse(url if "://" in url else "https://" + url)
    host = u.hostname or ""
    rest = unquote(u.path + "?" + u.query + "#" + u.fragment)
    if "«" in url or "@" in rest or re.search(r"\d{7,}|\(?\d{3}\)?[\s.-]*\d{3}[\s.-]\d{4}|(?:\d[\s.-]?){12,}", rest) \
            or len(rest) > 260 or any(len(x) > 40 for x in host.split(".")):
        return "That link carries something that looks like personal data (an email, a phone number or a long code), so Yolkee won't open it."
    if strict and (u.query or u.fragment or len(u.path) > 40 or any(len(x) > 30 for x in host.split(".")) or len(host) > 60):
        return ("This task read private data (mail, texts, money, health or files), so Yolkee only opens plain web "
                "addresses now: no ?parameters and a short path. Open the site's main page and navigate from there.")
    return ""
