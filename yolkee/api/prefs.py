"""This phone's own settings, plugins, and what Yolkee did by itself. Part of the web app (web.py), as a mixin of WebFrontend."""
import re

from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    COOKIE, asyncio, json, os, switches, web,
)


class PrefsRoutes:
    # ---- this phone's own settings, kept on the Mac too: an update or signing in again never resets them -------
    PREF_KEYS = {"yolkee.loc", "yolkee.sounds", "yolkee.theme", "yolkee.inmode", "yolkee.photoAsked", "yolkee.locask",
                 "yolkee.askHint", "yolkee.fold", "yolkee.sidechats", "yolkee.bpmode", "yolkee.ctauto", "yolkee.mealPhotos",
                 "yolkee.seen"}

    def _device_name(self, request: web.Request) -> str:
        row = self.core.db.session(request.cookies.get(COOKIE, ""))
        return (row["name"] if row is not None else "") or "this device"

    async def device_prefs(self, request: web.Request) -> web.Response:
        f = switches.home() / "device-prefs.json"
        try:
            allp = json.loads(f.read_text())
        except (OSError, ValueError):
            allp = {}
        name = self._device_name(request)
        if request.method == "POST":
            b = await request.json()
            got = {k: str(v)[:400] for k, v in (b.get("prefs") or {}).items() if k in self.PREF_KEYS and v is not None}
            gone = [k for k in (b.get("cleared") or []) if k in self.PREF_KEYS]
            cur = {**(allp.get(name) or {}), **got}
            for k in gone:
                cur.pop(k, None)
            allp[name] = cur
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(allp))
            os.chmod(f, 0o600)
        return web.json_response({"prefs": allp.get(name) or {}})

    # ---- skills (skills.py): know-how in SKILL.md files, yours and bundled -------------------------------------
    async def skills_view(self, request: web.Request) -> web.Response:
        from .. import skills
        if request.method == "POST":
            b = await request.json()
            name = str(b.get("name", ""))
            if not any(s["name"] == name for s in skills.listing()):
                return web.json_response({"error": "No such skill."}, status=404)
            skills.turn(name, bool(b.get("on")))
        return web.json_response({"skills": await asyncio.to_thread(skills.listing), "folder": "~/Yolkee/skills"})

    # ---- plugins (plugins.py): asks and routines anyone can add, no code ---------------------------------------
    async def plugins_view(self, request: web.Request) -> web.Response:
        from .. import plugins
        mine = await asyncio.to_thread(plugins.installed)
        have = {p["id"] for p in mine}
        return web.json_response({"installed": mine, "catalog": [p for p in await asyncio.to_thread(plugins.catalog)
                                                                  if p["id"] not in have],
                                  "caps": plugins.CAPS, "asks": await asyncio.to_thread(plugins.asks)})

    async def plugins_add(self, request: web.Request) -> web.Response:
        """Add a plugin: one from the community list (by id) or a yolkee-plugin.json you chose (at most 32 KB)."""
        from .. import plugins
        if (request.content_length or 0) > 32_000:
            return web.json_response({"error": "That file is too big for a plugin."}, status=413)
        b = await request.json()
        try:
            if b.get("id") and not b.get("manifest"):
                m = next((p for p in await asyncio.to_thread(plugins.catalog) if p["id"] == b["id"]), None)
                if not m:
                    raise plugins.PluginError("That plugin isn't in the list.")
            else:
                m = b.get("manifest")
                if isinstance(m, str):
                    m = json.loads(m)
            if b.get("check"):                            # just read it: what it is and what it can do
                return web.json_response({"plugin": plugins.validate(m)})
            p = await asyncio.to_thread(plugins.install, m)
        except (plugins.PluginError, ValueError) as e:
            return web.json_response({"error": str(e) or "That isn't a Yolkee plugin."}, status=400)
        from .. import activity
        activity.add("done", f"Added the plugin {p['name']}", area="plugins")
        return web.json_response({"plugin": p})

    async def plugins_edit(self, request: web.Request) -> web.Response:
        from .. import plugins
        b, pid = await request.json(), request.match_info["pid"]
        try:
            if b.get("remove"):
                await asyncio.to_thread(plugins.remove, pid)
            elif "on" in b:
                await asyncio.to_thread(plugins.set_on, pid, bool(b["on"]))
        except plugins.PluginError as e:
            return web.json_response({"error": str(e)}, status=400)
        return await self.plugins_view(request)

    # ---- activity (activity.py): what Yolkee did by itself, and what it may do without asking -------------------
    async def activity_view(self, request: web.Request) -> web.Response:
        from .. import activity, watch
        return web.json_response({"items": await asyncio.to_thread(activity.recent), "trust": activity.trust(),
                                  "always": activity.ALWAYS_ASK,
                                  "watching": [{k: w.get(k) for k in ("id", "label", "kind", "value")}
                                               for w in watch.items() if not w.get("done")]})

    async def usuals_view(self, request: web.Request) -> web.Response:
        from .. import usuals
        return web.json_response({"usuals": usuals.items()})

    async def usual_remove(self, request: web.Request) -> web.Response:
        from .. import usuals
        return web.json_response({"ok": usuals.remove(request.match_info["uid"])})

    async def usual_order(self, request: web.Request) -> web.Response:
        """Order Again: a request in its own chat, on your Mac's Chrome, following last time; paying is a card."""
        from .. import usuals
        u = usuals.get(request.match_info["uid"])
        if not u:
            return web.json_response({"error": "That usual isn't there anymore."}, status=404)
        cid = self.core.db.create_chat(f"{u['title']} · again"[:60])
        tid, _ = await self.core.submit(usuals.prompt(u), "web", thread_id=cid, label=f"Order {u['title']} again")
        return web.json_response({"chat": cid, "task": tid})

    # ------------------------------------------------------------------ Tasks: working now, and the ones that keep going (jobs.py)
    WEB_STEP = re.compile(r"^(Open|Click|Type|Read the page|Scroll|Choose|Go back|Search|Press|Look at the page)\b|https?://|"
                          r"\b[\w-]+\.(com|co|org|net|io|app|ai|gov|edu|cn)\b", re.I)

    def _working(self) -> list[dict]:
        db = self.core.db
        rows = db._x("SELECT * FROM tasks WHERE status IN ('running','queued','awaiting_approval') AND thread_id IS NOT NULL "
                     "AND source NOT IN ('helper','yolkee') ORDER BY id DESC LIMIT 20").fetchall()
        titles = {c["id"]: c["title"] for c in db.list_chats()}
        out = []
        for t in rows:
            steps = [e["text"] for e in db.events_for_task(t["id"]) if e["kind"] == "tool"]
            out.append({"id": t["id"], "chat_id": t["thread_id"], "chat": titles.get(t["thread_id"], ""),
                        "title": (t["label"] or "") if "label" in t.keys() and t["label"] else " ".join(t["prompt"].split())[:80],
                        "status": t["status"], "step": steps[-1] if steps else "", "steps": len(steps),
                        "since": t["created_at"], "web": any(self.WEB_STEP.search(s or "") for s in steps)})
        return out

    async def jobs_view(self, request: web.Request) -> web.Response:
        from .. import jobs, watch
        seen = {c["id"]: float(dict(c).get("seen_at") or 0) for c in self.core.db.list_chats()}
        js = [dict(j, fresh=bool(j.get("new_at")) and float(j["new_at"]) > seen.get(j.get("chat_id"), 0)) for j in jobs.view()]
        return web.json_response({"working": await asyncio.to_thread(self._working), "jobs": js,
                                  "days": jobs.DAYS, "letter": await asyncio.to_thread(self._letter),
                                  "watches": [w for w in watch.items() if not w.get("done")], "every": jobs.EVERY})

    def _letter(self) -> dict:
        """The morning letter, the built-in first routine: its time (off when paused) and what the last one said."""
        from .. import report
        last = next((r for r in report.recent(4) if r.get("kind") == "morning"), None)
        at = switches.get("brief_morning") or ""
        return {"on": bool(at), "at": at or switches.get("brief_morning_was") or "08:00",
                "last": (last or {}).get("summary", ""), "last_date": (last or {}).get("date", "")}

    async def jobs_add(self, request: web.Request) -> web.Response:
        from .. import jobs
        b = await request.json()
        from .. import reach
        cid = reach.main_chat(self.core.db)                 # its runs land in your one Chat
        t = self.core.db.get_task(int(b["from_task"])) if str(b.get("from_task", "")).isdigit() else None
        try:
            j = jobs.add(str(b.get("title", "")), str(b.get("prompt", "")), str(b.get("every", "")), cid,
                         str(b.get("at", "")), str(b.get("day", "")), notify=str(b.get("notify", "")),
                         act=str(b.get("act", "")), before=b.get("before"), from_chat=(t["thread_id"] if t else 0) or cid)
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        try:
            jobs.keep_files(getattr(getattr(self.core, "cfg", None), "work_root", None), j)   # kept while that chat is here
        except OSError:
            pass
        cid = jobs.own_chat(self.core.db, j)                # its own chat: the one it was talked through in, or a new one
        if b.get("now", True):                              # the first one right away, so you see it working
            jobs.update(j["id"], next_at=0)
            asyncio.create_task(jobs.tick(self.core, self._notify))
        return web.json_response({"job": j, "chat_id": cid})

    async def jobs_op(self, request: web.Request) -> web.Response:
        from .. import jobs
        jid = request.match_info["jid"]
        if request.method == "DELETE":
            return web.json_response({"ok": jobs.stop(jid)})
        b = await request.json()
        if jid == "letter":
            return await self._letter_op(str(b.get("op", "")))
        if b.get("op") == "run":
            j = jobs.update(jid, next_at=0)
            asyncio.create_task(jobs.tick(self.core, self._notify))
        elif b.get("op") == "chat":                         # open its own chat (made now if it has none)
            j = next((x for x in jobs.items() if x["id"] == jid), None)
            if j:
                jobs.own_chat(self.core.db, j)
        elif b.get("op") in ("forget", "keep"):             # a lesson in its Memory: remove it, or keep a waiting one
            j = jobs.forget(jid, str(b.get("mid", "")), keep=b["op"] == "keep")
        elif b.get("op") == "remember":                     # a lesson you type into its Memory yourself
            try:
                j = jobs.remember(jid, str(b.get("text", "")))
            except ValueError as e:
                return web.json_response({"error": str(e)}, status=400)
        elif b.get("op") in ("pause", "resume"):
            j = jobs.update(jid, on=b["op"] == "resume")
        elif b.get("op") == "edit":
            try:
                j = jobs.edit(jid, str(b.get("title", "")), str(b.get("prompt", "")), str(b.get("every", "")),
                              str(b.get("at", "")), str(b.get("day", "")), notify=str(b.get("notify", "")),
                              act=str(b.get("act", "")), before=b.get("before"))
            except ValueError as e:
                return web.json_response({"error": str(e)}, status=400)
        elif b.get("op") == "set":                          # Notify or Can act, a tap in the routine's details
            f = {k: b[k] for k, ok in (("notify", jobs.NOTIFY), ("act", jobs.ACT)) if b.get(k) in ok}
            if not f:
                return web.json_response({"error": "Nothing to change."}, status=400)
            j = jobs.update(jid, **f)
        else:
            return web.json_response({"error": "Unknown action."}, status=400)
        return web.json_response({"job": j}) if j else web.json_response({"error": "That routine is gone."}, status=404)

    async def _letter_op(self, op: str) -> web.Response:
        """Pause or resume the morning letter from its switch in Routines; its time comes back as it was."""
        if op == "pause":
            if switches.get("brief_morning"):
                switches.put("brief_morning_was", switches.get("brief_morning"))
            switches.put("brief_morning", "")
        elif op == "resume":
            switches.put("brief_morning", switches.get("brief_morning") or switches.get("brief_morning_was") or "08:00")
        else:
            return web.json_response({"error": "Unknown action."}, status=400)
        return web.json_response({"letter": await asyncio.to_thread(self._letter)})

    async def tab_dots(self, request: web.Request) -> web.Response:
        from .. import tabnews
        if request.method == "POST":
            b = await request.json()
            await asyncio.to_thread(tabnews.seen, self.core.db, str(b.get("tab", "")))
        return web.json_response(await asyncio.to_thread(tabnews.dots, self.core.db))

    async def watch_stop(self, request: web.Request) -> web.Response:
        from .. import watch
        return web.json_response({"ok": watch.stop(request.match_info["wid"])})

    async def activity_undo(self, request: web.Request) -> web.Response:
        from .. import activity
        b = await request.json()
        try:
            msg = await asyncio.to_thread(activity.undo, str(b.get("id", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        except Exception:
            return web.json_response({"error": "Couldn't put that back."}, status=400)
        return web.json_response({"ok": True, "message": msg})

    async def activity_trust(self, request: web.Request) -> web.Response:
        from .. import activity
        b = await request.json()
        try:
            activity.set_trust(str(b.get("key", "")), bool(b.get("on")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return await self.activity_view(request)

    async def logout(self, request: web.Request) -> web.Response:
        self.core.db.drop_session(request.cookies.get(COOKIE, ""))
        resp = web.json_response({"ok": True})
        resp.del_cookie(COOKIE, path="/")
        resp.headers["Clear-Site-Data"] = '"storage"'          # what this phone kept for offline goes too
        return resp
