"""Health, meals and health records. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    INLINE_TYPES, Path, asyncio, datetime, json, log, mimetypes, os,
    quote, re, secrets, subprocess, switches, time, timedelta, web,
)


class HealthRoutes:
    # ------------------------------------------------------------------ health (Apple Health, via a Shortcut)
    async def health_push(self, request: web.Request) -> web.Response:
        from .. import health
        if not secrets.compare_digest(request.match_info["token"], await asyncio.to_thread(health.token)):
            log.info("health sync: wrong link")
            return web.json_response({"error": "This link is old. Tap Add to iPhone in Yolkee → Health again."}, status=404)
        if (request.content_length or 0) > 4_000_000:
            return web.json_response({"error": "Too big"}, status=413)
        try:
            body = await request.json()
        except Exception:
            body = dict(await request.post())
        if not isinstance(body, dict):
            return web.json_response({"error": "Send a dictionary"}, status=400)
        r = await asyncio.to_thread(health.record, body)
        log.info("health sync: got %s, saved %s, types %s", sorted(body)[:8], sorted(r["saved"]), r.get("types", ""))  # names only
        return web.json_response({"ok": True, **r})

    async def health_view(self, request: web.Request) -> web.Response:
        from .. import health
        return web.json_response(await asyncio.to_thread(health.overview, int(request.query.get("days", "30") or 30)))

    async def health_apple_export(self, request: web.Request) -> web.Response:
        """Health's "Export All Health Data" file (often 100 MB+ zipped, GBs inside): saved to disk, then read in the
        background. One at a time; the page follows along with /api/health/apple-export/status."""
        from .. import health
        import tempfile
        job = self.__dict__.setdefault("_ah_job", {})
        if job.get("running"):
            return web.json_response({"running": True, "progress": job.get("progress", 0)})
        for old in health.home().glob("tmp*.zip"):            # left over from an import that was cut short
            try:
                old.unlink()
            except OSError:
                pass
        fd, tmp = tempfile.mkstemp(suffix=".zip", dir=str(health.home()))
        size = 0
        try:
            with os.fdopen(fd, "wb") as f:
                async for chunk in request.content.iter_chunked(1 << 20):
                    size += len(chunk)
                    if size > 4 << 30:
                        raise ValueError("That file is too big.")
                    f.write(chunk)
        except ValueError as e:
            os.unlink(tmp)
            return web.json_response({"error": str(e)}, status=413)
        job.clear()
        job.update({"running": True, "progress": 0.0, "started": time.time()})

        def run():
            try:
                job["result"] = health.import_apple_export(tmp, progress=lambda f: job.__setitem__("progress", f))
                log.info("apple export: %s days", job["result"]["days"])
            except ValueError as e:
                job["error"] = str(e)
            except Exception as e:
                log.info("apple export: %s", type(e).__name__)
                job["error"] = "Couldn't read that file. Export it again from the Health app."
            finally:
                job["running"] = False
                job["progress"] = 1.0
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

        asyncio.get_running_loop().run_in_executor(None, run)
        return web.json_response({"running": True, "progress": 0})

    async def health_apple_export_status(self, request: web.Request) -> web.Response:
        job = self.__dict__.get("_ah_job") or {}
        return web.json_response({k: job.get(k) for k in ("running", "progress", "result", "error", "started")})

    # ------------------------------------------------------------------ meals
    async def meals_view(self, request: web.Request) -> web.Response:
        from .. import meals
        return web.json_response(await asyncio.to_thread(meals.view, 7))

    async def meals_add(self, request: web.Request) -> web.Response:
        """JSON {text, kind}, or a photo as the raw body with X-Text / X-Kind / X-Filename headers."""
        from urllib.parse import unquote
        from .. import meals
        photo, name = None, ""
        if request.content_type == "application/json":
            b = await request.json()
            text, kind = str(b.get("text", "")), str(b.get("kind", ""))
        else:
            photo = await request.read()
            name = unquote(request.headers.get("X-Filename", "meal.jpg"))
            text, kind = unquote(request.headers.get("X-Text", "")), unquote(request.headers.get("X-Kind", ""))
        when = (b.get("when", "") if request.content_type == "application/json" else request.headers.get("X-When", "")) or ""
        try:
            m = await asyncio.to_thread(meals.add, text, kind, photo, name, str(when)[:16])
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        att = []
        if photo:
            try:
                att = [self.core.save_upload(name or "meal.jpg", photo)]
            except ValueError:
                att = []
        cid = self.core.db.create_chat("Meals")
        tid, _ = await self.core.submit(meals.prompt(m), "web", thread_id=cid, attachments=att,
                                        label=f"Log {m['kind'].lower()}")
        if photo and switches.get("meal_photos"):        # you said yes: it also goes into Photos (iCloud brings it to the iPhone)
            asyncio.create_task(self._to_photos(photo, cid))
        if att:                                           # the photo was only for reading it: gone once Yolkee is done
            asyncio.create_task(self._drop_upload_after(tid, att))
        return web.json_response({"meal": m, "task": tid, "chat": cid})

    async def _to_photos(self, photo: bytes, cid: int) -> None:
        import tempfile
        from .. import photoslib
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(photo)
            path = f.name
        try:
            await asyncio.to_thread(photoslib.add, path)
        except photoslib.PhotosError as e:
            tid = self.core.db.create_task(0, "Photos", None, "yolkee", None, cid)
            self.core.db.update_task(tid, status="done", result=f"I couldn't put this photo in Photos. {e}")
            await self.core.emit("created", tid, pos=0)
        finally:
            Path(path).unlink(missing_ok=True)

    async def meals_photos_setting(self, request: web.Request) -> web.Response:
        """Keep every meal photo in Photos (yes/no). Saying yes asks the Mac for permission right away."""
        from .. import photoslib
        b = await request.json()
        on = bool(b.get("on"))
        switches.put("meal_photos", on)
        if not on:
            return web.json_response({"ok": True, "on": False})
        try:
            await asyncio.to_thread(photoslib.check)
        except photoslib.PhotosError as e:
            return web.json_response({"ok": False, "on": True, "why": str(e)})
        return web.json_response({"ok": True, "on": True})

    async def _drop_upload_after(self, tid: int, att: list[str], limit: float = 1800) -> None:
        """The meal photo was only lent to the AI: delete it once the answer is in."""
        t0 = time.time()
        while time.time() - t0 < limit:
            await asyncio.sleep(5)
            t = self.core.db.get_task(tid)
            if not t or t["status"] not in ("queued", "running", "awaiting_approval"):
                break
        for u in att:
            p = self.core.upload_path(u)
            if p:
                try:
                    p.unlink()
                except OSError:
                    pass
        try:
            self.core.db.update_task(tid, attachments="[]")
        except Exception:
            pass

    async def meals_plan(self, request: web.Request) -> web.Response:
        from .. import meals
        cid = self.core.db.create_chat("Meal plan")
        tid, _ = await self.core.submit(meals.plan_prompt(), "web", thread_id=cid)
        return web.json_response({"task": tid, "chat": cid})

    async def meals_edit(self, request: web.Request) -> web.Response:
        from .. import meals
        b = await request.json()
        try:
            m = await asyncio.to_thread(meals.update, request.match_info["mid"],
                                        **{k: b[k] for k in ("text", "kind", "kcal", "protein", "carbs", "fat") if k in b})
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"meal": m})

    async def calories_view(self, request: web.Request) -> web.Response:
        """Calories: one day's meals (?day=YYYY-MM-DD, default today), your goal, and every day so far for the chart."""
        from datetime import date as _date
        from .. import meals
        try:
            d = await asyncio.to_thread(meals.day, request.query.get("day") or _date.today().isoformat())
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        d["history"] = await asyncio.to_thread(meals.history, 90)
        return web.json_response(d)

    async def calories_goal(self, request: web.Request) -> web.Response:
        from .. import meals
        b = await request.json()
        try:
            g = await asyncio.to_thread(meals.set_goal, b.get("kcal"))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"goal": g})

    async def meals_remove(self, request: web.Request) -> web.Response:
        from .. import meals
        await asyncio.to_thread(meals.remove, request.match_info["mid"])
        return web.json_response({"ok": True})

    async def meals_photo(self, request: web.Request) -> web.StreamResponse:
        from .. import meals
        p = meals.photo_path(request.match_info["mid"])
        if not p:
            raise web.HTTPNotFound()
        return web.FileResponse(p, headers={"Cache-Control": "private, max-age=86400"})

    # ------------------------------------------------------------------ health records & health accounts
    async def hr_list(self, request: web.Request) -> web.Response:
        from .. import healthrecords as hr
        try:
            known = json.loads((Path(__file__).resolve().parent.parent / "extensions" / "health_portals.json").read_text())
        except (OSError, ValueError):
            known = []
        known = [k for k in known if isinstance(k, dict) and str(k.get("name", "")).strip()
                 and (not k.get("url") or str(k["url"]).startswith("https://"))][:20]
        for p in hr.portals():           # apps now connect through their official APIs (wearables), not a website
            if p.get("kind") == "app":
                hr.remove_portal(p["site"])
        recs = await asyncio.to_thread(hr.items)
        try:
            apps = json.loads((Path(__file__).resolve().parent.parent / "extensions" / "health_apps.json").read_text())
        except (OSError, ValueError):
            apps = []
        apps = [a for a in apps if isinstance(a, dict) and a.get("name") and all(str(a.get(k) or "https://").startswith("https://")
                                                                                for k in ("url", "export"))][:20]
        from .. import connectors
        for x in known + apps + hr.portals():            # each company's own icon, fetched once in the background
            d = x.get("icon") or hr.brand_domain(x.get("site") or x.get("url") or x.get("export") or "")
            if d:
                connectors.fetch_later("site", d)
        hs = self._hsync_state()
        ports = []
        for p in hr.portals():
            sy = hs.get(p["site"])
            got = any(r["source"] == p["name"] and r["added"] > (sy or {}).get("started", 0) for r in recs) if sy else False
            if not p.get("signed_in"):
                state = "connect"                     # never signed in here
            elif sy and sy["status"] in ("done", "failed", "cancelled") and sy["started"] > p["signed_in"] and not got:
                state = "signin"                      # the last sync couldn't get in: sign in again
            else:
                state = "sync"
            ports.append({**p, "state": state})
        return web.json_response({"records": recs, "trends": await asyncio.to_thread(hr.trends), "portals": ports,
                                  "apps": apps,
                                  "summary": await asyncio.to_thread(hr.summary), "syncing": self._hsync_state(),
                                  "folder": str(hr.folder()).replace(str(Path.home()), "~"),
                                  "known": known, "allowed": hr.ai_allowed()})

    async def ins_view(self, request: web.Request) -> web.Response:
        from .. import insurance
        return web.json_response(await asyncio.to_thread(insurance.view))

    async def ins_remove(self, request: web.Request) -> web.Response:
        from .. import insurance
        return web.json_response(await asyncio.to_thread(insurance.remove, request.match_info["kind"], request.match_info["iid"]))

    async def hr_add(self, request: web.Request) -> web.Response:
        from urllib.parse import unquote
        from .. import healthrecords as hr
        name = unquote(request.headers.get("X-Filename", "report.pdf"))
        data = await request.read()
        try:
            rec = await asyncio.to_thread(hr.add_file, name, data)
            if request.headers.get("X-Kind") == "insurance":       # a card, EOB or plan document from the Insurance page
                m = hr._load(rec["id"])
                m["kind"] = "insurance"
                hr._save(m)
                rec["kind"] = "insurance"
        except hr.RecordError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"record": rec})

    async def hr_remove(self, request: web.Request) -> web.Response:
        from .. import healthrecords as hr
        try:
            await asyncio.to_thread(hr.remove, request.match_info["rid"])
        except hr.RecordError as e:
            return web.json_response({"error": str(e)}, status=404)
        return web.json_response({"ok": True})

    async def hr_file(self, request: web.Request) -> web.StreamResponse:
        from .. import healthrecords as hr
        try:
            p = hr.file_path(request.match_info["rid"])
        except hr.RecordError:
            p = None
        if not p:
            raise web.HTTPNotFound()
        resp = web.FileResponse(p)
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        resp.content_type = ctype
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
        if ctype not in INLINE_TYPES:
            resp.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(p.name, safe='')}"
        return resp

    async def _health_sync(self, p: dict) -> dict:
        from .. import healthrecords
        cur = self.__dict__.setdefault("_hsync", {}).get(p["site"])
        if cur:
            t = self.core.db.get_task(cur["task"])
            if t and t["status"] in ("queued", "running"):
                return cur
        cid = self.core.db.create_chat()
        tid, _ = await self.core.submit(healthrecords.sync_prompt(p), "web", thread_id=cid,
                                        label=f"Bring in {p.get('name') or p['site']}")
        self._hsync[p["site"]] = {"task": tid, "chat": cid, "started": time.time()}
        return self._hsync[p["site"]]

    async def hr_results(self, request: web.Request) -> web.Response:
        from .. import healthrecords as hr
        rows = await asyncio.to_thread(hr.results)
        return web.json_response({"results": rows, "missing_ranges": sum(1 for x in rows if not x["range"])})

    async def hr_tidy(self, request: web.Request) -> web.Response:
        """Re-read every record against the one standard (the report's own ranges, who measured it)."""
        from .. import healthrecords as hr
        if not hr.ai_allowed():
            return web.json_response({"error": hr.NOT_ALLOWED}, status=403)
        cid = self.core.db.create_chat("Health records")
        tid, _ = await self.core.submit(
            "Tidy my health records to one standard. For every record in health_records that has values: open it with "
            "health_record_read and save it again with health_record_save: the same values, each with the report's OWN "
            "normal range copied exactly as printed (empty if it shows none), flags only from that range or the "
            "report's own H/L marks, and lab = who measured it (lab, hospital or device). Don't invent ranges. When done, "
            "tell me in two sentences what's out of range.", "web", thread_id=cid)
        return web.json_response({"task": tid, "chat": cid})

    async def hr_finder(self, request: web.Request) -> web.Response:
        """Show the Health Records folder (or one document in it) in Finder on the Mac."""
        from .. import healthrecords as hr
        body = await request.json()
        target = hr.folder()
        if body.get("workbook"):                               # open the spreadsheet itself (Numbers or Excel)
            path = await asyncio.to_thread(hr.write_workbook)
            if path:
                await asyncio.to_thread(subprocess.run, ["open", path], capture_output=True)
                return web.json_response({"ok": True, "path": path})
        rid = str(body.get("id", ""))
        if rid:
            try:
                m = hr._load(rid)
                if m.get("exported") and Path(m["exported"]).exists():
                    target = Path(m["exported"])
            except hr.RecordError:
                pass
        target.parent.mkdir(parents=True, exist_ok=True) if target.suffix else target.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(subprocess.run, ["open", "-R" if target.suffix else "", str(target)] if target.suffix
                                else ["open", str(target)], capture_output=True)
        return web.json_response({"ok": True, "path": str(target)})

    async def hr_sync(self, request: web.Request) -> web.Response:
        """Pull everything from a connected health account into Health (in the background, its own conversation)."""
        from .. import healthrecords
        body = await request.json()
        p = next((x for x in healthrecords.portals() if x["site"] == str(body.get("site", ""))), None)
        if not p:
            return web.json_response({"error": "Connect that portal first."}, status=404)
        if not healthrecords.ai_allowed():
            return web.json_response({"error": healthrecords.NOT_ALLOWED}, status=403)
        return web.json_response(await self._health_sync(p))

    def _hsync_state(self) -> dict:
        out = {}
        for site, v in self.__dict__.get("_hsync", {}).items():
            t = self.core.db.get_task(v["task"])
            if t:
                out[site] = {**v, "status": t["status"], "waiting": t["status"] == "running" and self._task_waiting(v["task"])}
        return out

    async def hr_allow(self, request: web.Request) -> web.Response:
        body = await request.json()
        switches.put("health_ai", bool(body.get("on")))
        return web.json_response({"ok": True, "allowed": bool(switches.get("health_ai"))})

    async def hr_portal_add(self, request: web.Request) -> web.Response:
        from .. import healthrecords as hr
        body = await request.json()
        try:
            p = hr.add_portal(str(body.get("name", "")), str(body.get("url", "")), str(body.get("kind", "clinic")),
                              str(body.get("icon", "")))
            if body.get("signed_in"):                    # added right after you signed in to it
                hr.mark_signed_in(p["site"])
        except hr.RecordError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"portal": p})

    async def hr_portal_remove(self, request: web.Request) -> web.Response:
        from .. import healthrecords as hr
        hr.remove_portal(request.match_info["site"])
        return web.json_response({"ok": True})

    async def sites_popular(self, request: web.Request) -> web.Response:
        """The websites offered in Accounts (extensions/sites.json, open to contributions)."""
        try:
            rows = json.loads((Path(__file__).resolve().parent.parent / "extensions" / "sites.json").read_text())
        except (OSError, ValueError):
            rows = []
        ok = [r for r in rows if isinstance(r, dict) and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", str(r.get("site", "")))
              and str(r.get("login", "")).startswith("https://") and str(r.get("name", "")).strip()][:40]
        return web.json_response({"sites": ok})

    async def goals_list(self, request: web.Request) -> web.Response:
        from .. import goals
        return web.json_response({"goals": goals.items(), "done": [g for g in goals.items(True) if g.get("done")][-10:], **goals.view()})

    async def goals_add(self, request: web.Request) -> web.Response:
        from .. import goals
        body = await request.json()
        try:
            g = goals.add(str(body.get("title", "")), str(body.get("why", "")), "you", str(body.get("horizon", "short")),
                          str(body.get("area", "life")), str(body.get("due", "")), body.get("steps"),
                          str(body.get("remind", "")), body.get("days"), body.get("times"))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True, "goal": g})

    async def shortcuts_get(self, request: web.Request) -> web.Response:
        """Your Ask shortcuts on the home screen (up to 6, in order) and the ones you made yourself."""
        from .. import switches
        try:
            d = json.loads((switches.home() / "shortcuts.json").read_text())
        except (OSError, ValueError):
            d = {}
        return web.json_response({"home": d.get("home"), "custom": d.get("custom", []), "uses": d.get("uses", {})})

    async def shortcuts_set(self, request: web.Request) -> web.Response:
        from .. import switches
        b = await request.json()
        home = [str(k)[:24] for k in (b.get("home") or []) if re.fullmatch(r"[a-z0-9_]{1,24}", str(k))][:6]
        custom = []
        for c in (b.get("custom") or [])[:40]:
            if not isinstance(c, dict):
                continue
            cid, label, prompt = str(c.get("id", ""))[:24], " ".join(str(c.get("label", "")).split())[:24], str(c.get("prompt", "")).strip()[:600]
            if re.fullmatch(r"c_[a-z0-9]{1,20}", cid) and label and prompt:
                custom.append({"id": cid, "label": label, "prompt": prompt})
        uses = {}                                          # how often you tap each one: the most used come first on Home
        for k, v in (b.get("uses") or {}).items() if isinstance(b.get("uses"), dict) else []:
            if re.fullmatch(r"[a-z0-9_]{1,24}", str(k)) and isinstance(v, (int, float)) and 0 <= v < 1e6:
                uses[str(k)] = int(v)
        p = switches.home() / "shortcuts.json"
        p.write_text(json.dumps({"home": home, "custom": custom, "uses": dict(list(uses.items())[:80])}, ensure_ascii=False))
        return web.json_response({"home": home, "custom": custom, "uses": uses})

    async def tabs_get(self, request: web.Request) -> web.Response:
        """Your tab order (dragged in the Mac's sidebar); the first 6 are the iPhone's tab bar."""
        from .. import switches
        try:
            order = json.loads((switches.home() / "tabs.json").read_text()).get("order", [])
        except (OSError, ValueError):
            order = []
        return web.json_response({"order": order})

    async def tabs_set(self, request: web.Request) -> web.Response:
        from .. import switches
        b = await request.json()
        order = [str(k)[:20] for k in (b.get("order") or []) if re.fullmatch(r"[a-z]{2,20}", str(k))][:30]
        (switches.home() / "tabs.json").write_text(json.dumps({"order": order}))
        return web.json_response({"order": order})

    async def news_view(self, request: web.Request) -> web.Response:
        from .. import feed, lifestyle
        if request.query.get("only") == "prefs":    # the News page needs just your picks: don't wait on every feed
            return web.json_response({"prefs": lifestyle.state()["prefs"]["news"]})
        items = await feed.rss_items(request.query.get("refresh") == "1")
        return web.json_response({"items": items, "sources": feed.rss_sources(), "prefs": lifestyle.state()["prefs"]["news"],
                                  "suggested": [{"name": n, "url": u} for n, u in feed.SUGGESTED
                                                if u not in {s["url"] for s in feed.rss_sources()}]})

    async def news_sources(self, request: web.Request) -> web.Response:
        from .. import feed
        b = await request.json()
        try:
            if b.get("remove"):
                rows = await asyncio.to_thread(feed.remove_rss, str(b["remove"]))
            else:
                rows = await asyncio.to_thread(feed.add_rss, str(b.get("name", "")), str(b.get("url", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"sources": rows})

    async def travel_view(self, request: web.Request) -> web.Response:
        from .. import travel, trips
        v = await asyncio.to_thread(trips.view)
        cut = (datetime.now().date() - timedelta(days=183)).isoformat()
        v["past"] = [t for t in v["past"] if (t.get("end") or t.get("start") or "") >= cut]
        both = await asyncio.to_thread(trips.with_calendar, v["upcoming"] + v["past"])   # fill gaps from your calendar
        v["upcoming"], v["past"] = both[:len(v["upcoming"])], both[len(v["upcoming"]):]
        v["calendar"], v["mail"] = [], []
        v["leave"] = travel.next_leave()
        from .. import lifestyle
        v["life"] = await asyncio.to_thread(lifestyle.travel_history)
        from .. import preset
        v["apps"] = await asyncio.to_thread(preset.travel)   # flights and hotels your AI searches directly
        return web.json_response(v)

    async def purchases_view(self, request: web.Request) -> web.Response:
        """What you bought in the last 6 months (from order emails and texts) and your shopping preferences."""
        from .. import lifestyle
        return web.json_response(await asyncio.to_thread(lifestyle.shopping_view))

    async def food_view(self, request: web.Request) -> web.Response:
        """Your food profile (from the quiz or picked by hand) and what you logged lately."""
        from .. import lifestyle, meals
        st = await asyncio.to_thread(lifestyle.state)
        try:
            m = await asyncio.to_thread(meals.view, 7)
        except Exception:
            m = {}
        from .. import preset
        apps = await asyncio.to_thread(preset.food)       # restaurants your AI searches directly
        return web.json_response({"prefs": st["prefs"]["food"], "meals": m, "apps": apps})

    async def prefs_save(self, request: web.Request) -> web.Response:
        from .. import lifestyle
        b = await request.json()
        try:
            p = await asyncio.to_thread(lifestyle.save_prefs, request.match_info["kind"], b if isinstance(b, dict) else {})
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"prefs": p})

    async def lifestyle_refresh(self, request: web.Request) -> web.Response:
        """Pull to refresh on Shopping or Travel: look at new mail and texts now."""
        from .. import lifestyle
        n = await lifestyle.run(self.core)
        return web.json_response({"new": n})

    def switches_get(self, k):
        from .. import switches
        return switches.get(k)

    async def travel_save(self, request: web.Request) -> web.Response:
        from .. import trips
        b = await request.json()
        if not isinstance(b, dict) or not (str(b.get("place") or b.get("title") or b.get("id") or "").strip()):
            return web.json_response({"error": "Where are you going?"}, status=400)
        return web.json_response(await asyncio.to_thread(trips.save, [b]))

    async def travel_packai(self, request: web.Request) -> web.Response:
        """✨ Make my packing list: Yolkee adds what this trip needs."""
        from .. import trips
        try:
            v = await trips.ai_pack(self.core, request.match_info["tid"])
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=503)
        return web.json_response(v)

    async def travel_pack(self, request: web.Request) -> web.Response:
        from .. import trips
        b = await request.json()
        try:
            return web.json_response(await asyncio.to_thread(trips.pack, request.match_info["tid"], b.get("index"), str(b.get("add", ""))))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)

    async def travel_remove(self, request: web.Request) -> web.Response:
        from .. import trips
        return web.json_response(await asyncio.to_thread(trips.remove, request.match_info["tid"]))

    async def goals_update(self, request: web.Request) -> web.Response:
        from .. import goals
        b = await request.json()
        try:
            g = goals.update(request.match_info["gid"], **{k: b.get(k) for k in ("title", "why", "horizon", "area", "due", "steps", "step", "remind", "days", "times") if k in b})
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return web.json_response({"ok": True, "goal": g})

    async def goals_plan(self, request: web.Request) -> web.Response:
        """Ask the assistant to plan a goal: it looks at everything it knows and saves steps with goals_plan."""
        from .. import goals
        g = next((x for x in goals.items(True) if x["id"] == request.match_info["gid"]), None)
        if not g:
            raise web.HTTPNotFound()
        prompt = (f"Make a plan for my goal \"{g['title']}\" (id {g['id']}, {'long-term' if g.get('horizon') == 'long' else 'short-term'}"
                  + (f", by {g['due']}" if g.get("due") else "") + "). Look at what you know about me that matters for it: my calendar, "
                  "health trends, spending, notes and memory. Then break it into 3 to 7 small, concrete steps I can actually do, "
                  "in order, and save them with goals_plan. Reply with the plan in a few short lines and one sentence on why it fits me.")
        return web.json_response({"ok": True, "prompt": prompt})        # the page sends it as a new chat

    GOAL_YES, GOAL_NO = "Start", "Skip"
    GOAL_ANSWERS = {"Start": "done", "Doing it now": "done", "Skip": "skip", "Not today": "skip"}

    def _goal_answer(self, thread, prompt: str) -> str:
        from .. import goals
        if prompt not in self.GOAL_ANSWERS or not thread:
            return ""
        try:
            last = json.loads(self.core.db.get_setting("goal_nudge") or "{}")
        except ValueError:
            return ""
        if last.get("chat") != thread or last.get("day") != datetime.now().date().isoformat():
            return ""
        try:
            sc = goals.checkin(last["gid"], self.GOAL_ANSWERS[prompt])
        except ValueError:
            return ""
        self._fresh("home")
        return self.goal_reply(sc["goal"], self.GOAL_ANSWERS[prompt], sc["streak"])

    @staticmethod
    def goal_reply(title: str, answer: str, streak: int = 0) -> str:
        """The answer to Start / Skip, written ahead: warm, short, and there the moment you tap."""
        import random
        low = title.lower()
        if answer == "done":
            if streak >= 2:
                line = random.choice([f"{streak} days in a row! 🔥 Go get it.", f"Day {streak} of your streak 🔥 You've got this.",
                                      f"That's {streak} days straight 🔥 Proud of you."])
            else:
                line = random.choice(["Yes! 🎉 You've got this.", "Love it 💪 Go for it.", "Nice! 🙌 Have fun with it."])
            if re.search(r"sleep|bed|\u7761", low):
                line += " Sleep well 🌙"
            return line
        alt = ("Even 5 minutes counts, if you feel like it." if re.search(r"run|walk|jog|gym|workout|exercise|yoga|swim|bike|\u8dd1|\u8fd0\u52a8", low)
               else "Even a page or two counts." if re.search(r"read|book|\u8bfb", low)
               else "Maybe a glass now and one later?" if re.search(r"water|drink|\u559d\u6c34", low)
               else "Tomorrow's a fresh start.")
        return random.choice(["No worries 💛 ", "That's okay, rest is part of it 💛 ", "All good 💛 "]) + alt

    def _goal_chat(self) -> int:
        from .. import reach
        return reach.main_chat(self.core.db)

    @staticmethod
    def nudge_text(g: dict) -> str:
        t, title = g.get("at") or g.get("remind", ""), g["title"]
        hm = datetime.strptime(t, "%H:%M").strftime("%-I:%M %p") if t else ""
        low = title.lower()
        if re.search(r"sleep|bed|\u7761", low):
            line = f"It's {hm}. Time to wind down 🌙 Phone down, lights low. Heading to bed?"
        elif re.search(r"run|walk|jog|gym|workout|exercise|yoga|swim|bike|\u8dd1|\u8fd0\u52a8", low):
            line = f"It's {hm}, your time for “{title}” 🏃 Shoes on?"
        elif re.search(r"read|book|\u8bfb", low):
            line = f"{hm}: a few pages of “{title}”? 📖"
        elif re.search(r"water|drink|\u559d\u6c34", low):
            line = "Quick sip of water? 💧"
        elif re.search(r"meditat|breath|\u51a5\u60f3", low):
            line = "Two minutes to breathe? 🧘"
        else:
            line = f"It's {hm}, time for “{title}”. Ready?"
        cards = json.dumps([{"type": "choices", "options": [HealthRoutes.GOAL_YES, HealthRoutes.GOAL_NO]}])
        return f"{line}\n\n```cards\n{cards}\n```"

    async def goals_loop(self) -> None:
        """At a goal's reminder time: a nudge in your Goals chat and on your phone, with Doing it now / Not today."""
        from .. import goals
        await asyncio.sleep(30)
        while True:
            try:
                for g in await asyncio.to_thread(goals.due_nudges):
                    goals.mark_nudged(g["id"], g.get("at", ""))
                    cid = self._goal_chat()
                    tid = self.core.db.create_task(0, g["title"], None, "yolkee", None, cid)
                    self.core.db.update_task(tid, status="done", label=g["title"], result=self.nudge_text(g))
                    self.core.db.set_setting("goal_nudge", json.dumps({"chat": cid, "gid": g["id"], "task": tid,
                                                                       "day": datetime.now().date().isoformat()}))
                    await self.core.emit("created", tid, pos=0)
                    await self._notify(self.core.identity.fields().get("name") or "Yolkee",
                                       self.nudge_text(g).split("\n")[0], f"/#/chat/{cid}", f"goal-{g['id']}")
            except Exception as e:
                log.warning("goal nudges: %s", e)
            await asyncio.sleep(60)

    async def mirror_view(self, request: web.Request) -> web.Response:
        from .. import mirror
        return web.json_response(mirror.status(self.core.identity))

    async def mirror_now(self, request: web.Request) -> web.Response:
        """Rewrite ~/Documents/<Yolkee>/<Yolkee>.xlsx now."""
        from .. import mirror
        try:
            await asyncio.to_thread(mirror.write, self.core.identity, True)
        except Exception as e:
            log.warning("mirror now: %s", e)
            return web.json_response({"error": "Couldn't write the file right now."}, status=500)
        return web.json_response(mirror.status(self.core.identity))

    async def mirror_reveal(self, request: web.Request) -> web.Response:
        """Show the file in Finder (on the Mac)."""
        from .. import mirror
        p = mirror.path(self.core.identity)
        if not p.exists():
            await asyncio.to_thread(mirror.write, self.core.identity, True)
        try:
            subprocess.run(["open", "-R", str(p)], timeout=10)
        except Exception:
            return web.json_response({"error": "Couldn't open Finder."}, status=500)
        return web.json_response({"ok": True})
