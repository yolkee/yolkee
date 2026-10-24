"""Money (Plaid, read-only). Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    asyncio, json, log, re, web,
)


class MoneyRoutes:
    # ------------------------------------------------------------------ money (Plaid, read-only)
    async def money_view(self, request: web.Request) -> web.Response:
        from .. import money
        return web.json_response(await self._swr("money", money.overview, 60))

    async def money_keys(self, request: web.Request) -> web.Response:
        from .. import money
        b = await request.json()
        err = await self._face_check(request, b)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        try:
            await asyncio.to_thread(money.set_keys, str(b.get("client_id", ""))[:100], str(b.get("secret", ""))[:200],
                                    str(b.get("env", "production")))
            await asyncio.to_thread(money.link_token)          # checks the keys right away
        except money.MoneyError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True})

    async def money_link(self, request: web.Request) -> web.Response:
        from .. import money
        b = await request.json()
        redirect = str(b.get("redirect_uri", ""))[:300]
        try:
            tok = await asyncio.to_thread(money.link_token, redirect if redirect.startswith("https://") else "")
        except money.MoneyError as e:
            if redirect:                                         # not registered in Plaid: try without it
                try:
                    tok = await asyncio.to_thread(money.link_token, "")
                except money.MoneyError as e2:
                    return web.json_response({"error": str(e2)}, status=400)
            else:
                return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"link_token": tok})

    async def money_connect(self, request: web.Request) -> web.Response:
        from .. import money
        b = await request.json()
        try:
            r = await asyncio.to_thread(money.connect, str(b.get("public_token", ""))[:200], str(b.get("institution", ""))[:80])
            await asyncio.to_thread(money.sync_item, r["item"])
        except money.MoneyError as e:
            return web.json_response({"error": str(e)}, status=400)
        self._fresh("money", "money_*")
        return web.json_response({"ok": True, **r})

    async def money_sync(self, request: web.Request) -> web.Response:
        from .. import money
        await asyncio.to_thread(money.sync)
        await self._check_unusual()
        self._fresh("money", "money_*")
        return web.json_response(await self._swr("money", money.overview, 60))

    async def money_month(self, request: web.Request) -> web.Response:
        from .. import money
        m = request.query.get("m", "")[:7]
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", m):    # one cache entry per real month, nothing else
            m = ""
        return web.json_response(await self._swr(f"money_month:{m}", lambda: money.month_report(m), 120))

    async def money_tx(self, request: web.Request) -> web.Response:
        from .. import money
        q = request.query
        try:
            off = int(q.get("offset", "0") or 0)
        except ValueError:
            off = 0
        return web.json_response(await asyncio.to_thread(money.list_tx, q.get("m", ""), q.get("q", "")[:80],
                                                         q.get("cat", "")[:40], q.get("flagged") == "1", off))

    async def money_mark(self, request: web.Request) -> web.Response:
        from .. import money
        b = await request.json()
        try:
            r = await asyncio.to_thread(money.mark, request.match_info["tx"],
                                        b.get("flagged") if "flagged" in b else None,
                                        b.get("note") if "note" in b else None,
                                        b.get("category") if "category" in b else None)
        except money.MoneyError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True, **r})

    async def money_subs(self, request: web.Request) -> web.Response:
        from .. import money
        return web.json_response({"items": await self._swr("money_subs", money.subscriptions, 600)})

    async def money_budget(self, request: web.Request) -> web.Response:
        from .. import money
        b = await request.json()
        try:
            await asyncio.to_thread(money.set_budget, float(b.get("amount") or 0))
        except (TypeError, ValueError):
            return web.json_response({"error": "Enter an amount."}, status=400)
        self._fresh("money_*")
        return web.json_response({"ok": True})

    async def money_new(self, request: web.Request) -> web.Response:
        """Charges that just posted, for Home's Going On."""
        from .. import money
        if not money.ready():
            return web.json_response({"items": []})
        return web.json_response({"items": await asyncio.to_thread(money.new_charges)})

    async def money_new_done(self, request: web.Request) -> web.Response:
        from .. import money
        await asyncio.to_thread(money.charge_done, request.match_info["tx"][:120])
        return web.json_response({"ok": True})

    async def money_flag(self, request: web.Request) -> web.Response:
        """Your answer to "was this you?", from the Money tab (the same question waits in the Money chat)."""
        from .. import money
        b = await request.json()
        tx, answer = request.match_info["tx"], str(b.get("answer", ""))
        for a in self.core.db.pending_approvals():
            if a["kind"] == "money_check" and json.loads(a["payload"]).get("tx") == tx:
                ok, msg = await (self.core.approve(a["id"], a["hash"]) if answer == "ok" else self.core.reject(a["id"], a["hash"]))
                return web.json_response({"ok": ok, "message": msg})
        try:
            await asyncio.to_thread(money.resolve_flag, tx, "ok" if answer == "ok" else "not_me")
        except money.MoneyError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True, "message": "Thanks." if answer == "ok" else
                                  "Call your card issuer with the number on the back of the card, or lock the card in your bank's app."})

    async def _check_unusual(self) -> None:
        """New odd-looking charges become a quick "was this you?" in the Money chat, with a notification."""
        from .. import money
        try:
            new = await asyncio.to_thread(money.find_unusual)
        except Exception as e:
            log.warning("unusual charges: %s", e)
            return
        if not new:
            return
        tid = self.core.system_task("Watch my accounts for unusual charges", "Finance", "A charge needs a quick look.")
        for f in new[:10]:
            self.core.db.create_approval(tid, "money_check", f)
        if self.push and self.push.devices():
            f = new[0]
            name = self.core.identity.fields().get("name") or "Yolkee"
            more = f" (+{len(new) - 1} more)" if len(new) > 1 else ""
            await self.push.send(name, f"Was this you? ${f['amount']:,.2f} at {f['merchant']}{more}", "/#/money", tag=f"flag-{f['tx']}")

    async def money_remove(self, request: web.Request) -> web.Response:
        from .. import money
        await asyncio.to_thread(money.disconnect, request.match_info["item"])
        self._fresh("money", "money_*")
        return web.json_response({"ok": True})

    async def money_loop(self) -> None:
        """Every few hours: fresh balances and transactions, and a heads-up before a card bill is due."""
        from .. import money
        await asyncio.sleep(120)
        while True:
            try:
                if money.ready() and money._meta()["items"]:
                    await asyncio.to_thread(money.sync)
                    await self._check_unusual()
                    sent = set(self.core.db.get_setting("bill_alerts").split(",")) - {""}
                    for b in await asyncio.to_thread(money.due_soon, 3):
                        today = b["due"] == __import__("datetime").date.today().isoformat()
                        key = f"{b['account']}:{b['due']}" + (":today" if today else "")
                        if key not in sent and self.push and self.push.devices():
                            name = self.core.identity.fields().get("name") or "Yolkee"
                            await self.push.send(name, f"{b['account']} ••{b['mask']}: ${b.get('minimum') or 0:,.2f} due "
                                                       + ("today." if today else f"{b['due']}."), "/#/money", tag=f"bill-{key}")
                            sent.add(key)
                    self.core.db.set_setting("bill_alerts", ",".join(list(sent)[-50:]))
            except Exception as e:
                log.warning("money sync: %s", e)
            await asyncio.sleep(4 * 3600)
