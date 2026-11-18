"""Developer mode (devmode.py): change Yolkee from your phone. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    asyncio, json, log, logging, runners, time, web,
)


class DevRoutes:
    # ------------------------------------------------------------------ Developer mode (devmode.py)
    async def whats_new(self, request: web.Request) -> web.Response:
        """After an update: what this version brought, and whether updates install by themselves."""
        from .. import devmode
        d = await asyncio.to_thread(devmode.whats_new)
        d.update(dev=devmode.on(), auto=devmode.auto(), here=self.on_mac(request))
        return web.json_response(d)

    async def dev_view(self, request: web.Request) -> web.Response:
        from .. import devmode
        here = self.on_mac(request)
        src = devmode.repo()
        st = devmode.state()
        d = {"on": devmode.on(), "here": here, "repo": str(src) if src else "", "build": devmode.build_id(),
             "items": devmode.items(self.core.db) if devmode.on() else [], "last": st.get("last"),
             "job": self.__dict__.get("_dev_job"), "app": bool(devmode.installed_app())}
        d["commits"] = await asyncio.to_thread(devmode.new_commits) if devmode.on() else []
        job = self.__dict__.get("_dev_job")
        if job and job.get("done") and job.get("error") and not d["commits"] and \
                not any(i["status"] == "done" and not i["installed"] for i in d["items"]):
            self._dev_job = d["job"] = None                # a failure about something that's since gone in (or gone): not shown again
        d["auto"] = devmode.auto()
        d["web"] = devmode.web()
        d["history"] = devmode.history()[:10]
        eta = self.__dict__.get("_dev_eta") or {}
        d["auto_in"] = max(0, round(eta["at"] - time.time())) if d["auto"] and eta.get("at") and d["commits"] else None
        d["auto_wait"] = eta.get("why", "") if d["auto"] and d["commits"] else ""
        d["ready"] = max(sum(1 for i in d["items"] if i["status"] == "done" and not i["installed"]), len(d["commits"]))
        if devmode.on() and request.query.get("check"):          # the Developer sheet: is everything there?
            d["checks"] = await asyncio.to_thread(devmode.check, runners.detected(self.cfg))
        if here and not src and devmode.on():
            d["sources"] = await asyncio.to_thread(devmode.find_sources)
        return web.json_response(d)

    async def dev_set(self, request: web.Request) -> web.Response:
        """On/off and the source folder. Turning it on, and choosing the folder, only at the Mac itself."""
        from .. import devmode, macauth
        b = await request.json()
        here = self.on_mac(request)
        if b.get("on") is False:
            devmode.set_on(False)
        if "auto" in b:                           # install saved changes by itself: turned on at the Mac only
            if b["auto"] and not here:
                return web.json_response({"error": "Turn this on at the Mac itself."}, status=403)
            if b["auto"]:
                ok = await asyncio.to_thread(macauth.confirm, "install Yolkee updates automatically")
                if ok is not True:
                    return web.json_response({"error": "Not confirmed."}, status=403)
            devmode.set_auto(bool(b["auto"]))
        if "web" in b:                            # let the developer AI read the web: turned on at the Mac only
            if b["web"] and not here:
                return web.json_response({"error": "Turn this on at the Mac itself."}, status=403)
            if b["web"]:
                ok = await asyncio.to_thread(macauth.confirm, "let the developer AI use the web")
                if ok is not True:
                    return web.json_response({"error": "Not confirmed."}, status=403)
            devmode.set_web(bool(b["web"]))
        if b.get("install_git"):
            if not here:
                return web.json_response({"error": "Do this on the Mac itself."}, status=403)
            await asyncio.to_thread(devmode.install_git)
            return web.json_response({"ok": True})
        if b.get("on") is True or b.get("repo") or b.get("pick"):
            if not here:
                return web.json_response({"error": "Do this on the Mac itself: Settings → Developer."}, status=403)
        if b.get("on") is True:
            ok = await asyncio.to_thread(macauth.confirm, "turn on Developer mode")
            if ok is not True:
                return web.json_response({"error": "Not confirmed."}, status=403)
            devmode.set_on(True)
            asyncio.get_running_loop().run_in_executor(None, devmode.ensure_pytest)   # tests run with Yolkee's own Python
        path = str(b.get("repo") or "")
        if b.get("pick"):
            path = await asyncio.to_thread(devmode.pick_folder)
            if not path:
                return await self.dev_view(request)
        if path:
            try:
                devmode.set_repo(path)
            except ValueError as e:
                return web.json_response({"error": str(e)}, status=400)
        return await self.dev_view(request)

    async def dev_task(self, request: web.Request) -> web.Response:
        """A change you want (from the phone or the Mac): your AI does it on the source folder, in its own chat."""
        from .. import devmode
        if not devmode.on() or not devmode.repo():
            return web.json_response({"error": "Turn on Developer mode and choose the source folder on the Mac first."},
                                     status=400)
        b = await request.json()
        err = await self._face_check(request, b)            # with Face ID Lock on, a change needs your face too
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        text = " ".join(str(b.get("text", "")).split())[:2000]
        if not text:
            return web.json_response({"error": "Say what should change."}, status=400)
        avail = runners.detected(self.cfg)                 # a coding AI on this Mac, whichever you picked for chat
        backend = "claude" if "claude" in avail else "codex" if "codex" in avail else ""
        if not backend:
            return web.json_response({"error": "Developer mode needs Claude Code or Codex on this Mac."}, status=400)
        db = self.core.db
        try:
            here = int(b.get("from_chat") or 0)                # sent from a chat with the Developer button
            again = int(b.get("to_dev") or 0)                  # an answer to the developer's question
        except (TypeError, ValueError):
            here = again = 0
        if here and (not db.get_chat(here) or devmode.is_dev_chat(here)):
            here = 0
        if again and not devmode.is_dev_chat(again):
            return web.json_response({"error": "That developer request is gone."}, status=404)
        atts = [str(x) for x in (b.get("attachments") or [])][:6]
        if again:
            cid = again
            tid, _ = await self.core.submit(text, "web", thread_id=cid, backend=backend, attachments=atts)
        else:
            cid = db.create_chat("Dev · " + text[:40])
            devmode.add_chat(cid, text)
            tid, _ = await self.core.submit(devmode.prompt(text) + (self._dev_context(here) if here else ""), "web",
                                            thread_id=cid, backend=backend, attachments=atts, label="Dev · " + text[:40])
        link = 0
        if here:                                           # in your chat: what you said, and the developer's progress
            link = db.create_task(0, text, None, "dev-link", None, here)
            db.update_task(link, status="done", label="",
                           result="```cards\n" + json.dumps([{"type": "dev", "chat": cid, "task": tid}]) + "\n```")
        return web.json_response({"chat": cid, "task": tid, "link": link})

    def _dev_context(self, chat: int) -> str:
        """The last few turns of the chat the change was asked from, so 'ordering still isn't good' means something.
        It's the owner's own conversation on their own Mac; it must never end up in the code."""
        rows = [t for t in self.core.db.chat_tasks(chat) if t["source"] != "dev-link"][-6:]
        if not rows:
            return ""
        turns = "\n".join(f"User: {(t['prompt'] or '')[:400]}\nYolkee: {(t['result'] or t['error_detail'] or '')[:700]}"
                          for t in rows)
        return ("\n\n[Asked from the user's chat. Its last turns, as an example of what went wrong. It's private: "
                "never copy any of it into code, tests, fixtures or commit messages; use made-up data.]\n" + turns)

    async def _dev_run(self, kind: str, fn) -> None:
        job = self._dev_job = {"kind": kind, "step": "Starting", "pct": 1, "error": "", "at": time.time(), "done": False}

        def log(m, pct=None):
            job["step"] = str(m).rstrip("…")
            if pct is not None:
                job["pct"] = max(int(pct), int(job.get("pct") or 0))
        try:
            await asyncio.to_thread(fn, log)
            job["step"] = "Restarting…"
        except Exception as e:
            job["error"] = str(e)[:400]
            log_ = logging.getLogger("yolkee.dev")
            log_.info("developer %s refused: %s", kind, str(e)[:6000])     # the whole reason, for fixing it
        job["done"] = True

    async def _dev_auto(self) -> None:
        """Install Updates Automatically: new saved changes in the source folder go in by themselves, once they've sat
        still for a minute, nothing is running, and the tests pass (apply checks). The phone follows on its own."""
        mem: dict = {}
        while True:
            eta = (self.__dict__.get("_dev_eta") or {}).get("at", 0)
            await asyncio.sleep(max(1.0, min(30.0, eta - time.time())) if eta else 30)   # right on time, not up to 30 s late
            try:
                if await self._dev_queued_tick():
                    continue
                await self._dev_auto_tick(mem)
            except Exception as e:
                log.info("developer auto-install skipped: %s", e)

    async def _dev_queued_tick(self) -> bool:
        """You tapped Restart & Update while the developer was still working: every saved change goes in together,
        once it's finished (nothing running, nothing unsaved), after the same tests. Given up after 2 hours."""
        from .. import devmode
        at = self.__dict__.get("_dev_queued") or 0
        if not at:
            return False
        if time.time() - at > 7200 or not devmode.on():
            self._dev_queued = 0
            return False
        src = devmode.repo()
        if self.core.running or (self.__dict__.get("_dev_job") or {}).get("done") is False or \
                (src and await asyncio.to_thread(devmode.unsaved, src)):
            return False
        self._dev_queued = 0
        log.info("developer: installing the update you asked for, now that the developer has finished")
        asyncio.create_task(self._dev_run("update", lambda log_: devmode.apply(self.core.db, log_)))
        return True

    async def _dev_auto_tick(self, mem: dict, settle: float = 60) -> str:
        from .. import devmode
        if not (devmode.on() and devmode.auto() and devmode.installed_app()):
            return "off"
        self._dev_eta = {}
        commits = await asyncio.to_thread(devmode.new_commits)
        if not commits:
            mem.clear()
            return "nothing"
        fresh = commits[0] != mem.get("seen")
        if fresh:                                          # still being saved: wait until it stops moving
            mem.update(seen=commits[0], since=time.time())
        from .. import call as _call
        on_call = any(time.time() - c["at"] < 120 for c in _call.CALLS.values())   # a call: a restart would cut it
        busy = bool(self.core.running) or on_call or (self.__dict__.get("_dev_job") or {}).get("done") is False
        dirty = await asyncio.to_thread(devmode.unsaved, devmode.repo())
        if fresh or time.time() - mem.get("since", 0) < settle or busy or dirty:   # the phone shows the countdown, or why it waits
            self._dev_eta = {"at": max(mem["since"] + settle, time.time() + (30 if busy or dirty else 0)),
                             "why": "you're on a call" if on_call and not self.core.running else "your AI is still working" if busy else "a change isn't saved yet" if dirty else ""}
            return "waiting"
        if await asyncio.to_thread(devmode.auto_blockers):   # tests, test settings, packages, security: your tap only
            self._dev_eta = {"at": time.time() + 86400, "why": "tap"}
            if mem.get("asked") != commits[0]:                # tell the phone once: one tap installs it
                mem["asked"] = commits[0]
                cid = await asyncio.to_thread(self._update_note, commits)
                await self._tell("A new Yolkee is ready", "It changes the parts that keep you safe, so it waits for "
                                 "your tap. Tap to install.", f"/#/chat/{cid}" if cid else "/#/dev", tag="dev-auto")
            return "waiting"
        log.info("developer: installing %s saved change(s) by itself", len(commits))
        await self._tell("Updating Yolkee", f"{len(commits)} new change{'s' if len(commits) > 1 else ''} · back in a moment",
                         "/#/dev", tag="dev-auto")
        await self._dev_run("update", lambda lg: devmode.apply(self.core.db, lg, by="auto"))
        job = self.__dict__.get("_dev_job") or {}
        if job.get("error"):
            await self._tell("Update didn't install", job["error"][:120], "/#/dev", tag="dev-auto")
            mem["since"] = time.time() + 3600                  # don't retry the same thing for an hour
            return "failed"
        return "installed"

    def _update_note(self, commits: list[str]) -> int:
        """A new version that waits for your tap, as a message in the Updates chat (+1 on Chat) with Update Now.
        One message while it waits: newer changes update it instead of adding another."""
        db = self.core.db
        try:
            cid = int(db.get_setting("updates_chat") or 0)
            if not cid or not db.get_chat(cid):
                cid = db.create_chat("Updates")
                db.set_setting("updates_chat", str(cid))
            lines = [c.split(" ", 1)[1] if " " in c else c for c in commits[:5]]
            more = f"\n- and {len(commits) - 5} more" if len(commits) > 5 else ""
            head = commits[0].split(" ", 1)[0]
            text = ("A new version of Yolkee is ready.\n\n" + "\n".join(f"- {x[:160]}" for x in lines) + more +
                    "\n\nIt changes parts that keep you safe, so it waits for your OK.\n\n```cards\n" +
                    json.dumps([{"type": "update", "head": head}]) + "\n```")
            from .. import devmode
            now = devmode.installed_head() or ""                 # one note per installed version
            tid = int(db.get_setting("updates_note") or 0)
            t = db.get_task(tid) if tid else None
            if not t or t["thread_id"] != cid or (db.get_setting("updates_note_for") or "") != now:
                tid = db.create_task(0, "Update", None, "yolkee", None, cid)
                db.set_setting("updates_note", str(tid))
                db.set_setting("updates_note_for", now)
            db.update_task(tid, status="done", label="Update", result=text)
            return cid
        except Exception as e:
            log.info("update note: %s", e)
            return 0

    async def dev_update(self, request: web.Request) -> web.Response:
        """Restart & Update (Face ID): tests pass → the current version is kept → the new code goes in → restart."""
        from .. import devmode
        b = await request.json()
        err = await self._face_check(request, b)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        if (self.__dict__.get("_dev_job") or {}).get("done") is False:
            return web.json_response({"error": "An update is already going."}, status=409)
        src = devmode.repo()
        from .. import call as _call
        busy = bool(self.core.running) or bool(src and await asyncio.to_thread(devmode.unsaved, src)) or \
            any(time.time() - c["at"] < 120 for c in _call.CALLS.values())
        if busy:                                           # the developer is still at work: install everything once it's done
            self._dev_queued = time.time()
            return web.json_response({"ok": True, "queued": True})
        asyncio.create_task(self._dev_run("update", lambda log: devmode.apply(self.core.db, log)))
        return web.json_response({"ok": True})

    async def dev_delete(self, request: web.Request) -> web.Response:
        """Delete a developer request (its conversation). What it already saved in the source folder stays."""
        from .. import devmode
        cid = int(request.match_info["cid"])
        if not devmode.is_dev_chat(cid):
            return web.json_response({"error": "Not a developer request."}, status=404)
        await self.core.delete_chat(cid)
        devmode.forget_chat(cid)
        return web.json_response({"ok": True})

    async def dev_clear(self, request: web.Request) -> web.Response:
        """Clear All: every developer request that isn't still working goes, in one tap. Saved changes stay."""
        from .. import devmode
        gone = [i["chat"] for i in devmode.items(self.core.db) if i["status"] != "running"]
        for cid in gone:
            await self.core.delete_chat(cid)
        devmode.forget_chats(gone)
        return web.json_response({"ok": True, "deleted": len(gone)})

    async def dev_undo(self, request: web.Request) -> web.Response:
        from .. import devmode
        b = await request.json()
        err = await self._face_check(request, b)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        asyncio.create_task(self._dev_run("undo", devmode.undo))
        return web.json_response({"ok": True})

    async def _quick(self, fn, fallback, wait: float = 1.5):
        """A slow Mac app (Mail) never holds a screen: answer within a moment, the lookup finishes in the background."""
        try:
            return await asyncio.wait_for(asyncio.shield(asyncio.ensure_future(asyncio.to_thread(fn))), wait)
        except Exception:
            return fallback

    async def list_approvals(self, request: web.Request) -> web.Response:
        out = []
        for a in self.core.db.pending_approvals():
            t = self.core.db.get_task(a["task_id"])
            pl = json.loads(a["payload"])
            out.append({"id": a["id"], "kind": a["kind"], "hash": a["hash"], "payload": pl,
                        "task_id": a["task_id"], "chat_id": t["thread_id"] if t else None,
                        "prompt": t["prompt"] if t else "", "mail_from": self.core.mail_from(),
                        "from": self.core.sends_from_now(pl) if a["kind"] == "send_email" else ""})
        return web.json_response({"approvals": out})
