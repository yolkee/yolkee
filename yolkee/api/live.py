"""Live updates to every open page (SSE) and notifications. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    asyncio, json, setup_check, switches, web,
)


class LiveRoutes:
    # ------------------------------------------------------------------ live updates (SSE)
    async def on_core_event(self, kind: str, tid: int, data: dict) -> None:
        msg = {"type": kind, "task_id": tid}
        if kind == "step":
            msg["text"] = data.get("text", "")
        if kind == "approval":
            msg["message"] = data.get("message", "")
        for q in list(self.clients):
            if q.qsize() < 200:
                q.put_nowait(msg)
        if kind == "finished" and self._reachable():
            asyncio.create_task(self.notify(tid))
        if kind == "step" and self._reachable() and str(data.get("text", "")).startswith(("Ask you to sign in", "Ask you to approve", "Ask you to add a card")):
            t = self.core.db.get_task(tid)
            name = self.core.identity.fields().get("name") or "Yolkee"
            url = f"/#/chat/{t['thread_id']}" if t and t["thread_id"] else "/#/chats"
            asyncio.create_task(self._tell(name, data["text"].replace("Ask you to", "Please") + ".", url, tag=f"ask-{tid}"))
        if kind == "step" and self._reachable() and str(data.get("text", "")).startswith("Ask to use your "):
            what = data["text"][len("Ask to use your "):]
            name = self.core.identity.fields().get("name") or "Yolkee"
            t = self.core.db.get_task(tid)
            url = f"/#/chat/{t['thread_id']}" if t and t["thread_id"] else "/#/chats"
            asyncio.create_task(self._tell(name, f"Can I use your {what}? Tap to answer.", url, tag=f"ask-{tid}"))

    def _badge_count(self) -> int:
        """The number on the app icon: chats with something new, and what's waiting for your OK."""
        chats = [dict(c) for c in self.core.db.list_chats()]
        return sum(1 for c in chats if c.get("unread") or int(c.get("pending") or 0) > 0)

    def _reachable(self) -> bool:
        return bool(self.push and self.push.devices()) or bool(switches.get("text_me"))

    # what's on screen right now: a chat you're looking at doesn't also buzz you with what you're reading
    HERE_FOR = 45

    async def presence(self, request: web.Request) -> web.Response:
        import time as _t
        b = await request.json()
        here = self.__dict__.setdefault("_here", {})
        dev = str(b.get("device") or "")[:40]
        try:
            here[dev] = (int(b.get("chat") or 0), _t.time())
        except (TypeError, ValueError):
            here.pop(dev, None)
        if b.get("visible"):                                            # when you last had Yolkee open (daily.py's hello)
            try:
                (switches.home() / "home" / "seen.json").write_text(json.dumps({"at": _t.time()}))
            except OSError:
                pass
        if b.get("visible") and 5 <= _t.localtime().tm_hour < 11:      # opened this morning: you're up (daily.up)
            import json as _j
            p = switches.home() / "home" / "awake.json"
            day = _t.strftime("%Y-%m-%d")
            try:
                if _j.loads(p.read_text()).get("day") == day:
                    return web.json_response({"ok": True})
            except (OSError, ValueError):
                pass
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(_j.dumps({"day": day, "at": _t.time()}))
        return web.json_response({"ok": True})

    def _seeing(self, url: str) -> bool:
        import re as _re
        import time as _t
        m = _re.search(r"#/chat/(\d+)", url or "")
        if not m:
            return False
        cid = int(m.group(1))
        return any(c == cid and _t.time() - at < self.HERE_FOR for c, at in self.__dict__.get("_here", {}).values())

    async def _tell(self, title: str, body: str, url: str = "/", tag: str = "") -> None:
        """Yolkee's own news (done, needs you): a notification where they're on, and with Text Me on, a text in
        your chat with yourself too, so you hear it even with the app closed. Not when that chat is on your screen."""
        if getattr(self, "_seeing", None) and self._seeing(url):
            return
        if self.push:
            try:
                badge = self._badge_count()
            except Exception:
                badge = None
            await self.push.send(title, body, url, tag=tag, badge=badge)
        if not switches.get("text_me"):
            return
        from .. import textme
        if tag.startswith("task-") and tag[5:].isdigit() and (t := self.core.db.get_task(int(tag[5:]))) \
                and t["thread_id"] == textme.state().get("chat"):
            return                                         # asked by text: the answer is already there
        base = self.cfg.web_url or setup_check.saved_phone_url(self.cfg)
        name = self.core.identity.fields().get("name") or "Yolkee"
        text = (body if title == name else f"{title}: {body}") + (f" {base}{url}" if base and url != "/" else "")
        await asyncio.to_thread(textme.tell, text, tag)

    async def notify(self, tid: int) -> None:
        """A short notification when a task needs you or is done."""
        t = self.core.db.get_task(tid)
        if not t or t["status"] == "cancelled" or t["prompt"].startswith("This is a connection test") or t["source"] == "helper":
            return                                         # a helper reports to its request, never to you
        if t["source"] in ("job", "yolkee"):               # a repeating task or Yolkee's own line: each tells you itself,
            return                                         # through the Gate (quiet nights, a few a day, never twice)
        from .. import devmode
        if devmode.is_dev_chat(t["thread_id"]):            # Developer mode: ready to install, or it needs you
            text, mark = devmode.clean_result(t["result"] or "")
            title = (devmode.title_of(t["result"] or "")
                     or devmode.state().get("meta", {}).get(str(t["thread_id"]), {}).get("text") or "Your change")[:60]
            done = t["status"] == "done" and mark != "NEED_ME"
            await self._tell("Ready · Restart & Update?" if done else "Developer · needs you", title, f"/#/dev/{t['thread_id']}",
                             tag=f"dev-{t['thread_id']}")
            return
        name = self.core.identity.fields().get("name") or "Yolkee"
        url = f"/#/chat/{t['thread_id']}" if t["thread_id"] else "/#/chats"
        if t["prompt"].startswith("Help me buy ") and t["status"] == "done":    # a guided shopping search: open its picks
            from .. import shopping
            s = next((x for x in shopping.searches() if x.get("task") == tid), None)
            if s:
                lows = [r["low"] for r in s["results"] if r.get("low")]
                body = (f"{len(s['results'])} picks for {s['q']}" + (f", from ${min(lows):,.2f}" if lows else "")) if s["results"] \
                    else f"I couldn't find good picks for {s['q']}. Tap to try again."
                await self._tell("Your picks are ready" if s["results"] else name, body, f"/#/shopping?s={s['id']}",
                                 tag=f"shop-{s['id']}")
                return
        if t["status"] == "awaiting_approval":
            a = self.core.db.approvals_for_task(tid, "pending")
            subj = json.loads(a[0]["payload"]).get("subject", "") if a else ""
            title, body = name, f"An email is ready for your OK: {subj}" if subj else "Something is waiting for your OK."
        elif t["status"] == "done":
            first = next((ln.strip() for ln in (t["result"] or "").splitlines() if ln.strip()), "All done.")
            title, body = name, first
        else:
            title, body = name, "Couldn't finish: " + (t["error_text"] or "something went wrong").splitlines()[0]
        await self._tell(title, body, url, tag=f"task-{tid}")

    async def stream(self, request: web.Request) -> web.StreamResponse:
        resp = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache",
                                           "X-Accel-Buffering": "no"})
        await resp.prepare(request)
        q: asyncio.Queue = asyncio.Queue()
        self.clients.add(q)
        try:
            await resp.write(b"retry: 3000\n\n")
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=20)
                    await resp.write(f"data: {json.dumps(msg, ensure_ascii=False)}\n\n".encode())
                except asyncio.TimeoutError:
                    await resp.write(b": ping\n\n")
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        finally:
            self.clients.discard(q)
        return resp


    # ------------------------------------------------------------------ notifications
    async def push_key(self, request: web.Request) -> web.Response:
        if not self.push:
            return web.json_response({"error": "Notifications aren't available on this Mac."}, status=400)
        return web.json_response({"key": self.push.public_key})

    async def push_subscribe(self, request: web.Request) -> web.Response:
        if not self.push:
            return web.json_response({"error": "Notifications aren't available on this Mac."}, status=400)
        body = await request.json()
        try:
            self.push.add(body.get("subscription") or {}, str(body.get("device", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        name = self.core.identity.fields().get("name") or "Yolkee"
        asyncio.create_task(self.push.send(name, "Notifications are on.",
                                           "/#/settings", tag="hello"))
        return web.json_response({"ok": True})

    async def push_unsubscribe(self, request: web.Request) -> web.Response:
        body = await request.json()
        if self.push:
            self.push.remove(str(body.get("endpoint", "")))
        return web.json_response({"ok": True})
