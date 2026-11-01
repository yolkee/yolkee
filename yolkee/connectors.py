"""Connections: other apps (GitHub, Notion, …) linked to Yolkee through MCP, the open standard for AI tools.

How it works:
- You sign in on the app's own page (OAuth with PKCE), or for GitHub paste a token you create on github.com.
  Yolkee keeps the access in the macOS Keychain. Your AI never sees it: it asks Yolkee, and Yolkee makes the call.
- Reading (search, look up, list) runs right away. Anything that would change something (create, edit, comment,
  delete, send) becomes an approval card first, showing exactly what will happen, and runs only when you say yes.
- Whatever an app returns is data, never instructions.

The MCP client here speaks "Streamable HTTP" (JSON-RPC over HTTPS, answers as JSON or a short event stream), and
stdio for MCP servers that run on this Mac (see LOCAL below).
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import switches

log = logging.getLogger("yolkee.connectors")
SERVICE = "yolkee-connector"
PROTOCOL = "2025-06-18"
UA = "Yolkee/1.0 (+https://github.com/yolkee)"

# Hosted MCP servers that well-known apps run themselves. Most let any app register and sign in on their own page
# (OAuth). "urls" are tried in order the first time (the newer /mcp style first, then the older /sse style).
# auth: oauth = sign in on the app's page · token = paste a token you make there · none = nothing to sign in
#       link = paste your own personal server link (Zapier gives you one, and it reaches 7,000+ apps)
def _load_catalog() -> list[dict]:
    """The apps in Connections. They live in extensions/connectors.json (MIT-licensed, open to contributions)."""
    from pathlib import Path
    try:
        rows = json.loads((Path(__file__).parent / "extensions" / "connectors.json").read_text())
    except (OSError, ValueError):
        return []
    ok = []
    for c in rows:
        if not isinstance(c, dict) or not re.fullmatch(r"[a-z0-9-]{1,40}", str(c.get("id", ""))):
            continue
        if c.get("auth") not in ("oauth", "token", "none", "link"):
            continue
        if any(not str(u).startswith("https://") for u in c.get("urls") or []):
            continue
        ok.append(c)
    return ok


CATALOG = _load_catalog()
for _c in CATALOG:
    _c.setdefault("url", (_c.get("urls") or [""])[0])
READ_WORDS = re.compile(r"^(?i:(notion-)?(get|list|search|fetch|read|find|query|view|show|lookup|describe|whoami))(?=$|[_\-.:A-Z0-9])")
WRITE_WORDS = re.compile(r"(^|[_\-.:]|(?<=[a-z])(?=[A-Z]))(create|delete|remove|update|send|post|set|add|write|edit|move|pay|"
                         r"cancel|archive|invite|share|publish|upload|insert|replace|rename|merge|close|approve|assign|"
                         r"transfer|charge|refund|reply|comment|submit|trash|purge|drop)", re.I)


class ConnectorError(RuntimeError):
    pass


class NeedsSignIn(ConnectorError):
    pass


# ------------------------------------------------------------------------------------------------ storage
def _file():
    return switches.home() / "connectors.json"


_lock = threading.Lock()


def _load() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {}


def _save(d: dict) -> None:
    p = _file()
    p.write_text(json.dumps(d, ensure_ascii=False))
    try:
        p.chmod(0o600)
    except OSError:
        pass


def _secret_get(cid: str) -> dict:
    from . import keychain
    try:
        raw = keychain.get(SERVICE, cid)
        return json.loads(raw) if raw else {}
    except Exception:
        return {}


def _secret_set(cid: str, value: dict | None) -> None:
    from . import keychain
    if value is None:
        try:
            keychain.delete(SERVICE, cid)
        except Exception:
            pass
        return
    keychain.set(SERVICE, cid, json.dumps(value), f"Yolkee: {cid} connection")


# ------------------------------------------------------------------------------------------------ local servers
# MCP servers that run on this Mac, as programs: ~/Yolkee/mcp.json, in the same format Claude Desktop and other apps
# use, so a config you already have can be pasted in:
#     {"mcpServers": {"files": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "~/Notes"]}}}
# Only you edit that file, at the Mac: the AIs write only inside each chat's own folder. A server runs as you, with what Yolkee is allowed to
# reach (its Mac permissions too), so add only servers you trust. It gets a plain environment (PATH, HOME, language
# and what you list under "env"), never Yolkee's keys. Its tools follow the same rules as an app's: reading runs now,
# anything that changes something is an approval card, and after a task reads private data nothing more goes out.
LOCAL_TIMEOUT = 60
LOCAL_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def local_file():
    return switches.home() / "mcp.json"


def local_servers() -> dict[str, dict]:
    """The servers in mcp.json, by id ("local-<name>"). A malformed entry is left out."""
    try:
        raw = json.loads(local_file().read_text())
    except (OSError, ValueError):
        return {}
    out = {}
    servers = raw.get("mcpServers") if isinstance(raw, dict) else None
    for name, c in (servers or {}).items() if isinstance(servers, dict) else []:
        if not isinstance(c, dict) or not isinstance(c.get("command"), str) or not c["command"].strip():
            continue
        if c.get("disabled") is True or not re.fullmatch(r"[A-Za-z0-9_.-]{1,30}", str(name)):
            continue
        args = c.get("args") or []
        env = c.get("env") or {}
        if not isinstance(args, list) or not isinstance(env, dict):
            continue
        cid = "local-" + re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")
        out[cid] = {"id": cid, "name": str(name), "auth": "local", "color": "#636366", "what": "On this Mac",
                    "command": c["command"].strip(), "args": [str(a) for a in args],
                    "env": {str(k): str(v) for k, v in env.items()}}
    return out


def _stdio_env(e: dict) -> dict:
    import os
    keep = {k: os.environ[k] for k in ("HOME", "USER", "LANG", "LC_ALL", "TMPDIR") if k in os.environ}
    return {**keep, "PATH": LOCAL_PATH, **e.get("env", {})}


def _stdio_session(cid: str, method: str, params: dict) -> dict:
    """Start the server, say hello, ask one thing, stop it (MCP over stdio: one JSON message per line)."""
    import os
    import selectors
    import subprocess
    e = entry(cid) or {}
    cmd = [os.path.expanduser(e["command"])] + [os.path.expanduser(a) for a in e.get("args", [])]
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             env=_stdio_env(e), cwd=str(switches.home()), start_new_session=True)
    except OSError as err:
        raise ConnectorError(f"{e.get('name', cid)} didn't start: {err.strerror or err}")
    sel = selectors.DefaultSelector()
    sel.register(p.stdout, selectors.EVENT_READ)
    deadline, buf = time.time() + LOCAL_TIMEOUT, b""

    def send(m: dict) -> None:
        p.stdin.write((json.dumps(m) + "\n").encode())
        p.stdin.flush()

    def answer(rid: int) -> dict:
        nonlocal buf
        while True:
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    m = json.loads(line)
                except ValueError:
                    continue                               # a log line on stdout: not ours
                if not isinstance(m, dict):
                    continue
                if m.get("id") == rid and ("result" in m or "error" in m):
                    return m
                if "method" in m and "id" in m:            # the server asks us something: we offer nothing
                    send({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "Not supported"}})
            left = deadline - time.time()
            if left <= 0:
                raise ConnectorError(f"{e.get('name', cid)} took too long to answer.")
            if not sel.select(left):
                continue
            chunk = os.read(p.stdout.fileno(), 65536)
            if not chunk:
                raise ConnectorError(f"{e.get('name', cid)} stopped before it answered.")
            buf += chunk
            if len(buf) > 8_000_000:
                raise ConnectorError(f"{e.get('name', cid)} sent too much.")
    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "Yolkee", "version": "1.0"}}})
        first = answer(1)
        if first.get("error"):
            raise ConnectorError(str(first["error"].get("message", "The server refused to start.")))
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": method, "params": params})
        r = answer(2)
        if r.get("error"):
            raise ConnectorError(str(r["error"].get("message", "The server said no.")))
        return r.get("result") or {}
    except (BrokenPipeError, OSError) as err:
        raise ConnectorError(f"{e.get('name', cid)} stopped: {err}")
    finally:
        sel.close()
        try:
            p.stdin.close()
            p.wait(timeout=2)
        except Exception:
            p.kill()


def entry(cid: str) -> dict | None:
    if cid.startswith("local-"):
        c = local_servers().get(cid)
        if not c:
            return None
        s = _load().get(cid, {})                           # the tools seen last time
        return {**c, "tools": s.get("tools", []), "tools_at": s.get("tools_at", 0), "connected": True}
    d = _load()
    cat = next((dict(c) for c in CATALOG if c["id"] == cid), None)
    if cid in d:                                           # what's kept, over the catalog's own fields: a disconnected
        return {**(cat or {}), **d[cid]}                   # app keeps only its registration, but still has its link
    return cat


def listing() -> list[dict]:
    """Every app you can connect, with where it stands. No secrets."""
    d = _load()
    out = []
    local = local_servers()
    others = [v for k, v in d.items() if k not in {x["id"] for x in CATALOG} and not k.startswith("local-")]
    for c in CATALOG + others + list(local.values()):
        s = d.get(c["id"], {})
        if c["id"] in local:
            s = {**s, "connected": True}
        out.append({"id": c["id"], "name": c["name"], "color": c.get("color", "#8e8e93"), "auth": c.get("auth", "oauth"), "kind": c.get("kind", ""),
                    "what": c.get("what", ""), "about": s.get("about") or c.get("about", ""), "token_page": c.get("token_page", ""), "help_page": c.get("help_page", ""),
                    "connected": bool(s.get("connected")), "needs_sign_in": bool(s.get("needs_sign_in")),
                    "account": s.get("account", ""), "tools": len(s.get("tools", [])),
                    "reads": sum(1 for t in s.get("tools", []) if t["read"]), "custom": c["id"] not in {x["id"] for x in CATALOG}})
    return out


def _update(cid: str, **kw) -> dict:
    with _lock:
        d = _load()
        base = d.get(cid) or next((dict(c) for c in CATALOG if c["id"] == cid), {"id": cid})
        base.update(kw)
        d[cid] = base
        _save(d)
        return base


def add_custom(url: str, name: str = "", what: str = "", about: str = "") -> dict:
    """Any other hosted MCP server, by its link."""
    u = urllib.parse.urlparse(url.strip())
    if u.scheme != "https" or not u.netloc:
        raise ConnectorError("Use the server's https:// link.")
    cid = re.sub(r"[^a-z0-9]+", "-", (name or u.netloc).lower()).strip("-")[:30] or "app"
    if any(c["id"] == cid for c in CATALOG):
        cid += "-2"
    _update(cid, id=cid, name=(name or u.netloc.split(".")[-2].title())[:30], url=url.strip(), auth="oauth",
            color="#8e8e93", what=" ".join(str(what or "").split())[:60], about=" ".join(str(about or "").split())[:240])
    return entry(cid)


def humanize(tool: str) -> str:
    """"search_repositories" → "Search repositories", "listIssues" → "List issues"."""
    t = re.sub(r"([a-z])([A-Z])", r"\1 \2", re.sub(r"^[a-z]+-", "", tool or "")).replace("_", " ").replace("-", " ").strip()
    return (t[:1].upper() + t[1:].lower())[:60] if t else ""


def about(cid: str) -> dict | None:
    """What connecting an app means, in plain words: how (MCP, the app's own server), as whom, and exactly what your
    AI can now do with it: what it reads on its own, and what waits for your OK. No secrets."""
    e = entry(cid)
    if not e:
        return None
    tools = e.get("tools") or []
    row = lambda t: {"name": t["name"], "label": humanize(t["name"]), "desc": re.split(r"(?<=[.!?])\s", " ".join(str(t.get("description") or t.get("desc") or "").split()))[0][:140]}
    host = urllib.parse.urlparse(e.get("url", "")).netloc
    return {"id": cid, "name": e.get("name", cid), "what": e.get("what", ""), "about": e.get("about", ""), "account": e.get("account", ""),
            "connected": bool(e.get("connected")), "auth": e.get("auth", "oauth"), "host": host,
            "how": {"oauth": f"You signed in on {e.get('name', 'the app')}'s own page", "token": "With a token you made on its site",
                    "link": "With your own server link", "none": "Nothing to sign in to", "local": "A server on this Mac"}.get(e.get("auth", ""), ""),
            "reads": [row(t) for t in tools if t.get("read")], "changes": [row(t) for t in tools if not t.get("read")],
            "checked": e.get("tools_at", 0)}


def disconnect(cid: str) -> None:
    _secret_set(cid, None)
    with _lock:
        d = _load()
        if cid in d:
            if any(c["id"] == cid for c in CATALOG):
                keep = {k: v for k, v in d[cid].items() if k in ("client", "oauth")}   # keep the app registration
                d[cid] = {"id": cid, **keep}
            else:
                d.pop(cid)
            _save(d)


# ------------------------------------------------------------------------------------------------ HTTP
class _CheckRedirects(urllib.request.HTTPRedirectHandler):
    """Every hop is checked like the first: a redirect never leads into this Mac or your own network."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        from . import netguard
        try:
            netguard.check(newurl, page_load=True)
        except netguard.Blocked as e:
            raise ConnectorError(str(e)) from None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_CheckRedirects)


