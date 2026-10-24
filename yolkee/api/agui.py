"""AG-UI: any client that speaks the open Agent-User Interaction protocol (docs.ag-ui.com; CopilotKit and others)
can talk to Yolkee. Part of the web app (web.py), as a mixin of WebFrontend.

    POST /api/agui      body: RunAgentInput (threadId, runId, messages, …)   answer: an event stream (SSE)

It's the same front door as the app: a signed-in device (the session cookie), the X-Yolkee header, Face ID Lock. A
threadId is one Yolkee chat, so the conversation also shows in the app. The last user message is the request; Yolkee
keeps the rest of the conversation itself. What happens maps onto AG-UI events:

    RUN_STARTED → STEP_STARTED / STEP_FINISHED for each step (the same lines the app shows)
    → TEXT_MESSAGE_START / CONTENT / END (the answer) → CUSTOM "yolkee.approvals" (cards waiting for the user)
    → RUN_FINISHED, or RUN_ERROR

Approval cards are never skipped: a client shows them and approves through /api/approvals/{id}/approve with the
card's hash, the same as the app (or the user taps them in Yolkee).
"""
from __future__ import annotations

import hashlib
import uuid

from .common import asyncio, json, web


def _ev(kind: str, **fields) -> bytes:
    return f"data: {json.dumps({'type': kind, **fields}, ensure_ascii=False)}\n\n".encode()


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):                          # content parts: only the text ones
        return " ".join(str(p.get("text", "")) for p in content if isinstance(p, dict) and p.get("type") == "text")
    return ""


class AguiRoutes:
    def _agui_chat(self, thread: str, prompt: str) -> int:
        """The Yolkee chat for an AG-UI thread (made the first time)."""
        key = "agui_thread:" + hashlib.sha256(thread.encode()).hexdigest()[:24]
        cid = int(self.core.db.get_setting(key) or 0)
        if not cid or not self.core.db.get_chat(cid):
            from .. import titles
            cid = self.core.db.create_chat(titles.short(prompt))
            self.core.db.set_setting(key, str(cid))
        return cid

    async def agui_run(self, request: web.Request) -> web.StreamResponse:
        b = await request.json()
        thread = str(b.get("threadId") or "")[:200] or str(uuid.uuid4())
        run = str(b.get("runId") or "")[:200] or str(uuid.uuid4())
        msgs = b.get("messages") if isinstance(b.get("messages"), list) else []
        prompt = next((_text_of(m.get("content")) for m in reversed(msgs)
                       if isinstance(m, dict) and m.get("role") == "user"), "").strip()
        if not prompt:
            return web.json_response({"error": "No user message to answer."}, status=400)
        q: asyncio.Queue = asyncio.Queue()

        async def hear(kind, tid, data):                   # before submitting, so nothing is missed
            q.put_nowait((kind, tid, data))
        self.core.listeners.append(hear)
        resp = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache",
                                           "X-Accel-Buffering": "no"})
        try:
            await resp.prepare(request)
            await resp.write(_ev("RUN_STARTED", threadId=thread, runId=run))
            try:
                tid, _ = await self.core.submit(prompt[:20000], "agui", thread_id=self._agui_chat(thread, prompt))
            except ValueError as e:
                await resp.write(_ev("RUN_ERROR", message=str(e), code="BAD_REQUEST"))
                return resp
            while True:
                try:
                    kind, t, data = await asyncio.wait_for(q.get(), timeout=20)
                except asyncio.TimeoutError:
                    await resp.write(b": ping\n\n")
                    continue
                if t != tid:
                    continue
                if kind == "step" and data.get("text"):
                    await resp.write(_ev("STEP_STARTED", stepName=data["text"]) + _ev("STEP_FINISHED", stepName=data["text"]))
                elif kind == "finished":
                    if not data.get("ok"):
                        from .. import errors
                        code = data.get("error_code") or "UNKNOWN"
                        if code == "CANCELLED":
                            await resp.write(_ev("RUN_FINISHED", threadId=thread, runId=run, outcome={"type": "cancelled"}))
                        else:
                            await resp.write(_ev("RUN_ERROR", message=errors.explain(code, None), code=code))
                        break
                    mid = f"yolkee-{tid}"
                    text = data.get("text") or ""
                    if text:
                        await resp.write(_ev("TEXT_MESSAGE_START", messageId=mid, role="assistant")
                                         + _ev("TEXT_MESSAGE_CONTENT", messageId=mid, delta=text)
                                         + _ev("TEXT_MESSAGE_END", messageId=mid))
                    cards = [{"id": a["id"], "kind": a["kind"], "hash": a["hash"], "payload": json.loads(a["payload"])}
                             for a in self.core.db.approvals_for_task(tid, "pending")]
                    if cards:
                        await resp.write(_ev("CUSTOM", name="yolkee.approvals", value={"taskId": tid, "cards": cards}))
                    await resp.write(_ev("RUN_FINISHED", threadId=thread, runId=run, result={"taskId": tid}))
                    break
        except (ConnectionResetError, asyncio.CancelledError):
            pass                                           # the client left; the request goes on in the app
        finally:
            if hear in self.core.listeners:
                self.core.listeners.remove(hear)
        return resp
