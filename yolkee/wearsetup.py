""""Set it up for me" for Oura and WHOOP: Yolkee makes your personal developer app in your own Chrome.

It runs as a message in your chat, so you watch the page live there (and can Take Over to sign in). Fixed code
does every step, not the AI: it opens the company's developer page, types in the app details Yolkee already knows,
clicks Create, reads the Client ID and Secret straight into the Keychain (they never reach the AI, the chat or the
log), then opens the company's own Allow page and taps Allow, since you asked for exactly that. Anything it can't
recognise ends with a pointer to the by-hand steps in Health.
"""
from __future__ import annotations

import asyncio
import logging
import time
import urllib.parse

from . import wearables

log = logging.getLogger("yolkee.wearsetup")

AUTO = ("oura", "whoop")         # Withings asks which kind of integration first: still by hand

# Every page action is a fixed function run in the page; values come back to Python only.
VISIBLE = """const vis=e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);
  return r.width>0&&r.height>0&&s.visibility!=="hidden"&&s.display!=="none";};"""

SIGNIN_JS = """()=>{const p=document.querySelector("input[type=password]");
  return !!(p&&p.getBoundingClientRect().width)||/(log-?in|sign-?in|auth\\/login)/i.test(location.pathname);}"""

FILL_JS = "(a)=>{" + VISIBLE + """
  const desc=e=>{let s=[e.getAttribute("aria-label"),e.placeholder,e.name,e.id].join(" ");
    if(e.id){const l=document.querySelector('label[for="'+CSS.escape(e.id)+'"]');if(l)s+=" "+l.textContent;}
    const w=e.closest("label");if(w)s+=" "+w.textContent;
    (e.getAttribute("aria-labelledby")||"").split(/\\s+/).forEach(i=>{const x=i&&document.getElementById(i);if(x)s+=" "+x.textContent;});
    let p=e.parentElement;
    for(let i=0;i<3&&p;i++,p=p.parentElement){
      const t=[...p.querySelectorAll("label,legend,span,p,div,h3,h4,h5")].filter(x=>!x.contains(e)&&!x.querySelector("input,textarea")&&x.textContent.trim().length<70).map(x=>x.textContent).join(" ");
      if(t.trim()){s+=" "+t;break;}}
    return s.toLowerCase();};
  const own=e=>{let s=[e.getAttribute("aria-label"),e.name,e.id,(e.closest("label")||{}).textContent].join(" ");   // a box's own words only
    if(e.id){const l=document.querySelector('label[for="'+CSS.escape(e.id)+'"]');if(l)s+=" "+l.textContent;}
    const n=e.nextElementSibling;if(n&&n.textContent.length<80)s+=" "+n.textContent;
    return s;};
  const set=(e,v)=>{const pr=e.tagName==="TEXTAREA"?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
    e.focus();Object.getOwnPropertyDescriptor(pr,"value").set.call(e,v);
    e.dispatchEvent(new Event("input",{bubbles:true}));e.dispatchEvent(new Event("change",{bubbles:true}));e.blur();};
  const els=[...document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]):not([type=password]):not([type=search]),textarea')].filter(e=>vis(e)&&!e.disabled&&!e.readOnly);
  const used=new Set(),out={filled:[],missing:[],ticked:0,fields:els.length};
  for(const r of a.rules){const re=new RegExp(r.re,"i");const e=els.find(x=>!used.has(x)&&re.test(desc(x)));
    if(e){used.add(e);if(!e.value)set(e,r.v);out.filled.push(r.k);}else out.missing.push(r.k);}
  if(a.tick)for(const c of document.querySelectorAll("input[type=checkbox]")){
    if(!c.checked&&!c.disabled&&!/terms|agree|newsletter|marketing|remember/i.test(own(c))){c.click();out.ticked++;}}
  return out;}"""

FIND_JS = "(a)=>{" + VISIBLE + """
  const re=new RegExp(a,"i");
  const xs=[...document.querySelectorAll('button,a,[role=button],input[type=submit]')].filter(e=>vis(e)&&!e.disabled&&e.getAttribute("aria-disabled")!=="true")
    .map(e=>({e,t:(e.textContent||e.value||e.getAttribute("aria-label")||"").replace(/\\s+/g," ").trim()})).filter(x=>x.t&&x.t.length<40&&re.test(x.t))
    .sort((p,q)=>p.t.length-q.t.length);
  if(!xs.length)return null;const e=xs[0].e;e.scrollIntoView({block:"center"});const r=e.getBoundingClientRect();
  return {x:r.left+r.width/2,y:r.top+r.height/2,label:xs[0].t};}"""

REVEAL_JS = "()=>{" + VISIBLE + """
  let n=0;for(const b of document.querySelectorAll('button,[role=button]')){
    const t=((b.textContent||"")+" "+(b.getAttribute("aria-label")||"")+" "+(b.title||"")).toLowerCase();
    if(vis(b)&&/\\b(show|reveal|view)\\b/.test(t)&&!/hide/.test(t)){b.click();n++;}}
  for(const i of document.querySelectorAll('input[type=password]'))if(i.value){i.type="text";n++;}
  return n;}"""