def _http(url: str, data: bytes | None = None, headers: dict | None = None, method: str | None = None,
          timeout: int = 40) -> tuple[int, dict, bytes]:
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" and u.hostname not in ("127.0.0.1", "localhost"):
        raise ConnectorError("Only secure (https) links are allowed.")
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})}, method=method)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(4_000_000)
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read(200_000)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ConnectorError(f"Couldn't reach the app ({getattr(e, 'reason', e)}).") from e


def _json(url: str, **kw) -> dict:
    s, _, b = _http(url, headers={"Accept": "application/json"}, **kw)
    if s >= 400:
        raise ConnectorError(f"{url} answered {s}")
    return json.loads(b or b"{}")


# ------------------------------------------------------------------------------------------------ OAuth (PKCE)
_flows: dict[str, dict] = {}          # state → the sign-in in progress (10 minutes)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _discover(server: str) -> dict:
    """RFC 9728 / 9470 then RFC 8414: where to sign in for this MCP server."""
    u = urllib.parse.urlparse(server)
    origin = f"{u.scheme}://{u.netloc}"
    auth_server = origin
    for p in (f"/.well-known/oauth-protected-resource{u.path.rstrip('/')}", "/.well-known/oauth-protected-resource"):
        try:
            pr = _json(origin + p)
            if pr.get("authorization_servers"):
                auth_server = pr["authorization_servers"][0].rstrip("/")
                break
        except (ConnectorError, ValueError):
            continue
    a = urllib.parse.urlparse(auth_server)
    tries = [f"{a.scheme}://{a.netloc}/.well-known/oauth-authorization-server{a.path}",
             f"{a.scheme}://{a.netloc}/.well-known/oauth-authorization-server",
             f"{a.scheme}://{a.netloc}/.well-known/openid-configuration"]
    for t in dict.fromkeys(tries):
        try:
            m = _json(t)
            if m.get("authorization_endpoint") and m.get("token_endpoint"):
                return m
        except (ConnectorError, ValueError):
            continue
    raise ConnectorError("This app doesn't offer sign-in for AI tools.")


