"""Which AI: cloud API keys. Part of the web app (web.py), as a mixin of WebFrontend."""
from .common import (  # shared with every part of the web app (yolkee/api/common.py)
    agent, asyncio, json, providers, runners, web,
)


class AiRoutes:
    # ------------------------------------------------------------------ cloud AI (API keys)
    def _pid(self, request: web.Request) -> str:
        pid = request.match_info["pid"]
        if pid not in providers.PROVIDERS:
            raise web.HTTPNotFound(text=json.dumps({"error": "Unknown provider."}), content_type="application/json")
        return pid

    async def list_ai(self, request: web.Request) -> web.Response:
        subs = runners.available(self.cfg)
        out = []
        for pid, p in providers.PROVIDERS.items():
            s = providers.settings(pid)
            out.append({"id": pid, "backend": f"api:{pid}", "name": p["name"], "short": p["short"], "blurb": p["blurb"],
                        "key_url": p["key_url"], "free": bool(p.get("free")), "no_key": bool(p.get("no_key")),
                        "custom": bool(p.get("custom")), "base": s.get("base", ""),
                        "configured": providers.is_configured(pid), "model": providers.model(pid),
                        "models": p["models"], "key_hint": await asyncio.to_thread(providers.key_hint, pid)})
        return web.json_response({"providers": out, "subscriptions": [a for a in subs if not a.startswith("api:")],
                                  "default_ai": self.cfg.default_backend})

    async def set_ai_key(self, request: web.Request) -> web.Response:
        pid = self._pid(request)
        body = await request.json()
        key = str(body.get("key", "")).strip()
        p = providers.PROVIDERS[pid]
        err = await self._face_check(request, body)
        if err:
            return web.json_response({"error": err, "face": True}, status=403)
        if p.get("custom"):
            base = str(body.get("base", "")).strip()
            from urllib.parse import urlparse as _up
            host = (_up(base).hostname or "").lower()
            if not (base.startswith("https://") or (base.startswith("http://") and host in ("localhost", "127.0.0.1", "::1"))):
                return web.json_response({"error": "Enter the endpoint address, starting with https:// (http:// only for this Mac)"}, status=400)
            providers.update(pid, base=base.rstrip("/"))
        if not p.get("no_key"):
            if len(key) < 8 and not (p.get("custom") and not key):
                return web.json_response({"error": "That doesn't look like an API key."}, status=400)
            if key:
                await asyncio.to_thread(providers.set_key, pid, key)
        model = str(body.get("model") or "").strip() or None
        providers.update(pid, enabled=True, model=model)
        models = await agent.list_models(pid)
        if not providers.model(pid) and models:
            providers.update(pid, model=models[0])
        self._use_now(pid)
        return web.json_response({"ok": True, "models": models, "model": providers.model(pid)})

    async def ai_models(self, request: web.Request) -> web.Response:
        pid = self._pid(request)
        return web.json_response({"models": await agent.list_models(pid), "model": providers.model(pid)})

    async def set_ai_model(self, request: web.Request) -> web.Response:
        pid = self._pid(request)
        body = await request.json()
        m = str(body.get("model", "")).strip()
        if not m:
            return web.json_response({"error": "Choose a model."}, status=400)
        providers.update(pid, model=m)
        return web.json_response({"ok": True, "model": m})

    async def test_ai(self, request: web.Request) -> web.Response:
        pid = self._pid(request)
        ok, msg = await agent.quick_test(pid)
        return web.json_response({"ok": ok, "message": msg})

    def _local_hint(self):
        """Best free local AI for this Mac's memory, until one is set up (cached: it reads sysctl)."""
        import time as _t
        c = getattr(self, "_lh", None)
        if c and _t.time() - c[0] < 30:
            return c[1]
        try:
            from .. import localai
            v = localai.hint()
        except Exception:
            v = None
        self._lh = (_t.time(), v)
        return v

    async def localai_status(self, request: web.Request) -> web.Response:
        from .. import localai
        return web.json_response(await asyncio.to_thread(localai.status))

    async def localai_use(self, request: web.Request) -> web.Response:
        """Use local AI that's already on this Mac: an Ollama model or LM Studio's loaded model."""
        from .. import localai
        body = await request.json()
        kind, m = str(body.get("kind", "")), str(body.get("model", "")).strip()
        if kind == "ollama":
            have = {x["tag"] for x in await asyncio.to_thread(localai.ollama_models)}
            if m not in have:
                return web.json_response({"error": "That model isn't in Ollama on this Mac."}, status=400)
            providers.update("ollama", enabled=True, model=m)
            self._lh = None
        elif kind == "lmstudio":
            if m not in await asyncio.to_thread(localai.lmstudio_models):
                return web.json_response({"error": "Load the model in LM Studio and start its server first."}, status=400)
            providers.update("lmstudio", enabled=True, model=m)
        else:
            return web.json_response({"error": "Unknown kind."}, status=400)
        self._use_now(kind)
        self._fresh()
        return web.json_response({"ok": True})

    async def remove_ai(self, request: web.Request) -> web.Response:
        pid = self._pid(request)
        await asyncio.to_thread(providers.remove, pid)
        from .. import whichai
        whichai.forget(self.cfg, f"api:{pid}")
        return web.json_response({"ok": True})

    def _use_now(self, pid: str) -> None:
        """An AI just added from the picker is the one used (the cloud AI or the local one, by where it runs)."""
        from .. import whichai
        if providers.is_configured(pid):
            whichai.choose(self.cfg, f"api:{pid}")