KEYS_JS = """()=>{const tok=/^[A-Za-z0-9][A-Za-z0-9._~\\-]{15,}$/;
  const near=re=>{const labs=[...document.querySelectorAll("label,dt,th,span,div,p,h3,h4,h5,strong,b")]
      .filter(x=>re.test(x.textContent)&&x.textContent.trim().length<40);
    for(const l of labs){let p=l;for(let i=0;i<4&&p;i++,p=p.parentElement){
      const inp=[...p.querySelectorAll("input,textarea")].find(e=>tok.test((e.value||"").trim()));if(inp)return inp.value.trim();
      const c=[...p.querySelectorAll("code,pre,span,div,dd,td,p,input")].map(e=>e.childElementCount?"":(e.textContent||"").trim()).find(t=>tok.test(t));
      if(c)return c;}}
    return "";};
  const id=near(/client[\\s_-]*id/i), sec=near(/client[\\s_-]*secret/i);
  return {id:id, secret:sec&&sec!==id?sec:""};}"""

URL_JS = "()=>location.href"

NAME = "My Yolkee"
CREATE = r"^(\+\s*)?(create( a)?( new)?( app(lication)?| team)?|new app(lication)?|add( an)? app(lication)?|register( an)? app(lication)?)$"
SUBMIT = r"^(create( app(lication)?| team)?|save( changes)?|submit|done|continue)$"
ALLOW = r"^(allow|accept|authorize|approve|agree|grant( access)?|allow access)$"


def rules(name: str, email: str, redirect: str, site: str) -> list[dict]:
    """The form, from what Yolkee knows: the most specific boxes first, the name last (whatever box is left)."""
    return [
        {"k": "redirect", "re": r"redirect|callback", "v": redirect},
        {"k": "privacy", "re": r"privacy", "v": site},
        {"k": "terms", "re": r"terms", "v": site},
        {"k": "email", "re": r"e-?mail", "v": email},
        {"k": "about", "re": r"descr|about|purpose", "v": f"Reads my own {name} data into my personal assistant"},
        {"k": "website", "re": r"web ?site|home ?page|\burl\b", "v": site},
        {"k": "name", "re": r"name|title", "v": NAME},
    ]


class _Run:
    """Stands in core.running while it works: Stop in the chat cancels it, and Chrome keeps its page open."""

    def __init__(self) -> None:
        self.stopped = False

    async def cancel(self) -> bool:
        self.stopped = True
        return True


class Stopped(Exception):
    pass