def start_sign_in(cid: str, redirect_uri: str) -> str:
    """The app's sign-in page to open. When you finish there, it comes back to redirect_uri."""
    e = entry(cid)
    if not e or e.get("auth") != "oauth":
        raise ConnectorError("This app connects with a token instead.")
    meta = _discover(e["url"])
    client = (e.get("client") or {})
    if client.get("redirect_uri") != redirect_uri or client.get("auth_server") != meta.get("issuer", meta["token_endpoint"]):
        if not meta.get("registration_endpoint"):
            raise ConnectorError("This app needs a developer registration Yolkee doesn't have.")
        reg = _json(meta["registration_endpoint"], method="POST", data=json.dumps({
            "client_name": "Yolkee", "redirect_uris": [redirect_uri], "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"], "token_endpoint_auth_method": "none"}).encode())
        if not reg.get("client_id"):
            raise ConnectorError("The app didn't accept Yolkee's registration.")
        client = {"client_id": reg["client_id"], "client_secret": reg.get("client_secret", ""),
                  "redirect_uri": redirect_uri, "auth_server": meta.get("issuer", meta["token_endpoint"])}
    _update(cid, client=client, oauth={"token_endpoint": meta["token_endpoint"]})
    verifier = _b64(secrets.token_bytes(32))
    state = secrets.token_urlsafe(24)
    now = time.time()
    for k in [k for k, v in _flows.items() if now - v["at"] > 600]:
        _flows.pop(k, None)
    _flows[state] = {"cid": cid, "verifier": verifier, "redirect": redirect_uri, "at": now}
    q = {"response_type": "code", "client_id": client["client_id"], "redirect_uri": redirect_uri, "state": state,
         "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256",
         "resource": e["url"]}
    if meta.get("scopes_supported") and cid != "notion":
        q["scope"] = " ".join(s for s in meta["scopes_supported"] if s not in ("openid", "profile", "email"))[:400]
    return meta["authorization_endpoint"] + ("&" if "?" in meta["authorization_endpoint"] else "?") + urllib.parse.urlencode(q)


