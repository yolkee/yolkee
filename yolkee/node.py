"""A Yolkee node: run this on another computer (macOS, Linux or Windows) so your Yolkee can use it.

    python -m yolkee.node join https://<your-mac>.<tailnet>.ts.net CODE [--share FOLDER ...] [--allow-run] [--allow-screen]
    python -m yolkee.node run                  stay connected (start it at login to keep it on)
    python -m yolkee.node show                 what this computer allows
    python -m yolkee.node screen on|off        a Mac: allow your devices to see and control this screen (or stop)

Needs Python 3.10+ and aiohttp (`pip install aiohttp`). Only this file is needed on the node.

This computer decides what it allows, in ~/.yolkee-node/config.json, whatever the gateway asks:
- `shares`: folders the AI may list and read (none until you add one). Paths outside them, and links that lead out of
  them, are refused.
- `allow_run`: whether commands may run here (false unless you joined with --allow-run). Each one is also an
  approval card on your phone first, and every request is written to ~/.yolkee-node/activity.log.
- `sandbox` (join with --sandbox, needs Docker): every command runs in a fresh throwaway container instead, with no
  network, nothing of this computer but its own workspace folder (~/.yolkee-node/workspace, which is also the one
  shared folder), not as root, read-only apart from that folder, and stopped after a minute. Good for letting the AI
  write and run scripts without reaching anything else. The image is packaging/sandbox/Dockerfile (or any you name).
- `screen` (a Mac only, with Yolkee installed; `screen on` or join with --allow-screen; off unless you say): your own
  signed-in devices may see this screen and control it, like your main Mac. Each start is your tap on that device,
  confirmed with Face ID; this Mac shows a banner with a Stop button while it lasts, and it ends after 10 minutes
  without a touch. Checked again here on every frame and input, so `screen off` stops it at once.
  The AI can't ask for it: only the Show Screen button can.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import platform
import shlex
import socket
import subprocess
import sys
import time
from pathlib import Path

VERSION = "0.3.0"
HOME = Path(os.environ.get("YOLKEE_NODE_HOME") or Path.home() / ".yolkee-node")
MAX_READ = 200_000
MAX_LIST = 500
RUN_TIMEOUT = 300
SANDBOX_TIMEOUT = 60
SANDBOX_IMAGE = "yolkee-sandbox:1"


def workspace() -> Path:
    return HOME / "workspace"


def sandbox_cmd(c: dict, cmd: str) -> list[str]:
    """The command inside a throwaway container: no network, only the workspace, not root, limited, gone after."""
    return [c.get("docker", "docker"), "run", "--rm", "--network", "none", "--read-only", "--tmpfs", "/tmp:rw,size=64m",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "1000:1000",
            "--memory", "1g", "--cpus", "1", "--pids-limit", "256",
            "-v", f"{workspace()}:/workspace", "-w", "/workspace", c.get("image") or SANDBOX_IMAGE, "sh", "-lc", cmd]


def config_file() -> Path:
    return HOME / "config.json"


def load() -> dict:
    try:
        return json.loads(config_file().read_text())
    except (OSError, ValueError):
        return {}


def save(c: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    try:
        HOME.chmod(0o700)
    except OSError:
        pass
    config_file().write_text(json.dumps(c, indent=1))
    try:
        config_file().chmod(0o600)
    except OSError:
        pass


def note(line: str) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    with open(HOME / "activity.log", "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line.replace("\n", " ")[:500] + "\n")


def screen_allowed(c: dict) -> bool:
    """This Mac allows screen and control: in the config it started with AND (if there's a file) the file right now,
    so turning it off here takes effect at once, even while connected."""
    if sys.platform != "darwin" or not c.get("screen"):
        return False
    return not config_file().exists() or bool(load().get("screen"))


def caps(c: dict) -> list[str]:
    return ["info"] + (["fs.list", "fs.read"] if c.get("shares") else []) + (["run"] if c.get("allow_run") else []) \
        + (["sandbox"] if c.get("sandbox") else []) + (["screen"] if screen_allowed(c) else [])


def hello(c: dict) -> dict:
    return {"hello": True, "key": c.get("key", ""), "version": VERSION, "os": f"{platform.system()} {platform.release()}",
            "host": socket.gethostname(), "caps": caps(c), "shares": c.get("shares", [])}


# ---------------------------------------------------------------------------------------------- what it does
def _inside(c: dict, path: str) -> Path:
    """A real path inside one of the shared folders (after following links), or PermissionError."""
    shares = [Path(s).expanduser().resolve() for s in c.get("shares", [])]
    if not shares:
        raise PermissionError("This computer shares no folders.")
    p = Path(os.path.expanduser(str(path or ""))) if path else shares[0]
    if not p.is_absolute():
        p = shares[0] / p
    p = p.resolve()
    if not any(p == s or s in p.parents for s in shares):
        raise PermissionError("That's outside the folders this computer shares: " + ", ".join(map(str, shares)))
    return p


def _remote():
    try:
        from yolkee import remote
        return remote
    except ImportError:
        raise PermissionError("Screen and control needs Yolkee installed on this Mac.")


def _screen(c: dict, op: str, args: dict) -> str:
    """Your device sees and controls this Mac (after your confirmed tap on it), with this Mac's own banner and limit."""
    remote = _remote()
    if op == "screen.start":
        if not remote.trusted():
            remote.ask()
            raise PermissionError("On this Mac, allow the app running yolkee.node (Terminal or Python) in System "
                                  "Settings → Privacy & Security → Accessibility, then try again.")
        from yolkee import screen
        if not screen.allowed():
            screen.ask()
            raise PermissionError("On this Mac, allow the app running yolkee.node in System Settings → Privacy & "
                                  "Security → Screen Recording, then try again.")
        remote.control.start("gateway", " ".join(str(args.get("device") or "Your device").split())[:60])
        return "ok"
    if op == "screen.end":
        remote.control.end("by your device")
        return "ok"
    if not remote.control.active():
        raise PermissionError("Control ended on this Mac.")
    if op == "screen.frame":
        return base64.b64encode(remote.frame(0.45)).decode()
    if op == "screen.input":
        for ev in (args.get("events") or [])[:20]:
            remote.handle(ev)
        remote.control.touch()
        return "ok"
    raise ValueError(f"Unknown action {op}.")


def do(c: dict, op: str, args: dict) -> str:
    need = "screen" if op.startswith("screen.") else op
    if need not in caps(c):
        if need == "screen" and "yolkee.remote" in sys.modules:      # turned off here while on: it ends now
            sys.modules["yolkee.remote"].control.end("not allowed here any more")
        raise PermissionError(f"This computer doesn't allow {need}.")
    if need == "screen":
        return _screen(c, op, args)
    if op == "info":
        return json.dumps({"os": f"{platform.system()} {platform.release()}", "machine": platform.machine(),
                           "host": socket.gethostname(), "python": platform.python_version(), "shares": c.get("shares", []),
                           "allows": caps(c)})
    if op == "fs.list":
        p = _inside(c, args.get("path", ""))
        if not p.is_dir():
            raise FileNotFoundError(f"{p} isn't a folder.")
        rows = []
        for e in sorted(p.iterdir(), key=lambda x: x.name.lower())[:MAX_LIST]:
            try:
                st = e.stat()
                rows.append(("/" if e.is_dir() else "") + e.name + ("" if e.is_dir() else f"  ({st.st_size} bytes)"))
            except OSError:
                continue
        return f"{p}\n" + "\n".join(rows)
    if op == "fs.read":
        p = _inside(c, args.get("path", ""))
        if not p.is_file():
            raise FileNotFoundError(f"{p} isn't a file.")
        with p.open("rb") as f:
            data = f.read(MAX_READ)
        if b"\x00" in data[:4096]:
            return f"{p} is a binary file ({p.stat().st_size} bytes); it can't be shown as text."
        return data.decode("utf-8", errors="replace")
    if op == "run":
        cmd = str(args.get("command", "")).strip()
        if not cmd:
            raise ValueError("No command.")
        if c.get("sandbox"):
            workspace().mkdir(parents=True, exist_ok=True)
            try:
                r = subprocess.run(sandbox_cmd(c, cmd), capture_output=True, text=True, timeout=SANDBOX_TIMEOUT + 15)
            except subprocess.TimeoutExpired:
                return f"stopped after {SANDBOX_TIMEOUT} seconds (the sandbox's limit)"
            out = (r.stdout or "")[-60_000:] + (("\n[stderr]\n" + r.stderr[-20_000:]) if r.stderr else "")
            return f"exit {r.returncode} (in the sandbox)\n{out}".strip()
        folder = args.get("folder") or ""
        cwd = _inside(c, folder) if folder and c.get("shares") else (Path(os.path.expanduser(folder)) if folder else Path.home())
        argv = cmd if os.name == "nt" else shlex.split(cmd)
        r = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, timeout=RUN_TIMEOUT,
                           shell=os.name == "nt")
        out = (r.stdout or "")[-60_000:] + (("\n[stderr]\n" + r.stderr[-20_000:]) if r.stderr else "")
        return f"exit {r.returncode}\n{out}".strip()
    raise ValueError(f"Unknown action {op}.")


