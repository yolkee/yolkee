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