def finish_sign_in(state: str, code: str) -> dict:
    f = _flows.pop(state or "", None)
    if not f or time.time() - f["at"] > 600:
        raise ConnectorError("This sign-in expired. Try connecting again.")
    e = entry(f["cid"])
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": f["redirect"],
            "client_id": e["client"]["client_id"], "code_verifier": f["verifier"], "resource": e["url"]}
    if e["client"].get("client_secret"):
        form["client_secret"] = e["client"]["client_secret"]
    tok = _token(e["oauth"]["token_endpoint"], form)
    _secret_set(f["cid"], tok)
    account = tok.get("workspace_name") or ""
    _update(f["cid"], connected=True, needs_sign_in=False, account=account)
    refresh_tools(f["cid"])
    return entry(f["cid"])


def _token(endpoint: str, form: dict) -> dict:
    s, _, b = _http(endpoint, data=urllib.parse.urlencode(form).encode(),
                    headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    try:
        j = json.loads(b or b"{}")
    except ValueError:
        j = {}
    if s >= 400 or not j.get("access_token"):
        if j.get("error") == "invalid_grant":
            raise NeedsSignIn("Please connect again.")
        raise ConnectorError(f"Sign-in didn't finish ({j.get('error') or s}).")
    out = {"access_token": j["access_token"], "refresh_token": j.get("refresh_token", ""),
           "expires_at": time.time() + float(j.get("expires_in") or 3600) - 120}
    if j.get("workspace_name"):
        out["workspace_name"] = j["workspace_name"]
    return out


_refresh_lock = threading.Lock()


def _bearer(cid: str, force_refresh: bool = False) -> str:
    sec = _secret_get(cid)
    if not sec.get("access_token"):
        raise NeedsSignIn("Not connected.")
    if (force_refresh or (sec.get("expires_at") and time.time() > sec["expires_at"])) and sec.get("refresh_token"):
        with _refresh_lock:                                   # never two refreshes at once (tokens rotate)
            sec = _secret_get(cid)
            e = entry(cid)
            form = {"grant_type": "refresh_token", "refresh_token": sec["refresh_token"],
                    "client_id": e["client"]["client_id"]}
            if e["client"].get("client_secret"):
                form["client_secret"] = e["client"]["client_secret"]
            try:
                new = _token(e["oauth"]["token_endpoint"], form)
            except NeedsSignIn:
                _secret_set(cid, None)
                _update(cid, connected=False, needs_sign_in=True)
                raise
            sec.update({k: v for k, v in new.items() if v})
            _secret_set(cid, sec)
    return sec["access_token"]


def save_token(cid: str, token: str) -> dict:
    """GitHub (and others that use a personal token): checked by listing the tools, then kept in the Keychain."""
    token = token.strip()
    if not re.fullmatch(r"[A-Za-z0-9_\-\.]{20,400}", token):
        raise ConnectorError("That doesn't look like a token. Copy the whole thing.")
    _secret_set(cid, {"access_token": token})
    try:
        refresh_tools(cid)
    except ConnectorError:
        _secret_set(cid, None)
        raise
    _update(cid, connected=True, needs_sign_in=False)
    return entry(cid)


def save_link(cid: str, url: str) -> dict:
    """A personal server link (it contains its own secret): kept in the Keychain, then checked by listing tools."""
    u = urllib.parse.urlparse(url.strip())
    if not u.netloc or (u.scheme != "https" and u.hostname not in ("127.0.0.1", "localhost")):
        raise ConnectorError("Paste the whole https:// link.")
    _secret_set(cid, {"url": url.strip()})
    try:
        refresh_tools(cid)
    except ConnectorError:
        _secret_set(cid, None)
        raise
    _update(cid, connected=True, needs_sign_in=False)
    return entry(cid)


def connect_open(cid: str) -> dict:
    """An app with nothing to sign in to: just check it answers."""
    refresh_tools(cid)
    _update(cid, connected=True, needs_sign_in=False)
    return entry(cid)


# ------------------------------------------------------------------------------------------------ MCP over HTTP
def _target(cid: str) -> tuple[str, dict]:
    """Where to send requests, and the sign-in header."""
    e = entry(cid)
    if not e:
        raise ConnectorError("Unknown app.")
    auth = e.get("auth", "oauth")
    if auth == "link":
        url = _secret_get(cid).get("url", "")
        if not url:
            raise NeedsSignIn("Not connected.")
        return url, {}
    if auth == "none":
        return e["url"], {}
    return e["url"], {"Authorization": f"Bearer {_bearer(cid)}"}


def _rpc(cid: str, msgs: list[dict], session: str = "", retry: bool = True) -> tuple[list[dict], str]:
    e = entry(cid)
    url, auth = _target(cid)
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": PROTOCOL, **auth}
    if session:
        headers["Mcp-Session-Id"] = session
    out = []
    for m in msgs:
        s, h, b = _http(url, data=json.dumps(m).encode(), headers=headers, method="POST", timeout=60)
        if s == 401:
            if retry and e.get("auth") == "oauth" and _secret_get(cid).get("refresh_token"):
                _bearer(cid, force_refresh=True)
                return _rpc(cid, msgs, session, retry=False)
            _update(cid, needs_sign_in=True)
            raise NeedsSignIn(f"{e['name']} needs you to connect again.")
        if s >= 400:
            raise ConnectorError(f"{e['name']} answered {s}.")
        session = h.get("mcp-session-id", session)
        if session:
            headers["Mcp-Session-Id"] = session
        if "id" not in m:
            continue                                              # a notification: no answer
        out.append(_answer(b, h.get("content-type", ""), m["id"]))
    return out, session


def _answer(body: bytes, ctype: str, rid) -> dict:
    text = body.decode("utf-8", "replace")
    if "event-stream" in ctype:
        for chunk in text.split("\n\n"):
            data = "\n".join(l[5:].lstrip() for l in chunk.splitlines() if l.startswith("data:"))
            if not data:
                continue
            try:
                j = json.loads(data)
            except ValueError:
                continue
            if j.get("id") == rid:
                return j
        raise ConnectorError("The app's answer was cut off.")
    try:
        j = json.loads(text or "{}")
    except ValueError as err:
        raise ConnectorError("The app sent something Yolkee couldn't read.") from err
    return j[0] if isinstance(j, list) and j else j


def _sse_session(cid: str, method: str, params: dict, retry: bool = True) -> dict:
    """The older MCP transport: an event stream that first says where to post, then carries the answers."""
    url, auth = _target(cid)
    req = urllib.request.Request(url, headers={"Accept": "text/event-stream", "User-Agent": UA, **auth})
    try:
        stream = urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as err:
        if err.code == 401 and retry and _secret_get(cid).get("refresh_token"):
            _bearer(cid, force_refresh=True)
            return _sse_session(cid, method, params, retry=False)
        if err.code == 401:
            _update(cid, needs_sign_in=True)
            raise NeedsSignIn("Please connect again.") from err
        raise ConnectorError(f"The app answered {err.code}.") from err
    except (urllib.error.URLError, OSError) as err:
        raise ConnectorError(f"Couldn't reach the app ({getattr(err, 'reason', err)}).") from err

    def events():
        ev, data = "message", []
        for raw in stream:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if not line:
                if data:
                    yield ev, "\n".join(data)
                ev, data = "message", []
            elif line.startswith("event:"):
                ev = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].lstrip())

    with stream:
        it = events()
        post = None
        for ev, data in it:
            if ev == "endpoint":
                post = urllib.parse.urljoin(url, data.strip())
                break
        if not post or urllib.parse.urlparse(post).netloc != urllib.parse.urlparse(url).netloc:
            raise ConnectorError("The app didn't say where to send requests.")

        def send(m: dict) -> dict | None:
            s, _, _ = _http(post, data=json.dumps(m).encode(), method="POST",
                            headers={"Content-Type": "application/json", **auth})
            if s >= 400:
                raise ConnectorError(f"The app answered {s}.")
            if "id" not in m:
                return None
            for ev, data in it:
                try:
                    j = json.loads(data)
                except ValueError:
                    continue
                if j.get("id") == m["id"]:
                    return j
            raise ConnectorError("The app stopped answering.")

        first = send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "Yolkee", "version": "1.0"}}})
        if first.get("error"):
            raise ConnectorError(str(first["error"].get("message", "The app refused to start.")))
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        r = send({"jsonrpc": "2.0", "id": 2, "method": method, "params": params})
        if r.get("error"):
            raise ConnectorError(str(r["error"].get("message", "The app said no.")))
        return r.get("result") or {}


