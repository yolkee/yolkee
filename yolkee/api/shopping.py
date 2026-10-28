"""Shopping. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    asyncio, html_escape, json, log, qr_svg, secrets, setup_check, subprocess,
    switches, time, urlencode, web,
)


class ShoppingRoutes:
    # ------------------------------------------------------------------ stores your AI shops at directly (stores.py)
    async def stores_list(self, request: web.Request) -> web.Response:
        from .. import stores
        return web.json_response({"stores": await asyncio.to_thread(stores.listing)})

    async def stores_add(self, request: web.Request) -> web.Response:
        from .. import stores
        b = await request.json()
        try:
            s = await asyncio.to_thread(stores.add, str(b.get("site", ""))[:200])
        except stores.StoreError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True, "store": s})

    async def stores_remove(self, request: web.Request) -> web.Response:
        from .. import stores
        ok = await asyncio.to_thread(stores.remove, request.match_info["sid"])
        return web.json_response({"ok": ok}, status=200 if ok else 404)

    # ------------------------------------------------------------------ shopping
    async def shop_view(self, request: web.Request) -> web.Response:
        from .. import shopping
        v = await asyncio.to_thread(shopping.view, *self._ship_ctx())
        for s in v["searches"]:
            if s["status"] == "searching" and s.get("task"):
                ev = [e for e in self.core.db.events_for_task(s["task"]) if e["kind"] == "tool" and e["text"]]
                s["doing"] = ev[-1]["text"] if ev else ""
                s["steps_done"] = len(ev)
                t = self.core.db.get_task(s["task"])
                if t and t["status"] not in ("queued", "running"):
                    s["status"] = "empty"
                    shopping.update_search(s["id"], status="empty")
        for s in v["searches"]:
            if s.get("comparing") is not None and s.get("compare_task"):
                t = self.core.db.get_task(s["compare_task"])
                ev = [e for e in self.core.db.events_for_task(s["compare_task"]) if e["kind"] == "tool" and e["text"]]
                s["doing"] = ev[-1]["text"] if ev else "Opening the first product…"
                if not t or t["status"] not in ("queued", "running"):
                    s["comparing"] = None
                    shopping.update_search(s["id"], comparing=None)
        for o in v["orders"]:
            if o["status"] == "buying" and o.get("task"):
                t = self.core.db.get_task(o["task"])
                spent = any(a["kind"] == "purchase" and json.loads(a["payload"]).get("spent")
                            for a in self.core.db.approvals_for_task(o["task"]))
                waiting = any(a["status"] == "pending" for a in self.core.db.approvals_for_task(o["task"]))
                o["needs_you"] = waiting
                if t and t["status"] not in ("queued", "running", "waiting") and spent:
                    o["status"] = "ordered"
                    o.pop("problem", None)
                    shopping.update_order(o["id"], status="ordered")
                elif t and t["status"] not in ("queued", "running", "waiting"):
                    o["status"] = "failed"
                    o.setdefault("problem", "The order wasn't placed.")
                    shopping.update_order(o["id"], status="failed", problem=o["problem"])
        return web.json_response(v)

    def _ship_ctx(self) -> tuple[dict, dict]:
        """Your saved addresses and contact details from Settings, so checkout never asks twice."""
        try:
            from .. import brief
            pr = self.core.identity.profile()
            return pr.get("address_fields") or {}, {"name": brief.you_name(self.core.identity) or "", "phone": pr.get("phone", ""),
                                                    "email": pr.get("email", "")}
        except Exception:
            return {}, {}

    async def shop_search(self, request: web.Request) -> web.Response:
        from .. import shopping
        q = str((await request.json()).get("q", "")).strip()
        if len(q) < 2:
            return web.json_response({"error": "Say what you're looking for."}, status=400)
        s = await asyncio.to_thread(shopping.new_search, q)
        cid = self.core.db.create_chat("Shopping")
        tid, _ = await self.core.submit(shopping.search_prompt(s), "web", thread_id=cid)
        return web.json_response({"search": shopping.update_search(s["id"], task=tid, chat=cid)})

    async def shop_live(self, request: web.Request) -> web.Response:
        """The fast way: open Google Shopping in Yolkee's browser (you watch it live) and read the products right
        off the page. If the page can't be read, Yolkee does it the slow way in the background."""
        from .. import shopping
        b = await request.json()
        q = str(b.get("q", "")).strip()
        if len(q) < 2:
            return web.json_response({"error": "Say what you're looking for."}, status=400)
        if not switches.get("browser"):
            return web.json_response({"error": "The web browser is off."}, status=400)
        s = await asyncio.to_thread(shopping.new_search, q)
        await self._phone_browser(self.browser.set_view(bool(b.get("phone"))))
        await self._phone_browser(self.browser.open(shopping.google_url(q)))
        try:
            got = await self.browser.products()
        except Exception:
            got = []
        if got:
            await asyncio.to_thread(shopping.from_page, s["id"], got)
            s = shopping.update_search(s["id"], status="ready", source="page")
        else:
            cid = self.core.db.create_chat("Shopping")
            tid, _ = await self.core.submit(shopping.search_prompt(s), "web", thread_id=cid)
            s = shopping.update_search(s["id"], task=tid, chat=cid)
        return web.json_response({"search": s})

    async def shop_stores(self, request: web.Request) -> web.Response:
        from .. import shopping
        return web.json_response(await asyncio.to_thread(shopping.stores))

    async def shop_stores_save(self, request: web.Request) -> web.Response:
        from .. import shopping
        b = await request.json()
        return web.json_response(await asyncio.to_thread(shopping.save_stores, b.get("chosen"), b.get("member"), b.get("only")))

    async def shop_start(self, request: web.Request) -> web.Response:
        """After the quick questions: open Google Shopping for the refined search (you watch), and Yolkee narrows it
        to 3 that fit, then finds the cheapest way to get each."""
        from .. import shopping
        b = await request.json()
        q = str(b.get("q", "")).strip()[:120]
        needs = {str(k)[:40]: str(v)[:80] for k, v in (b.get("needs") or {}).items()}
        if len(q) < 2:
            return web.json_response({"error": "Say what you're looking for."}, status=400)
        if not switches.get("browser"):
            return web.json_response({"error": "The web browser is off."}, status=400)
        s = await asyncio.to_thread(shopping.new_search, q)
        where = b.get("where") if isinstance(b.get("where"), dict) else {}
        where = {"mode": str(where.get("mode", "any"))[:8], "site": shopping._site(str(where.get("site", "")))}
        await asyncio.to_thread(shopping.remember_where, str(b.get("cat", ""))[:30], where)
        cid = self.core.db.create_chat("Shopping")
        tid, _ = await self.core.submit(shopping.guided_prompt(s, needs, where), "web", thread_id=cid)
        s = shopping.update_search(s["id"], task=tid, chat=cid, needs=needs, guided=True, where=where)
        return web.json_response({"search": s})

    async def shop_compare(self, request: web.Request) -> web.Response:
        from .. import shopping
        b = await request.json()
        s = next((x for x in shopping.searches() if x["id"] == str(b.get("search", ""))), None)
        picks = [int(x) for x in (b.get("results") or [b.get("result", 0)]) if str(x).isdigit()]
        if not s or not picks or any(i >= len(s["results"]) for i in picks):
            return web.json_response({"error": "Pick a product first."}, status=400)
        cid = s.get("chat") or self.core.db.create_chat("Shopping")
        prompt = shopping.compare_prompt(s, picks[0]) if len(picks) == 1 else shopping.compare_many_prompt(s, picks[:4])
        tid, _ = await self.core.submit(prompt, "web", thread_id=cid)
        shopping.update_search(s["id"], comparing=picks[0], compare_picks=picks[:4], compare_task=tid, chat=cid, comparison=None)
        return web.json_response({"task": tid, "chat": cid})

    async def shop_search_remove(self, request: web.Request) -> web.Response:
        from .. import shopping
        await asyncio.to_thread(shopping.remove_search, request.match_info["sid"])
        return web.json_response({"ok": True})

    async def shop_buy(self, request: web.Request) -> web.Response:
        from .. import shopping
        b = await request.json()
        p = shopping.profile(*self._ship_ctx())
        if not p["line"]:
            return web.json_response({"error": "Add your shipping address first.", "need_address": True}, status=400)
        try:
            o = await asyncio.to_thread(shopping.new_order, str(b.get("search", "")), int(b.get("result", 0)), int(b.get("offer", 0)))
        except (ValueError, TypeError) as e:
            return web.json_response({"error": str(e)}, status=400)
        cid = self.core.db.create_chat("Shopping")
        tid, _ = await self.core.submit(shopping.buy_prompt(o, p), "web", thread_id=cid)
        return web.json_response({"order": shopping.update_order(o["id"], task=tid, chat=cid)})

    async def shop_track(self, request: web.Request) -> web.Response:
        from .. import shopping
        oid = str((await request.json()).get("order", ""))
        o = next((x for x in shopping.orders() if x["id"] == oid), None)
        if not o:
            return web.json_response({"error": "No such order"}, status=404)
        tid, _ = await self.core.submit(shopping.track_prompt(o), "web", thread_id=o.get("chat") or self.core.db.create_chat("Shopping"))
        return web.json_response({"task": tid})

    async def shop_profile(self, request: web.Request) -> web.Response:
        from .. import shopping
        b = await request.json()
        saved, me = self._ship_ctx()
        return web.json_response(await asyncio.to_thread(shopping.save_profile, b.get("name", ""), b.get("phone", ""),
                                                         b.get("email", ""), b.get("address"), b.get("notes", ""),
                                                         str(b.get("choice", "")), saved, me))

    async def shop_order_got(self, request: web.Request) -> web.Response:
        """You swiped "Got It" on an order Yolkee placed: delivered, even with no email to say so."""
        from .. import shopping
        o = await asyncio.to_thread(shopping.update_order, request.match_info["oid"], status="delivered", delivered_at=time.time())
        return web.json_response({"ok": True}) if o else web.json_response({"error": "That order is gone."}, status=404)

    async def shop_order_remove(self, request: web.Request) -> web.Response:
        from .. import shopping
        oid = request.match_info["oid"]
        await asyncio.to_thread(lambda: shopping._save("orders.json", [o for o in shopping.orders() if o["id"] != oid]))
        return web.json_response({"ok": True})

    async def health_meds(self, request: web.Request) -> web.Response:
        from .. import healthrecords
        b = await request.json()
        p = await asyncio.to_thread(healthrecords.med_change, str(b.get("add", "")), str(b.get("remove", "")),
                                    str(b.get("replace", "")))
        return web.json_response({"medications": p["medications"]})

    async def health_dated(self, request: web.Request) -> web.Response:
        from .. import healthrecords
        b = await request.json()
        try:
            p = await asyncio.to_thread(healthrecords.dated_change, str(b.get("kind", "")), b.get("add"), b.get("remove"))
        except healthrecords.RecordError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({k: p[k] for k in ("immunizations", "procedures")})

    async def health_mental(self, request: web.Request) -> web.Response:
        from .. import mental
        return web.json_response(await asyncio.to_thread(mental.view))

    async def health_mental_save(self, request: web.Request) -> web.Response:
        from .. import mental
        b = await request.json()
        try:
            r = await asyncio.to_thread(mental.save, str(b.get("kind", "")), b.get("answers"))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response(r)

    async def health_mental_remove(self, request: web.Request) -> web.Response:
        from .. import mental
        b = await request.json()
        return web.json_response(await asyncio.to_thread(mental.remove, str(b.get("id", ""))))

    async def health_me(self, request: web.Request) -> web.Response:
        from .. import healthscore
        return web.json_response(healthscore.public_me())

    async def health_me_save(self, request: web.Request) -> web.Response:
        from .. import healthscore
        b = await request.json()
        return web.json_response(await asyncio.to_thread(healthscore.save_me, str(b.get("born", "")), str(b.get("sex", "")),
                                                         b.get("height_cm"), b.get("context"), b.get("show_age")))

    async def health_metric(self, request: web.Request) -> web.Response:
        from .. import health
        return web.json_response(await asyncio.to_thread(health.history, request.match_info["key"]))

    def _health_link(self, token: str) -> str:
        base = self.cfg.web_url or ""
        if not base:
            cached = self.__dict__.get("_cache", {}).get("setup", {}).get("v") or {}
            base = cached.get("phone_url") or ""
        return f"{base.rstrip('/')}/hook/health/{token}" if base else ""

    async def health_setup(self, request: web.Request) -> web.Response:
        from .. import health
        if not self.cfg.web_url:
            try:
                data = await self._swr("setup", lambda: setup_check.run_checks(self.cfg), 20)
                if data.get("phone_url"):
                    self.cfg.web_url = data["phone_url"]
            except Exception:
                pass
        return web.json_response({"url": self._health_link(await asyncio.to_thread(health.token))})

    async def health_shortcut_link(self, request: web.Request) -> web.Response:
        """Make the signed Shortcut and a one-time link to it (Safari on the iPhone hands it to Shortcuts)."""
        from .. import health
        await self.health_setup(request)
        url = self._health_link(await asyncio.to_thread(health.token))
        if not url:
            return web.json_response({"error": "The private link is off."}, status=400)
        try:
            data = await asyncio.to_thread(health.signed_shortcut, url)
        except Exception as e:
            log.info("health shortcut: %s", e)
            return web.json_response({"error": str(e) if e.__class__.__name__ == "SignError" else f"Couldn't make the Shortcut on this Mac ({e}).", "manual": True}, status=400)
        once = secrets.token_urlsafe(24)
        self._shortcuts = {k: v for k, v in self.__dict__.get("_shortcuts", {}).items() if time.time() - v[1] < 900}   # old ones go
        self._shortcuts[once] = (data, time.time())
        base = url.split("/hook/")[0]
        page = f"{base}/hook/health-setup/{once}"           # what the iPhone opens: add it, then allow and send
        return web.json_response({"url": f"/hook/health-setup/{once}", "full": page, "qr": qr_svg(page),
                                  "qr_run": qr_svg(page + "?only=run")})

    async def health_setup_page(self, request: web.Request) -> web.Response:
        """The page the iPhone opens from the QR code: one button adds the Shortcut, the next runs it once, which is
        when iOS asks to allow Health, and sends today's numbers. (iOS always asks you to confirm both.)"""
        once = request.match_info["once"]
        item = self.__dict__.setdefault("_shortcuts", {}).get(once)
        if not item or time.time() - item[1] > 900:
            return web.Response(status=404, text="This code has expired. Show a new one in Yolkee on your Mac.")
        done = request.query.get("done") == "1"
        only_run = request.query.get("only") == "run"      # the Shortcut was added on the Mac: just allow and send
        base = self._public_base(request) or (request.scheme + "://" + request.host)
        run = "shortcuts://run-shortcut?" + urlencode({"name": "Yolkee Health", "x-success": f"{self._public_base(request) or (request.scheme + '://' + request.host)}/hook/health-setup/{once}?done=1"}).replace("+", "%20")
        page = f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Yolkee Health</title><style>