# ---------------------------------------------------------------------------------------------- link
async def join(url: str, code: str, shares: list[str], allow_run: bool, sandbox: bool = False, image: str = "",
               allow_screen: bool = False) -> dict:
    import aiohttp
    url = url.rstrip("/")
    if not url.startswith("https://") and not url.startswith("http://127.0.0.1") and not url.startswith("http://localhost"):
        raise SystemExit("Use your Yolkee's https:// address (Tailscale gives it one).")
    info = {"os": f"{platform.system()} {platform.release()}", "host": socket.gethostname()}
    async with aiohttp.ClientSession() as s:
        async with s.post(url + "/node/join", json={"code": code, **info}) as r:
            j = await r.json(content_type=None)
            if r.status != 200:
                raise SystemExit(j.get("error", f"Couldn't join ({r.status})."))
    if sandbox:                                         # the sandbox's own folder is the one thing shared
        workspace().mkdir(parents=True, exist_ok=True)
        shares, allow_run = [str(workspace())], True
    c = {"gateway": url, "id": j["id"], "name": j["name"], "key": j["key"],
         "shares": [str(Path(x).expanduser().resolve()) for x in shares], "allow_run": bool(allow_run),
         "sandbox": bool(sandbox), "screen": bool(allow_screen) and sys.platform == "darwin",
         **({"image": image} if image else {})}
    save(c)
    note(f"joined {url} as {j['name']}")
    return c