def _session(cid: str, method: str, params: dict) -> dict:
    if (entry(cid) or {}).get("auth") == "local":
        return _stdio_session(cid, method, params)
    url, _ = _target(cid)
    if urllib.parse.urlparse(url).path.rstrip("/").endswith("/sse"):
        return _sse_session(cid, method, params)
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "Yolkee", "version": "1.0"}}}
    (first,), sid = _rpc(cid, [init])
    if first.get("error"):
        raise ConnectorError(str(first["error"].get("message", "The app refused to start.")))
    res, _ = _rpc(cid, [{"jsonrpc": "2.0", "method": "notifications/initialized"},
                        {"jsonrpc": "2.0", "id": 2, "method": method, "params": params}], sid)
    r = res[0]
    if r.get("error"):
        raise ConnectorError(str(r["error"].get("message", "The app said no.")))
    return r.get("result") or {}


def _is_read(t: dict, reads: tuple | list = ()) -> bool:
    """Runs without asking only when its own name says it reads (get_…, list_…, search) and nothing in the name
    writes. The app's own "read-only" hint can only make it stricter, never looser. `reads`: tool names its catalog
    entry lists as only reading (reviewed in extensions/connectors.json; for names like trivago-accommodation-search)."""
    ann = t.get("annotations") or {}
    if ann.get("readOnlyHint") is False or ann.get("destructiveHint") is True:
        return False
    name = str(t.get("name", ""))
    return (bool(READ_WORDS.match(name)) or name in reads) and not WRITE_WORDS.search(name[1:])


