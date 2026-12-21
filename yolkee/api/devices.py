"""Signed-in devices, Face ID, screen view and controlling the Mac (from any of your signed-in devices). Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    COOKIE, LOCK_IDLE, SESSION_MAX_AGE, asyncio, device_name, json, log, secrets, subprocess,
    switches, time, web,
)


class DeviceRoutes:
    # ------------------------------------------------------------------ devices
    def mac_name(self) -> str:
        if not self._mac_name:
            import subprocess
            try:
                self._mac_name = subprocess.run(["scutil", "--get", "ComputerName"], capture_output=True, text=True,
                                                timeout=3).stdout.strip()
            except Exception:
                pass
            self._mac_name = self._mac_name or "Your Mac"
        return self._mac_name

    async def macs_view(self, request: web.Request) -> web.Response:
        """This Mac's part (main, window, new), the main Mac if it's a window, and your other Macs with Yolkee."""
        from .. import macs
        force = request.query.get("fresh") == "1"                 # "Check again" after installing or signing in to Tailscale
        return web.json_response({**await asyncio.to_thread(macs.view, self.core.db, force), "here": self.on_mac(request)})

    async def tailscale_lock_view(self, request: web.Request) -> web.Response:
        """Whether only your own Tailscale account may open Yolkee, and which account that is."""
        from .. import macs, switches
        login = await asyncio.to_thread(macs.self_login)
        return web.json_response({"on": bool(switches.get("tailscale_lock")), "login": login, "available": bool(login),
                                  "env": bool(self.cfg.tailscale_login), "here": self.on_mac(request)})

    async def tailscale_lock_set(self, request: web.Request) -> web.Response:
        """Only on this Mac itself: a phone or another computer can't change who may reach the main Mac."""
        from .. import macs, switches
        if not self.on_mac(request):
            return web.json_response({"error": "Change this on the Mac itself."}, status=403)
        on = bool((await request.json()).get("on"))
        if on and not await asyncio.to_thread(macs.self_login):
            return web.json_response({"error": "Sign in to Tailscale on this Mac first."}, status=400)
        switches.put("tailscale_lock", on)
        self._ts_login_at = 0.0                                    # the next request sees the new rule
        return await self.tailscale_lock_view(request)

    async def macs_window(self, request: web.Request) -> web.Response:
        """On this Mac only, before it's set up: open the main Mac's Yolkee from now on."""
        from .. import macs
        if not self.on_mac(request):
            return web.json_response({"error": "Choose this on the Mac itself."}, status=403)
        if macs.role(self.core.db) == "main":
            return web.json_response({"error": "This Mac is already set up as your main Mac."}, status=409)
        body = await request.json()
        found = await asyncio.to_thread(macs.find, True)
        m = next((x for x in found if x["url"] == body.get("url") and x["role"] == "main"), None)
        if not m:
            return web.json_response({"error": "That Mac isn't reachable right now. Is it on, with Tailscale?"}, status=404)
        d = macs.become_window(m["url"], m["mac"] if m["mac"] != "Mac" else m["name"])
        return web.json_response({"ok": True, "main": {"url": d["main_url"], "name": d["main_name"], "online": True}})

    async def macs_own(self, request: web.Request) -> web.Response:
        """On this Mac only: stop being a window, to set this Mac up as its own."""
        from .. import macs
        if not self.on_mac(request):
            return web.json_response({"error": "Choose this on the Mac itself."}, status=403)
        macs.stop_window()
        return web.json_response({"ok": True})

    async def devices(self, request: web.Request) -> web.Response:
        from hashlib import sha256
        mine = sha256(request.cookies.get(COOKIE, "").encode()).hexdigest()
        out = []
        for r in self.core.db.list_sessions():
            if time.time() - r["created_at"] > SESSION_MAX_AGE:
                continue
            out.append({"id": r["token_hash"][:16], "name": r["name"] or device_name(r["user_agent"] or ""),
                        "last_seen": r["last_seen"], "created_at": r["created_at"],
                        "current": r["token_hash"] == mine, "faceid": bool(r["passkey"])})
        push = len(self.push.devices()) if self.push else 0
        return web.json_response({"devices": out, "mac": self.mac_name(), "here": self.on_mac(request),
                                  "notifications": push})

    async def drop_device(self, request: web.Request) -> web.Response:
        body = await request.json() if request.can_read_body else {}
        err = await self._face_check(request, body)              # removing a device needs Face ID once it's on
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        n = self.core.db.drop_session_hash(request.match_info["did"])
        return web.json_response({"ok": bool(n)})

    # ------------------------------------------------------------------ Face ID (passkeys)
    def _rp(self, request: web.Request) -> tuple[str, set[str]]:
        host = request.host
        rp_id = host.split(":")[0]
        origins = {f"https://{host}"}
        if rp_id in ("localhost", "127.0.0.1"):
            origins.add(f"http://{host}")
        return rp_id, origins

    def _take_challenge(self, request: web.Request) -> str:
        tok = request.cookies.get(COOKIE, "")
        ch, exp = self.challenges.pop(tok, ("", 0))
        if not ch or exp < time.time():
            raise ValueError("That took too long. Try again.")
        return ch

    async def passkey_challenge(self, request: web.Request) -> web.Response:
        tok = request.cookies.get(COOKIE, "")
        ch = secrets.token_urlsafe(32)
        self.challenges[tok] = (ch, time.time() + 120)
        row = self.core.db.session(tok)
        cred = json.loads(row["passkey"]) if row and row["passkey"] else None
        rp_id, _ = self._rp(request)
        from hashlib import sha256
        return web.json_response({"challenge": ch, "rp_id": rp_id, "user_id": sha256(tok.encode()).hexdigest()[:16],
                                  "cred_id": cred["id"] if cred else None})

    async def passkey_register(self, request: web.Request) -> web.Response:
        from .. import webauthn
        body = await request.json()
        if any(r["passkey"] for r in self.core.db.list_sessions()):
            row = self.core.db.session(request.cookies.get(COOKIE, ""))
            if not (row and row["passkey"]):               # adding Face ID elsewhere needs the existing Face ID device
                return web.json_response({"error": "Face ID is already on another device. Turn it off there first."},
                                         status=403)
        rp_id, origins = self._rp(request)
        try:
            cred = webauthn.verify_registration(str(body.get("clientDataJSON", "")), str(body.get("attestationObject", "")),
                                                self._take_challenge(request), rp_id, origins)
        except ValueError as e:
            return web.json_response({"error": f"Couldn't turn on Face ID: {e}"}, status=400)
        tok = request.cookies.get(COOKIE, "")
        self.core.db.update_session(tok, passkey=json.dumps(cred), unlocked_until=time.time() + LOCK_IDLE)
        return web.json_response({"ok": True})

    async def passkey_unlock(self, request: web.Request) -> web.Response:
        from .. import webauthn
        body = await request.json()
        tok = request.cookies.get(COOKIE, "")
        row = self.core.db.session(tok)
        if not row or not row["passkey"]:
            return web.json_response({"ok": True})
        cred = json.loads(row["passkey"])
        rp_id, origins = self._rp(request)
        try:
            count = webauthn.verify_assertion(cred, str(body.get("id", "")), str(body.get("clientDataJSON", "")),
                                              str(body.get("authenticatorData", "")), str(body.get("signature", "")),
                                              self._take_challenge(request), rp_id, origins)
        except ValueError as e:
            return web.json_response({"error": f"Couldn't unlock: {e}"}, status=400)
        cred.update(count=count, face_at=time.time())          # a send right after needs no second Face ID
        self.core.db.update_session(tok, passkey=json.dumps(cred), unlocked_until=time.time() + LOCK_IDLE)
        return web.json_response({"ok": True})

    # one Face ID in the iPhone app: after a passkey unlock, the app keeps a key behind Face ID (iOS Keychain); next
    # time it sends that key instead of a passkey sheet. Only its hash is kept here, tied to this sign-in.
    async def passkey_facekey(self, request: web.Request) -> web.Response:
        import hashlib
        import secrets as _s
        tok = request.cookies.get(COOKIE, "")
        row = self.core.db.session(tok)
        if not row or not row["passkey"]:
            return web.json_response({"error": "Face ID isn't on for this device."}, status=400)
        cred = json.loads(row["passkey"])
        key = _s.token_urlsafe(32)
        cred.update(face=hashlib.sha256(key.encode()).hexdigest(), face_misses=0)
        self.core.db.update_session(tok, passkey=json.dumps(cred))
        return web.json_response({"secret": key})

    async def passkey_faceunlock(self, request: web.Request) -> web.Response:
        import hashlib
        import hmac
        body = await request.json()
        tok = request.cookies.get(COOKIE, "")
        row = self.core.db.session(tok)
        if not row or not row["passkey"]:
            return web.json_response({"ok": True})
        cred = json.loads(row["passkey"])
        want = cred.get("face") or ""
        got = hashlib.sha256(str(body.get("secret", "")).encode()).hexdigest()
        if not want or not hmac.compare_digest(want, got):
            cred["face_misses"] = cred.get("face_misses", 0) + 1
            if cred["face_misses"] >= 5:                        # guessing: the key is dropped, a passkey is needed again
                cred.pop("face", None)
            self.core.db.update_session(tok, passkey=json.dumps(cred))
            return web.json_response({"error": "Use your passkey this time."}, status=403)
        cred.update(face_misses=0, face_at=time.time())
        self.core.db.update_session(tok, passkey=json.dumps(cred), unlocked_until=time.time() + LOCK_IDLE)
        return web.json_response({"ok": True})

    async def passkey_remove(self, request: web.Request) -> web.Response:
        body = await request.json() if request.can_read_body else {}
        err = await self._face_check(request, body)              # turning Face ID off needs Face ID
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        self.core.db.update_session(request.cookies.get(COOKIE, ""), passkey=None, unlocked_until=None)
        return web.json_response({"ok": True})


    # ------------------------------------------------------------------ screen view
    async def mac_status(self, request: web.Request) -> web.Response:
        """What the phone shows above the screen: lid, screen, lock, power, last used, and why it might be black."""
        from .. import macstate, remote, screen

        def build():
            st = macstate.read()
            on = bool(switches.get("screen")) and screen.allowed()
            return {**st, "name": self.mac_name(), "screen_view": on, "keep_awake": bool(switches.get("keep_awake")),
                    "issues": macstate.diagnose(st, on, remote.trusted())}
        return web.json_response(await self._swr("macstatus", build, 8))

    async def screen_shot(self, request: web.Request) -> web.Response:
        from .. import screen
        if not switches.get("screen"):
            return web.json_response({"error": "Screen View is off."}, status=403)
        from .. import remote
        fast = remote.control.active(request.cookies.get(COOKIE, ""))
        if await asyncio.to_thread(screen.wake):         # the display was asleep: give it a moment to light up
            await asyncio.sleep(1.2)
        try:
            data = await asyncio.to_thread(remote.frame) if fast else await asyncio.to_thread(screen.capture)
        except Exception as e:
            if fast:
                try:
                    data = await asyncio.to_thread(screen.capture)
                except Exception as e2:
                    return web.json_response({"error": str(e2) or "Couldn't capture the screen."}, status=500)
            else:
                return web.json_response({"error": str(e) or "Couldn't capture the screen."}, status=500)
        try:
            if await asyncio.to_thread(screen.is_dark, data):        # still black after waking: say why
                lid = await asyncio.to_thread(screen.lid_closed)
                return web.json_response({"error": "Lid closed" if lid else "Screen off", "dark": True, "lid": lid}, status=409)
        except Exception:
            pass
        return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------ control the Mac from your phone
    async def control_state(self, request: web.Request) -> web.Response:
        from .. import remote
        me = request.cookies.get(COOKIE, "")
        return web.json_response({"active": remote.control.active(me), "busy": remote.control.active() and not remote.control.active(me),
                                  "left": remote.control.remaining()})

    def _device_label(self, request: web.Request) -> str:
        """Who is controlling, as the controlled Mac's banner says it: "Your iPhone", "Your MacBook Air"…"""
        ua = request.headers.get("User-Agent", "")
        if "iPad" in ua:
            return "Your iPad"
        if "iPhone" in ua:
            return "Your iPhone"
        row = self.core.db.session(request.cookies.get(COOKIE, ""))
        name = str((row["name"] if row else "") or "").replace(" · window", "").strip()
        if name and not name.startswith(("Mac · ", "Browser")):
            return f"Your {name}"[:60]
        return "Your other Mac" if "Macintosh" in ua else "Your PC" if "Windows" in ua else "Your browser"

    async def _control_gate(self, request: web.Request, b: dict, target: str, target_name: str) -> web.Response | None:
        """Every start of control is a tap by you, confirmed: Face ID on the iPhone that has it (or Touch ID on the
        main Mac). A device without Face ID (a Mac window, a browser elsewhere) asks, and that iPhone allows it with
        Face ID; then only the asking device may start, once, within two minutes. None means go ahead."""
        from .. import remote
        tok = request.cookies.get(COOKIE, "")
        if b.get("ask"):
            st = remote.take_ask(str(b["ask"]), tok, target)
            if st == "ok":
                return None
            if st == "waiting":
                return web.json_response({"waiting": True, "ask": str(b["ask"])}, status=202)
            return web.json_response({"error": "Not allowed on your iPhone."}, status=403)
        row = self.core.db.session(tok)
        if not self.on_mac(request) and not (row and row["passkey"]) and any(r["passkey"] for r in self.core.db.list_sessions()):
            device = self._device_label(request)
            again = any(a["by"] == tok and a["until"] - remote.ASK_TTL > time.time() - 20 for a in remote.ASKS.values())
            aid = remote.ask_for(tok, target, device, target_name)
            if again:                                          # tapped twice: one notification is enough
                return web.json_response({"waiting": True, "ask": aid}, status=202)
            for q in list(self.clients):                       # the iPhone, if it's open, asks right away
                if q.qsize() < 200:
                    q.put_nowait({"type": "control_ask", "task_id": 0})
            try:
                await self._notify(self.core.identity.fields().get("name") or "Yolkee",
                                   f"Allow {device} to control {target_name}?", "/#/mac", tag=f"ask-control-{aid}")
            except Exception as e:
                log.info("control ask notification: %s", e)
            return web.json_response({"waiting": True, "ask": aid}, status=202)
        err = await self._face_check(request, b, required=True)
        if err:
            return web.json_response({"error": err if "Face ID" in err or "confirmed" in err else
                                      "Controlling a Mac needs Face ID Lock on your iPhone.", "face": True}, status=403)
        return None

    async def control_asks(self, request: web.Request) -> web.Response:
        """For the iPhone with Face ID (or the main Mac): devices asking to take control right now."""
        from .. import remote
        tok = request.cookies.get(COOKIE, "")
        row = self.core.db.session(tok)
        if not (self.on_mac(request) or (row and row["passkey"])):
            return web.json_response({"asks": []})
        return web.json_response({"asks": remote.asks_waiting(tok)})

    async def control_allow(self, request: web.Request) -> web.Response:
        """Allow (with Face ID) or Not Now, for one device's ask. Never your own ask."""
        from .. import remote
        b = await request.json() if request.can_read_body else {}
        yes = b.get("yes") is not False
        if yes:
            err = await self._face_check(request, b, required=True)
            if err:
                return web.json_response({"error": err, "face": True}, status=403)
        if not remote.allow(str(b.get("ask", "")), request.cookies.get(COOKIE, ""), yes):
            return web.json_response({"error": "That ask has ended."}, status=409)
        return web.json_response({"ok": True})

    async def control_start(self, request: web.Request) -> web.Response:
        from .. import remote
        if self.on_mac(request):
            return web.json_response({"error": "You're on this Mac already."}, status=400)
        if not switches.get("screen"):
            return web.json_response({"error": "Turn on Screen View first.", "need": "screen"}, status=400)
        b = await request.json() if request.can_read_body else {}
        stop = await self._control_gate(request, b, "mac", self.mac_name())
        if stop is not None:
            return stop
        if not await asyncio.to_thread(remote.trusted):
            await asyncio.to_thread(remote.ask)
            return web.json_response({"error": "On your Mac, turn on Yolkee in System Settings → Privacy & Security → "
                                               "Accessibility (it just opened there), then try again.", "need": "accessibility"}, status=400)
        try:
            await asyncio.to_thread(remote.control.start, request.cookies.get(COOKIE, ""), self._device_label(request))
        except remote.RemoteError as e:
            return web.json_response({"error": str(e)}, status=409)
        return web.json_response({"ok": True, "left": remote.control.remaining()})

    async def control_input(self, request: web.Request) -> web.Response:
        from .. import remote
        if not remote.control.active(request.cookies.get(COOKIE, "")):
            return web.json_response({"error": "Control ended. Tap Take Control again.", "ended": True}, status=409)
        b = await request.json()
        events = b.get("events") if isinstance(b.get("events"), list) else [b]
        try:
            for ev in events[:20]:
                await asyncio.to_thread(remote.handle, ev)
        except (remote.RemoteError, KeyError, TypeError, ValueError) as e:
            return web.json_response({"error": str(e) or "That didn't work."}, status=400)
        remote.control.touch()
        return web.json_response({"ok": True, "left": remote.control.remaining()})

    async def control_end(self, request: web.Request) -> web.Response:
        from .. import remote
        if remote.control.active(request.cookies.get(COOKIE, "")):
            await asyncio.to_thread(remote.control.end, "by the controlling device")
        return web.json_response({"ok": True})