async def serve_once(c: dict, stop: asyncio.Event | None = None) -> None:
    """One connection: say hello, then answer requests until it drops."""
    import aiohttp
    ws_url = c["gateway"].replace("https://", "wss://").replace("http://", "ws://") + "/node/link"
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(ws_url, heartbeat=30, max_msg_size=16 * 1024 * 1024) as ws:
            await ws.send_str(json.dumps(hello(c)))
            first = await ws.receive(timeout=15)
            w = json.loads(first.data) if first.type == aiohttp.WSMsgType.TEXT else {}
            if not w.get("welcome"):
                raise PermissionError(w.get("error") or "The gateway didn't accept this computer.")
            async for msg in ws:
                if stop is not None and stop.is_set():
                    break
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                m = json.loads(msg.data)
                op, args = str(m.get("op", "")), m.get("args") or {}
                if op not in ("screen.frame", "screen.input"):    # what's typed on this screen isn't written down
                    note(f"{op} {json.dumps(args)[:300]}")
                try:
                    out = {"id": m.get("id"), "result": await asyncio.to_thread(do, c, op, args)}
                except Exception as e:
                    out = {"id": m.get("id"), "error": f"{type(e).__name__}: {e}"[:500]}
                    note(f"  refused or failed: {out['error']}")
                await ws.send_str(json.dumps(out))


async def run_forever(c: dict) -> None:
    wait = 2
    while True:
        try:
            print(f"Connecting to {c['gateway']} as {c.get('name')}…", flush=True)
            await serve_once(c)
            wait = 2
        except PermissionError as e:
            raise SystemExit(str(e))
        except Exception as e:
            print(f"Disconnected ({e}). Trying again in {wait}s.", flush=True)
        await asyncio.sleep(wait)
        wait = min(wait * 2, 60)


def main(argv: list[str]) -> int:
    args = argv[1:]
    if len(args) >= 3 and args[0] == "join":
        shares = [args[i + 1] for i, a in enumerate(args) if a == "--share" and i + 1 < len(args)]
        image = next((args[i + 1] for i, a in enumerate(args) if a == "--image" and i + 1 < len(args)), "")
        c = asyncio.run(join(args[1], args[2], shares, "--allow-run" in args, "--sandbox" in args, image,
                             "--allow-screen" in args))
        how = ("in a sandbox: no network, only " + str(workspace())) if c.get("sandbox") else \
            ("allowed (each one asks on your phone)" if c["allow_run"] else "off")
        print(f"Joined as {c['name']}. Shares: {', '.join(c['shares']) or 'none'}. Commands: {how}. "
              f"Screen and control: {'on' if c.get('screen') else 'off'}.\n"
              "Now run: python -m yolkee.node run")
        return 0
    if args == ["run"]:
        c = load()
        if not c.get("key"):
            print("Join first: python -m yolkee.node join URL CODE")
            return 2
        try:
            asyncio.run(run_forever(c))
        except KeyboardInterrupt:
            pass
        return 0
    if len(args) == 2 and args[0] == "screen" and args[1] in ("on", "off"):
        c = load()
        if not c.get("key"):
            print("Join first: python -m yolkee.node join URL CODE")
            return 2
        if args[1] == "on" and sys.platform != "darwin":
            print("Screen and control is for a Mac.")
            return 2
        c["screen"] = args[1] == "on"
        save(c)
        note(f"screen and control turned {args[1]}")
        print("Screen and control: on. Your devices show Show Screen for this Mac; each start asks you first.\n"
              "Restart `python -m yolkee.node run` if it's running." if c["screen"] else
              "Screen and control: off (at once, even while connected).")
        return 0
    if args == ["show"]:
        c = load()
        print(json.dumps({k: v for k, v in c.items() if k != "key"}, indent=1) if c else "Not joined yet.")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
