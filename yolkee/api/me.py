"""Who you are: identity, memory, private info, people and groups, contacts, send-from. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    COOKIE, agent, asyncio, json, mailer, re, switches, time,
    web,
)


class MeRoutes:
    # ------------------------------------------------------------------ identity & memory
    async def get_identity(self, request: web.Request) -> web.Response:
        idt = self.core.identity
        return web.json_response({"fields": idt.fields(), "soul": idt.read("soul"), "memory": idt.facts(),
                                  "folder": str(idt.dir)})

    async def set_identity(self, request: web.Request) -> web.Response:
        body = await request.json()
        f = self.core.identity.set_fields(body.get("name"), body.get("vibe"), body.get("tagline"), body.get("hat"),
                                          body.get("persona"), body.get("color"))
        if body.get("color"):                    # Chrome's Yolkee icon and tab group follow the colour
            asyncio.ensure_future(self.chrome.recolor(self.cfg.web_port))
        return web.json_response({"ok": True, "fields": f})

    async def onboard(self, request: web.Request) -> web.Response:
        body = await request.json()
        you = " ".join(str(body.get("user_name", "")).split())[:60]
        agent = " ".join(str(body.get("agent_name", "")).split())[:40]
        if agent:
            self.core.identity.set_fields(name=agent)
        if you:
            self.core.identity.remember(f"Name: {you}")
            self.core.identity.set_profile({"Name": you})
        self.core.db.set_setting("onboarded", "1")
        return web.json_response({"ok": True, "fields": self.core.identity.fields()})

    async def set_soul(self, request: web.Request) -> web.Response:
        body = await request.json()
        try:
            self.core.identity.write("soul", str(body.get("text", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True})

    async def reset_soul(self, request: web.Request) -> web.Response:
        self.core.identity.reset("soul")
        return web.json_response({"ok": True, "soul": self.core.identity.read("soul")})

    async def add_memory(self, request: web.Request) -> web.Response:
        body = await request.json()
        ok, msg = self.core.identity.remember(str(body.get("text", "")))
        self._fresh("knowledge")
        return web.json_response({"ok": ok, "message": msg, "memory": self.core.identity.facts()}, status=200 if ok else 400)

    async def edit_memory(self, request: web.Request) -> web.Response:
        body = await request.json()
        try:
            self.core.identity.edit_fact(int(request.match_info["idx"]), str(body.get("text", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        self._fresh("knowledge")
        return web.json_response({"ok": True, "memory": self.core.identity.facts()})

    async def experience_get(self, request: web.Request) -> web.Response:
        """How many examples the model on this Mac has learned from (never their text: that stays in the file)."""
        from .. import experience
        return web.json_response({"count": len(experience.all_lessons())})

    async def experience_clear(self, request: web.Request) -> web.Response:
        from .. import experience
        experience.clear()
        return web.json_response({"count": 0})

    async def privacy_get(self, request: web.Request) -> web.Response:
        """Which kinds of private notes cloud AI may see without asking (the user said Always)."""
        from .. import privacy
        return web.json_response({"always": [{"id": k, "label": privacy.LABELS[k]} for k in privacy.always()
                                             if k in privacy.LABELS]})

    async def privacy_set(self, request: web.Request) -> web.Response:
        from .. import privacy
        body = await request.json()
        cat = str(body.get("category", ""))
        if cat not in privacy.LABELS:
            return web.json_response({"error": "No such kind."}, status=400)
        if body.get("always"):                         # turning sharing on is only ever done from the card itself
            return web.json_response({"error": "Allow it from the card when an AI asks."}, status=400)
        privacy.set_always(cat, False)
        return await self.privacy_get(request)

    async def confirm_memory(self, request: web.Request) -> web.Response:
        """The user says an AI's guess is right: from now on it counts as theirs."""
        try:
            self.core.identity.confirm_fact(int(request.match_info["idx"]))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        self._fresh("knowledge")
        return web.json_response({"ok": True, "memory": self.core.identity.facts()})

    async def delete_memory(self, request: web.Request) -> web.Response:
        try:
            self.core.identity.forget(int(request.match_info["idx"]))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        self._fresh("knowledge")
        return web.json_response({"ok": True, "memory": self.core.identity.facts()})

    # ------------------------------------------------------------------ about you + private info
    async def _face_check(self, request: web.Request, body: dict, required: bool = False, recent: float = 0) -> str:
        """'' if OK. On the Mac itself: Touch ID (or the Mac password). Elsewhere, once Face ID Lock is on anywhere,
        sensitive actions need a fresh Face ID from a device that has it. required=True: no Face ID set up at all
        also means no (except on the Mac, which confirms with Touch ID). recent: a Face ID on this device within that
        many seconds is enough (sending a message right after unlocking shouldn't ask twice)."""
        from .. import webauthn
        any_lock = any(r["passkey"] for r in self.core.db.list_sessions())
        if self.on_mac(request) and not any_lock and not required:
            return ""                           # no lock turned on: same as the phone, your OK is enough
        if self.on_mac(request) and not isinstance(body.get("face"), dict):
            from .. import macauth
            ok = await asyncio.to_thread(macauth.confirm, "confirm it's you")
            if ok is not None:                  # None: this Mac can't ask, so the usual Face ID rules apply
                return "" if ok else "Not confirmed."
        tok = request.cookies.get(COOKIE, "")
        row = self.core.db.session(tok)
        any_face = any(r["passkey"] for r in self.core.db.list_sessions())
        if not any_face:
            return "This needs Face ID Lock on your iPhone." if required else ""
        if not row or not row["passkey"]:
            return "Do this on the iPhone that has Face ID Lock."
        f = body.get("face") or {}
        if not isinstance(f, dict) or not f:
            if recent and time.time() - json.loads(row["passkey"]).get("face_at", 0) < recent:
                return ""
            return "Confirm with Face ID."
        cred = json.loads(row["passkey"])
        rp_id, origins = self._rp(request)
        try:
            count = webauthn.verify_assertion(cred, str(f.get("id", "")), str(f.get("clientDataJSON", "")),
                                              str(f.get("authenticatorData", "")), str(f.get("signature", "")),
                                              self._take_challenge(request), rp_id, origins)
        except ValueError as e:
            return f"Face ID didn't match: {e}"
        cred.update(count=count, face_at=time.time())
        self.core.db.update_session(tok, passkey=json.dumps(cred))
        return ""

    async def get_profile(self, request: web.Request) -> web.Response:
        from .. import vault
        p = self.core.identity.profile()
        return web.json_response({**p, **self.core.identity.name_parts(), "vault": vault.items(), "suggested": vault.SUGGESTED})

    async def set_name(self, request: web.Request) -> web.Response:
        """First and last name, typed by you (iPhone can fill them from your contact card)."""
        b = await request.json()
        n = self.core.identity.set_name(b.get("first", ""), b.get("last", ""))
        self._fresh("knowledge", "home")
        return web.json_response(n)

    async def set_profile(self, request: web.Request) -> web.Response:
        body = await request.json()
        return web.json_response(self.core.identity.set_doc(str(body.get("doc", ""))))

    async def profile_file(self, request: web.Request) -> web.Response:
        return web.Response(text=self.core.identity.read("user"), content_type="text/markdown",
                            headers={"Content-Disposition": 'attachment; filename="USER.md"', "Cache-Control": "no-store"})

    async def verify_start(self, request: web.Request) -> web.Response:
        from .. import verify
        body = await request.json()
        kind = str(body.get("kind", ""))
        try:
            value = await asyncio.to_thread(verify.start, kind, str(body.get("value", "")), self.core.mail_from())
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True, "value": value})

    async def verify_check(self, request: web.Request) -> web.Response:
        from .. import verify
        body = await request.json()
        kind = str(body.get("kind", ""))
        try:
            value = verify.check(kind, str(body.get("code", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response(self.core.identity.set_verified(kind, value))

    async def verify_remove(self, request: web.Request) -> web.Response:
        kind = request.match_info["kind"]
        if kind not in ("phone", "email"):
            raise web.HTTPNotFound()
        return web.json_response(self.core.identity.set_verified(kind, ""))

    async def circle_view(self, request: web.Request) -> web.Response:
        """Your people (partner, children, parents…): what helps Yolkee book and plan for them."""
        from .. import circle
        me = " ".join(x for x in self.core.identity.name_parts().values() if x)
        await asyncio.to_thread(circle.tidy, me)
        return web.json_response({"people": await asyncio.to_thread(circle.view), "relations": list(circle.RELATIONS),
                                  "you": {"name": me, "private": await asyncio.to_thread(circle.you)}})

    async def circle_add(self, request: web.Request) -> web.Response:
        from .. import circle
        try:
            r = await asyncio.to_thread(circle.add, await request.json())
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"person": r})

    async def circle_op(self, request: web.Request) -> web.Response:
        from .. import circle
        pid = request.match_info["pid"]
        if request.method == "DELETE":
            return web.json_response({"ok": await asyncio.to_thread(circle.remove, pid)})
        try:
            r = await asyncio.to_thread(circle.update, pid, await request.json())
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"person": r}) if r else web.json_response({"error": "They're not in your people."}, status=404)

    def _whose(self, p: dict) -> dict:
        """Whose ID: yours, one of your people's, or someone new (by the name on it)."""
        from .. import circle
        low = lambda x: " ".join(str(x or "").lower().split())
        first, last = low(p.get("given", "")).split(" ")[0:1] or [""], low(p.get("surname", ""))
        mine = self.core.identity.name_parts()
        if low(mine.get("last")) == last and low(mine.get("first")) in (first[0], low(p.get("given"))):
            return {"kind": "me", "name": p.get("name", "")}
        for r in circle.items():
            n = low(r["name"])
            if last and last in n.split() and (not first[0] or first[0] in n.split()):
                return {"kind": "person", "id": r["id"], "name": r["name"]}
        return {"kind": "new", "name": p.get("name", "")}

    async def passport_read(self, request: web.Request) -> web.Response:
        """A photo of an ID (passport, ID card, driver's license), read on this Mac by code, never by an AI, and
        never stored; the details back, and whose it looks like."""
        from .. import passport
        form = await request.post()
        f = form.get("file")
        if f is None or not hasattr(f, "file"):
            return web.json_response({"error": "Add a photo of the ID."}, status=400)
        data = f.file.read(20 * 1024 * 1024 + 1)
        if len(data) > 20 * 1024 * 1024:
            return web.json_response({"error": "That photo is too big."}, status=400)
        p = await asyncio.to_thread(passport.read_image, data, "." + str(getattr(f, "filename", "x.jpg")).rsplit(".", 1)[-1])
        del data
        if not p:
            return web.json_response({"error": "Couldn't read an ID in this photo. You can type the details instead."}, status=422)
        return web.json_response({"passport": p, "whose": self._whose(p)})

    async def passport_save(self, request: web.Request) -> web.Response:
        """Save what was read: yours, one of your people's, or a new person (added to your people)."""
        from .. import circle, passport
        b = await request.json()
        p = {k: str((b.get("passport") or {}).get(k) or "")[:80] for k in ("number", "expiry", "birth", "name", "nationality", "state")}
        doc = str((b.get("passport") or {}).get("doc") or "Passport")
        p["doc"] = doc if doc in passport.FIELDS else "Passport"
        to = str(b.get("to") or "")
        try:
            if to == "me":
                saved = await asyncio.to_thread(passport.save, p, "",
                                                " ".join(x for x in self.core.identity.name_parts().values() if x))
                who = "you"
            else:
                r = next((x for x in circle.items() if x["id"] == to), None)
                if not r:
                    r = await asyncio.to_thread(circle.add, {"name": p["name"] or "Someone", "relation": str(b.get("relation") or ""),
                                                             "birthday": p["birth"]})
                elif p["birth"] and not r.get("birthday"):
                    await asyncio.to_thread(circle.update, r["id"], {"birthday": p["birth"]})
                saved = await asyncio.to_thread(passport.save, p, r["name"])
                who = r["name"]
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True, "saved": saved, "who": who})

    async def vault_add(self, request: web.Request) -> web.Response:
        from .. import vault
        body = await request.json()
        try:
            item = await asyncio.to_thread(vault.put, str(body.get("label", "")), str(body.get("value", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        except Exception:
            return web.json_response({"error": "Couldn't save it to the Keychain."}, status=500)
        return web.json_response({"ok": True, "item": item, "vault": vault.items()})

    async def vault_remove(self, request: web.Request) -> web.Response:
        from .. import vault
        await asyncio.to_thread(vault.remove, request.match_info["key"])
        return web.json_response({"ok": True, "vault": vault.items()})

    async def vault_reveal(self, request: web.Request) -> web.Response:
        from .. import vault
        key = request.match_info["key"]              # signed in to Yolkee is enough to see your own details; the AI
        if not any(r["key"] == key for r in vault.items()):    # still asks each time it wants to use one
            return web.json_response({"error": "Not found"}, status=404)
        return web.json_response({"value": await asyncio.to_thread(vault.get, key)})


    async def accounts_view(self, request: web.Request) -> web.Response:
        from .. import accounts
        if request.query.get("fresh") == "1":
            g = await asyncio.to_thread(accounts.google, True)
            self.__dict__.setdefault("_cache", {})["google"] = {"v": g, "t": time.time()}
        else:
            g = await self._swr("google", accounts.google, 60)
        return web.json_response({**g, "drive_on": bool(switches.get("drive")), "here": self.on_mac(request),
                                  "mail_on": bool(switches.get("mail")), "calendar_on": bool(switches.get("perm_calendar"))})

    # ------------------------------------------------------------------ import from Apple Contacts
    async def contacts_me(self, request: web.Request) -> web.Response:
        from .. import contacts
        try:
            card = await asyncio.to_thread(contacts.my_card)
        except contacts.ContactsError as e:
            return web.json_response({"error": str(e) + ("" if self.on_mac(request) else " (The pop-up appears on your Mac.)")},
                                     status=400)
        switches.put("perm_contacts", True)
        return web.json_response(card)

    async def contacts_import(self, request: web.Request) -> web.Response:
        """Save the addresses you picked from your card (Home / Work / Other)."""
        body = await request.json()
        prof = None
        for item in (body.get("addresses") or [])[:3]:
            label, value = str(item.get("label", "")), str(item.get("address", ""))
            if label in ("Home", "Work", "Other") and value.strip():
                prof = self.core.identity.set_address(label, item.get("fields") or value)
        return web.json_response(prof or self.core.identity.profile())


    # ------------------------------------------------------------------ send from (Inbox)
    async def send_from_view(self, request: web.Request) -> web.Response:
        """The addresses Mail can send from and the ways Messages can, and which ones Yolkee uses."""
        from .. import messages
        mail = await self._quick(mailer.accounts, [], 4)
        try:
            texts = await asyncio.to_thread(messages.accounts)
        except Exception:
            texts = []
        mf = self.core.mail_from() or (mail[0]["email"] if mail else "")
        tf = str(switches.get("text_from") or "")
        if tf and not any(t["id"] == tf for t in texts):
            tf = ""
        return web.json_response({"mail": mail, "mail_from": mf, "texts": texts,
                                  "text_from": tf or next((t["id"] for t in texts if t["kind"] == "iMessage"), "")})

    async def send_from_set(self, request: web.Request) -> web.Response:
        b = await request.json()
        if "mail_from" in b:
            v = str(b["mail_from"] or "").strip().lower()
            if v and "@" not in v:
                return web.json_response({"error": "That isn't an email address."}, status=400)
            switches.put("mail_from", v)
        if "text_from" in b:
            switches.put("text_from", re.sub(r"[^\w:;.@+-]", "", str(b["text_from"] or ""))[:120])
        return web.json_response({"ok": True})

    # ------------------------------------------------------------------ people
    async def people_view(self, request: web.Request) -> web.Response:
        """The people who matter to you, from your texts (personal only)."""
        from .. import people
        return web.json_response(await asyncio.to_thread(people.view))

    async def people_refresh(self, request: web.Request) -> web.Response:
        """Look again now (Messages and Contacts, no AI)."""
        from .. import people
        return web.json_response(await asyncio.to_thread(people.view, True))

    # ---- groups: a few people, one Messages group chat ------------------------------------------------------
    async def group_add(self, request: web.Request) -> web.Response:
        from .. import people
        b = await request.json()
        try:
            return web.json_response(await asyncio.to_thread(people.add_group, b.get("name", ""), b.get("members") or []))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)

    async def group_list(self, request: web.Request) -> web.Response:
        """Your groups, for the chat list: they sit with your chats and Clear All never removes them."""
        from .. import people
        gs = await asyncio.to_thread(people.groups)
        gs = sorted(gs, key=lambda g: -(g.get("last") or g.get("created") or 0))
        return web.json_response({"groups": [{k: g.get(k) for k in ("id", "name", "members", "created", "last")} for g in gs]})

    async def group_view(self, request: web.Request) -> web.Response:
        from .. import people
        g = await asyncio.to_thread(people.group_view, request.match_info["gid"])
        return web.json_response(g) if g else web.json_response({"error": "That group is gone."}, status=404)

    async def group_edit(self, request: web.Request) -> web.Response:
        from .. import people
        b, gid = await request.json(), request.match_info["gid"]
        if b.get("delete"):
            await asyncio.to_thread(people.remove_group, gid)
            return web.json_response({"ok": True})
        try:
            g = await asyncio.to_thread(people.update_group, gid, b.get("name"), b.get("members"))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response(g) if g else web.json_response({"error": "That group is gone."}, status=404)

    async def group_send(self, request: web.Request) -> web.Response:
        """You wrote it and tapped Send: it goes to the group's Messages chat from your iMessage."""
        from .. import messages, people
        b, gid = await request.json(), request.match_info["gid"]
        g = next((x for x in await asyncio.to_thread(people.groups) if x["id"] == gid), None)
        text = " ".join(str(b.get("text") or "").split())[:2000]
        if not g or not text:
            return web.json_response({"error": "Write something first." if g else "That group is gone."}, status=400)
        chat = await asyncio.to_thread(messages.group_for, [m["handle"] for m in g["members"]])
        if not chat:
            return web.json_response({"start": True}, status=409)     # the phone opens Messages with everyone in it
        try:
            await asyncio.to_thread(messages.send, {"to": chat["guid"], "chat": chat["guid"], "name": g["name"], "text": text})
        except Exception as e:
            return web.json_response({"error": str(e) or "Couldn't send."}, status=400)
        await asyncio.to_thread(people.touch_group, gid)
        if b.get("leave"):                    # "Leave and Say Bye": the goodbye went out, then the group leaves your chats
            await asyncio.to_thread(people.remove_group, gid)
        return web.json_response({"ok": True})

    async def people_catchup(self, request: web.Request) -> web.Response:
        """✨ Catch me up on one person: the AI reads your texts with them (only when you ask)."""
        from .. import people
        res = await people.catch_up(self.core, request.match_info["key"])
        if res.get("error"):
            return web.json_response(res, status=400)
        return web.json_response(res)

    async def people_invite(self, request: web.Request) -> web.Response:
        """Invite a friend to Yolkee by iMessage: a preview first; it is sent only when you tap Send."""
        from .. import messages, people
        from ..report_bug import repo_url
        b = await request.json()
        from .. import brief
        if not b.get("key"):                                 # just the text: you pick who in Messages / the share sheet
            return web.json_response({"text": people.invite_text(brief.you_name(self.core.identity) or "", "", repo_url())})
        v = await asyncio.to_thread(people.view)
        p = next((x for x in v["people"] + v.get("book", []) if x["key"] == str(b.get("key", ""))), None)
        if not p:
            return web.json_response({"error": "That person isn't here anymore."}, status=404)
        from .. import brief
        text = people.invite_text(brief.you_name(self.core.identity) or "", p["name"], repo_url())
        if not b.get("send"):
            return web.json_response({"text": text, "to": p["name"]})
        if str(b.get("text") or "").strip():                 # what you wrote (you saw it before tapping Send)
            text = " ".join(str(b["text"]).split())[:600]
        try:
            await asyncio.to_thread(messages.send, {"to": p["handle"], "name": p["name"], "chat": "", "text": text})
        except Exception as e:
            return web.json_response({"error": str(e) or "Couldn't send."}, status=400)
        return web.json_response({"ok": True, "sent": p["name"]})

    async def people_contacts(self, request: web.Request) -> web.Response:
        """Use Contacts: macOS asks once on the Mac; then People reads again with names, birthdays and family."""
        from .. import contacts, people
        ok = await asyncio.to_thread(contacts.ask)
        if not ok:
            return web.json_response({"error": "Contacts is off for Yolkee. On your Mac: System Settings → Privacy & Security → Contacts → turn on Yolkee."}, status=403)
        switches.put("perm_contacts", True)
        await asyncio.to_thread(people.view, True)
        return web.json_response({"ok": True})

    async def people_photo(self, request: web.Request) -> web.Response:
        """A contact's picture, read live from Contacts (never stored)."""
        from .. import contacts
        b = await asyncio.to_thread(contacts.photo, request.match_info["cid"])
        if not b:
            raise web.HTTPNotFound()
        return web.Response(body=b, content_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})

    async def people_remind(self, request: web.Request) -> web.Response:
        """How many days before a birthday to remind you (-1: off)."""
        from .. import people
        b = await request.json() if request.can_read_body else {}
        return web.json_response({"ok": True, "remind": people.set_remind(b.get("days"))})

    async def people_update(self, request: web.Request) -> web.Response:
        """Hide someone, add a note, set a birthday, or mark a reach-out as done."""
        from .. import people
        b = await request.json() if request.can_read_body else {}
        p = people.update(request.match_info["key"], **{k: b[k] for k in ("hidden", "note", "birthday", "pinned") if k in b})
        if not p:
            raise web.HTTPNotFound()
        return web.json_response({"ok": True, "person": p})