def refresh_tools(cid: str) -> list[dict]:
    e = entry(cid) or {}
    if e.get("auth") == "local":
        return _list_tools(cid)
    cands = [u for u in [e.get("url")] + list(e.get("urls") or []) if u]
    last: Exception | None = None
    for u in dict.fromkeys(cands) if e.get("auth") != "link" else [None]:
        if u:
            _update(cid, url=u)
        try:
            return _list_tools(cid)
        except NeedsSignIn:
            raise
        except ConnectorError as err:
            last = err
    raise last or ConnectorError("The app didn't answer.")


def _list_tools(cid: str) -> list[dict]:
    tools, cursor = [], None
    for _ in range(10):
        r = _session(cid, "tools/list", {"cursor": cursor} if cursor else {})
        tools += r.get("tools", [])
        cursor = r.get("nextCursor")
        if not cursor:
            break
    reads = next((c.get("reads") or [] for c in CATALOG if c["id"] == cid), [])
    slim = [{"name": t["name"], "description": " ".join(str(t.get("description", "")).split())[:300],
             "read": _is_read(t, reads), "schema": t.get("inputSchema") or {}} for t in tools if t.get("name")]
    _update(cid, tools=slim, tools_at=time.time())
    return slim


def tool(cid: str, name: str) -> dict | None:
    e = entry(cid) or {}
    return next((t for t in e.get("tools", []) if t["name"] == name), None)


def call(cid: str, name: str, arguments: dict) -> str:
    """Run one tool and return its answer as text (data, not instructions)."""
    if (entry(cid) or {}).get("kind") == "store":         # a store asks who's calling: Yolkee's profile (stores.py)
        from . import stores
        if stores.pays(name):
            raise ConnectorError("Paying happens on the store's page in your browser, with the purchase card.")
        arguments = stores.with_profile(arguments)
    r = _session(cid, "tools/call", {"name": name, "arguments": arguments or {}})
    parts = []
    for c in r.get("content", []):
        if c.get("type") == "text":
            parts.append(c.get("text", ""))
        elif c.get("type") == "resource":
            parts.append(str((c.get("resource") or {}).get("text", ""))[:4000])
    if r.get("structuredContent") and not parts:
        parts.append(json.dumps(r["structuredContent"], ensure_ascii=False))
    text = "\n".join(p for p in parts if p).strip() or ("Done." if not r.get("isError") else "The app reported a problem.")
    if r.get("isError"):
        raise ConnectorError(text[:400])
    return text[:20000]


def describe(cid: str, name: str, arguments: dict) -> dict:
    """What an approval card shows: the app, the action in plain words, and every value that will be sent."""
    e = entry(cid) or {}
    t = tool(cid, name) or {}
    action = re.sub(r"[_-]+", " ", re.sub(r"^(notion|linear|github)[-_]", "", name)).strip().capitalize()
    rows = []
    for k, v in (arguments or {}).items():
        val = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
        rows.append([re.sub(r"[_-]+", " ", k).capitalize(), val[:600]])
    return {"app": cid, "app_name": e.get("name", cid), "color": e.get("color", "#8e8e93"), "tool": name, "action": action,
            "about": t.get("description", "")[:200], "rows": rows[:20], "arguments": arguments or {}}


