"""Your own tabs (customtabs.py). Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    asyncio, log, switches, web,
)


class TabRoutes:
    # ---- your own tabs (customtabs.py): a template filled in from what you say, never code ----
    async def ctabs_list(self, request: web.Request) -> web.Response:
        from .. import customtabs
        return web.json_response({"tabs": [{**t, "permissions": customtabs.permissions(t), "due": customtabs.due(t)}
                                           for t in customtabs.items()],
                                  "icons": customtabs.ICONS, "colors": customtabs.COLORS})

    async def ctabs_draft(self, request: web.Request) -> web.Response:
        """What you said → a tab to look at (not added yet). Only your words go to the AI."""
        from .. import customtabs
        b = await request.json()
        try:
            t = await customtabs.draft(self.core, str(b.get("text", "")), b.get("base") if isinstance(b.get("base"), dict) else None)
        except customtabs.TabError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"tab": t, "permissions": customtabs.permissions(t)})

    async def ctabs_save(self, request: web.Request) -> web.Response:
        from .. import customtabs
        b = await request.json()
        try:
            t = await asyncio.to_thread(customtabs.save, b.get("tab") or {}, str(b.get("id") or ""))
        except (customtabs.TabError, ValueError, TypeError) as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"tab": t})

    async def ctabs_view(self, request: web.Request) -> web.Response:
        from .. import customtabs
        try:
            return web.json_response(await asyncio.to_thread(customtabs.view, request.match_info["tid"]))
        except customtabs.TabError as e:
            return web.json_response({"error": str(e)}, status=404)

    async def ctabs_state(self, request: web.Request) -> web.Response:
        from .. import customtabs
        b = await request.json()
        try:
            return web.json_response(await asyncio.to_thread(customtabs.set_state, request.match_info["tid"], int(b.get("block", -1)),
                                                             str(b.get("kind", "")), b.get("value")))
        except (customtabs.TabError, ValueError, TypeError, OverflowError) as e:
            return web.json_response({"error": str(e) or "Couldn't save that."}, status=400)

    async def ctabs_remove(self, request: web.Request) -> web.Response:
        from .. import customtabs
        if not await asyncio.to_thread(customtabs.remove, request.match_info["tid"]):
            raise web.HTTPNotFound()
        return web.json_response({"ok": True})

    async def goals_suggest(self, request: web.Request) -> web.Response:
        """✨ Yolkee reads what it knows about you and proposes a few goals; you pick and set the times."""
        from .. import goals
        try:
            out = await goals.suggest(self.core)
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=503)
        return web.json_response({"goals": out})

    async def goals_check(self, request: web.Request) -> web.Response:
        """Tap the circle on Goals: done today (or undo). Returns the new score for the celebration."""
        from .. import goals
        b = await request.json() if request.can_read_body else {}
        try:
            sc = await asyncio.to_thread(goals.checkin, request.match_info["gid"], str(b.get("status", "done")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        self._fresh("home")
        return web.json_response(sc)

    async def goals_done(self, request: web.Request) -> web.Response:
        from .. import goals
        body = await request.json() if request.can_read_body else {}
        if not goals.set_done(request.match_info["gid"], body.get("done", True) is not False):
            raise web.HTTPNotFound()
        return web.json_response({"ok": True})

    async def goals_remove(self, request: web.Request) -> web.Response:
        from .. import goals
        if not goals.remove(request.match_info["gid"]):
            raise web.HTTPNotFound()
        return web.json_response({"ok": True})

    async def logins_save(self, request: web.Request) -> web.Response:
        """After you sign in on your own phone or Mac: keep that login in the Keychain so Yolkee can use it too.
        Signed in with Google or Apple: just the site and which one (no password)."""
        from .. import logins
        body = await request.json()
        url, user, pw = str(body.get("url", ""))[:300], str(body.get("username", ""))[:200].strip(), str(body.get("password", ""))
        if pw:
            err = await self._face_check(request, body)
            if err:
                return web.json_response({"error": err, "face": True}, status=403)
        if not logins.site_of(url):
            return web.json_response({"error": "Which website?"}, status=400)
        if pw and not user:
            return web.json_response({"error": "Add the email or username too."}, status=400)
        via = str(body.get("via", ""))[:12] if not pw else ""
        row = await asyncio.to_thread(logins.put, url, user or (via.title() if via else ""), pw)
        pw = ""
        log.info("login saved for %s%s", row["site"], f" (via {via})" if via else "")
        return web.json_response({"ok": True, **row, "task": await self._learn_site(row["site"]) if body.get("learn") else None})

    async def logins_remove(self, request: web.Request) -> web.Response:
        from .. import logins
        await asyncio.to_thread(logins.remove, request.match_info["lid"])
        return web.json_response({"ok": True})

    async def logins_reveal(self, request: web.Request) -> web.Response:
        """Seeing a saved password needs Face ID on the phone, or being at the Mac."""
        from .. import logins
        body = await request.json()
        err = await self._face_check(request, body, required=True)      # seeing a password always needs Face ID
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        lid = request.match_info["lid"]
        if not logins.get(lid):
            raise web.HTTPNotFound()
        return web.json_response({"password": await asyncio.to_thread(logins.password, lid)})

    def _signin_task(self, aid) -> int | None:
        """The task behind an open sign-in request (None if it's closed)."""
        if not aid:
            return 0
        ap = self.core.db.get_approval(int(aid))
        if not ap or ap["kind"] != "signin" or ap["status"] != "pending":
            return None
        return ap["task_id"]

    async def browser_sso_options(self, request: web.Request) -> web.Response:
        """Google / Apple sign-in offered on the page Yolkee is on (for the sign-in card)."""
        task = self._signin_task(request.query.get("aid") or 0)
        if task is None:
            return web.json_response({"options": []})
        try:
            opts = await asyncio.wait_for(self.browser.sso_options(task), 6)
        except Exception:
            opts = []
        return web.json_response({"options": opts})

    async def browser_sso(self, request: web.Request) -> web.Response:
        """You tapped Continue with Google/Apple: click it on the page. No password involved."""
        body = await request.json()
        task = self._signin_task(body.get("aid") or 0)
        if task is None:
            return web.json_response({"error": "This sign-in request isn't open anymore."}, status=409)
        kind = str(body.get("kind", ""))
        if kind not in ("google", "apple"):
            return web.json_response({"error": "Unknown sign-in."}, status=400)
        res = await self._phone_browser(self.browser.sso_click(kind, task))
        if res.get("ok") and body.get("aid"):
            self.core.db.finish_approval(int(body["aid"]), "done", f"Signed in with {kind.capitalize()}")
        return web.json_response(res)

    async def browser_signin_saved(self, request: web.Request) -> web.Response:
        """One tap: Yolkee types the saved login from the Keychain into the site. The AI never sees it."""
        from .. import logins
        body = await request.json()
        err = await self._face_check(request, body)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        row = logins.get(str(body.get("id", "")))
        if not row:
            return web.json_response({"error": "That saved login is gone."}, status=404)
        if row.get("nopw"):
            return web.json_response({"error": "No password is saved for this login. Sign in yourself; it'll be saved."}, status=409)
        task = 0
        if body.get("aid"):
            ap = self.core.db.get_approval(int(body["aid"]))
            if not ap or ap["kind"] != "signin" or ap["status"] != "pending":
                return web.json_response({"error": "This sign-in request isn't open anymore."}, status=409)
            task = ap["task_id"]
        from ..browser import host_ok, host_of
        here = (await self.browser.checkout_facts(task)).get("url", "")
        if not host_ok(host_of(here), row.get("host", ""), row["site"]):
            return web.json_response({"error": f"The page isn't {row['site']} anymore. Nothing was typed."}, status=409)
        pw = await asyncio.to_thread(logins.password, row["id"])
        if not pw:
            return web.json_response({"error": "The password isn't in the Keychain anymore. Sign in yourself; it'll be saved."}, status=409)
        res = await self._phone_browser(self.browser.sign_in(row["username"], pw, row.get("host", ""), row["site"], task))
        pw = ""
        if res.get("ok"):
            logins.touch(row["id"])
            from .. import healthrecords
            healthrecords.mark_signed_in(row["site"])
            if body.get("aid"):
                self.core.db.finish_approval(int(body["aid"]), "done", "")
        return web.json_response(res)


    async def contacts_auto(self, request: web.Request) -> web.Response:
        """Fill your addresses from your Apple card automatically; return your phones and emails to pick from."""
        from .. import contacts
        body = await request.json() if request.can_read_body else {}
        try:
            card = await asyncio.to_thread(contacts.my_card)
        except contacts.ContactsError as e:
            return web.json_response({"error": str(e)}, status=400)
        switches.put("perm_contacts", True)
        prof = self.core.identity.profile()
        used = set()
        for a in card["addresses"]:
            label = a["label"] if a["label"] not in used else next((x for x in ("Home", "Work", "Other") if x not in used), None)
            if not label:
                break
            used.add(label)
            if body.get("overwrite") or not prof["addresses"].get(label):
                prof = self.core.identity.set_address(label, a.get("fields") or a["address"])
        return web.json_response({"profile": prof, "phones": card["phones"], "emails": card["emails"],
                                  "name": card.get("name", "")})


    async def browser_code(self, request: web.Request) -> web.Response:
        """A one-time code the site texted or emailed you, typed into the page."""
        body = await request.json()
        res = await self._phone_browser(self.browser.enter_code(str(body.get("code", ""))[:12]))
        if body.get("aid") and res.get("ok"):
            self.core.db.finish_approval(int(body["aid"]), "done", "")
        return web.json_response(res)
