"""Websites you've signed Yolkee into, saved logins and Wallet. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    Path, asyncio, json, log, macicons, re, secrets, switches,
    time, web,
)


class AccountRoutes:
    # ------------------------------------------------------------------ websites you've signed Yolkee into
    async def _learn_site(self, site: str) -> int:
        from .. import healthrecords, sites
        p = healthrecords.portal_of(site)
        if p:                                       # a health account: bring its results, notes and visits into Health
            return (await self._health_sync(p))["task"]
        cid = self.core.db.create_chat()
        tid, _ = await self.core.submit(sites.learn_prompt(site), "web", thread_id=cid)
        return tid

    async def sites_signin(self, request: web.Request) -> web.Response:
        """Phone → Yolkee's browser on the Mac: open the site, sign in, keep the password in the Keychain, then look
        around the account. The password is never logged or shown to the AI."""
        from .. import logins
        body = await request.json()
        url, user, pw = str(body.get("url", "")).strip()[:300], str(body.get("username", ""))[:300], str(body.get("password", ""))[:300]
        ask = bool(body.get("ask"))
        body.clear()
        if not url or not pw:
            return web.json_response({"error": "Add the website and password."}, status=400)
        if not switches.get("browser"):
            return web.json_response({"error": "The web browser is off."}, status=400)
        await self._phone_browser(self.browser.open(url))
        await self._phone_browser(self.browser.find_sign_in())
        res = await self._phone_browser(self.browser.sign_in(user, pw))
        if (res.get("ok") or res.get("need_code")) and ask:
            # it worked: hold the login for a few minutes and ask you whether Yolkee should keep it
            pend = self.__dict__.setdefault("_keep", {})
            for k in [k for k, v in pend.items() if time.time() - v["t"] > 600]:
                pend.pop(k, None)
            token = secrets.token_urlsafe(16)
            pend[token] = {"url": res.get("url") or url, "user": user, "pw": pw, "t": time.time()}
            res["keep"], res["site"] = token, logins.site_of(url)
        elif res.get("ok") or res.get("need_code"):
            row = await asyncio.to_thread(logins.put, res.get("url") or url, user, pw)
            res["site"] = row["site"]
            if res.get("ok"):
                res["task"] = await self._learn_site(row["site"])
        user = pw = ""
        return web.json_response(res)

    async def logins_keep(self, request: web.Request) -> web.Response:
        """After a sign-in through Yolkee worked: keep it for Yolkee (asking first, or automatically), or forget it."""
        from .. import logins
        body = await request.json()
        item = self.__dict__.setdefault("_keep", {}).get(str(body.get("keep", "")))
        if not item or time.time() - item["t"] > 600:
            return web.json_response({"error": "That sign-in is too old. Sign in again to save it."}, status=410)
        if not body.get("save"):
            self._keep.pop(str(body["keep"]), None)
            return web.json_response({"ok": True, "saved": False})
        auto = bool(body.get("auto"))
        if auto:
            err = await self._face_check(request, body)
            if err:
                return web.json_response({"error": err, "face": True}, status=403)
        self._keep.pop(str(body["keep"]), None)
        row = await asyncio.to_thread(logins.put, item["url"], item["user"], item["pw"])
        item.clear()
        if auto:
            await asyncio.to_thread(logins.set_auto, row["id"], True)
        log.info("login kept for %s (%s)", row["site"], "automatic" if auto else "asks first")
        return web.json_response({"ok": True, "saved": True, "site": row["site"], "task": await self._learn_site(row["site"])})

    async def sites_open(self, request: web.Request) -> web.Response:
        """Open the site's sign-in page in Yolkee's browser; you sign in yourself from your phone."""
        from .. import logins
        body = await request.json()
        url = str(body.get("url", "")).strip()[:300]
        if not url:
            return web.json_response({"error": "Add the website."}, status=400)
        if not switches.get("browser"):
            return web.json_response({"error": "The web browser is off."}, status=400)
        await self._phone_browser(self.browser.set_view(bool(body.get("phone"))))
        await self._phone_browser(self.browser.open(url))
        await self._phone_browser(self.browser.find_sign_in())
        site = logins.site_of(url)
        self.browser.arm(site)
        return web.json_response({"ok": True, "site": site})

    async def sites_arm(self, request: web.Request) -> web.Response:
        """You'll finish signing in yourself on the page: remember what you type there (like a password manager)."""
        from .. import logins
        body = await request.json()
        site = logins.site_of(str(body.get("url", ""))[:300]) or str(body.get("site", ""))[:80]
        if not site:
            return web.json_response({"error": "Which website?"}, status=400)
        self.browser.arm(site)
        return web.json_response({"ok": True, "site": site})

    async def sites_done(self, request: web.Request) -> web.Response:
        """You've signed in: keep the login in the Keychain and let Yolkee look around the account."""
        from .. import logins
        body = await request.json()
        site = logins.site_of(str(body.get("site", ""))) or self.browser.capture_site
        cap = self.browser.take()
        try:
            await self.browser.set_view(False)
        except Exception:
            pass
        if body.get("save") is False:                     # "Not now": forget what was typed, keep nothing
            if cap.get("p") and body.get("signed_in"):
                from .. import healthrecords
                healthrecords.mark_signed_in((await self.browser.state()).get("url") or site)
            cap.clear()
            return web.json_response({"ok": True, "saved": False, "site": site})
        saved = bool(cap.get("p"))
        st = await self.browser.state()
        where = cap.get("site") if saved else (logins.site_of(st.get("url", "")) or site)
        if not where:
            return web.json_response({"error": "Open the website first."}, status=400)
        if not saved and logins.items(where):               # already known: nothing new to keep
            row = logins.items(where)[0]
        else:
            row = await asyncio.to_thread(logins.put, where, cap.get("u", ""), cap.get("p", ""), "", cap.get("host", ""))
        cap.clear()
        from .. import healthrecords
        healthrecords.mark_signed_in(st.get("url") or where)
        return web.json_response({"ok": True, "saved": saved, "site": where, "login": row,
                                  "task": await self._learn_site(site or where) if body.get("learn") is not False else None})

    async def sites_code(self, request: web.Request) -> web.Response:
        from .. import logins
        body = await request.json()
        res = await self._phone_browser(self.browser.enter_code(str(body.get("code", ""))[:12]))
        if res.get("ok"):
            res["task"] = await self._learn_site(logins.site_of(res.get("url", "")) or str(body.get("site", "")))
        return web.json_response(res)

    async def _chrome_signed_in(self) -> None:
        """A task asked you to sign in (in its Chrome tab). The moment the page shows you're signed in, it carries on:
        no Done to tap."""
        ch = self.chrome
        for task in list(ch.tabs):
            try:
                pend = [a for a in self.core.db.approvals_for_task(task) if a["status"] == "pending" and a["kind"] == "takeover"]
            except Exception:
                continue
            for a in pend:
                reason = (json.loads(a["payload"] or "{}").get("reason") or "")
                if not re.search(r"sign|log ?in|password", reason, re.I) or time.time() - (a["created_at"] or 0) < 4:
                    continue
                if await ch.signed_in(task):
                    self.core.db.finish_approval(a["id"], "done", "Signed in.")
                    await self.core.emit("approval", task, approval_id=a["id"], status="done", message="Signed in.")
                    log.info("chrome: signed in, task %s goes on", task)

    async def _otp_watch(self) -> None:
        """Whenever a page asks for a sign-in code (your tab or one Yolkee is working in), the moment one arrives in
        your mail or texts it goes in, so nobody has to ask you. Codes are never shown to the AI or kept."""
        from .. import logins, otp
        since: dict = {}
        used: set = set()
        while True:
            await asyncio.sleep(2.5)
            try:
                b = self.browser
                ch = self.chrome
                if ch.connected and (ch.tabs or ch.parked):
                    await ch.task_done(set(self.core.running))      # finished tasks: their pages wait for the chat's next message, then close
                    await self._chrome_signed_in()                   # you signed in in Chrome: the task goes on by itself
                    for task, tab, url in await ch.code_tabs():
                        t0 = since.setdefault(("c", tab), time.time() - 120)
                        c = await asyncio.to_thread(otp.find, logins.site_of(url) or "", t0)
                        if c.get("code") and c["code"] not in used:
                            used.add(c["code"])
                            await ch.enter_code(tab, c["code"])
                            log.info("otp: filled a code in Chrome on %s", (url.split("/") + ["", "", ""])[2].replace("www.", ""))
                if ch.connected:
                    await ch.sync_state(set(self.core.running))     # its tab group: Working · Needs you · You're driving · Done
                if not (switches.get("browser") and b.ctx):
                    continue
                if b.page and not b.page.is_closed() and b.captured.get("p"):   # save a login even when no screen is watching
                    await self._autosave_login(await b.state())
                pages = await b.code_tabs()
                live = {id(p) for p in pages} | {k for k in since if isinstance(k, tuple)}
                for k in [k for k in since if k not in live]:
                    since.pop(k)
                for p in pages:
                    t0 = since.setdefault(id(p), time.time() - 120)
                    c = await asyncio.to_thread(otp.find, logins.site_of(p.url) or "", t0)
                    if c.get("code") and c["code"] not in used:
                        used.add(c["code"])
                        res = await b.enter_code(c["code"], p)
                        if res.get("ok") is not False:
                            log.info("otp: filled a code on %s", (p.url.split("/") + ["", "", ""])[2].replace("www.", ""))
            except Exception as e:
                log.info("otp watch: %s", e)
                await asyncio.sleep(5)

    async def sites_refresh(self, request: web.Request) -> web.Response:
        from .. import logins
        row = logins.get(request.match_info["lid"])
        if not row:
            return web.json_response({"error": "That site is gone."}, status=404)
        return web.json_response({"ok": True, "task": await self._learn_site(row["site"])})

    # ------------------------------------------------------------------ Wallet
    async def wallet_view(self, request: web.Request) -> web.Response:
        from .. import wallet
        return web.json_response(wallet.view())

    async def wallet_add(self, request: web.Request) -> web.Response:
        from .. import wallet
        body = await request.json()
        err = await self._face_check(request, body)
        if err:
            body.clear()
            return web.json_response({"error": err, "face": True}, status=403)
        if body.get("scan"):                                 # a card you scanned: the number never left the Mac
            sc = wallet.take_scan(str(body["scan"]))
            if not sc:
                body.clear()
                return web.json_response({"error": "That scan expired. Scan the card again."}, status=400)
            body["number"] = sc["number"]
            body["exp"] = body.get("exp") or sc["exp"]
            body["name"] = body.get("name") or sc["name"]
        try:
            row = await asyncio.to_thread(wallet.add, str(body.get("number", ""))[:30], str(body.get("exp", ""))[:10],
                                          str(body.get("cvc", ""))[:6], str(body.get("name", ""))[:80], str(body.get("label", ""))[:30],
                                          bool(body.get("agent")), body.get("per", 0), body.get("month", 0))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        except Exception as e:
            log.warning("wallet: couldn't save a card (%s)", type(e).__name__)
            return web.json_response({"error": "Couldn't save it to the Keychain."}, status=500)
        finally:
            body.clear()
        return web.json_response({"ok": True, "card": row, **wallet.view()})

    async def wallet_scan(self, request: web.Request) -> web.Response:
        """A photo of your card, read on this Mac (Apple's text recognition), never stored, never sent to an AI."""
        from .. import wallet
        data = await request.read()
        if len(data) > 15 * 1024 * 1024:
            return web.json_response({"error": "That photo is too big."}, status=400)
        try:
            return web.json_response(await asyncio.to_thread(wallet.scan, data))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        finally:
            data = b""

    async def wallet_act(self, request: web.Request) -> web.Response:
        from .. import wallet
        cid, act = request.match_info["cid"], request.match_info["act"]
        body = await request.json() if request.can_read_body else {}
        if act == "remove":
            err = await self._face_check(request, body)
            if err:
                return web.json_response({"error": err, "face": True}, status=403)
            await asyncio.to_thread(wallet.remove, cid)
        elif act == "default":
            await asyncio.to_thread(wallet.set_default, cid)
        elif act == "limits":
            await asyncio.to_thread(wallet.set_limits, cid, body.get("per", 0), body.get("month", 0))
        else:
            return web.json_response({"error": "Unknown"}, status=400)
        return web.json_response({"ok": True, **wallet.view()})

    async def wallet_prefer(self, request: web.Request) -> web.Response:
        from .. import wallet
        b = await request.json()
        switches.put("pay_prefer", "card" if b.get("method") == "card" else "applepay")
        return web.json_response({"ok": True, **wallet.view()})

    async def logins_import(self, request: web.Request) -> web.Response:
        """Your passwords exported from Apple's Passwords app (or Chrome, Firefox, 1Password…) as CSV → the Keychain.
        Read in memory and never written anywhere else; the AI never sees them."""
        import csv
        import io
        from .. import logins
        from ..browser import host_of
        if not self.on_mac(request):
            err = await self._face_check(request, {})
            if err:
                return web.json_response({"error": "Import on your Mac (the file is there).", "face": True}, status=403)
        raw = await request.read()
        if len(raw) > 5_000_000:
            return web.json_response({"error": "That file is too big."}, status=400)
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        raw = b""
        rows = list(csv.DictReader(io.StringIO(text)))
        text = ""

        def col(r, *names):
            for k, v in r.items():
                if k and k.strip().lower() in names and v:
                    return v.strip()
            return ""

        def run():
            n, skipped = 0, 0
            for r in rows:
                url = col(r, "url", "login_uri", "website", "web site", "login url")
                user = col(r, "username", "login_username", "user name", "login", "email")
                pw = col(r, "password", "login_password")
                if not url or not pw:
                    skipped += 1
                    continue
                if "://" not in url:
                    url = "https://" + url
                if not logins.site_of(url):
                    skipped += 1
                    continue
                try:
                    logins.put(url, user, pw, "", host_of(url))
                    n += 1
                except Exception:
                    skipped += 1
            return n, skipped
        n, skipped = await asyncio.to_thread(run)
        rows.clear()
        return web.json_response({"ok": True, "imported": n, "skipped": skipped})

    async def browser_signin(self, request: web.Request) -> web.Response:
        """Your phone → the website's login form. Never logged, never stored, never shown to the AI."""
        body = await request.json()
        aid = body.get("aid")
        if aid:
            err = await self._face_check(request, body)
            if err:
                return web.json_response({"error": err, "face": True}, status=403)
        task = 0
        if aid:
            ap = self.core.db.get_approval(int(aid))
            if not ap or ap["kind"] != "signin":                 # only a sign-in card can be finished here
                body.clear()
                return web.json_response({"error": "This sign-in isn't open anymore."}, status=409)
            task = ap["task_id"] if ap["status"] == "pending" else 0
        user, pw = str(body.get("username", ""))[:300], str(body.get("password", ""))[:300]
        from ..browser import host_of
        page_url = (await self.browser.checkout_facts(task)).get("url", "")
        self.browser.take().clear()                              # this card is the source of truth now
        res = await self._phone_browser(self.browser.sign_in(user, pw, "", "", task))
        if body.get("save", True) and pw and not res.get("message", "").startswith("This login belongs"):
            from .. import logins                                 # keep it in the Keychain (only if it got past the form)
            if res.get("ok") or res.get("need_code"):
                try:
                    await asyncio.to_thread(logins.put, page_url or res.get("url", ""), user, pw, res.get("url", ""), host_of(page_url))
                    res["saved"] = True
                except Exception:
                    res["saved"] = False
        user = pw = ""
        body.clear()
        if aid and res.get("ok"):
            self.core.db.finish_approval(int(aid), "done", "")
        return web.json_response(res)


    # ------------------------------------------------------------------ saved logins (Keychain)
    async def logins_list(self, request: web.Request) -> web.Response:
        from .. import logins
        site = request.query.get("url")
        rows = logins.items(logins.site_of(site) if site else None)
        if site:                                    # also the logins that sign you in here (Google for YouTube)
            here = logins.site_of(site)
            rows += [r for r in logins.items() if here in r.get("also", []) and r not in rows]
        rows = sorted(rows, key=lambda r: -(r.get("used") or 0))
        return web.json_response({"logins": [{**{k: r.get(k, "") for k in ("id", "site", "username", "used", "host")}, "nopw": bool(r.get("nopw")),
                                              "auto": bool(r.get("auto")), "also": r.get("also", [])} for r in rows]})

    async def logins_auto(self, request: web.Request) -> web.Response:
        """Ask first (the default), or use this login automatically. Turning it on needs Face ID."""
        from .. import logins
        body = await request.json()
        on = bool(body.get("on"))
        if on:
            err = await self._face_check(request, body)
            if err:
                return web.json_response({"error": err, "face": True}, status=403)
        if not await asyncio.to_thread(logins.set_auto, request.match_info["lid"], on):
            raise web.HTTPNotFound()
        return web.json_response({"ok": True})

    async def mac_icon(self, request: web.Request) -> web.Response:
        """The real icon of an app on this Mac (only the ones macicons lists). 404: the page shows its own icon."""
        b = await asyncio.to_thread(macicons.icon, request.match_info["key"])
        if not b:
            return web.Response(status=404, headers={"Cache-Control": "no-store"})
        return web.Response(body=b, content_type="image/png",
                            headers={"Cache-Control": "private, max-age=604800", "Content-Security-Policy": "default-src 'none'"})

    async def site_icon(self, request: web.Request) -> web.Response:
        """A website's own icon (from the site, kept on the Mac). 404: show its letter instead."""
        from .. import connectors
        got = connectors.site_icon(request.match_info["site"], cached_only=True)
        if not got:
            connectors.fetch_later("site", request.match_info["site"])
            return web.Response(status=404, headers={"Cache-Control": "no-store"})
        return web.Response(body=got[0], content_type=got[1],
                            headers={"Cache-Control": "private, max-age=604800", "Content-Security-Policy": "default-src 'none'"})

    async def report_details(self, request: web.Request) -> web.Response:
        """Report a problem: what the person may choose to include (scrubbed of private data). Nothing is sent."""
        from .. import report_bug
        ai = self.cfg.default_backend or "auto"
        d = await asyncio.to_thread(report_bug.details, self._version(), ai)
        return web.json_response(d)

    async def report_scrub(self, request: web.Request) -> web.Response:
        """The report Yolkee wrote, cleaned on the Mac before it goes into a GitHub link: no names, emails, links,
        host names, paths or numbers."""
        from .. import people, report_bug
        b = await request.json()
        names = [self.core.identity.fields().get("name", "")]
        try:                                              # you, your places, the people you know, who writes to you
            prof = self.core.identity.profile()
            names += [prof.get("email", ""), prof.get("phone", ""), *(prof.get("addresses") or {}).values()]
            for f in (prof.get("address_fields") or {}).values():
                names += [str(v) for v in (f or {}).values() if v]
            first = re.search(r"(?im)^\s*(?:name|my name is)\s*[:\-]?\s*(.+)$", prof.get("doc", ""))
            if first:
                names += first.group(1).split()
        except Exception:
            pass
        try:
            ppl = json.loads(people._file().read_text()).get("people", []) if people._file().exists() else []
            for p_ in ppl if isinstance(ppl, list) else []:
                n = str((p_ or {}).get("name", "")) if isinstance(p_, dict) else ""
                names += [n] + [w for w in n.split() if len(w) >= 3]
        except Exception:
            pass
        try:
            from .. import mailwatch
            for e in mailwatch.state().get("log", [])[-400:]:
                names.append(str(e.get("from", "")))         # whole names only (single words like "Press" stay)
        except Exception:
            pass
        try:
            from .. import healthrecords
            pr = healthrecords.profile()
            names += [str(x if isinstance(x, str) else x.get("name", "")) for k in ("conditions", "medications", "allergies")
                      for x in pr.get(k, [])]
        except Exception:
            pass
        names += [p.name for p in Path.home().parents] + [Path.home().name]
        return web.json_response({"text": await asyncio.to_thread(report_bug.scrub, str(b.get("text", ""))[:8000], names)})

    async def search_all(self, request: web.Request) -> web.Response:
        """The search bar on Inbox, Notes, Money and Health: look further than what's on screen, on the Mac."""
        q = request.query.get("q", "").strip()[:80]
        scope = request.query.get("scope", "")
        if len(q) < 2:
            return web.json_response({"items": []})

        def run():
            out = []
            if scope == "inbox":
                from .. import mailindex, messages
                try:
                    out += [{"kind": "email", "id": m["id"], "title": re.sub(r"\s*<.*", "", m["from"]) or m["from"],
                             "sub": m["subject"], "when": m["date"]} for m in mailindex.search(q, 12)]
                except Exception:
                    pass
                try:
                    out += [{"kind": "text", "id": m["id"], "handle": m["handle"], "title": m["with"], "sub": m["text"],
                             "when": m["when"]} for m in messages.search(q, 8)]
                except Exception:
                    pass
            elif scope == "notes":
                from .. import notebook
                out = [{"kind": "note", "id": n["id"], "title": n["title"], "sub": n.get("snippet", ""),
                        "when": time.strftime("%b %d", time.localtime(n["ts"]))} for n in notebook.search(q)]
            elif scope == "money":
                from .. import money
                try:
                    out = [{"kind": "tx", "id": t["id"], "title": t["name"], "sub": f"{t['date']} · {t.get('category') or ''}".strip(" ·"),
                            "amount": t["amount"], "tx": t} for t in money.list_tx(query=q, limit=30).get("items", [])]
                except Exception:
                    out = []
            elif scope == "health":
                from .. import healthrecords
                ql = q.lower()
                for r in healthrecords.items():
                    hit = [v for v in r["values"] if ql in v["name"].lower()]
                    if hit or ql in (r["title"] + " " + r["summary"]).lower():
                        out.append({"kind": "record", "id": r["id"], "title": r["title"],
                                    "sub": ", ".join(f"{v['name']} {v['value']} {v['unit']}".strip() for v in hit[:3]) or r["summary"][:120],
                                    "when": r["date"]})
            return out[:30]
        return web.json_response({"items": await asyncio.to_thread(run)})