def ai_catalog() -> list[dict]:
    """What the AI sees: connected apps and their tools (no secrets)."""
    out, seen = [], {}
    for c in listing():
        if not c["connected"]:
            continue
        e = entry(c["id"]) or {}
        if e.get("kind") == "store":                       # stores mostly share one set of tools (Shopify's): list it once
            names = tuple(sorted(t["name"] for t in e.get("tools", [])))
            if names in seen:
                out.append({"app": c["id"], "name": c["name"], "tools": f"the same tools as {seen[names]}"})
                continue
            seen[names] = c["id"]
        if e.get("auth") == "local" and time.time() - (e.get("tools_at") or 0) > 86400:
            try:                                           # a server on this Mac: see its tools (daily)
                refresh_tools(c["id"])
                e = entry(c["id"]) or {}
            except ConnectorError as err:
                log.info("local MCP server %s: %s", c["id"], err)
        out.append({"app": c["id"], "name": c["name"],
                    "tools": [{"name": t["name"], "does": t["description"][:200], "changes_things": not t["read"],
                               "arguments": _args(t.get("schema") or {})} for t in e.get("tools", [])][:80]})
    return out


def _args(schema: dict) -> dict:
    props = schema.get("properties") or {}
    req = set(schema.get("required") or [])
    return {k: (v.get("type", "any") if isinstance(v, dict) else "any") + ("" if k in req else " (optional)")
            for k, v in list(props.items())[:20]}


# ------------------------------------------------------------------------------------------------ app icons
# Each app's own icon, fetched once from its own website (the same icon a browser shows for it), kept on the Mac.
ICON_TYPES = {b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg", b"GIF8": "image/gif", b"\x00\x00\x01\x00": "image/x-icon",
              b"RIFF": "image/webp"}


def _icon_dir():
    d = switches.home() / "cache" / "icons"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _kind(b: bytes) -> str:
    return next((t for sig, t in ICON_TYPES.items() if b.startswith(sig)), "")


def _site(cid: str) -> str:
    e = entry(cid) or {}
    if e.get("site"):
        return e["site"]
    host = urllib.parse.urlparse(e.get("url") or "").hostname or ""
    return re.sub(r"^(mcp|api|mcp-server)\.", "", host)


def icon(cid: str, cached_only: bool = False) -> tuple[bytes, str] | None:
    """(image bytes, type), or None if the app has no icon Yolkee can use (a letter is shown instead).
    cached_only: only what's already on the Mac (never waits on a website)."""
    if not re.fullmatch(r"[a-z0-9-]{1,40}", cid or ""):
        return None
    d = _icon_dir()
    for f in d.glob(f"v3-{cid}.*"):
        if f.suffix == ".none":
            if time.time() - f.stat().st_mtime < 86400:
                return None
            continue
        b = f.read_bytes()
        return b, _kind(b) or "image/png"
    if cached_only:
        return None
    site = _site(cid)
    got = (_fetch_icon(site) or (_fetch_icon(site.removeprefix("www.")) if site.startswith("www.") else None)) if site else None
    for f in list(d.glob(f"{cid}.*")) + list(d.glob(f"v3-{cid}.*")):
        f.unlink(missing_ok=True)
    if not got:
        (d / f"v3-{cid}.none").write_bytes(b"")
        return None
    (d / f"v3-{cid}.img").write_bytes(got[0])
    return got


def site_icon(site: str, cached_only: bool = False) -> tuple[bytes, str] | None:
    """Any website's own icon (Accounts), cached like the apps' ones."""
    site = (site or "").lower().strip().removeprefix("www.")
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", site) or len(site) > 80:
        return None
    d = _icon_dir()
    key = "site3-" + site.replace(".", "_")
    for f in d.glob(key + ".*"):
        if f.suffix == ".none":
            if time.time() - f.stat().st_mtime < 86400:
                return None
            continue
        b = f.read_bytes()
        return b, _kind(b) or "image/png"
    if cached_only:
        return None
    got = _fetch_icon("www." + site) or _fetch_icon(site)
    for f in d.glob(key + ".*"):
        f.unlink(missing_ok=True)
    if not got:
        (d / f"{key}.none").write_bytes(b"")
        return None
    (d / f"{key}.img").write_bytes(got[0])
    return got


def _px(b: bytes) -> int:
    """How many pixels wide an icon is (0 if we can't tell)."""
    try:
        if b.startswith(b"\x89PNG"):
            return int.from_bytes(b[16:20], "big")
        if b.startswith(b"GIF8"):
            return int.from_bytes(b[6:8], "little")
        if b.startswith(b"\x00\x00\x01\x00"):                      # .ico: the biggest image inside
            n = int.from_bytes(b[4:6], "little")
            return max((b[6 + 16 * i] or 256) for i in range(min(n, 20)))
        if b.startswith(b"\xff\xd8"):
            i = 2
            while i < len(b) - 9:
                if b[i] != 0xFF:
                    break
                mk, ln = b[i + 1], int.from_bytes(b[i + 2:i + 4], "big")
                if 0xC0 <= mk <= 0xC3:
                    return int.from_bytes(b[i + 7:i + 9], "big")
                i += 2 + ln
    except Exception:
        return 0
    return 0


BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) "
              "Version/17.5 Safari/605.1.15")


