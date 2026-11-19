"""Talking to Yolkee: voice in, its speaking voice, and Siri. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    Path, asyncio, log, secrets, subprocess, switches, time, voice,
    web,
)


class VoiceRoutes:
    # ------------------------------------------------------------------ voice
    def _voice_hints(self) -> str:
        """Words you're likely to say: your assistant's name, your places and people, things Yolkee remembers."""
        idt = self.core.identity
        bits = [idt.fields().get("name", "")]
        p = idt.profile()
        bits += [v.split(",")[0] for v in p.get("addresses", {}).values() if v]
        bits += [ln.split(":", 1)[-1].strip() for ln in p.get("doc", "").splitlines()[:6]]
        bits += [f["text"] for f in idt.facts()[-8:]]
        return "\uff0c".join(b for b in bits if b)[:250]

    # ------------------------------------------------------------------ a call (call.py)
    async def call_start(self, request: web.Request) -> web.Response:
        from .. import call
        if not voice.installed():
            return web.json_response({"error": "Voice is off.", "setup": True}, status=409)
        b = await request.json()
        thread = int(b["chat_id"]) if str(b.get("chat_id", "")).isdigit() else self.core.db.create_chat("Call")
        mine = [t["prompt"] for t in self.core.db.recent_tasks(40) if t["source"] == "web"][:15]
        c = call.start(thread, call.usual_lang(mine))
        asyncio.get_running_loop().run_in_executor(None, voice.warm_up)        # the speech model ready before you speak
        return web.json_response({"call": c["id"], "chat_id": thread, "lang": c["base"]})

    async def call_audio(self, request: web.Request) -> web.Response:
        """Your voice as you speak: 16 kHz 16-bit sound, a piece at a time. Back: the words so far; with end=1, the
        whole turn, heard again from the start for the best words."""
        from .. import call
        c = call.get(request.query.get("call", ""))
        if not c:
            return web.json_response({"error": "The call ended."}, status=404)
        if request.query.get("fresh") == "1":
            c["pcm"], c["said"], c["heard_len"], c["ulang"] = bytearray(), "", 0, ""
            c["turn"] = c.get("turn", 0) + 1
        c["pcm"] += (await request.read())[: call.MAX_UTTER]
        del c["pcm"][call.MAX_UTTER:]
        if request.query.get("end") == "1":
            if c.get("task") and not c["task"].done():    # one pass at a time: the one going on is nearly all of it
                await asyncio.shield(c["task"])
            pcm, turn = bytes(c["pcm"]), c.get("turn", 0)
            if c.get("said_turn") == turn and c["said"] and len(pcm) - c.get("said_len", 0) <= call.TAIL:
                text, lang = c["said"], c.get("said_lang", "")   # already heard up to your pause: no second pass
            else:
                text, lang = await asyncio.to_thread(voice.hear, call.samples(pcm), c.get("ulang") or None,
                                                     self._voice_hints(), c["base"])
            c["pcm"], c["said"], c["heard_len"] = bytearray(), "", 0
            c["lang"] = lang or c["lang"]
            return web.json_response({"heard": text, "lang": c["lang"]})
        if not c["busy"] and len(c["pcm"]) - c["heard_len"] >= call.RATE * 2 * 0.6:   # every ~0.6 s of new sound
            c["busy"], c["heard_len"] = True, len(c["pcm"])
            c["task"] = asyncio.ensure_future(self._call_hear(c))   # heard alongside: the next piece isn't kept waiting
        return web.json_response({"partial": c["said"]})

    async def _call_hear(self, c: dict) -> None:
        from .. import call
        turn, pcm = c.get("turn", 0), bytes(c["pcm"])
        try:
            said, lang = await asyncio.to_thread(voice.hear, call.samples(pcm), c.get("ulang") or None,
                                                 self._voice_hints(), c["base"])
            if c.get("turn", 0) != turn:
                return
            c["said"], c["said_len"], c["said_turn"], c["said_lang"] = said, len(pcm), turn, lang
            if len(pcm) >= call.RATE * 2 * 2.5:   # each turn's language, told once there's enough to tell
                c["ulang"] = c.get("ulang") or lang
        except Exception:
            log.exception("call: hearing failed")
        finally:
            c["busy"] = False

    async def call_reply(self, request: web.Request) -> web.Response:
        """What you said, answered like on the phone; real work goes to Yolkee in the same chat."""
        from .. import call
        b = await request.json()
        c = call.get(str(b.get("call", "")))
        heard = " ".join(str(b.get("text", "")).split())[:1500]
        if not c or not heard:
            return web.json_response({"error": "The call ended."}, status=404)
        idt = self.core.identity
        name = idt.fields().get("name") or "Yolkee"
        raw = await call.think(self.core, call.brain_prompt(c, heard, idt.prompt_block("cloud"), name))
        say, do = call.parse(raw)
        if not say:
            say = "嗯，我在听，你再说一遍？" if c["lang"] == "zh" else "Sorry, could you say that again?"
        c["turns"] += [("me", heard), ("you", say)]
        tid = self.core.db.create_task(0, heard, None, "web", "call", c["thread"])   # the call, kept in the chat
        self.core.db.update_task(tid, status="done", result=say)   # your words stay words in the chat, not a "Voice" bubble
        job = None
        if do:
            try:
                jid, _ = await self.core.submit(do, "web", self.cfg.allowed_user_id, thread_id=c["thread"], voice=True,
                                                label=do[:60])
                c["jobs"][jid] = {"title": do, "state": "working"}
                job = {"id": jid, "title": do}
            except ValueError as e:
                log.info("call job: %s", e)
        return web.json_response({"say": say, "job": job})

    async def call_report(self, request: web.Request) -> web.Response:
        """A request from the call is done: Yolkee says what came of it, in a sentence or two."""
        from .. import call
        b = await request.json()
        c = call.get(str(b.get("call", "")))
        jid = int(b.get("job") or 0)
        if not c or jid not in c["jobs"]:
            return web.json_response({"error": "The call ended."}, status=404)
        t = self.core.db.get_task(jid)
        if not t or t["status"] in ("queued", "running"):
            return web.json_response({"pending": True})
        waiting = t["status"] == "awaiting_approval"
        c["jobs"][jid]["state"] = "done" if t["status"] == "done" else t["status"]
        name = self.core.identity.fields().get("name") or "Yolkee"
        if t["status"] in ("failed", "cancelled"):
            say = "这个没做成，你在聊天里看看。" if c["lang"] == "zh" else "That one didn't work out. It's in the chat."
        else:
            raw = await call.think(self.core, call.report_prompt(c, c["jobs"][jid]["title"], t["result"] or "", waiting, name))
            say = call.clean(raw) or ("做好了，在聊天里。" if c["lang"] == "zh" else "Done. It's in the chat.")
        c["turns"].append(("you", say))
        return web.json_response({"say": say, "state": c["jobs"][jid]["state"]})

    async def call_end(self, request: web.Request) -> web.Response:
        from .. import call
        b = await request.json()
        call.CALLS.pop(str(b.get("call", "")), None)
        return web.json_response({"ok": True})

    async def transcribe(self, request: web.Request) -> web.Response:
        if not voice.installed():
            return web.json_response({"error": "Voice is off.", "setup": True}, status=409)
        data = await request.read()
        if not data:
            return web.json_response({"error": "No audio received."}, status=400)
        ctype = request.headers.get("Content-Type", "")
        ext = ".mp4" if "mp4" in ctype or "m4a" in ctype or "aac" in ctype else ".ogg" if "ogg" in ctype else ".webm"
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as f:
            f.write(data)
            path = f.name
        try:
            text = await asyncio.to_thread(voice.transcribe, path, None, self._voice_hints())
        except Exception as e:
            log.exception("transcription failed")
            return web.json_response({"error": f"Couldn't understand the recording: {e}"}, status=500)
        finally:
            Path(path).unlink(missing_ok=True)
        return web.json_response({"text": text})


    # ------------------------------------------------------------------ Siri: "Ask Yolkee"
    def _siri_link(self, token: str) -> str:
        base = self._health_link("x")[:-len("/hook/health/x")] if self._health_link("x") else ""
        return f"{base}/hook/ask/{token}" if base else ""

    async def siri_ask(self, request: web.Request) -> web.Response:
        from .. import siri
        if not secrets.compare_digest(request.match_info["token"], await asyncio.to_thread(siri.token)):
            return web.Response(text="This Shortcut's link is old. Add Ask Yolkee again from Yolkee's Settings.", status=404)
        if (request.content_length or 0) > 64_000:
            return web.Response(text="That was too long.", status=413)
        try:
            body = await request.json()
        except Exception:
            body = dict(await request.post())
        text = " ".join(str((body or {}).get("text", "")).split())[:2000]
        if not text:
            return web.Response(text="I didn't catch that.", content_type="text/plain")
        now = time.time()                                 # a copied link can't be hammered: 30 asks an hour
        self._siri_hits = [t for t in getattr(self, "_siri_hits", []) if now - t < 3600][-60:]
        if len(self._siri_hits) >= 30:
            return web.Response(text="That's a lot of asks. Try again in a little while.", content_type="text/plain", status=429)
        self._siri_hits.append(now)
        self.core.db.set_setting("siri_last", str(int(now)))
        locked = any(r["passkey"] for r in self.core.db.list_sessions())   # Face ID Lock is on: Siri can't prove it's you
        cid = int(self.core.db.get_setting("siri_chat") or 0)
        if not cid or not self.core.db.get_chat(cid):
            cid = self.core.db.create_chat("Siri")
            self.core.db.set_setting("siri_chat", str(cid))
        tid, _ = await self.core.submit(text, "siri-locked" if locked else "siri", self.cfg.allowed_user_id,
                                        thread_id=cid, voice=True)
        for _ in range(110):                              # Shortcuts waits about a minute for an answer
            t = self.core.db.get_task(tid)
            if t and t["status"] in ("done", "failed", "cancelled", "awaiting_approval"):
                break
            await asyncio.sleep(0.5)
        t = self.core.db.get_task(tid)
        if t and t["status"] == "done":
            return web.Response(text=siri.spoken(t["result"] or ""), content_type="text/plain")
        if t and t["status"] == "awaiting_approval":
            return web.Response(text="It's ready for your OK. Open Yolkee on your phone to approve.", content_type="text/plain")
        if t and t["status"] == "failed":
            return web.Response(text=siri.spoken(self.core.task_dict(t).get("error_text") or "I couldn't do that."), content_type="text/plain")

        async def later():                                # still working: the answer comes as a notification
            for _ in range(240):
                await asyncio.sleep(2)
                x = self.core.db.get_task(tid)
                if x and x["status"] in ("done", "failed", "awaiting_approval"):
                    await self._notify(self.core.identity.fields().get("name") or "Yolkee",
                                       siri.spoken(x["result"] or self.core.task_dict(x).get("error_text") or "Ready for your OK.")[:170], "/#/chat", f"siri-{tid}")
                    return
        asyncio.create_task(later())
        return web.Response(text="I'm on it. I'll send the answer to your phone.", content_type="text/plain")

    async def siri_view(self, request: web.Request) -> web.Response:
        from .. import siri
        await self.health_setup(request)
        link = self._siri_link(await asyncio.to_thread(siri.token))
        return web.json_response({"url": link, "always": siri.always()})

    async def siri_shortcut_link(self, request: web.Request) -> web.Response:
        from .. import siri
        await self.health_setup(request)
        url = self._siri_link(await asyncio.to_thread(siri.token))
        if not url:
            return web.json_response({"error": "The private link is off."}, status=400)
        try:
            data = await asyncio.to_thread(siri.signed_shortcut, url)
        except Exception as e:
            return web.json_response({"error": str(e) if e.__class__.__name__ == "SignError" else f"Couldn't make the Shortcut on this Mac ({e}).", "manual": True}, status=400)
        once = secrets.token_urlsafe(24)
        self._shortcuts = {k: v for k, v in self.__dict__.get("_shortcuts", {}).items() if time.time() - v[1] < 900}   # old ones go
        self._shortcuts[once] = (data, time.time())
        return web.json_response({"url": f"/hook/ask-shortcut/{once}"})

    async def siri_shortcut_on_mac(self, request: web.Request) -> web.Response:
        """Add Ask Yolkee on this Mac: Shortcuts opens here, and iCloud puts it on your iPhone."""
        from .. import siri
        await self.health_setup(request)
        url = self._siri_link(await asyncio.to_thread(siri.token))
        if not url:
            return web.json_response({"error": "The private link is off."}, status=400)
        try:
            data = await asyncio.to_thread(siri.signed_shortcut, url)
        except Exception as e:
            return web.json_response({"error": str(e) if e.__class__.__name__ == "SignError" else f"Couldn't make the Shortcut on this Mac ({e}).", "manual": True}, status=400)
        return await self._open_in_shortcuts("Ask Yolkee", data)

    async def siri_shortcut_file(self, request: web.Request) -> web.Response:
        item = self.__dict__.setdefault("_shortcuts", {}).pop(request.match_info["once"], None)
        if not item or time.time() - item[1] > 600:
            return web.Response(status=404, text="This link has expired. Tap Add to Siri again in Yolkee.")
        return web.Response(body=item[0], content_type="application/octet-stream",
                            headers={"Content-Disposition": 'attachment; filename="Ask Yolkee.shortcut"', "Cache-Control": "no-store"})

    async def siri_always(self, request: web.Request) -> web.Response:
        from .. import siri
        b = await request.json()
        if b.get("on"):
            err = await self._face_check(request, b)
            if err:
                return web.json_response({"error": err, "face": True}, status=403)
        await asyncio.to_thread(siri.set_always, str(b.get("name", ""))[:120], bool(b.get("on")))
        return web.json_response({"ok": True, "always": siri.always()})

    async def siri_new_link(self, request: web.Request) -> web.Response:
        from .. import siri
        b = await request.json() if request.can_read_body else {}
        err = await self._face_check(request, b)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        return web.json_response({"url": self._siri_link(await asyncio.to_thread(siri.new_token))})

    # ------------------------------------------------------------------ Yolkee's speaking voice
    async def speak(self, request: web.Request) -> web.Response:
        from .. import tts
        body = await request.json()
        text = str(body.get("text", ""))[:4000]
        persona = str(body.get("persona") or self.core.identity.fields().get("persona", "calm"))
        try:
            data, mime = await asyncio.to_thread(tts.speak, text, persona, str(body.get("voice") or "")[:80])
        except Exception as e:
            return web.json_response({"error": str(e) or "Couldn't make the voice."}, status=503)
        return web.Response(body=data, content_type=mime, headers={"Cache-Control": "private, max-age=86400"})

    async def voice_settings(self, request: web.Request) -> web.Response:
        from .. import tts
        from .. import natural
        nat = await asyncio.to_thread(natural.ready)
        return web.json_response({"engine": await asyncio.to_thread(tts.engine), "natural": nat,
                                  "natural_voices": [{"id": "nat:" + k, "name": n, "kind": "natural"} for k, n in natural.CHOICES] if nat else [],
                                  "chinese_voices": [{"id": "nat:" + k, "name": n, "kind": "natural"} for k, n in natural.CHOICES_ZH] if nat else [],
                                  "voice_zh": switches.get("voice_zh") or "",
                                  "mac_quality": await asyncio.to_thread(tts.best_mac_quality),
                                  "voices": await asyncio.to_thread(tts.english_voices), "voice": switches.get("voice_name") or "",
                                  "here": self.on_mac(request)})

    async def voice_models(self, request: web.Request) -> web.Response:
        """The speech models you can listen with: size, whether it's here, and how far a download is."""
        return web.json_response({"installed": voice.installed(), "models": await asyncio.to_thread(voice.models)})

    async def set_voice_models(self, request: web.Request) -> web.Response:
        b = await request.json()
        mid, act = str(b.get("id") or ""), str(b.get("action") or "")
        try:
            if act == "download":
                if not voice.installed():
                    return web.json_response({"error": "Turn on voice first.", "setup": True}, status=409)
                voice.download(mid)
            elif act == "use":
                await asyncio.to_thread(voice.use, mid)
            elif act == "delete":
                await asyncio.to_thread(voice.delete, mid)
            else:
                return web.json_response({"error": "Unknown action."}, status=400)
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        return await self.voice_models(request)

    async def set_voice_settings(self, request: web.Request) -> web.Response:
        from .. import tts
        body = await request.json()
        if "voice" in body:                                 # one English Mac voice (or "" for the personality's own)
            v = str(body.get("voice") or "")
            from .. import natural
            if v and v not in {x["id"] for x in await asyncio.to_thread(tts.english_voices, 40)} | {"nat:" + k for k, _ in natural.CHOICES}:
                return web.json_response({"error": "That voice isn't available."}, status=400)
            switches.put("voice_name", v)
        if "voice_zh" in body:                              # the voice that reads Chinese
            from .. import natural
            v = str(body.get("voice_zh") or "")
            if v and v not in {"nat:" + k for k, _ in natural.CHOICES_ZH}:
                return web.json_response({"error": "That voice isn't available."}, status=400)
            switches.put("voice_zh", v)
        if body.get("open_mac_voices"):                   # from the phone too: it opens on the Mac, where the voices live
            subprocess.run(["open", "x-apple.systempreferences:com.apple.Accessibility-Settings.extension?SpokenContent"])
        return await self.voice_settings(request)