:root{{--bg:#f2f2f7;--card:#fff;--l:#1c1c1e;--l2:rgba(60,60,67,.6)}}@media (prefers-color-scheme:dark){{:root{{--bg:#000;--card:#1c1c1e;--l:#fff;--l2:rgba(235,235,245,.6)}}}}
body{{margin:0;background:var(--bg);color:var(--l);font:17px -apple-system,system-ui,sans-serif;text-align:center;padding:12vh 24px 40px}}
.t{{width:72px;height:72px;border-radius:20px;background:#fff;display:grid;place-items:center;margin:0 auto 18px;box-shadow:0 10px 28px -12px rgba(0,0,0,.3)}}
h1{{font-size:28px;margin:0 0 6px;letter-spacing:-.02em}}p{{color:var(--l2);margin:0 0 28px}}
a.b{{display:flex;align-items:center;gap:14px;text-align:left;text-decoration:none;color:var(--l);background:var(--card);border-radius:18px;padding:16px 18px;margin:0 auto 12px;max-width:420px}}
a.b i{{font-style:normal;width:30px;height:30px;border-radius:50%;background:#1c1c1e;color:#fff;display:grid;place-items:center;font-weight:600;flex:none}}
@media (prefers-color-scheme:dark){{a.b i{{background:#fff;color:#000}}}}a.b b{{display:block}}a.b small{{color:var(--l2)}}.alt{{font-size:14px;margin-top:22px}}.alt a{{color:#0a84ff}}
.q{{display:flex;gap:10px;justify-content:center;margin-top:26px}}.q a{{font-size:15px;text-decoration:none;color:#0a84ff;background:var(--card);border-radius:99px;padding:9px 16px}}</style>
<div class="t"><svg width="40" height="40" viewBox="0 0 24 24" fill="#ff2d55"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/></svg></div>
{'<h1>All set ✓</h1><p>Your numbers are in Yolkee.</p>'
  '<p class="alt">Every day on its own: Shortcuts → Automation → + → Time of Day → Yolkee Health → Run Immediately.</p>' if done else
 ('<h1>Last step</h1><p>Tap below, then tap Allow.</p>'
  f'<a class="b" href="{html_escape(run)}"><i>✓</i><span><b>Allow Health &amp; send</b><small>Yolkee Health is already on this iPhone (from your Mac)</small></span></a>'
  '<p class="alt">Not on this iPhone yet? Wait a few seconds for iCloud, then try again.</p>') if only_run else
 '<h1>Apple Health</h1><p>Two taps on this iPhone.</p>'
 f'<a class="b" href="/hook/health-shortcut/{once}"><i>1</i><span><b>Add Shortcut</b><small>Tap Download, then <b>⬇︎</b> in the address bar → Yolkee Health → Add Shortcut</small></span></a>'
 f'<a class="b" href="{html_escape(run)}"><i>2</i><span><b>Allow Health &amp; send</b><small>Tap Allow, then it comes back here</small></span></a>'
 '<p class="alt">Downloaded already? Open the Files app → Downloads → Yolkee Health.</p>'}
<p class="alt">Says “not allowed”? Settings → Apps → Shortcuts → Advanced → Allow Sharing Large Amounts of Data.</p>
<div class="q"><a href="shortcuts://">Open Shortcuts</a><a href="x-apple-health://">Open Health</a></div>"""
        return web.Response(text=page, content_type="text/html", headers={"Cache-Control": "no-store"})

    async def health_ask_phone(self, request: web.Request) -> web.Response:
        """Sync from the Mac: Health lives on the iPhone, so the iPhone gets a nudge; one tap runs the Shortcut."""
        n = await self.push.send("Apple Health", "Tap to send today's numbers to Yolkee.", "/#/health?run=1",
                                 tag="health-run")
        return web.json_response({"sent": n})

    async def health_shortcut_on_mac(self, request: web.Request) -> web.Response:
        """Add the Shortcut on this Mac instead: Shortcuts asks once here, then iCloud puts it on your iPhone."""
        from .. import health
        url = self._health_link(await asyncio.to_thread(health.token))
        if not url:
            return web.json_response({"error": "The private link is off."}, status=400)
        try:
            data = await asyncio.to_thread(health.signed_shortcut, url)
        except Exception as e:
            return web.json_response({"error": str(e)[:200]}, status=400)
        return await self._open_in_shortcuts("Yolkee Health", data)

    async def _open_in_shortcuts(self, name: str, data: bytes) -> web.Response:
        """Hand a signed Shortcut to the Shortcuts app on this Mac: one click on Add Shortcut, iCloud does the rest."""
        f = switches.home() / "cache" / "shortcuts" / f"{name}.shortcut"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        await asyncio.to_thread(subprocess.run, ["open", "-a", "Shortcuts", str(f)], capture_output=True)
        return web.json_response({"ok": True})

    async def health_shortcut_file(self, request: web.Request) -> web.Response:
        item = self.__dict__.setdefault("_shortcuts", {}).get(request.match_info["once"])   # the page may ask twice
        if not item or time.time() - item[1] > 900:
            return web.Response(status=404, text="This link has expired. Tap Add to iPhone again in Yolkee.")
        return web.Response(body=item[0], content_type="application/octet-stream",
                            headers={"Content-Disposition": 'attachment; filename="Yolkee Health.shortcut"', "Cache-Control": "no-store"})

    async def health_new_link(self, request: web.Request) -> web.Response:
        from .. import health
        b = await request.json() if request.can_read_body else {}
        err = await self._face_check(request, b)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        return web.json_response({"url": self._health_link(await asyncio.to_thread(health.new_token))})