class Setup:
    def __init__(self, core, ch, pid: str, redirect: str, email: str, cid: int, tid: int) -> None:
        self.core, self.ch, self.pid, self.redirect, self.email, self.cid, self.tid = core, ch, pid, redirect, email, cid, tid
        self.p = wearables.PROVIDERS[pid]
        self.run = _Run()

    async def say(self, text: str) -> None:
        self.core.db.add_event(self.tid, "tool", text)
        await self.core.emit("step", self.tid, text=text)

    async def tab(self) -> int:
        if self.run.stopped:
            raise Stopped()
        while self.tid in self.ch.held:             # you took over: wait until you hand it back
            await asyncio.sleep(1)
            if self.run.stopped:
                raise Stopped()
        return await self.ch.tab(self.tid)

    async def ev(self, js: str, arg=None):
        return await self.ch.eval(await self.tab(), js, arg)

    async def click(self, pattern: str) -> str:
        t = await self.tab()
        hit = await self.ch.eval(t, FIND_JS, pattern)
        if not hit:
            return ""
        await asyncio.sleep(0.3)                     # it was scrolled into view: let it land
        hit = await self.ch.eval(t, FIND_JS, pattern) or hit
        await self.ch._click_at(t, float(hit["x"]), float(hit["y"]))
        await self.ch._settle(t, 1.0)
        return str(hit.get("label") or "")

    async def signed_in(self, where: str) -> bool:
        """The company asks you to sign in: you do it in the chat (Take Over), Yolkee waits up to 10 minutes."""
        if not await self.ev(SIGNIN_JS):
            return True
        await self.say(f"Sign in to {where}: tap Take Over, then Done")
        t0 = time.time()
        while time.time() - t0 < 600:
            await asyncio.sleep(3)
            if self.tid in self.ch.held:
                continue
            try:
                if not await self.ev(SIGNIN_JS):
                    await self.ch._settle(await self.tab(), 0.5)
                    return True
            except Stopped:
                raise
            except Exception:
                pass
        return False

    async def chrome_up(self) -> bool:
        """Your Chrome, answering: opened in the back if it's closed; restarted quietly if its Yolkee link went
        quiet (it reopens your windows if Chrome is set to continue where you left off)."""
        if self.ch.connected:
            return True
        await self.say("Connecting to Chrome")
        if await self.ch.wake():
            return True
        if self.run.stopped:
            raise Stopped()
        await self.say("Restarting Chrome")
        await asyncio.to_thread(self.ch.restart_quiet)
        for _ in range(60):
            if self.ch.connected:
                await asyncio.sleep(1)
                return True
            if self.run.stopped:
                raise Stopped()
            await asyncio.sleep(0.5)
        return False

    async def make_app(self) -> bool:
        name, site = self.p["name"], self.redirect.rsplit("/connect/callback", 1)[0]
        await self.say(f"Open {name} for developers")
        await self.ch.show(self.tid, self.p["dev"])
        tried_mine = submitted = 0
        for _ in range(14):
            if not await self.signed_in(f"{name} for developers"):
                return False
            await self.ev(REVEAL_JS)
            await asyncio.sleep(0.4)
            k = await self.ev(KEYS_JS) or {}
            if k.get("id") and k.get("secret"):
                await self.say("Save the keys to your Keychain")
                await asyncio.to_thread(wearables.set_app, self.pid, k["id"], k["secret"])
                return True
            if not tried_mine and await self.click(rf"^{NAME}$"):      # made before: open it instead of a second one
                tried_mine = 1
                continue
            f = await self.ev(FILL_JS, {"rules": rules(name, self.email, self.redirect, site), "tick": True}) or {}
            if len(f.get("filled") or []) >= 2 or (f.get("fields") == 1 and f.get("filled")):
                await self.say("Type in the app details")
                if await self.click(SUBMIT):
                    submitted += 1
                    await self.say("Click Create")
                    await asyncio.sleep(1.5)
                    if submitted > 3:
                        return False
                    continue
            if await self.click(CREATE):
                await self.say("Click New Application")
                continue
            return False
        return False

    async def allow(self) -> bool:
        name = self.p["name"]
        url = wearables.start(self.pid, self.redirect)
        state = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("state", [""])[0]
        await self.say(f"Open {name}'s Allow page")
        t = await self.tab()
        await self.ch.call("navigate", tab=t, url=url)
        await self.ch._settle(t, 1.2)
        for _ in range(14):
            try:
                here = str(await self.ev(URL_JS) or "")
            except Exception as e:                   # the tab wandered off (another extension's page, a closed tab):
                log.info("allow page: %s", str(e)[:80])  # open the Allow page again and keep going
                t = await self.tab()
                await self.ch.call("navigate", tab=t, url=url)
                await self.ch._settle(t, 1.5)
                continue
            if here.startswith(self.redirect):
                await asyncio.sleep(2)               # Yolkee's own page usually takes the code first
                if not wearables.owns(state):
                    return any(r["connected"] for r in wearables.status() if r["id"] == self.pid)
                q = urllib.parse.parse_qs(urllib.parse.urlparse(here).query)
                if q.get("code") and q.get("state", [""])[0] == state:
                    await asyncio.to_thread(wearables.finish, state, q["code"][0])
                    return True
                return False
            if not await self.signed_in(name):
                return False
            if await self.click(ALLOW):
                await self.say("Click Allow (read-only)")
                await asyncio.sleep(1.5)
                continue
            await asyncio.sleep(1.5)
        return False

    async def go(self) -> None:
        name, ok, why = self.p["name"], False, ""
        self.core.running[self.tid] = self.run
        await self.core.emit("started", self.tid)
        try:
            if not await self.chrome_up():
                why = "Chrome on your Mac isn't answering. Open it and try again."
            elif not await self.make_app():
                why = f"I couldn't finish the form on {name}'s page."
            elif not await self.allow():
                why = f"Your {name} app is made and its keys are saved, but {name} didn't confirm access."
            else:
                ok = True
        except Stopped:
            why = "stopped"
        except wearables.WearableError as e:
            why = str(e)
        except Exception as e:
            log.warning("wear setup %s: %s", self.pid, e.__class__.__name__)
            why = str(e)[:160] or "Chrome stopped answering."
        finally:
            self.core.running.pop(self.tid, None)
        if why == "stopped":
            self.core.db.update_task(self.tid, status="cancelled", error_code="CANCELLED")
            await self.core.emit("finished", self.tid, ok=False, text="", error_code="CANCELLED", error_detail="",
                                 files=[], denials=[], approvals=[], can_continue=False)
            return
        text = f"{why} [Finish by hand](#/health)"
        if ok:                                             # check it works, and show what came in
            try:
                c = await asyncio.to_thread(wearables.check, self.pid)
                text = wearables.welcome(c)
            except Exception as e:
                text = (f"{name} is connected, but the first sync didn't work yet ({str(e)[:80]}). "
                        f"I'll try again in a few minutes; it shows in [Health](#/health).")
        self.core.db.update_task(self.tid, status="done", result=text)
        await self.core.emit("finished", self.tid, ok=True, text=text, files=[], denials=[], approvals=[],
                             can_continue=False)