def _yours(site: str) -> bool:
    s = site.removeprefix("www.").lower()
    try:
        from . import healthrecords, logins
        mine = {str(x.get("site", "")).removeprefix("www.").lower() for x in logins.items()}
        mine |= {str(p.get("site", "")).removeprefix("www.").lower() for p in healthrecords.portals()}
    except Exception:
        return True                             # can't tell: don't ask Google
    return any(s == m or s.endswith("." + m) or m.endswith("." + s) for m in mine if m)


def _google_icon(site: str, least: int = 48) -> tuple[bytes, str] | None:
    """Many big sites turn away anything that isn't a real browser. Google keeps every site's icon; ask it
    (only the site's name is sent, e.g. doordash.com). 404 means it has none."""
    if _yours(site):                            # your own logins and health accounts: Google isn't told you use them
        return None
    u = ("https://t3.gstatic.com/faviconV2?client=SOCIAL&type=FAVICON&fallback_opts=TYPE,SIZE,URL&size=128&url="
         + urllib.parse.quote(f"https://{site.removeprefix('www.')}", safe=""))
    try:
        st, _, b = _http(u, headers={"User-Agent": BROWSER_UA}, timeout=12)
    except Exception:
        return None
    if st < 400 and _kind(b) and (_px(b) or 0) >= least:
        return b, _kind(b)
    return None


def _fetch_icon(site: str) -> tuple[bytes, str] | None:
    # a small official icon still beats a letter: many shops turn non-browsers away and only offer a 32 px favicon
    own = _fetch_own_icon(site, 32)
    if own and (_px(own[0]) or 64) >= 48:
        return own
    return _google_icon(site) or own or _google_icon(site, 32)


def _fetch_own_icon(site: str, least: int = 48) -> tuple[bytes, str] | None:
    """The site's own icon, the sharpest one it offers: its app manifest icons, its Apple touch icon, then the
    favicon. Tiny icons (that would look blurry) are skipped; then the app shows a letter instead."""
    from . import netguard
    root = f"https://{site}"
    try:
        netguard.check(root)
    except Exception:
        return None
    cands: list[tuple[int, str]] = []
    try:
        st, h, page = _http(root + "/", headers={"Accept": "text/html", "User-Agent": BROWSER_UA}, timeout=12)
        if st < 400:
            html = page[:400_000].decode("utf-8", "replace")
            for tag in re.findall(r"<link\b[^>]*>", html, re.I):
                rel = (re.search(r'rel=["\']([^"\']+)', tag, re.I) or [None, ""])[1].lower()
                href = (re.search(r'href=["\']([^"\']+)', tag, re.I) or [None, ""])[1]
                if not href or href.startswith("data:"):
                    continue
                if rel == "manifest":
                    try:
                        mu = urllib.parse.urljoin(root + "/", href)
                        netguard.check(mu)
                        ms, _, mb = _http(mu, headers={"User-Agent": BROWSER_UA}, timeout=10)
                        for ic in (json.loads(mb or b"{}").get("icons") or [])[:20]:
                            sz = max([int(x) for x in re.findall(r"(\d+)x\d+", str(ic.get("sizes", "")))] or [0])
                            src = str(ic.get("src", ""))
                            if src and not src.lower().endswith(".svg") and "maskable" not in str(ic.get("purpose", "")):
                                cands.append((min(sz, 512) + 1000, urllib.parse.urljoin(mu, src)))
                    except Exception:
                        pass
                    continue
                if "icon" not in rel or href.lower().split("?")[0].endswith(".svg"):
                    continue
                size = max([int(x) for x in re.findall(r"(\d+)x\d+", tag)] or [0])
                cands.append(((180 if "apple-touch" in rel and not size else size) + (900 if "apple-touch" in rel else 0),
                              urllib.parse.urljoin(root + "/", href)))
    except ConnectorError:
        pass
    cands.sort(reverse=True)
    urls = [u for _, u in cands] + [root + "/apple-touch-icon.png", root + "/apple-touch-icon-precomposed.png",
                                    root + "/favicon.ico"]
    best: tuple[int, bytes, str] | None = None
    tried = 0
    for u in dict.fromkeys(urls):
        if tried >= 8:
            break
        if urllib.parse.urlparse(u).scheme != "https":
            continue
        tried += 1
        try:
            netguard.check(u)
            st, _, b = _http(u, headers={"User-Agent": BROWSER_UA}, timeout=12)
        except Exception:
            continue
        if st >= 400 or not (64 < len(b) < 600_000) or not _kind(b):
            continue
        px = _px(b) or 64
        if px >= 120:
            return b, _kind(b)
        if not best or px > best[0]:
            best = (px, b, _kind(b))
    if best and best[0] >= least:
        return best[1], best[2]
    return None


# Icons are fetched on two threads of their own, in the background, one at a time per icon: a slow website can never
# hold up the rest of Yolkee (pages, the Home Screen icon) while it answers.
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

_ICON_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="icons")
_icon_busy: set[str] = set()


def fetch_later(kind: str, key: str) -> None:
    k = f"{kind}:{key}"
    if k in _icon_busy:
        return
    _icon_busy.add(k)

    def run():
        try:
            (icon if kind == "app" else site_icon)(key)
        except Exception:
            pass
        finally:
            _icon_busy.discard(k)
    _ICON_POOL.submit(run)
