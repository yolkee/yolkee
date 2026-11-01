"""Telegram front end (optional): send tasks, follow progress, approve with buttons.
Tasks started on the web app also send their 'done' and 'needs approval' notices here."""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import tempfile
import time
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message, Update
from telegram.error import BadRequest
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from . import errors, runners, voice
from .core import Core
from .db import STATUS_LABEL

log = logging.getLogger("yolkee")
MAX_MSG, MAX_FILE, EDIT_INTERVAL = 3900, 45 * 1024 * 1024, 2.0
NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def chunks(text: str, n: int = MAX_MSG) -> list[str]:
    text = text or "(empty)"
    return [text[i:i + n] for i in range(0, len(text), n)]


class Progress:
    def __init__(self, msg: Message):
        self.msg, self.steps, self.started, self.last_edit = msg, [], time.time(), 0.0


class TelegramFrontend:
    def __init__(self, core: Core):
        self.core, self.cfg = core, core.cfg
        self.uid = self.cfg.allowed_user_id
        self.progress: dict[int, Progress] = {}
        self.revise_target: tuple[int, str] | None = None
        self.pending_voice: dict[str, str] = {}
        self.app = Application.builder().token(self.cfg.bot_token).build()
        core.listeners.append(self.on_core_event)
        private = filters.ChatType.PRIVATE
        for name in ("start", "status", "stop", "history", "retry", "web"):
            self.app.add_handler(CommandHandler(name, getattr(self, f"cmd_{name}"), filters=private))
        self.app.add_handler(MessageHandler(private & (filters.VOICE | filters.AUDIO), self.on_voice))
        self.app.add_handler(MessageHandler(private & filters.TEXT & ~filters.COMMAND, self.on_text))
        self.app.add_handler(CallbackQueryHandler(self.on_callback))

    async def start(self, interrupted: int = 0) -> None:
        await self.app.initialize()
        await self.app.start()
        await self.app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
        if self.uid:
            try:
                await self.app.bot.send_message(self.uid, "Yolkee is online." +
                                                (f" {interrupted} task(s) were interrupted by a restart; see /history." if interrupted else ""))
            except Exception:
                log.warning("Couldn't message you. Send /start to your bot first.")
        else:
            log.warning("TELEGRAM_ALLOWED_USER_ID is not set: the bot only tells people their user ID.")

    async def stop(self) -> None:
        await self.app.updater.stop()
        await self.app.stop()
        await self.app.shutdown()

    # ------------------------------------------------------------------ helpers
    def is_me(self, update: Update) -> bool:
        u = update.effective_user
        return bool(u and self.uid and u.id == self.uid)

    def link(self, tid: int) -> str:
        return f"\n{self.cfg.web_url}/#/task/{tid}" if self.cfg.web_url else ""

    async def send(self, text: str, markup=None) -> Message | None:
        if not self.uid:
            return None
        parts, msg = chunks(text), None
        for i, part in enumerate(parts):
            msg = await self.app.bot.send_message(self.uid, part, link_preview_options=NO_PREVIEW,
                                                  reply_markup=markup if i == len(parts) - 1 else None)
        return msg

    async def safe_edit(self, msg: Message, text: str, markup=None) -> None:
        try:
            await msg.edit_text(text[:4000], reply_markup=markup)
        except BadRequest as e:
            if "not modified" not in str(e).lower():
                log.warning("edit failed: %s", e)

    def render(self, tid: int, p: Progress, head: str) -> str:
        shown = p.steps[-8:]
        offset = len(p.steps) - len(shown)
        more = f"({offset} earlier steps)\n" if offset else ""
        body = "\n".join(f"{offset + i + 1}. {s}" for i, s in enumerate(shown))
        return f"#{tid} {head} ({int(time.time() - p.started)}s)\n{more}{body}"

    def stop_kb(self, tid: int) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([[InlineKeyboardButton("Stop", callback_data=f"stop:{tid}")]])

    # ------------------------------------------------------------------ core events → Telegram
    async def on_core_event(self, kind: str, tid: int, data: dict) -> None:
        t = self.core.db.get_task(tid)
        if not t or not self.uid:
            return
        mine = t["source"] == "telegram"
        if kind == "created" and mine:
            pos = data.get("pos", 0)
            ai = errors.ai_name(t["backend"]) if t["backend"] else ""
            await self.send(f"Got it. Task #{tid}" + (f" ({ai})" if ai else "") + (f", {pos} ahead of it." if pos else ", starting now."))
        elif kind == "started" and mine:
            msg = await self.app.bot.send_message(self.uid, f"#{tid} running…", reply_markup=self.stop_kb(tid))
            self.progress[tid] = Progress(msg)
        elif kind == "step" and tid in self.progress:
            p = self.progress[tid]
            p.steps.append(data["text"])
            if time.time() - p.last_edit > EDIT_INTERVAL:
                p.last_edit = time.time()
                await self.safe_edit(p.msg, self.render(tid, p, "running"), self.stop_kb(tid))
        elif kind == "finished":
            await self._finished(t, data, mine)
        elif kind == "approval":
            await self.send(data["message"])

    async def _finished(self, t, data: dict, mine: bool) -> None:
        tid = t["id"]
        p = self.progress.pop(tid, None)
        if data["ok"]:
            if p:
                await self.safe_edit(p.msg, self.render(tid, p, "done"))
            if mine:
                await self.send(data["text"])
                if data["denials"]:
                    await self.send("Note: these actions were blocked because they aren't allowed: " + ", ".join(sorted(set(data["denials"]))))
                files = [Path(f) for f in data["files"]]
                for f in files[:10]:
                    if f.exists() and f.stat().st_size <= MAX_FILE:
                        with f.open("rb") as fh:
                            await self.app.bot.send_document(self.uid, document=fh, filename=f.name)
                if len(files) > 10:
                    await self.send(f"{len(files) - 10} more files are on the web app.{self.link(tid)}")
            else:
                summary = data["text"][:300] + ("…" if len(data["text"]) > 300 else "")
                await self.send(f"Web task #{tid} is done:\n{summary}{self.link(tid)}")
            for aid in data["approvals"]:
                a = self.core.db.get_approval(aid)
                if a:
                    await self.send_approval_card(a)
            return
        code = data["error_code"] or "UNKNOWN"
        status = "cancelled" if code == "CANCELLED" else "failed"
        if p:
            await self.safe_edit(p.msg, self.render(tid, p, STATUS_LABEL[status].lower()))
        text = f"{'' if mine else 'Web '}Task #{tid} {STATUS_LABEL[status].lower()}.\n{errors.explain(code, t['backend'])}"
        if data["error_detail"] and code != "CANCELLED":
            text += f"\n\nDetails: {data['error_detail'][:800]}"
        buttons = [InlineKeyboardButton("Retry", callback_data=f"retry:{tid}")]
        others = [a for a in runners.detected(self.cfg) if a != t["backend"]]   # one task only, when you tap it
        other = next((a for a in others if not str(a).startswith("api:")), others[0] if others else None)   # free first
        if other and code in ("QUOTA_EXHAUSTED", "AUTH_REQUIRED", "CLI_NOT_FOUND", "API_KEY_LOGIN"):
            buttons.append(InlineKeyboardButton(f"Retry with {errors.ai_name(other)}" + (" (pay per use)" if str(other).startswith("api:") else ""), callback_data=f"retryai:{tid}:{other}"))
        if data.get("can_continue"):
            buttons.append(InlineKeyboardButton("Continue", callback_data=f"cont:{tid}"))
        await self.send(text + self.link(tid), InlineKeyboardMarkup([buttons]))

    async def send_approval_card(self, a) -> None:
        p = json.loads(a["payload"])
        text = (f"NEEDS YOUR APPROVAL · Send email (#{a['id']})\nTo: {', '.join(p['to'])}\n"
                + (f"Cc: {', '.join(p['cc'])}\n" if p.get("cc") else "")
                + (f"From: {self.cfg.mail_from}\n" if self.cfg.mail_from else "")
                + f"Subject: {p['subject']}\n————————\n{p['body']}")
        h = a["hash"][:16]
        await self.send(text, InlineKeyboardMarkup([[
            InlineKeyboardButton("Approve & send", callback_data=f"ok:{a['id']}:{h}"),
            InlineKeyboardButton("Edit", callback_data=f"edit:{a['id']}:{h}"),
            InlineKeyboardButton("Cancel", callback_data=f"no:{a['id']}:{h}")]]))

    # ------------------------------------------------------------------ buttons
    async def on_callback(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        q = update.callback_query
        if not self.is_me(update):
            await q.answer("Not allowed", show_alert=True)
            return
        await q.answer()
        action, *rest = (q.data or "").split(":")
        try:
            if action == "stop":
                if await self.core.cancel(int(rest[0])):
                    await q.message.reply_text(f"Stopping task #{rest[0]}…")
            elif action == "retry":
                await self.core.retry(int(rest[0]), "telegram")
            elif action == "retryai":
                await self.core.retry(int(rest[0]), "telegram", backend=rest[1])
            elif action == "cont":
                await self.core.cont(int(rest[0]), "telegram")
            elif action in ("vok", "vno"):
                text = self.pending_voice.pop(rest[0], None)
                await q.edit_message_reply_markup(None)
                if action == "vok" and text:
                    await self.core.submit(text, "telegram", q.message.chat_id)
            elif action == "ok":
                await q.edit_message_reply_markup(None)
                a = self.core.db.get_approval(int(rest[0]))
                if a and a["kind"] != "send_email" or (a and any(r["passkey"] for r in self.core.db.list_sessions())):
                    await q.message.reply_text("Approve this in the Yolkee app (it needs Face ID or your phone).")
                    return
                ok, msg = await self.core.approve(int(rest[0]), rest[1])
                if not ok and "already" in msg:
                    await q.message.reply_text(msg)
            elif action == "no":
                await q.edit_message_reply_markup(None)
                ok, msg = await self.core.reject(int(rest[0]), rest[1])
                if not ok:
                    await q.message.reply_text(msg)
            elif action == "edit":
                self.revise_target = (int(rest[0]), rest[1])
                await q.message.reply_text(f"Reply with what to change (approval #{rest[0]}) and I'll write a new draft.")
        except ValueError as e:
            await q.message.reply_text(str(e))

    # ------------------------------------------------------------------ messages
    async def on_text(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self.is_me(update):
            log.warning("ignored message from %s", update.effective_user.id if update.effective_user else "?")
            return
        text = update.message.text.strip()
        if self.revise_target:
            (aid, h), self.revise_target = self.revise_target, None
            try:
                await self.core.revise(aid, h, text, "telegram")
                return
            except ValueError as e:
                await update.message.reply_text(f"{e} I'll treat your message as a new task.")
        await self.core.submit(text, "telegram", update.effective_chat.id)

    async def on_voice(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self.is_me(update):
            return
        if not voice.installed():
            await update.message.reply_text("Voice input is off. Turn it on in Yolkee's Setup page, or use your keyboard's mic to dictate.")
            return
        clip = update.message.voice or update.message.audio
        with tempfile.TemporaryDirectory() as d:
            src, wav = Path(d) / "in.oga", Path(d) / "in.wav"
            await (await clip.get_file()).download_to_drive(str(src))
            try:
                text = await asyncio.to_thread(self._transcribe, src, wav)
            except Exception as e:
                await update.message.reply_text(f"Couldn't transcribe that: {e}")
                return
        if not text:
            await update.message.reply_text("I couldn't make that out. Try again or type it.")
            return
        key = str(update.message.message_id)
        self.pending_voice[key] = text
        await update.message.reply_text(f"I heard:\n{text}", reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Run it", callback_data=f"vok:{key}"), InlineKeyboardButton("Cancel", callback_data=f"vno:{key}")]]))

    def _transcribe(self, src: Path, wav: Path) -> str:
        return voice.transcribe(str(src))

    # ------------------------------------------------------------------ commands
    async def cmd_start(self, update: Update, ctx) -> None:
        if not self.is_me(update):
            await update.message.reply_text(f"This is a private assistant. Your Telegram user ID is {update.effective_user.id}.")
            return
        await update.message.reply_text(
            "Hi. I'm on your Mac and ready. Send me a task in plain words, for example:\n"
            "• Find every 2025 invoice PDF in Documents and list them\n"
            "• Hotels near Back Bay, Boston, Nov 20–22, under $300 a night\n"
            "• Find Prof. Wang's latest email and draft a reply saying Wednesday works\n\n"
            "Commands: /web sign in to the web app · /status · /stop · /history · /retry")

    async def cmd_web(self, update: Update, ctx) -> None:
        if not self.is_me(update):
            return
        if any(r["passkey"] for r in self.core.db.list_sessions()):     # Face ID Lock: no way around it from a chat
            await update.message.reply_text("Face ID Lock is on, so sign-in links come only from your Mac (Profile → Devices).")
            return
        code = secrets.token_urlsafe(9)
        self.core.db.add_login_code(code, ttl=600)
        if self.cfg.web_url:
            await update.message.reply_text(f"Web app sign-in link (works once, for 10 minutes):\n{self.cfg.web_url}/login?code={code}\n\n"
                                            "Open it in Safari, then Share → Add to Home Screen. Tailscale must be connected.")
        else:
            await update.message.reply_text(f"Sign-in code (10 minutes): {code}\nThe private web link isn't on yet. Open Yolkee → Profile on your Mac.")

    async def cmd_status(self, update: Update, ctx) -> None:
        if not self.is_me(update):
            return
        h = self.core.health()
        lines = [f"Running: #{h['current']}" if h["current"] else "Idle", f"Queued: {h['queued']}",
                 "AI: " + (", ".join(errors.ai_name(a) for a in h["ais"]) or "none set up")]
        if h["power"]:
            lines.append(f"Power: {h['power']}")
        await update.message.reply_text("\n".join(lines))

    async def cmd_stop(self, update: Update, ctx) -> None:
        if not self.is_me(update):
            return
        cur = self.core.current
        await update.message.reply_text(f"Stopping task #{cur}…" if cur and await self.core.cancel(cur) else "Nothing is running.")

    async def cmd_history(self, update: Update, ctx) -> None:
        if not self.is_me(update):
            return
        rows = self.core.db.recent_tasks(10)
        if not rows:
            await update.message.reply_text("No tasks yet.")
            return
        lines = [f"#{r['id']} {time.strftime('%b %d %H:%M', time.localtime(r['created_at']))} "
                 f"[{STATUS_LABEL.get(r['status'], r['status'])}] {r['prompt'][:40]}" for r in rows]
        await update.message.reply_text("\n".join(lines))

    async def cmd_retry(self, update: Update, ctx) -> None:
        if not self.is_me(update):
            return
        arg = (ctx.args or [None])[0]
        t = self.core.db.get_task(int(arg)) if arg and arg.isdigit() else self.core.db.last_failed()
        if not t:
            await update.message.reply_text("Nothing to retry. Usage: /retry or /retry 12")
            return
        await self.core.retry(t["id"], "telegram")
