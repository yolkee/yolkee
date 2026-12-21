"""Setup, its one-tap actions, first run and updates. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    SESSION_MAX_AGE, Path, asyncio, device_name, mailer, os, qr_svg, runners, secrets,
    setup_check, switches, time, voice, web,
)


class SetupRoutes:
    # ------------------------------------------------------------------ setup
    async def setup(self, request: web.Request) -> web.Response:
        if request.query.get("fresh") == "1":
            self._fresh("setup")
        data = dict(await self._swr("setup", lambda: setup_check.run_checks(self.cfg), 20))
        if data["phone_url"] and not self.cfg.web_url:
            self.cfg.web_url = data["phone_url"]
        data["phone_url"] = ""               # the private address names your Mac and account: never sent to pages
        return web.json_response(data)

    async def setup_test_ai(self, request: web.Request) -> web.Response:
        body = await request.json()
        ai = body.get("ai")
        if not runners.is_known(ai):
            return web.json_response({"error": "Unknown AI."}, status=400)
        tid, pos = await self.core.submit("This is a connection test from Yolkee Setup. Reply with exactly: Connected.",
                                          "web", self.cfg.allowed_user_id, backend=ai)
        return web.json_response({"id": tid, "position": pos})

    async def setup_test_mail(self, request: web.Request) -> web.Response:
        try:
            n = await asyncio.to_thread(mailer.check_access)
            return web.json_response({"ok": True, "message": f"Mail access works. {n} account(s) found."})
        except mailer.MailError as e:
            return web.json_response({"ok": False, "message": str(e)})

    async def setup_qr(self, request: web.Request) -> web.Response:
        base = self.cfg.web_url or setup_check.saved_phone_url(self.cfg)
        if not base:
            return web.json_response({"error": "Turn on the private link first."}, status=400)
        code = secrets.token_urlsafe(6)                     # short link → a simpler code that scans faster
        self.core.db.add_login_code(code, ttl=600)
        url = f"{base}/login?code={code}"
        return web.json_response({"svg": qr_svg(url), "url": url, "expires_in": 600})

    async def settings(self, request: web.Request) -> web.Response:
        """Which AI: {"cloud_ai": id} or {"local_ai": id or ""} (Off); "default_ai" as before (it picks one)."""
        body = await request.json()
        want = body.get("cloud_ai") or body.get("default_ai") or "auto"
        if "local_ai" in body:
            want = str(body.get("local_ai") or "") or "local:off"
        try:
            self.core.set_default_ai(str(want))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        from .. import whichai
        self._fresh()
        return web.json_response({"ok": True, "default_ai": self.cfg.default_backend, **whichai.summary(self.cfg)})

    # ------------------------------------------------------------------ setup actions
    async def setup_action(self, request: web.Request) -> web.Response:
        body = await request.json()
        self._fresh()
        try:
            job = self.actions.start(str(body.get("action", "")), str(body.get("arg", "")), here=self.on_mac(request))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response(job.to_dict())

    async def flip(self, request: web.Request) -> web.Response:
        """One endpoint for every switch in Settings. The choice is saved and stays until flipped back."""
        body = await request.json()
        name, on = str(body.get("name", "")), bool(body.get("on"))
        out: dict = {"ok": True, "on": on}
        self._fresh()
        if name.startswith("add:") or name.startswith("remove:"):
            verb, ai = name.split(":", 1)
            if ai not in runners.RUNNERS:
                return web.json_response({"error": "Unknown AI"}, status=400)
            from .. import whichai
            (switches.add_sub if verb == "add" else switches.remove_sub)(ai)
            if verb == "remove":
                whichai.forget(self.cfg, ai)
            elif ai in runners.detected(self.cfg):         # added from the picker and already here: use it
                whichai.choose(self.cfg, ai)
        elif name == "mail":
            if on:
                try:
                    n = await asyncio.to_thread(mailer.check_access)
                except Exception as e:      # macOS said no, or Mail isn't set up
                    switches.put("mail", False)
                    return web.json_response({"error": "Mac didn't allow it. In System Settings → Privacy & Security → "
                                                       "Automation, allow Mail, then try again.",
                                              "on": False}, status=400)
                out["message"] = ""
            switches.put("mail", on)
            if on and switches.get("keep_mail"):
                from .. import mailwatch
                await asyncio.to_thread(mailwatch.keep_mail_fetching, True)
        elif name == "voice":
            switches.put("voice", on)
            if on and not voice.installed():
                out["job"] = self.actions.start("install_voice", "", here=self.on_mac(request)).to_dict()
        elif name == "autostart":
            out["job"] = self.actions.start("autostart", "on" if on else "off", here=self.on_mac(request)).to_dict()
        elif name == "screen":
            from .. import screen
            if on and not await asyncio.to_thread(screen.allowed):
                # Second try within a few minutes: you've probably just allowed it. Some macOS versions only
                # notice after a restart, so Yolkee restarts itself (the background service comes right back).
                now = time.time()
                if now - getattr(self, "_screen_try", 0) < 300 and os.environ.get("YOLKEE_APP"):
                    self._screen_try = 0
                    switches.put("screen", True)
                    asyncio.get_running_loop().call_later(0.5, os._exit, 3)
                    return web.json_response({"ok": True, "on": True, "restarting": True,
                                              "message": "Restarting Yolkee… one moment."})
                self._screen_try = now
                from .. import perms
                if await asyncio.to_thread(perms.ask_screen, self.on_mac(request)):
                    switches.put("screen", True)
                    return web.json_response({"ok": True, "on": True})
                return web.json_response({"error": "Allow Yolkee in System Settings → Privacy & Security → Screen Recording, "
                                                   "then turn this on again." + ("" if self.on_mac(request) else
                                                   " This step needs your Mac."), "on": False}, status=400)
            switches.put("screen", on)
        elif name == "browser":
            from ..browser import installed, CHROME
            if on and not (installed() and (os.path.exists(CHROME) or self.browser.ctx)):
                out["job"] = self.actions.start("install_browser", "", here=self.on_mac(request)).to_dict()
            else:
                switches.put("browser", on)
                if not on:
                    await self.browser.close()
        elif name == "friends":                      # your Yolkee and your friends' talk over iMessage (signed texts)
            switches.put("friends", on)
        elif name == "keep_awake":
            switches.put("keep_awake", on)
            switches.apply_keep_awake()
        elif name == "learn":
            switches.put("learn", on)
        elif name == "cal_tidy":
            switches.put("cal_tidy", on)
        elif name == "fast_ai":
            switches.put("fast_ai", on)
        elif name == "text_me":                      # text yourself in Messages, Yolkee answers there
            switches.put("text_me", on)
        elif name == "watch_mail":
            switches.put("watch_mail", on)
        elif name == "keep_audio":
            switches.put("keep_audio", on)
        elif name == "keep_mail":                    # keep Apple Mail open in the background, so new email arrives
            from .. import mailwatch
            switches.put("keep_mail", on)
            if on:
                await asyncio.to_thread(mailwatch.keep_mail_fetching, True)
        elif name == "drive":
            from .. import accounts
            switches.put("drive", on)
            drives = accounts.drive_dirs()
            self.cfg.allowed_dirs = [d for d in self.cfg.allowed_dirs if d not in drives] + (drives if on else [])
        else:
            return web.json_response({"error": "Unknown switch"}, status=400)
        out["ais"] = runners.available(self.cfg)
        return web.json_response(out)

    @staticmethod
    def on_mac(request: web.Request) -> bool:
        """True when the request comes from a browser on this Mac, not through the private link from the phone."""
        return (request.remote in ("127.0.0.1", "::1") and "X-Forwarded-For" not in request.headers
                and "Tailscale-User-Login" not in request.headers)

    async def setup_jobs(self, request: web.Request) -> web.Response:
        return web.json_response({"jobs": [j.to_dict() for j in self.actions.active()], "here": self.on_mac(request)})

    async def setup_job_input(self, request: web.Request) -> web.Response:
        body = await request.json()
        text = str(body.get("text", "")).strip()
        if not text or len(text) > 2000:
            return web.json_response({"error": "Paste the code first."}, status=400)
        if not self.actions.give(request.match_info["jid"], text):
            return web.json_response({"error": "That sign-in has ended. Tap Sign In again."}, status=409)
        return web.json_response({"ok": True})

    async def setup_job(self, request: web.Request) -> web.Response:
        job = self.actions.get(request.match_info["jid"])
        if not job:
            return web.json_response({"error": "Unknown job"}, status=404)
        d = job.to_dict()
        if d.get("status") != "running":
            self._fresh()
        return web.json_response(d)

    # ------------------------------------------------------------------ first run
    async def start_status(self, request: web.Request) -> web.Response:
        from .. import start
        devs = [{"name": r["name"] or device_name(r["user_agent"] or "")} for r in self.core.db.list_sessions()
                if time.time() - r["created_at"] <= SESSION_MAX_AGE]
        return web.json_response(await asyncio.to_thread(start.status, self.core, self.on_mac(request), devs))

    async def start_accounts(self, request: web.Request) -> web.Response:
        from .. import start
        return web.json_response(await asyncio.to_thread(start.accounts))

    async def start_scan(self, request: web.Request) -> web.Response:
        from .. import start
        if not start.view()["running"]:
            asyncio.create_task(start.scan(self.core, self._home_changed))
            await asyncio.sleep(0)
        return web.json_response(start.view())

    async def start_scan_view(self, request: web.Request) -> web.Response:
        from .. import start
        return web.json_response(start.view())

    async def start_done(self, request: web.Request) -> web.Response:
        from .. import start
        start.finish(self.core.db)
        self._fresh("home*")
        return web.json_response({"ok": True})

    async def start_over(self, request: web.Request) -> web.Response:
        """Start Over on This Mac: only at the Mac, after Touch ID; then the service restarts into setup."""
        from .. import macauth, startover
        if not self.on_mac(request):
            return web.json_response({"error": "Start over at your Mac."}, status=403)
        ok = await asyncio.to_thread(macauth.confirm, "start over and remove everything Yolkee keeps on this Mac")
        if ok is False:
            return web.json_response({"error": "Not confirmed."}, status=403)
        try:
            await self.browser.close()                      # its Chrome profile is in the folder
        except Exception:
            pass
        window = Path.home() / "Library/Application Support/Yolkee/window"
        try:
            done = await asyncio.to_thread(startover.wipe, self.core.cfg.work_root, window)
        except (ValueError, OSError) as e:
            return web.json_response({"error": str(e)}, status=400)
        asyncio.get_running_loop().call_later(0.8, os._exit, 3)   # launchd brings it back, new
        return web.json_response({"ok": True, **done})

    async def perms_status(self, request: web.Request) -> web.Response:
        from .. import perms
        if request.query.get("fresh") == "1":
            self._fresh("perms")
        return web.json_response({**await self._swr("perms", perms.status, 15), "here": self.on_mac(request)})


    # ------------------------------------------------------------------ updates
    def _version(self) -> str:
        from .. import updater
        return updater.current()

    async def update_check(self, request: web.Request) -> web.Response:
        from .. import updater
        try:
            info = await asyncio.to_thread(updater.check, request.query.get("now") == "1")   # now=1: you asked, skip the waiting period
        except Exception as e:
            return web.json_response({"current": updater.current(), "error": "Couldn't check for updates right now.",
                                      "configured": bool(updater.feed_url())})
        info.pop("url", None)
        info.pop("sha256", None)
        return web.json_response(info)
