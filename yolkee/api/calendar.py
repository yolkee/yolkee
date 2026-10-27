"""Calendar, Add to Calendar, and Apple Calendar & Reminders for the AI. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    asyncio, datetime, json, secrets, time, timedelta, web,
)


class CalendarRoutes:
    # ------------------------------------------------------------------ calendar: every Apple calendar in one place
    async def calendar_view(self, request: web.Request) -> web.Response:
        from .. import apple
        from datetime import datetime, timedelta
        q = request.query
        try:
            start = datetime.fromisoformat(q.get("start", "")[:19])
        except ValueError:
            start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        try:
            end = datetime.fromisoformat(q.get("end", "")[:19])
        except ValueError:
            end = start + timedelta(days=42)
        end = min(end, start + timedelta(days=62))
        from .. import cal_tidy, eventnames, links

        def build() -> list[dict]:                                         # quick: nothing here waits on Mail
            evs = cal_tidy.dedupe(apple.list_events(start.isoformat(), end.isoformat()))
            links.enrich(evs, mail=False)                                  # links in the events themselves
            return eventnames.shown(evs)
        if getattr(self.core, "cal_changed_at", 0) > self.__dict__.get("_cal_seen", 0):   # an approved change since
            self._cal_changed()
            self._cal_seen = time.time()
        try:
            evs = [dict(e) for e in await self._swr(f"cal:{start.isoformat()}:{end.isoformat()}", build, 15)]
        except apple.AppleError as e:
            return web.json_response({"error": str(e), "allowed": False, "events": []})
        now = datetime.now().isoformat()
        soon = [e for e in evs if e.get("end", "") >= now][:20]

        async def later():                                                 # the slow part, after you have the page:
            await asyncio.to_thread(links.enrich, [dict(e) for e in soon])  # join links from invite emails (kept, so
            await eventnames.learn(self.core, soon)                        # the next look has them), meeting names
        self._bg_names = asyncio.create_task(later())                      # kept until it's done
        return web.json_response({"allowed": True, "events": evs})

    def _cal_changed(self) -> None:
        """Something on the calendar changed: the next look reads it again (no 15-second-old answer)."""
        for k in [k for k in self.__dict__.get("_cache", {}) if k.startswith("cal:")]:
            self._cache.pop(k, None)

    # ------------------------------------------------------------------ Add to Calendar
    async def ics(self, request: web.Request) -> web.Response:
        """A one-event calendar file: tapping it on iPhone or Mac opens Apple Calendar's Add Event."""
        import re as _re
        from datetime import datetime, timedelta
        q = request.query

        def esc_ics(v: str) -> str:
            v = "".join(ch if ch == "\n" or ord(ch) >= 32 else " " for ch in v)       # no injected lines
            return v.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")[:500]

        def when(v: str):
            try:
                return datetime.fromisoformat(v.strip()[:19])
            except ValueError:
                return None
        start = when(q.get("start", ""))
        if not start:
            raise web.HTTPBadRequest(text="Missing start time")
        end = when(q.get("end", "")) or start + timedelta(hours=1)
        f = "%Y%m%dT%H%M%S"
        uid = secrets.token_hex(8) + "@yolkee"
        body = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Yolkee//EN\r\nBEGIN:VEVENT\r\n"
                f"UID:{uid}\r\nDTSTAMP:{datetime.utcnow().strftime(f)}Z\r\n"
                f"DTSTART:{start.strftime(f)}\r\nDTEND:{end.strftime(f)}\r\n"
                f"SUMMARY:{esc_ics(q.get('title', 'Event'))}\r\n"
                + (f"LOCATION:{esc_ics(q['location'])}\r\n" if q.get("location") else "")
                + (f"DESCRIPTION:{esc_ics(q['notes'])}\r\n" if q.get("notes") else "")
                + "END:VEVENT\r\nEND:VCALENDAR\r\n")
        name = _re.sub(r"[^A-Za-z0-9]+", "-", q.get("title", "event"))[:40] or "event"
        return web.Response(text=body, content_type="text/calendar",
                            headers={"Content-Disposition": f'inline; filename="{name}.ics"'})


    async def browser_card(self, request: web.Request) -> web.Response:
        """Card details from your iPhone straight into the checkout page. Not stored, not logged, not shown to AI."""
        body = await request.json()
        err = await self._face_check(request, body)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        aid = int(body.get("aid") or 0)
        ap = self.core.db.get_approval(aid) if aid else None
        if not ap or ap["kind"] != "card" or ap["status"] != "pending":
            body.clear()
            return web.json_response({"error": "This card request isn't open anymore."}, status=409)
        pl = json.loads(ap["payload"])
        spend = None
        if body.get("wallet_id"):                                  # a card from your Wallet (Keychain)
            from .. import wallet
            ag = wallet.agent_card()
            if ag and ag["id"] == str(body["wallet_id"]):          # the Agent Card: only within its limits
                buy = next((json.loads(a["payload"]) for a in reversed(self.core.db.approvals_for_task(ap["task_id"]))
                            if a["kind"] == "purchase" and a["status"] in ("approved", "used")), {})
                spend = wallet.dollars(buy.get("page_total") or "")    # the page's own total, never the AI's
                why = wallet.agent_check(ag["id"], spend)
                if why:
                    body.clear()
                    return web.json_response({"ok": False, "message": why})
            cd = await asyncio.to_thread(wallet.card, str(body["wallet_id"]))
            if not cd:
                body.clear()
                return web.json_response({"error": "That card isn't in your Wallet anymore."}, status=404)
            body.update(cd)
        elif body.get("save") and body.get("number"):              # a new card, kept in the Wallet for next time
            from .. import wallet
            try:
                await asyncio.to_thread(wallet.add, str(body.get("number", "")), str(body.get("exp", "")), str(body.get("cvc", "")),
                                        str(body.get("name", "")))
            except Exception:
                pass
        res = await self._phone_browser(self.browser.fill_card(str(body.get("number", ""))[:30], str(body.get("exp", ""))[:10],
                                                               str(body.get("cvc", ""))[:6], str(body.get("name", ""))[:80],
                                                               task=ap["task_id"], site=pl.get("url") or pl.get("site", "")))
        body.clear()
        if aid and res.get("ok"):
            self.core.db.finish_approval(int(aid), "done", "")
            if spend is not None:
                from .. import wallet
                await asyncio.to_thread(wallet.agent_spend, ag["id"], spend)
        return web.json_response(res)


    async def set_address(self, request: web.Request) -> web.Response:
        body = await request.json()
        try:
            value = body.get("fields") if isinstance(body.get("fields"), dict) else str(body.get("value", ""))
            return web.json_response(self.core.identity.set_address(str(body.get("label", "")), value))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)


    # ------------------------------------------------------------------ Apple Calendar & Reminders
