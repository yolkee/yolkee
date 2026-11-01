"""Yolkee's web browser and your Chrome. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    asyncio, json, log, os, re, subprocess, switches, time,
    web,
)


class BrowserRoutes:
    # ------------------------------------------------------------------ Yolkee's web browser
    async def browser_internal(self, request: web.Request) -> web.Response:
        """Called by the AI's tools (local only, secret header). Passwords never come through here."""
        from ..browser import Blocked, BrowserOff
        body = await request.json()
        op, a, task = str(body.get("op", "")), body.get("args") or {}, int(body.get("task") or 0)
        b = self.browser
        if task and op != "state" and not self.chrome.ready():   # Yolkee's own browser: one task at a time (your Chrome: a tab each)
            for _ in range(80):
                owner = self.__dict__.get("_browser_owner")
                if not owner or owner == task or owner not in self.core.running:
                    break
                await asyncio.sleep(1)
            else:
                return web.json_response({"error": "Browser busy. Try again soon."},
                                         status=409)
            self._browser_owner = task
        try:
            ch = self.chrome
            if task and ch.ready() and op in ("open", "read", "click", "type", "select", "checkout_facts", "state", "auto_signin",
                                              "health_save_link", "health_save_page"):
                if task in ch.held and op != "state":
                    await ch.wait_released(task)     # you took over: the agent waits until you tap Done
                if op == "open":
                    from .. import healthrecords
                    if healthrecords.is_portal(str(a.get("url", ""))) and not healthrecords.ai_allowed():
                        return web.json_response({"error": healthrecords.NOT_ALLOWED}, status=403)
                    res = await ch.open(task, str(a.get("url", "")))
                elif op in ("health_save_link", "health_save_page"):
                    url = (await ch.state(task)).get("url", "")
                    res = await self._health_save(op, a, url, lambda: ch.fetch_link(task, int(a.get("ref", 0))), lambda: ch.page_text(task))
                elif op == "read":
                    res = await ch.read(task)
                elif op == "click":
                    res = await ch.click(task, int(a.get("ref", 0)))
                elif op == "type":
                    res = await ch.type(task, int(a.get("ref", 0)), str(a.get("text", "")), bool(a.get("submit")))
                elif op == "select":
                    res = await ch.select(task, int(a.get("ref", 0)), str(a.get("option", "")))
                elif op == "checkout_facts":
                    res = {**await ch.checkout_facts(task), "chrome": True}
                elif op == "state":
                    res = await ch.state(task)
                else:
                    res = {"skip": True}         # your Chrome is already signed in where you are
                return web.json_response(res)
            if task and op not in ("state",) and hasattr(b, "for_task"):
                await b.for_task(task, op)       # its own tab (marked for you while it works)
            if op == "open":
                from .. import healthrecords
                if healthrecords.is_portal(str(a.get("url", ""))) and not healthrecords.ai_allowed():
                    return web.json_response({"error": healthrecords.NOT_ALLOWED}, status=403)
                res = await b.open(str(a.get("url", "")))
            elif op == "read":
                res = await b.read(task)
            elif op == "checkout_facts":
                res = await b.checkout_facts(task)
            elif op == "click":
                res = await b.click(int(a.get("ref", 0)), task)
            elif op == "type":
                res = await b.type(int(a.get("ref", 0)), str(a.get("text", "")), bool(a.get("submit")), task)
            elif op == "select":
                res = await b.select(int(a.get("ref", 0)), str(a.get("option", "")), task)
            elif op == "state":
                res = await b.state()
            elif op in ("health_save_link", "health_save_page"):   # keep a portal document as a health record
                res = await self._health_save(op, a, (await b.state()).get("url", ""), lambda: b.fetch_link(int(a.get("ref", 0))), b.page_text)
            elif op == "auto_signin":                    # a login you chose to use automatically: typed by Yolkee
                from .. import logins
                st = await b.state()
                st = await b.checkout_facts(task)
                row = logins.auto_for(st.get("url", ""))
                if not row:
                    res = {"skip": True}
                else:
                    pw = await asyncio.to_thread(logins.password, row["id"])
                    t0 = time.time() - 30
                    res = await self._phone_browser(b.sign_in(row["username"], pw, row.get("host", ""), row["site"], task)) if pw else {"skip": True}
                    pw = ""
                    if res.get("need_code"):          # the site sent a code: it's in your mail or texts in a moment
                        from .. import otp
                        for _ in range(30):
                            await asyncio.sleep(3)
                            c = await asyncio.to_thread(otp.find, row["site"], t0)
                            if c.get("code"):
                                res = await self._phone_browser(b.enter_code(c["code"]))
                                break
                    if res.get("ok"):
                        logins.touch(row["id"])
                        from .. import healthrecords
                        healthrecords.mark_signed_in(row["site"])
                        res = {"ok": True, "site": row["site"]}
                    else:
                        res = {"skip": True}
            else:
                return web.json_response({"error": "Unknown action"}, status=400)
        except (Blocked, BrowserOff, ValueError) as e:
            log.info("browser %s refused: %s", op, str(e)[:160])        # why a step didn't go (never what was typed)
            return web.json_response({"error": str(e)}, status=400)
        except Exception as e:
            log.warning("browser %s failed: %s", op, e)
            return web.json_response({"error": f"The page didn't respond ({e.__class__.__name__}). Try browser_read."},
                                     status=500)
        finally:
            if task and op != "state" and hasattr(b, "back_to_user"):
                b.back_to_user(task)              # your Browser shows your tab again; the task's tab is watched in the chat
        return web.json_response(res)

    async def _health_save(self, op: str, a: dict, url: str, fetch_link, page_text) -> dict:
        """Keep a health-account document (a link's file, or the page itself) as a health record."""
        from .. import healthrecords
        if not healthrecords.ai_allowed():
            return {"error": healthrecords.NOT_ALLOWED}
        if not healthrecords.is_portal(url):
            return {"error": "This only works on a health account you connected."}
        src = next((p["name"] for p in healthrecords.portals() if healthrecords.is_portal(url)), "portal")
        if op == "health_save_link":
            name, data, ctype = await fetch_link()
            title = str(a.get("title", "")).strip()
            if ctype.startswith("text/html") or not data:
                import html as _html
                text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", data.decode("utf-8", "replace"), flags=re.S | re.I)
                text = _html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))).strip()
                rec = await asyncio.to_thread(healthrecords.add_text, title or name, text, str(a.get("date", "")), src)
            else:
                ext = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png", "text/plain": ".txt"}.get(ctype, "")
                if ext and not name.lower().endswith(ext):
                    name += ext
                rec = await asyncio.to_thread(healthrecords.add_file, (title + ext) if title and ext else name, data, src)
        else:
            title, text = await page_text()
            rec = await asyncio.to_thread(healthrecords.add_text, str(a.get("title", "")) or title, text,
                                          str(a.get("date", "")), src)
        res = {"saved": rec, "next": "Call health_record_read with this id, then health_record_save with what it says. If it lists any vaccines, also save each dose (short name + date given) with health_profile_save immunizations."}
        return res

    async def _phone_browser(self, coro):
        from ..browser import Blocked, BrowserOff
        try:
            return await coro
        except (Blocked, BrowserOff) as e:
            raise web.HTTPBadRequest(text=json.dumps({"error": str(e)}), content_type="application/json")

    def _task_waiting(self, task: int) -> bool:
        """The task is waiting for you (sign in, add a card, an OK): its tab is yours until you answer."""
        try:
            return any(a["status"] == "pending" for a in self.core.db.approvals_for_task(task))
        except Exception:
            return False

    async def browser_reader(self, request: web.Request) -> web.Response:
        res = await self._phone_browser(self.browser.reader())
        return web.json_response(res)

    async def browser_act(self, request: web.Request) -> web.Response:
        """Your taps and typing from the iPhone's Simple view (yours, so not gated like Yolkee's)."""
        b = await request.json()
        st = await self.browser.state()
        if st.get("ai_task") and not self._task_waiting(int(st["ai_task"])):
            return web.json_response({"error": f"{self.core.identity.fields().get('name') or 'Yolkee'} is working on this page. Take it back first."}, status=409)
        res = await self._phone_browser(self.browser.act(str(b.get("op", "")), int(b.get("ref", 0) or 0), b.get("value", ""), bool(b.get("submit"))))
        b.clear()
        return web.json_response(res)

    async def chrome_link(self, request: web.Request) -> web.StreamResponse:
        ws = web.WebSocketResponse(heartbeat=30, max_msg_size=16 * 1024 * 1024)
        await ws.prepare(request)
        try:
            first = await ws.receive(timeout=10)
            hello = json.loads(first.data) if first.type == web.WSMsgType.TEXT else {}
        except Exception:
            hello = {}
        if not hello.get("hello"):
            self.chrome.tried("hello")
            await ws.close()
            return ws
        await self.chrome.serve(ws, hello)
        return ws

    async def chrome_view(self, request: web.Request) -> web.Response:
        ch = self.chrome
        return web.json_response({"connected": ch.connected, "email": ch.email, "outdated": ch.connected and ch.outdated, "use": switches.get("use_chrome") is not False,
                                  "ready": ch.ready(), "set": ch.connected or bool(switches.get("chrome_seen")), "tried": ch.last_try,
                                  "installed": os.path.exists("/Applications/Google Chrome.app"), "here": self.on_mac(request)})

    def _chrome_task(self, v) -> int:
        """Which tab: yours (-1), or a running task's that's waiting for you."""
        try:
            t = int(v)
        except (TypeError, ValueError):
            return self.chrome.YOU
        return t if t == self.chrome.YOU or t in self.chrome.tabs else self.chrome.YOU

    async def _watching(self) -> None:
        """Someone is looking at a live page: keep the Mac's display awake (Chrome stops drawing a page on a sleeping
        screen, so the picture would freeze or come back empty). Each look extends it; it sleeps again after."""
        from .. import screen
        try:
            await asyncio.to_thread(screen.wake)
        except Exception:
            pass

    async def chrome_shot(self, request: web.Request) -> web.Response:
        from ..browser import Blocked
        await self._watching()
        try:
            data = await self.chrome.shot(self._chrome_task(request.query.get("task")))
        except Blocked as e:
            return web.json_response({"error": str(e)}, status=404)
        return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "no-store"})

    async def chrome_hold(self, request: web.Request) -> web.Response:
        """Take Over / Done on a task's page in its chat. Done also answers its "your turn" request, so it goes on."""
        b = await request.json()
        try:
            task = int(b.get("task"))
        except (TypeError, ValueError):
            return web.json_response({"error": "Which task?"}, status=400)
        on = bool(b.get("on"))
        self.chrome.hold(task, on)
        if on and b.get("phone"):                            # from a phone: the site's phone layout, at the phone's size
            await self.chrome.mobile(task, True, int(b.get("w") or 390), int(b.get("h") or 760))
            self.__dict__.setdefault("_mobile", set()).add(task)
        elif not on and task in self.__dict__.get("_mobile", set()):
            self._mobile.discard(task)
            await self.chrome.mobile(task, False)
        if not on:
            for a in self.core.db.approvals_for_task(task):
                if a["status"] == "pending" and a["kind"] == "takeover":
                    self.core.db.finish_approval(a["id"], "done", "Done.")
                    await self.core.emit("approval", task, approval_id=a["id"], status="done", message="Done.")
        await self.chrome.sync_state(set(self.core.running))   # its tab group says who's driving, right away
        return web.json_response({"ok": True, "held": sorted(self.chrome.held)})

    async def chrome_url(self, request: web.Request) -> web.Response:
        """The address of the page a task is on, so on your iPhone you can carry on there yourself (full size, your
        own app or Safari) instead of steering the Mac's page from a small picture."""
        try:
            task = int(request.query.get("task", ""))
        except ValueError:
            return web.json_response({"url": ""})
        url = ""
        try:
            if self.chrome.has(task):
                t = await self.chrome.tab(task, create=False)
                url = await self.chrome._url(t) if t is not None else ""
            else:
                page = next((p for p in self.browser._pages() if self.browser.ai_tab.get(id(p)) == task), None)
                url = page.url if page and not page.is_closed() else ""
        except Exception:
            url = ""
        url = url if re.match(r"^https?://", url or "") else ""
        if url and task == self.chrome.YOU:          # on a kept site: next time it opens on this page
            from .. import kept
            await asyncio.to_thread(kept.seen, url)
        if request.query.get("tabs") and task not in self.core.running:   # a finished task: how many tabs Close Tabs closes
            return web.json_response({"url": url, "tabs": len(await self.chrome.task_tabs(task))})
        return web.json_response({"url": url})

    async def chrome_sites(self, request: web.Request) -> web.Response:
        """Kept sites under the Browser page: list (GET), keep the page you're on (POST), or let one go (DELETE)."""
        from .. import kept
        if request.method == "POST":
            b = await request.json()
            try:
                kept.keep(str(b.get("url", "")), str(b.get("title", "")))
            except ValueError as e:
                return web.json_response({"error": str(e)}, status=400)
        elif request.method == "DELETE":
            kept.remove(str(request.query.get("host", "")))
        return web.json_response({"sites": kept.items()})

    async def chrome_act(self, request: web.Request) -> web.Response:
        """You, in the app's window onto a Chrome page: open, tap, type, keys, scroll, close. Never the AI."""
        r, status = await self._chrome_do(await request.json())
        return web.json_response(r, status=status)

    async def _chrome_do(self, b: dict) -> tuple[dict, int]:
        """One thing you did on the page (from a request, or over the live view's link)."""
        from ..browser import Blocked
        ch, op, task = self.chrome, str(b.get("op", "")), self._chrome_task(b.get("task"))
        try:
            if op == "close_tabs":                    # Close Tabs on a finished task: only the tabs that task opened
                try:
                    done = int(b.get("task"))
                except (TypeError, ValueError):
                    return {"error": "Which task?"}, 400
                if done in self.core.running:
                    return {"error": "Still working"}, 409
                n = await ch.close_task(done)
                await ch.sync_state(set(self.core.running))
                return {"ok": True, "closed": n}, 200
            if op == "open":
                return await ch.show(ch.YOU, str(b.get("url", ""))[:500]), 200
            if op in ("tap", "type", "scroll") and task != ch.YOU and task not in ch.held:
                return {"error": "Take over first"}, 409   # the agent's page is locked while it works
            if op == "tap":
                await ch.you_tap(task, float(b.get("x", 0)), float(b.get("y", 0)))
            elif op == "type":
                await ch.you_type(task, str(b.get("text", ""))[:500], str(b.get("key", "")))
            elif op == "scroll":
                await ch.you_scroll(task, float(b.get("dy", 0)), float(b.get("x", 0.5)), float(b.get("y", 0.5)), float(b.get("dx", 0)))
            elif op == "restart_chrome":              # you asked: Chrome again, the way that keeps pages live
                await ch.restart_for_live()
            elif op in ("back", "forward", "reload"):
                await ch.you_nav(task, op)
            elif op == "view":
                await ch.you_view(task, bool(b.get("phone")), int(b.get("h") or 900))
            elif op == "close":
                await ch.you_close()
            else:
                return {"error": "Unknown"}, 400
        except Blocked as e:
            return {"error": str(e)}, 400
        except Exception as e:
            from .. import netguard
            if isinstance(e, netguard.Blocked):
                return {"error": str(e)}, 400
            raise
        return {"ok": True}, 200

    async def chrome_live(self, request: web.Request) -> web.StreamResponse:
        """The live view, as one open link: Chrome's pictures come down as they change (no asking every half second),
        and your taps, typing and scrolling go up the same way. Falls back to plain requests on an older extension."""
        from .. import chrome as chrome_mod
        from ..browser import Blocked
        origin = request.headers.get("Origin", "")
        if not origin or origin.split("://", 1)[-1] != request.host:   # only this page, never another site's
            return web.json_response({"error": "Forbidden"}, status=403)
        ws = web.WebSocketResponse(heartbeat=25, max_msg_size=64 * 1024)
        await ws.prepare(request)
        ch, task, phone = self.chrome, self._chrome_task(request.query.get("task")), request.query.get("phone") == "1"
        state = {"t": None, "q": None}

        async def follow() -> None:                   # the page you're on (a new tab after Open), watched live
            t = ch.tabs.get(task) if ch.connected else None    # no round trip: this runs before every picture
            if t == state["t"]:
                return
            if state["t"] is not None and ch.unwatch(state["t"], state["q"]):
                try:
                    await ch.live(state["t"], False)
                except Blocked:
                    pass
            state["t"], state["q"] = t, (ch.watch(t) if t is not None else None)
            if t is not None:
                await ch.live(t, True, phone)
                last = ch.__dict__.get("_last_shot", {}).get(t)
                if last:
                    await ws.send_bytes(last)

        async def reader() -> None:
            async for msg in ws:
                if msg.type != web.WSMsgType.TEXT:
                    continue
                try:
                    b = json.loads(msg.data)
                except ValueError:
                    continue
                if not isinstance(b, dict):
                    continue
                r, _ = await self._chrome_do({**b, "task": task})
                if "error" in r:
                    await ws.send_json({"error": r["error"]})
                if b.get("op") == "open":
                    await follow()

        rd = asyncio.ensure_future(reader())
        try:
            try:
                while not ws.closed and not rd.done():
                    try:
                        await follow()
                    except Blocked as e:
                        if chrome_mod.OUTDATED in str(e) or "Unknown command" in str(e):
                            await ws.send_json({"fallback": True})
                            break
                        await ws.send_json({"note": str(e)})
                        await asyncio.sleep(2)
                        continue
                    if state["q"] is None:
                        await asyncio.sleep(0.5)
                        continue
                    await self._watching()
                    try:
                        frame = await asyncio.wait_for(state["q"].get(), 8)
                        await ws.send_bytes(frame)
                    except asyncio.TimeoutError:          # a still page, or a minimized window: say which, and renew
                        if await ch._tucked(state["t"]) and chrome_mod.chrome_drawing_flags() is False:
                            await ws.send_json({"note": chrome_mod.PAUSED, "restores": chrome_mod.chrome_restores_tabs()})
                        try:
                            await ch.live(state["t"], True, phone)
                        except Blocked:
                            pass
            except ConnectionResetError:             # the page went away mid-frame (closed, or the phone slept): done
                pass
        finally:
            rd.cancel()
            if state["t"] is not None and ch.unwatch(state["t"], state["q"]):
                try:
                    await ch.live(state["t"], False)
                except Exception:
                    pass
            await ws.close()
        return ws

    async def chrome_set(self, request: web.Request) -> web.Response:
        """Set up: the extension folder (shown in Finder) and Chrome's Extensions page, on the Mac. Or on/off."""
        from .. import chrome
        from ..browser import Blocked
        b = await request.json()
        if "use" in b:
            switches.put("use_chrome", bool(b["use"]))
        if b.get("quiet"):                        # restart Chrome without the "debugging this browser" bar
            await asyncio.to_thread(self.chrome.restart_quiet)
        if b.get("open"):                         # a site you want to sign in to: a normal tab in your Chrome on the Mac
            try:
                await self.chrome.open_for_you(str(b["open"])[:500])
            except Exception as e:
                return web.json_response({"error": str(e)}, status=400)
        if b.get("extensions"):                   # Chrome's Extensions page, on the Mac, straight from the app
            chrome.open_chrome("chrome://extensions/")
        if b.get("reload"):                       # refresh the Yolkee extension from its files, no hunting for ↻
            ok = False
            await asyncio.to_thread(chrome.make_folder, self.cfg.web_port)   # the newest files first
            if self.chrome.connected:
                try:
                    await self.chrome.call("reload", timeout=5)
                    ok = True
                except Blocked:
                    ok = False
            if not ok:                            # an old copy that can't refresh itself (or Chrome closed): open the page
                chrome.open_chrome("chrome://extensions/")
            v = await self.chrome_view(request)
            import json as _j
            d = _j.loads(v.text)
            d["reloaded"] = ok
            return web.json_response(d)
        if b.get("setup"):
            switches.put("use_chrome", True)      # setting it up again means: use it
            path = await asyncio.to_thread(chrome.make_folder, self.cfg.web_port)
            chrome.open_chrome("chrome://extensions/")
            subprocess.Popen(["open", "-R", str(path / "manifest.json")])
        return await self.chrome_view(request)

    async def browser_taskshot(self, request: web.Request) -> web.Response:
        try:
            task = int(request.query.get("task", "0") or 0)
        except ValueError:
            task = 0
        if task and self.chrome.has(task):        # the task works in your Chrome: its tab, live
            await self._watching()
            data = await self._phone_browser(self.chrome.shot(task))
            return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "no-store"})
        data = await self._phone_browser(self.browser.task_shot(task))
        return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "no-store"})

    async def browser_shot(self, request: web.Request) -> web.Response:
        data = await self._phone_browser(self.browser.screenshot())
        return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "no-store"})

    async def browser_arm(self, request: web.Request) -> web.Response:
        """Old clients: capture is always on for your own typing now."""
        return web.json_response({"ok": True})

    async def browser_passkey(self, request: web.Request) -> web.Response:
        """Use a passkey from your Mac: a real Chrome window opens on the Mac for Touch ID, then back to normal."""
        b = await request.json()
        return web.json_response(await self._phone_browser(self.browser.passkey_window(bool(b.get("on")))))

    async def browser_sound(self, request: web.Request) -> web.Response:
        b = await request.json()
        await self.browser.set_sound(bool(b.get("on")))
        return web.json_response({"ok": True, "sound": self.browser.sound})

    async def _save_capture(self, url: str = "") -> dict:
        """Keep what you just typed (the last password, the one that worked) in the Keychain. Returns {site} or {error}."""
        from .. import logins
        cap = self.browser.take()
        if not cap.get("p"):
            return {"error": "nothing"}
        where = cap.get("site") or logins.site_of(url)
        try:
            await asyncio.to_thread(logins.put, where, cap.get("u", ""), cap["p"], url, cap.get("host", ""))
        except Exception as e:                        # never log the error text: it can carry the command line
            log.warning("couldn't keep a login for %s (%s)", where, type(e).__name__)
            return {"error": "keychain", "site": where}
        finally:
            cap.clear()
        try:
            from .. import healthrecords
            healthrecords.mark_signed_in(url or where)
        except Exception:
            pass
        self._just_saved = (where, time.time())
        return {"site": where}

    async def _autosave_login(self, st: dict) -> str:
        """Like a browser's password manager, without asking: what you type into a sign-in form is remembered in memory,
        and once the site has really let you in (seen twice in a row), the last password — the one that worked — goes to
        the Keychain. Wrong tries are replaced by the next one and never kept. Runs whether or not a screen is watching."""
        if not st.get("signed_in"):
            self._si_seen = 0
            return ""
        self._si_seen = getattr(self, "_si_seen", 0) + 1
        if self._si_seen < 2:
            return ""
        self._si_seen = 0
        r = await self._save_capture(st.get("url", ""))
        if r.get("error") == "keychain":
            self._save_error = (r.get("site", ""), time.time())
        return r.get("site", "")

    async def browser_save_login(self, request: web.Request) -> web.Response:
        """Save (or forget) what was just typed: the 'Save this login?' chip and the Done of a sign-in banner."""
        b = await request.json()
        if not b.get("save"):
            self.browser.take().clear()
            return web.json_response({"ok": True, "saved": False})
        st = await self.browser.state()
        r = await self._save_capture(st.get("url", ""))
        if r.get("error") == "nothing":
            return web.json_response({"ok": True, "saved": False})
        if r.get("error"):
            return web.json_response({"error": "Couldn't save it to the Keychain. Try again."}, status=500)
        return web.json_response({"ok": True, "saved": True, "site": r["site"]})

    async def browser_handoff(self, request: web.Request) -> web.Response:
        """Open this page in Safari on the Mac — Yolkee's browser shows pictures only, so videos play there with sound."""
        url = str((await request.json()).get("url", "")).strip()
        if not re.match(r"^https?://[^\s]+$", url) or len(url) > 2000:
            return web.json_response({"error": "Not a web address"}, status=400)
        try:
            subprocess.Popen(["open", "-a", "Safari", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            return web.json_response({"error": str(e)}, status=500)
        return web.json_response({"ok": True})

    async def browser_state(self, request: web.Request) -> web.Response:
        st = {**await self.browser.state(), "enabled": bool(switches.get("browser")), "sound": getattr(self.browser, "sound", False)}
        if st.get("open"):
            js = getattr(self, "_just_saved", None)
            st["saved_login"] = await self._autosave_login(st) or (js[0] if js and time.time() - js[1] < 8 else "")
            se = getattr(self, "_save_error", None)
            if se and time.time() - se[1] < 10:
                st["save_error"] = se[0]
            self.browser.task_done(set(self.core.running))
            st["tabs"] = await self.browser.tabs()
            if st.get("ai_task") and self._task_waiting(int(st["ai_task"])):   # waiting for you: the page is yours meanwhile
                st["ai_waiting"], st["ai_task"] = st["ai_task"], 0
        return web.json_response(st)

    async def browser_tabs(self, request: web.Request) -> web.Response:
        """Your tabs: new (optionally with a site), switch, close."""
        b = await request.json()
        op, tid = str(b.get("op", "")), str(b.get("id", ""))
        if op in ("new", "switch", "close"):
            self.browser.take().clear()
        try:
            if op == "new":
                url = str(b.get("url", "")).strip()
                await self._phone_browser(self.browser.new_tab(url))
            elif op == "switch":
                await self.browser.switch_tab(tid)
            elif op == "close":
                await self.browser.close_tab(tid)
            elif op == "take":                      # unlock: you take the page back from Yolkee
                task = self.browser.take_back(tid)
                return web.json_response({"tabs": await self.browser.tabs(), "task": task})
            elif op == "give":                      # hand this tab to a task (it moves into that conversation)
                p = self.browser.find_tab(tid)
                if p and int(b.get("task", 0) or 0):
                    self.browser.ai_tab[id(p)] = int(b["task"])
                    self.browser.given.add(id(p))   # you shared this tab on purpose: it stays yours too
        except Exception as e:
            return web.json_response({"error": str(e)[:200]}, status=400)
        return web.json_response({"tabs": await self.browser.tabs()})

    async def browser_tap(self, request: web.Request) -> web.Response:
        b = await request.json()
        await self._phone_browser(self.browser.tap(float(b.get("x", 0)), float(b.get("y", 0))))
        return web.json_response({"ok": True})

    async def browser_keys(self, request: web.Request) -> web.Response:
        b = await request.json()
        await self._phone_browser(self.browser.keys(str(b.get("text", "")), str(b.get("key", ""))))
        return web.json_response({"ok": True})

    async def browser_window_site(self, request: web.Request) -> web.Response:
        """This site blocks a browser without a window: from now on it opens in a small real one, and reloads now."""
        from .. import healthrecords
        st = await self.browser.state()
        url = st.get("url") or ""
        site = healthrecords.brand_domain(url)
        if not site:
            return web.json_response({"error": "Open the website first."}, status=400)
        sites = list(dict.fromkeys((switches.get("window_sites") or []) + [site]))[:40]
        switches.put("window_sites", sites)
        res = await self._phone_browser(self.browser.open(url))
        return web.json_response({"ok": True, "site": site, "url": res.get("url", url)})

    async def browser_otp(self, request: web.Request) -> web.Response:
        """A sign-in code that just came by email or text, while the page you're signing in to asks for one."""
        from .. import logins, otp
        st = await self.browser.state()
        if not st.get("code_field"):
            return web.json_response({})
        try:
            since = max(float(request.query.get("since", "0")), time.time() - 900)
        except ValueError:
            since = time.time() - 300
        site = logins.site_of(st.get("url", "")) or ""
        return web.json_response(await asyncio.to_thread(otp.find, site, since))

    async def browser_frame(self, request: web.Request) -> web.Response:
        """Live picture of Yolkee's browser: answers as soon as the page changes (long poll)."""
        try:
            after = int(request.query.get("after", "0"))
        except ValueError:
            after = 0
        if not getattr(self.browser, "_headless", True):   # a visible window draws only while the display is on
            await self._watching()
        seq, data = await self._phone_browser(self.browser.next_frame(after))
        if not data:
            return web.Response(status=204, headers={"Cache-Control": "no-store", "X-Seq": str(seq)})
        return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Seq": str(seq)})

    async def browser_view(self, request: web.Request) -> web.Response:
        b = await request.json()
        await self._phone_browser(self.browser.set_view(bool(b.get("phone"))))
        return web.json_response({"ok": True})

    async def browser_scroll(self, request: web.Request) -> web.Response:
        b = await request.json()
        await self._phone_browser(self.browser.scroll(int(b.get("dy", 0))))
        return web.json_response({"ok": True})

    async def browser_open(self, request: web.Request) -> web.Response:
        b = await request.json()
        self.browser.take().clear()            # you went somewhere else: an unfinished sign-in isn't saved
        await self._phone_browser(self.browser.open(str(b.get("url", ""))))
        return web.json_response({"ok": True})
