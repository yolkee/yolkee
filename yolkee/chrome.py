"""Your own Chrome, for Yolkee's web tasks.

Yolkee works in your real Chrome (the profile you use every day), so every site you're signed in to there just
works: no second sign-in. It goes through a small Yolkee extension you add to Chrome once:

- The extension talks only to Yolkee on this Mac, with a key made for this Mac (in its config.js).
- It works only in tabs it opened itself (a tab group named after the assistant, in their own window). Your tabs are never read.
- Nothing is copied out of Chrome: no cookies, no saved passwords, no tokens. Yolkee just works inside it.
- The same rules as Yolkee's own browser, checked here on the Mac: it never types passwords or card numbers,
  pay / place-order buttons stay blocked until you approve the exact total, health accounts are read-only.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import secrets
import shutil
import time
from pathlib import Path

from . import switches


# only for a Chrome you opened yourself (without the flags below): minimized, it stops drawing pages
PAUSED = "Paused while Chrome is minimized"
OUTDATED = ("Chrome is still running the old Yolkee extension. In Chrome, open chrome://extensions and click ↻ on Yolkee. "
            "You only need to do this once; after that it updates by itself.")


def ext_version() -> str:
    try:
        return json.loads((Path(__file__).parent / "chrome_ext" / "manifest.json").read_text())["version"]
    except Exception:
        return ""


def _front_app() -> str:
    """Which app you're in right now (macOS), so a new assistant window never pulls Chrome in front of it."""
    import subprocess, sys
    if sys.platform != "darwin":
        return ""
    try:   # `lsappinfo info` answers nothing for the front app's ASN on current macOS; `list` marks it "(in front)"
        o = subprocess.run(["/usr/bin/lsappinfo", "list"], capture_output=True, text=True, timeout=3).stdout
        m = re.search(r'"([^"]+)"\s+ASN:[^\n]*\(in front\)', o)
        return m.group(1) if m else ""
    except Exception:
        return ""


def open_chrome(*args: str, back: bool = False) -> None:
    """Open your Chrome on the Mac (a page, or --args). Always `open -n`: Yolkee's own browser runs the same Chrome
    app (its own profile, no window), and while it runs a plain `open -a` only pokes that one, so yours never starts.
    With -n a new Chrome starts on your profile; if yours is already open, it hands the page over to it and exits.
    back: started by Yolkee for its own work: hidden (-j), so it never jumps in front of you (-g alone doesn't stop
    Chrome bringing itself forward as it starts; measured)."""
    import subprocess
    subprocess.Popen(["open", "-n", *(["-g", "-j"] if back else []), "-a", "Google Chrome", *args])


# Chrome as Yolkee starts it: no "debugging this browser" bar, and its window keeps drawing while it's behind yours
# Chrome as Yolkee starts it: no "debugging this browser" bar, and its pages keep drawing while its windows are
# behind yours, minimized or hidden (without these the live view freezes; with them it keeps going, measured)
CHROME_FLAGS = ("--silent-debugger-extension-api", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding")


def chrome_drawing_flags() -> bool | None:
    """Is your Chrome running with those flags? None: Chrome isn't running (or this isn't a Mac)."""
    import subprocess, sys
    if sys.platform != "darwin":
        return None
    try:
        o = subprocess.run(["/bin/ps", "-axo", "args="], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return None
    mains = [ln for ln in o.splitlines() if ln.startswith("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
             and "--type=" not in ln and "--user-data-dir=" not in ln and "--headless" not in ln]
    if not mains:
        return None
    return all(f in mains[0] for f in CHROME_FLAGS[1:])

def chrome_restores_tabs() -> bool:
    """Is your Chrome set to continue where you left off (so a restart brings your windows back)? Only that setting
    is read from Chrome's preferences."""
    try:
        p = Path.home() / "Library/Application Support/Google/Chrome/Default/Preferences"
        return int(((json.loads(p.read_text()).get("session") or {}).get("restore_on_startup") or 0)) == 1
    except Exception:
        return False


def _keep_front(prev: str, tries: int = 4) -> None:
    import subprocess
    if not prev or prev == "Google Chrome":
        return
    for _ in range(tries):
        time.sleep(0.4)
        if _front_app() == "Google Chrome":
            try:
                subprocess.run(["/usr/bin/open", "-a", prev], timeout=3)
            except Exception:
                pass
            return
from .browser import (PORTAL_OK, APPLE_PAY_JS, CARDISH, CHECKOUT_URL, COMMITISH, PORTAL_CHANGE, PURCHASE, READ_JS, TOTAL_JS, Blocked,
                      Browser, _luhn, _portal, host_of, money_value)

log = logging.getLogger("yolkee.chrome")
SRC = Path(__file__).parent / "chrome_ext"

# One element by its number from the last read: what it is and where it is (scrolled into view first).
INFO_JS = r"""(ref) => {
  const e = document.querySelector(`[data-yolkee-ref="${ref}"]`);
  if (!e) return null;
  e.scrollIntoView({block: 'center', inline: 'center'});
  const r = e.getBoundingClientRect();
  return {label: [e.getAttribute('aria-label') || '', e.innerText || '', e.value && e.type !== 'password' && e.tagName !== 'INPUT' ? e.value : (e.type === 'submit' || e.type === 'button' ? e.value || '' : '')].join(' '),
          type: (e.getAttribute('type') || '').toLowerCase(), tag: e.tagName,
          attrs: ['autocomplete', 'name', 'id', 'placeholder'].map(a => e.getAttribute(a) || '').join(' '),
          extra: [e.getAttribute('title') || '', e.getAttribute('data-testid') || ''],
          own: (e.getAttribute('aria-label') || (e.innerText || e.value || '').split('\n').map(x => x.trim()).find(Boolean) || '').slice(0, 80),
          link: e.tagName === 'A' && /^https?:/i.test(e.href || '') ? e.href : '',
          sends: !!(e.form && [...e.form.querySelectorAll('textarea, input[type=text], input:not([type])')].some(x => (x.value || '').trim())),
          login: !!((e.form || document).querySelector('input[type=password]')) && !/pay|send|submit (a|my) (claim|message)/i.test(e.innerText || e.value || ''),
          x: r.left + r.width / 2, y: r.top + r.height / 2};
}"""
FOCUS_JS = r"""(ref) => {
  const e = document.querySelector(`[data-yolkee-ref="${ref}"]`);
  if (!e) return false;
  e.focus();
  if (e.select) { try { e.select(); } catch (x) {} }
  else if (e.isContentEditable) { const s = getSelection(), g = document.createRange(); g.selectNodeContents(e); s.removeAllRanges(); s.addRange(g); }
  return document.activeElement === e || e.contains(document.activeElement) ? "focused" : "missed";
}"""
# The text goes into THIS field, never into whichever one happened to have focus (pages that re-draw, windows in the back)
SET_JS = r"""([ref, text]) => {
  const e = document.querySelector(`[data-yolkee-ref="${ref}"]`);
  if (!e) return false;
  if (e.isContentEditable) { e.focus(); e.textContent = text; e.dispatchEvent(new InputEvent("input", {bubbles: true})); return true; }
  const proto = e.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const set = Object.getOwnPropertyDescriptor(proto, "value").set;
  set.call(e, text);
  e.dispatchEvent(new Event("input", {bubbles: true}));
  e.dispatchEvent(new Event("change", {bubbles: true}));
  return true;
}"""
HAS_JS = r"""([ref, text]) => {
  const e = document.querySelector(`[data-yolkee-ref="${ref}"]`);
  if (!e) return false;
  const v = e.isContentEditable ? e.textContent : e.value;
  return (v || "").trim() === text.trim();
}"""
SELECT_JS = r"""([ref, opt]) => {
  const e = document.querySelector(`[data-yolkee-ref="${ref}"]`);
  if (!e || e.tagName !== 'SELECT') return false;
  const o = [...e.options].find(o => o.label.trim() === opt || o.text.trim() === opt) || [...e.options].find(o => o.value === opt)
         || [...e.options].find(o => o.text.toLowerCase().includes(opt.toLowerCase()));
  if (!o) return false;
  e.value = o.value; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true}));
  return true;
}"""
CARD_FORM_JS = r"""() => [...document.querySelectorAll('input')].some(e => e.offsetParent !== null &&
  /cc-|card.?number|cardnumber|cvc|cvv/i.test((e.autocomplete||'')+' '+(e.name||'')+' '+(e.id||'')))
  || [...document.querySelectorAll('iframe')].some(f => /stripe|braintree|adyen|checkout\.com|card/i.test((f.src||'')+' '+(f.name||'')+' '+(f.title||'')))"""
PAY_BUTTON_JS = r"""(src) => { const re = new RegExp(src, 'i');
  return [...document.querySelectorAll('button,[role=button],input[type=submit]')].some(b => b.offsetParent !== null && re.test((b.innerText||b.value||b.getAttribute('aria-label')||'').trim())); }"""
READY_JS = "() => document.readyState"
PAGE_TEXT_JS = "() => [document.title, document.body ? document.body.innerText : '']"
FETCH_LINK_JS = r"""async (ref) => {
          const e = document.querySelector(`[data-yolkee-ref="${ref}"]`);
          const href = e && e.getAttribute('href') || '';
          if (!href || /^(javascript:|#)/.test(href)) return {err: 'nolink'};
          const url = new URL(href, location.href).href;
          try { const r = await fetch(url, {credentials: 'include'});
            if (!r.ok) return {err: 'status ' + r.status};
            const b = new Uint8Array(await r.arrayBuffer()); if (b.length > 25 * 1024 * 1024) return {err: 'big'};
            let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
            return {url, type: (r.headers.get('content-type') || '').split(';')[0], b64: btoa(s)};
          } catch (x) { return {err: String(x)}; } }"""
CODE_FOCUS_JS = r"""() => {
  const vis = e => e && e.offsetParent !== null;
  const box = [...document.querySelectorAll('input[autocomplete=one-time-code], input[name*=code i], input[id*=code i], input[name*=otp i], input[id*=otp i], input[name*=pin i], input[id*=pin i], input[inputmode=numeric]')].find(vis);
  if (!box) return false;
  box.focus(); if (box.select) box.select(); return true;
}"""


def folder() -> Path:
    return switches.home() / "Chrome Extension"


def key() -> str:
    """This Mac's key for the extension (made once, private to you)."""
    p = switches.home() / "chrome-key"
    try:
        k = p.read_text().strip()
        if len(k) >= 32:
            return k
    except OSError:
        pass
    k = secrets.token_urlsafe(32)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(k)
    p.chmod(0o600)
    return k


def _by_ref(fn: str) -> str:
    return "(ref) => (" + fn + ")(document.querySelector(`[data-yolkee-ref=\"${ref}\"]`))"


def _confirm_js() -> str:
    from .browser import CONFIRM_DIALOG
    return _by_ref(CONFIRM_DIALOG)


def _chatbox_js() -> str:
    from .browser import CHATBOX
    return _by_ref(CHATBOX)


def _form_js() -> str:
    from .browser import FORM_RISK
    return _by_ref(FORM_RISK)


def page_fns() -> dict:
    """Every page action Yolkee runs in a Chrome tab, by name. The extension carries the same ones (pagefns.js), so when
    another extension's frame keeps Chrome's debugger out of a tab, the extension runs them itself: reading, finding a
    field, filling it, choosing, checking you're signed in all keep working."""
    from .browser import Browser
    return {"READ": READ_JS, "INFO": INFO_JS, "FOCUS": FOCUS_JS, "SET": SET_JS, "HAS": HAS_JS, "SELECT": SELECT_JS,
            "CARD_FORM": CARD_FORM_JS, "PAY_BUTTON": PAY_BUTTON_JS, "CODE_FOCUS": CODE_FOCUS_JS, "TOTAL": TOTAL_JS,
            "APPLE_PAY": APPLE_PAY_JS, "SIGNED_IN": ChromeLink.SIGNED_IN_JS, "CODE": Browser.CODE_JS, "READY": READY_JS,
            "PAGE_TEXT": PAGE_TEXT_JS, "FETCH_LINK": FETCH_LINK_JS, "CONFIRM_DIALOG": _confirm_js(), "CHATBOX": _chatbox_js(),
            "FORM_RISK": _form_js()}


def page_fn_name(js: str) -> str:
    rev = globals().setdefault("_FN_REV", {})
    if not rev:
        rev.update({v: k for k, v in page_fns().items()})
    return rev.get(js, "")


def pagefns_js() -> str:
    body = ",\n".join(f"  {json.dumps(k)}: ({v})" for k, v in page_fns().items())
    return ("// Made by Yolkee: the page actions Yolkee uses, run by the extension when Chrome's debugger can't reach a tab.\n"
            "self.PAGEFNS = {\n" + body + "\n};\n")


# Chrome's tab-group colours closest to each of Yolkee's (Rainbow has no match: yellow, Yolkee's own)
GROUP_COLOR = {"yellow": "yellow", "blue": "blue", "purple": "purple", "pink": "pink", "orange": "orange",
               "green": "green", "teal": "green", "gray": "grey", "rainbow": "yellow"}


# The card a checkout says it will charge ("Visa ending in 4242", "Mastercard •••• 1234"): only the brand and the last
# four the page itself shows, so the approval card can say which card. Never more digits than that.
CARD_SHOWN_JS = r"""() => {
  const txt = (document.body ? document.body.innerText : '').slice(0, 30000);
  const re = /(visa|master ?card|amex|american express|discover|jcb|union ?pay|diners)?[^\n\d]{0,24}?(?:ending(?: in)?|ends in|[•*·x]{2,})\s?(\d{4})(?!\d)/ig;
  let best = null, m;
  while ((m = re.exec(txt))) { if (m[1]) return m[1] + '|' + m[2]; if (!best) best = '|' + m[2]; }
  return best;
}"""
CARD_BRANDS = {"visa": "Visa", "mastercard": "Mastercard", "amex": "Amex", "americanexpress": "Amex", "discover": "Discover",
               "jcb": "JCB", "unionpay": "UnionPay", "diners": "Diners"}


def card_label(raw) -> str:
    m = re.fullmatch(r"([A-Za-z ]{0,20})\|(\d{4})", str(raw or "").strip())
    if not m:
        return ""
    return f"{CARD_BRANDS.get(m.group(1).replace(' ', '').lower(), 'Card')} •••• {m.group(2)}"


def color() -> str:
    from .identity import Identity
    try:
        return Identity(switches.home()).fields().get("color") or "yellow"
    except Exception:
        return "yellow"


def make_folder(port: int) -> Path:
    """The extension, ready to add to Chrome: Yolkee's files plus this Mac's key and port."""
    out = folder()
    out.mkdir(parents=True, exist_ok=True)
    for f in SRC.iterdir():
        if f.is_file():
            shutil.copy2(f, out / f.name)
    try:                                         # the icon in your colour (it ships blue, like the app icons)
        from . import icons
        (out / "icon.png").write_bytes(icons.recolor_bytes((SRC / "icon.png").read_bytes(), color()))
    except Exception as e:
        log.info("extension icon left blue: %s", e)
    (out / "pagefns.js").write_text(pagefns_js())
    cfg = out / "config.js"
    cfg.write_text("// Made for this Mac by Yolkee. Keep it private.\n"
                   f"const YOLKEE = {json.dumps({'port': int(port), 'key': key()})};\n")
    cfg.chmod(0o600)
    return out


class ChromeLink:
    """The live connection to the extension in your Chrome."""

    def __init__(self, browser: Browser):
        self.browser = browser                # for purchase approvals (one approval = one order, same as before)
        self.ws = None
        self.email = ""
        self.since = 0.0
        self._n = 0
        self.outdated = False
        self._wait: dict[int, asyncio.Future] = {}
        self.tabs: dict[int, int] = {}        # task -> Chrome tab id
        self.parked: dict[int, tuple[int, float]] = {}   # chat -> (tab, when): the page stays for your next message
        self.thread_of = lambda task: 0       # which chat a task is in (set by the web app)
        self._refs: dict[int, dict[int, tuple[str, str]]] = {}   # task -> what each number was at the last read
        self.lock = asyncio.Lock()
        self.last_try: dict = {}
        self.held: set[int] = set()           # tasks whose page you've taken over (the agent waits)

    # ---- the link ---------------------------------------------------------------------------------------------
    @property
    def connected(self) -> bool:
        return self.ws is not None and not self.ws.closed

    def on(self) -> bool:
        """Yolkee uses your Chrome when it's connected (you can switch back to its own browser in Accounts)."""
        return self.connected and switches.get("use_chrome") is not False

    def tried(self, why: str) -> None:
        """Chrome knocked: remember when and why it didn't connect (shown in Accounts → Google Chrome)."""
        self.last_try = {"at": time.time(), "why": why}
        if why:
            log.info("chrome: refused (%s)", why)

    async def serve(self, ws, hello: dict) -> None:
        if int(hello.get("v") or 1) >= 2:                # each side proves it knows this Mac's key; the key never travels
            import hashlib
            import hmac
            sign = lambda text: hmac.new(key().encode(), text.encode(), hashlib.sha256).hexdigest()
            snonce = secrets.token_hex(16)
            await ws.send_json({"proof": sign("server|" + str(hello.get("nonce", ""))[:64]), "snonce": snonce})
            try:
                m = await ws.receive_json(timeout=10)
            except Exception:
                m = {}
            if not secrets.compare_digest(str((m or {}).get("auth", "")), sign("client|" + snonce)):
                self.tried("key")
                await ws.close(code=4003, message=b"bad key")
                return
        elif not secrets.compare_digest(str(hello.get("key", "")), key()):   # an older extension (it's reloaded below)
            self.tried("key")
            await ws.close(code=4003, message=b"bad key")
            return
        self.tried("")
        if self.connected:
            try:
                await self.ws.close()
            except Exception:
                pass
        self.ws, self.email, self.since = ws, str(hello.get("email", ""))[:120], time.time()
        have, want = str(hello.get("ver", "")), ext_version()
        self.outdated = have != want
        if self.outdated and have:              # 1.3 and later can refresh themselves from the new files on disk
            log.info("chrome: extension %s → %s, reloading it", have, want)
            asyncio.get_running_loop().call_later(0.5, lambda: asyncio.ensure_future(self._reload(ws)))
        if not switches.get("browser"):          # you added Yolkee to Chrome: Yolkee can do web tasks
            switches.put("browser", True)
        if not switches.get("chrome_seen"):
            switches.put("chrome_seen", True)
        log.info("chrome: connected%s", " (signed in)" if self.email else "")
        try:                                     # the extension names its tab group after your assistant
            from .identity import Identity
            self._agent = (Identity(switches.home()).fields().get("name") or "Yolkee", GROUP_COLOR.get(color(), "yellow"))
            await ws.send_json({"agent": self._agent[0], "color": self._agent[1], "state": self._state or ""})
        except Exception:
            pass
        pinger = asyncio.create_task(self._ping(ws))
        try:
            async for msg in ws:
                try:
                    m = json.loads(msg.data)
                except Exception:
                    continue
                if m.get("ev") == "frame":            # the live view: a new picture of a page you're watching
                    self._on_frame(m)
                    continue
                f = self._wait.pop(m.get("id"), None) if "id" in m else None
                if f and not f.done():
                    f.set_result(m)
        finally:
            pinger.cancel()
            if self.ws is ws:
                self.ws = None
                for f in self._wait.values():
                    if not f.done():
                        f.set_exception(Blocked("Chrome disconnected."))
                self._wait.clear()
            log.info("chrome: disconnected")

    async def recolor(self, port: int) -> None:
        """You picked another colour: the icon file is rewritten and the extension reloads to show it (its tab
        group takes the new colour when it reconnects)."""
        await asyncio.to_thread(make_folder, port)
        if self.connected:
            await self._reload(self.ws)

    async def _reload(self, ws) -> None:
        try:
            await ws.send_str(json.dumps({"id": 0, "cmd": "reload"}))
        except Exception:
            pass

    async def _ping(self, ws) -> None:
        while not ws.closed:                  # keeps Chrome's extension awake while connected
            await asyncio.sleep(20)
            try:
                await ws.send_str('{"ping":1}')
            except Exception:
                return

    async def wake(self) -> bool:
        """Chrome closed? Open it quietly in the background (the extension connects by itself) and wait a moment."""
        if self.connected:
            return True
        if not switches.get("chrome_seen") or switches.get("use_chrome") is False:
            return False
        front = await asyncio.to_thread(_front_app)
        try:                                  # started by Yolkee: without Chrome's "debugging this browser" bar
            open_chrome("--args", *CHROME_FLAGS, back=True)
        except Exception:
            return False
        # Chrome brings its windows to the front as it starts, -g or not: hand the front back to the app you were in
        asyncio.get_running_loop().run_in_executor(None, _keep_front, front, 25)
        for _ in range(40):
            await asyncio.sleep(0.5)
            if self.connected:
                return True
        return False

    def ready(self) -> bool:
        """Yolkee should use your Chrome (connected now, or set up before and Chrome just isn't open)."""
        return switches.get("use_chrome") is not False and (self.connected or bool(switches.get("chrome_seen")))

    async def call(self, cmd: str, timeout: float = 30, **kw):
        if not self.connected and not await self.wake():
            raise Blocked("Open Chrome on your Mac")
        self._n += 1
        i = self._n
        f = asyncio.get_running_loop().create_future()
        self._wait[i] = f
        await self.ws.send_str(json.dumps({"id": i, "cmd": cmd, **kw}))
        try:
            m = await asyncio.wait_for(f, timeout)
        except asyncio.TimeoutError:
            self._wait.pop(i, None)
            raise Blocked("Chrome didn't answer in time.")
        if not m.get("ok"):
            err = str(m.get("error") or "Chrome said no.")
            if "Unknown command" in err:          # Chrome still runs an older copy of the extension
                self.outdated = True
                raise Blocked(OUTDATED)
            raise Blocked(err)
        return m.get("result") or {}

    async def cdp(self, tab: int, method: str, params: dict | None = None, timeout: float = 30):
        wall = self.__dict__.setdefault("_wall", {})
        if time.time() - wall.get(tab, 0) < 45:
            raise Blocked("Cannot access a chrome-extension:// URL of different extension (still there)")
        try:
            return await self.call("cdp", tab=tab, method=method, params=params or {}, timeout=timeout)
        except Blocked as e:
            if self._walled(e):
                wall[tab] = time.time()
            raise

    @staticmethod
    def _walled(e: Exception) -> bool:
        """Another extension's frame (a password manager menu, say) keeps the debugger out of this tab."""
        m = str(e)
        return "chrome-extension" in m or "Cannot access" in m or "Cannot attach" in m

    async def _check(self, tab: int, js: str, arg=None, unknown: bool = False) -> bool:
        """A yes/no look at the page. If it can't be asked (an older copy of the extension), the answer is `unknown`:
        no for the pop-up check, yes for the chat-box check (so Enter is never pressed blind)."""
        try:
            return bool(await self.eval(tab, js, arg))
        except Blocked as e:
            if "unknown" in str(e).lower() or "no such" in str(e).lower() or self._walled(e):
                return unknown
            raise

    async def eval(self, tab: int, js: str, arg=None):
        expr = f"({js})({json.dumps(arg)})" if arg is not None else f"({js})()"
        q = {"expression": expr, "returnByValue": True, "awaitPromise": True}
        try:
            r = await self.cdp(tab, "Runtime.evaluate", q)
        except Blocked as e:
            name = page_fn_name(js)
            if not self._walled(e) or not name:
                raise
            # another extension's frame keeps the debugger out: the extension runs its own copy of this page action
            out = await self.call("fn", tab=tab, name=name, arg=arg, timeout=30)
            return out.get("value")
        if r.get("exceptionDetails"):
            raise Blocked("The page didn't let Yolkee read it: " + str(r["exceptionDetails"].get("text", ""))[:120])
        return (r.get("result") or {}).get("value")

    # ---- tabs: one per task -----------------------------------------------------------------------------------
    async def tab(self, task: int, create: bool = True) -> int | None:
        t = self.tabs.get(task)
        if t is not None:
            try:
                info = await self.call("tab", tab=t, timeout=10)
                n = info.get("next")
                if isinstance(n, int) and n != t:      # the page opened its sign-in (or anything) in a new tab: follow it
                    log.info("chrome: task %s follows its page into a new tab", task)
                    self.tabs[task] = t = n
                    self._mine(task, n)
                    getattr(self, "_focus", set()).discard(n)
                return t
            except Blocked:
                self.tabs.pop(task, None)
        th = self._thread(task)
        if th and th in self.parked:                  # the same chat, a moment later: carry on on the same page
            t0, _ = self.parked.pop(th)
            try:
                await self.call("tab", tab=t0, timeout=10)
                self.tabs[task] = t0
                self._mine(task, t0)
                return t0
            except Exception:
                pass
        if not create:
            return None
        front = await asyncio.to_thread(_front_app)
        t = int((await self.call("newTab", url="about:blank"))["tab"])
        self.tabs[task] = t
        self._mine(task, t)
        asyncio.get_running_loop().run_in_executor(None, _keep_front, front)
        return t

    def has(self, task: int) -> bool:
        return self.connected and task in self.tabs

    _agent = ("Yolkee", "yellow")             # the tab group's name and colour, sent along with each state
    _state: str | None = None                  # the state its tab group shows now (None: not told yet)

    @property
    def opened(self) -> dict[int, set[int]]:
        """Task -> every tab it worked in (Close Tabs closes them once it's done)."""
        return self.__dict__.setdefault("_opened", {})

    def _mine(self, task: int, t: int) -> None:
        if task != self.YOU:
            self.opened.setdefault(task, set()).add(t)

    async def task_tabs(self, task: int) -> set[int]:
        """The tabs a task opened that are still open and not another task's page now (those aren't its to close)."""
        if task == self.YOU or not self.opened.get(task) or not self.connected:
            return set()
        others = {t for k, t in self.tabs.items() if k != task}
        try:                                          # what's really still open in Chrome (you may have closed some)
            still = set((await self.call("tabs", timeout=5)).get("tabs") or [])
        except Exception:
            still = {t for t, _ in self.parked.values()} | ({self.tabs[task]} if task in self.tabs else set())
        mine = {t for t in self.opened[task] if t in still and t not in others}
        if not mine:
            self.opened.pop(task, None)
        return mine

    async def close_task(self, task: int) -> int:
        """Close Tabs, on a finished task: the tabs it opened close (with the pages they opened), nothing else."""
        mine = await self.task_tabs(task)
        for th, (t, _) in list(self.parked.items()):
            if t in mine:
                self.parked.pop(th, None)
        if self.tabs.get(task) in mine:
            self.tabs.pop(task, None)
        self.opened.pop(task, None)
        for t in mine:
            try:
                await self.call("close", tab=t, tree=True, timeout=10)
            except Exception:
                pass
        return len(mine)

    # ---- the state its tab group shows: the same four words as the app -------------------------------------------
    WORKING, NEEDS, DRIVING, DONE = "Working", "Needs you", "You're driving", "Done"

    def task_state(self, task: int, running) -> str:
        if task not in running:
            return self.DONE
        if task in self.held:
            return self.DRIVING
        try:
            if self.browser.waiting(task):        # an OK, a sign-in, a card: it waits for you
                return self.NEEDS
        except Exception:
            pass
        return self.WORKING

    def group_state(self, running) -> str:
        """One word for the whole group: what needs you first, then you driving, then working; Done once all are."""
        tasks = [t for t in self.tabs if t != self.YOU]
        states = {self.task_state(t, running) for t in tasks}
        for s in (self.NEEDS, self.DRIVING, self.WORKING):
            if s in states:
                return s
        return self.DONE if tasks or self.parked else ""

    async def sync_state(self, running) -> None:
        """Tell the extension when the group's state changes. It rides along with the name and colour, so an older
        extension simply keeps its plain name."""
        s = self.group_state(set(running))
        if s == self._state or not self.connected:
            return
        self._state = s
        try:
            await self.ws.send_json({"agent": self._agent[0], "color": self._agent[1], "state": s})
        except Exception:
            pass

    PARK = 20 * 60                                    # a page waits this long for your answer, then closes

    def _thread(self, task: int) -> int:
        try:
            return int(self.thread_of(task) or 0) if task != self.YOU else 0
        except Exception:
            return 0

    async def task_done(self, running) -> None:
        """A finished task's page: kept for its chat's next message (picking a dish, then its options, stays on the
        menu instead of starting over), closed after PARK or when another page takes its place."""
        close = []
        for task in [t for t in self.tabs if t not in running and t != self.YOU]:
            t = self.tabs.pop(task)
            self._refs.pop(task, None)
            th = self._thread(task)
            if th:
                old = self.parked.get(th)
                if old and old[0] != t:
                    close.append(old[0])
                self.parked[th] = (t, time.time())
            else:
                close.append(t)
        for th, (t, at) in list(self.parked.items()):
            if time.time() - at > self.PARK:
                self.parked.pop(th, None)
                close.append(t)
        for t in close:
            try:
                await self.call("close", tab=t, timeout=10)
            except Exception:
                pass
        for task in list(self.opened):               # closed by themselves: no longer anyone's to close
            self.opened[task] -= set(close)
            if not self.opened[task]:
                self.opened.pop(task)

    async def _settle(self, tab: int, first: float = 0.6) -> None:
        await asyncio.sleep(first)
        for _ in range(24):
            try:
                if await self.eval(tab, READY_JS) == "complete":
                    break
            except Blocked:
                pass
            await asyncio.sleep(0.35)
        await asyncio.sleep(0.5)

    async def _url(self, tab: int) -> str:
        return (await self.call("tab", tab=tab, timeout=10)).get("url", "")

    # ---- what the AI can do (same rules as Yolkee's own browser) ----------------------------------------------
    def _hop(self, task: int, url: str) -> None:
        """A health account sending you on to its own other address: that one is read-only too."""
        prev = self.__dict__.setdefault("_prev", {}).get(task, "")
        if url and url != prev:
            if prev:
                try:
                    from . import healthrecords
                    healthrecords.note_hop(prev, url)
                except Exception:
                    pass
            self._prev[task] = url

    async def page_text(self, task: int) -> tuple[str, str]:
        t = await self.tab(task)
        r = await self.eval(t, PAGE_TEXT_JS) or ["", ""]
        return r[0], (r[1] or "")[:40000]

    async def fetch_link(self, task: int, ref: int) -> tuple[str, bytes, str]:
        """What a link points to, fetched inside the page with your own session (a PDF, an image, a page)."""
        t = await self.tab(task)
        r = await self.eval(t, FETCH_LINK_JS, int(ref)) or {}
        if r.get("err") == "nolink":
            raise Blocked("That isn't a link to a file. Click it instead.")
        if r.get("err"):
            raise Blocked("Couldn't get that file: " + r["err"][:80])
        name = r["url"].split("?")[0].rstrip("/").split("/")[-1] or "document"
        return name, base64.b64decode(r["b64"]), r["type"]

    async def read(self, task: int) -> dict:
        from .browser import own_site
        t = await self.tab(task)
        if own_site(await self._url(t)):            # a redirect onto this Mac (Yolkee itself) or your network: never read
            raise Blocked("That page is on this Mac or your own network. Yolkee doesn't use those.")
        info = await self.eval(t, READ_JS) or {"url": "", "title": "", "elements": [], "text": ""}
        self._refs[task] = {e["ref"]: (e.get("tag", ""), e.get("label", "")) for e in info.get("elements", []) if e.get("label")}
        self._hop(task, info.get("url", ""))
        info["login_form"] = any(e["password"] for e in info["elements"])
        return info

    async def _refind(self, task: int, ref: int) -> int:
        """The number of the one element that has the same kind and words as `ref` had, after a fresh read."""
        was = (self._refs.get(task) or {}).get(ref)
        if not was:
            return 0
        info = await self.read(task)
        hits = [e["ref"] for e in info.get("elements", []) if (e.get("tag", ""), e.get("label", "")) == was]
        return hits[0] if len(hits) == 1 else 0

    async def open_for_you(self, url: str) -> None:
        """A site you want to sign in to: a normal tab in your Chrome on the Mac (yours, not Yolkee's)."""
        from . import netguard
        if not re.match(r"^https?://", url):
            url = "https://" + url.lstrip("/")
        url = await asyncio.to_thread(netguard.check, url)
        open_chrome(url)

    async def open(self, task: int, url: str) -> dict:
        from . import netguard
        if not re.match(r"^https?://", url):
            url = "https://" + url.lstrip("/")
        try:
            url = await asyncio.to_thread(netguard.check, url)
        except netguard.Blocked as e:
            raise Blocked(str(e))
        async with self.lock:
            t = await self.tab(task)
            await self.call("navigate", tab=t, url=url)
            await self._settle(t, 1.2)
            return await self.read(task)

    async def _click_at(self, t: int, x: float, y: float) -> None:
        try:
            await self._cdp_click(t, x, y)
        except Blocked as e:
            if not self._walled(e):
                raise
            await self.call("fbTap", tab=t, x=x, y=y, timeout=10)

    async def _cdp_click(self, t: int, x: float, y: float) -> None:
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            p = {"type": kind, "x": x, "y": y}
            if kind != "mouseMoved":
                p.update(button="left", clickCount=1)
            await self.cdp(t, "Input.dispatchMouseEvent", p)

    async def _enter(self, t: int) -> None:
        try:
            await self._cdp_enter(t)
        except Blocked as e:
            if not self._walled(e):
                raise
            await self.call("fbType", tab=t, text="", key="Enter", timeout=10)

    async def _cdp_enter(self, t: int) -> None:
        for kind in ("keyDown", "keyUp"):
            await self.cdp(t, "Input.dispatchKeyEvent", {"type": kind, "key": "Enter", "code": "Enter",
                                                         "windowsVirtualKeyCode": 13, **({"text": "\r"} if kind == "keyDown" else {})})

    async def click(self, task: int, ref: int) -> dict:
        async with self.lock:
            t = await self.tab(task)
            url = await self._url(t)
            el = await self.eval(t, INFO_JS, int(ref))
            if not el:                                # the page re-drew: find the same button again by what it said
                ref = await self._refind(task, int(ref))
                el = await self.eval(t, INFO_JS, ref) if ref else None
            if not el:
                raise Blocked("That element is gone. Call browser_read again to get fresh numbers.")
            label = " ".join(el["label"].split())
            from .browser import SENDS, SENDS_OK, own_site
            if own_site(url):
                raise Blocked("That page is on this Mac or your own network. Yolkee doesn't use those.")
            own0 = " ".join(str(el.get("own") or label).split())
            from .browser import sends_button, DELETE_DIALOG
            if await self._check(t, _confirm_js(), int(ref)):   # "OK" / "Yes" in a "Delete this?" pop-up
                raise Blocked(DELETE_DIALOG)
            extra = el.get("extra") or []
            if sends_button(own0, extra, url) and not PORTAL_OK.search(own0[:40]) and not PURCHASE.search(label):
                raise Blocked("This button sends, posts, deletes or moves money. Yolkee doesn't press those: tell the "
                              "user to tap it themselves (for email and texts, use send_email / send_message, which ask first).")
            # read-only on health accounts: opening a page (a link, a menu, a claim) is fine; a button that
            # sends, pays, books or changes something is not (judged by its own label, not a whole menu's text)
            own = " ".join(str(el.get("own") or label).split())
            changes = (bool(PORTAL_CHANGE.search(own)) or (el["type"] == "submit" and (el.get("sends") or bool(PORTAL_CHANGE.search(label[:80]))))) \
                and not (PORTAL_OK.search(own) or el.get("login"))      # signing in, Next, View… are never "changes"
            if _portal(url) and not el.get("link") and changes:
                raise Blocked("Health accounts are read-only for Yolkee: it never sends, books, cancels, pays or "
                              "changes anything there. Tell the user what they'd need to do themselves.")
            total = await self.eval(t, TOTAL_JS)
            final = bool(PURCHASE.search(label)) or (el["type"] == "submit" and bool(await self.eval(t, CARD_FORM_JS)))
            if not final and CHECKOUT_URL.search(url) and COMMITISH.search(label) and total:
                final = True
            ap = self.browser.purchase_approval(task, url) if final else None
            if final and ap is None:
                raise Blocked("This button pays or places an order. First call browser_request_purchase on this page "
                              "(Yolkee reads the total from the page) and wait for the user's OK.")
            if final:
                was, now_ = money_value(ap.get("page_total")), money_value(total)
                if was is None or now_ is None or abs(now_ - was) > max(0.5, was * 0.02):   # no total seen: ask again
                    raise Blocked(f"The total changed from {ap.get('page_total')} to {total} since the user approved. "
                                  "Don't place the order: call browser_request_purchase again.")
            await self._click_at(t, el["x"], el["y"])
            if final:
                self.browser.spend_purchase(task, url, ap["id"])
            await self._settle(t)
            return await self.read(task)

    async def type(self, task: int, ref: int, text: str, submit: bool = False) -> dict:
        async with self.lock:
            t = await self.tab(task)
            url = await self._url(t)
            from .browser import own_site
            if own_site(url):
                raise Blocked("That page is on this Mac or your own network. Yolkee doesn't use those.")
            if _portal(url):
                raise Blocked("Health accounts are read-only for Yolkee: it doesn't type into them. Read the pages instead.")
            el = await self.eval(t, INFO_JS, int(ref))
            if not el:
                raise Blocked("That field is gone. Call browser_read again.")
            if el["type"] == "password":
                raise Blocked("Never type passwords. Call browser_sign_in.")
            digits = re.sub(r"[\s-]", "", text)
            if CARDISH.search(el["attrs"]) or (re.fullmatch(r"\d{13,19}", digits) and _luhn(digits)):
                raise Blocked("Never type card details. After the user approves the purchase, call browser_request_card.")
            f = await self.eval(t, FOCUS_JS, int(ref))
            if not f:
                raise Blocked("That field is gone. Call browser_read again.")
            # the text is put into THIS field itself (replacing what's there). Typing "wherever the cursor is" could
            # land in the field before it when a page in a background window re-draws (a note appended to Email).
            await self.eval(t, SET_JS, [int(ref), text])
            if not await self.eval(t, HAS_JS, [int(ref), text]) and f == "focused":
                await self.eval(t, SET_JS, [int(ref), ""])
                try:
                    await self.cdp(t, "Input.insertText", {"text": text})   # a page that ignores a set value: type it there
                except Blocked as e:
                    if not self._walled(e):
                        raise
                    await self.call("fbType", tab=t, text=text, key="", timeout=10)
            if submit:
                paying = bool(await self.eval(t, CARD_FORM_JS)) or bool(await self.eval(t, PAY_BUTTON_JS, PURCHASE.pattern))
                if paying and not self.browser.purchase_allowed(task, url):
                    raise Blocked("Pressing Enter here could place an order. Ask with browser_request_purchase first.")
                if paying:                              # the same total the user approved, or ask again
                    ap = self.browser.purchase_approval(task, url) or {}
                    was, now_ = money_value(ap.get("page_total")), money_value(await self.eval(t, TOTAL_JS))
                    if was is None or now_ is None or abs(now_ - was) > max(0.5, was * 0.02):
                        raise Blocked("The total isn't the one the user approved. Call browser_request_purchase again.")
                    self.browser.spend_purchase(task, url)
                else:
                    from .browser import CHAT_ENTER
                    if await self._check(t, _chatbox_js(), int(ref), unknown=True):
                        raise Blocked(CHAT_ENTER)
                    from .browser import form_risky, FORM_ENTER
                    try:
                        risk = await self.eval(t, _form_js(), int(ref))
                    except Blocked:
                        risk = None
                    if form_risky(risk, url):
                        raise Blocked(FORM_ENTER)
                await self._enter(t)
                await self._settle(t)
            return await self.read(task)

    async def select(self, task: int, ref: int, option: str) -> dict:
        async with self.lock:
            t = await self.tab(task)
            url = await self._url(t)
            from .browser import own_site
            if own_site(url):
                raise Blocked("That page is on this Mac or your own network. Yolkee doesn't use those.")
            if _portal(url):
                raise Blocked("Health accounts are read-only for Yolkee: it doesn't change choices there. Read the pages instead.")
            if not await self.eval(t, SELECT_JS, [int(ref), option]):
                raise Blocked(f'No option "{option[:60]}" there. Call browser_read again.')
            await self._settle(t, 0.3)
            return await self.read(task)

    async def checkout_facts(self, task: int) -> dict:
        t = await self.tab(task)
        url = await self._url(t)
        try:                                          # which card the page will charge, for the approval card
            card = await self.eval(t, CARD_SHOWN_JS)
        except Blocked:
            card = None
        return {"url": url, "host": host_of(url), "total": await self.eval(t, TOTAL_JS),
                "applepay": bool(await self.eval(t, APPLE_PAY_JS)), "card": card_label(card)}

    async def state(self, task: int) -> dict:
        t = await self.tab(task, create=False)
        if t is None:
            return {"open": False, "chrome": True}
        info = await self.call("tab", tab=t, timeout=10)
        code = False
        try:
            code = bool(await self.eval(t, Browser.CODE_JS))
        except Blocked:
            pass
        return {"open": True, "chrome": True, "url": info.get("url", ""), "title": info.get("title", ""), "code_field": code}

    SIGNED_IN_JS = r"""() => document.readyState === 'complete'
      && ![...document.querySelectorAll('input[type=password]')].some(e => e.offsetParent !== null)
      && !/sign.?in|log.?in|\/auth|\/sso|okta|identifier|challenge|verify/i.test(location.href)"""

    async def signed_in(self, task: int) -> bool:
        """The task's page shows no sign-in form any more (you signed in in Chrome)."""
        t = self.tabs.get(task)
        if t is None:
            return False
        try:
            return bool(await self.eval(t, self.SIGNED_IN_JS))
        except Exception:
            return False

    async def shot(self, task: int) -> bytes:
        """The task's page for the live view. Never keeps the chat waiting: while Chrome is slow to draw, the last
        picture comes back at once and a fresh one is taken in the background."""
        t = await self.tab(task, create=False)
        if t is None:
            raise Blocked("No page yet.")
        last = self.__dict__.setdefault("_last_shot", {})
        jobs = self.__dict__.setdefault("_shot_jobs", {})
        job = jobs.get(t)
        tucked = job is not None and job.done() and not job.cancelled() and str(job.exception() or "") == PAUSED
        if job is None or job.done():
            job = jobs[t] = asyncio.ensure_future(self._capture(t))
        try:
            return await asyncio.wait_for(asyncio.shield(job), 1.5 if t in last else 9)
        except asyncio.TimeoutError:
            if tucked:                 # say so (with a button), rather than a picture that never changes
                raise Blocked(PAUSED)
            if t in last:
                return last[t]
            raise Blocked("Loading…")
        except Blocked as e:
            if t in last and str(e) != PAUSED:   # never a frozen chat: the last picture until a new one comes
                return last[t]
            raise

    async def _capture(self, t: int) -> bytes:
        last = self.__dict__.setdefault("_last_shot", {})
        if t not in self.__dict__.setdefault("_focus", set()):   # draw even when its window is behind yours
            try:
                await self.cdp(t, "Emulation.setFocusEmulationEnabled", {"enabled": True}, timeout=3)
                self._focus.add(t)
            except Blocked:
                pass
        try:
            r = await self.cdp(t, "Page.captureScreenshot", {"format": "jpeg", "quality": 55}, timeout=4)
        except Blocked:                   # walled off, or Chrome slow to draw a window in the back: the other way
            if await self._tucked(t) and chrome_drawing_flags() is False:   # minimized, and this Chrome stops drawing
                raise Blocked(PAUSED)
            r = await self.call("fbShot", tab=t, timeout=4)
        data = base64.b64decode(r.get("data", ""))
        if data:
            last[t] = data
        return data or last.get(t, b"")

    # ---- the live view: Chrome sends a picture each time the page changes, to everyone watching it ------------
    def _on_frame(self, m: dict) -> None:
        try:
            t, data = int(m.get("tab")), base64.b64decode(str(m.get("data", "")))
        except (TypeError, ValueError):
            return
        if not data:
            return
        self.__dict__.setdefault("_last_shot", {})[t] = data
        for q in self.__dict__.setdefault("_watchers", {}).get(t, ()):
            if q.full():
                try:
                    q.get_nowait()             # only the newest picture matters
                except asyncio.QueueEmpty:
                    pass
            q.put_nowait(data)

    def watch(self, t: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1)
        self.__dict__.setdefault("_watchers", {}).setdefault(t, set()).add(q)
        return q

    def unwatch(self, t: int, q: asyncio.Queue) -> bool:
        """Stop watching; True when nobody else watches that page (then the screencast can stop)."""
        w = self.__dict__.setdefault("_watchers", {})
        w.get(t, set()).discard(q)
        if not w.get(t):
            w.pop(t, None)
            return True
        return False

    async def live(self, t: int, on: bool, phone: bool = False) -> None:
        size = {"maxWidth": 1000, "maxHeight": 2400} if phone else {"maxWidth": 1600, "maxHeight": 1200}
        await self.call("live", tab=t, on=on, quality=60, timeout=6, **size)

    async def _tucked(self, t: int) -> bool:
        """Is its window minimized? (Yolkee never un-minimizes it by itself: Chrome would pop up in front of you.)"""
        try:
            return (await self.call("winState", tab=t, timeout=3)).get("state") == "minimized"
        except Blocked:
            return False                  # an older extension: it refreshes itself on the next connect

    async def restart_for_live(self) -> None:
        """You tapped Restart Chrome: it comes back (hidden, never in front of you) with the flags that keep pages drawing."""
        await asyncio.to_thread(self.restart_quiet)
        await self.wake()

    def hold(self, task: int, on: bool) -> None:
        """Take Over (on): the agent's browser steps wait while the page is yours. Done (off): it goes on."""
        (self.held.add if on else self.held.discard)(task)

    async def mobile(self, task: int, on: bool, w: int = 390, h: int = 760) -> None:
        """Taken over on a phone: the page shows its phone layout at the phone's size, so it fits and every tap lands
        where you put it. Done: back to the desktop layout the agent works in."""
        t = await self.tab(task, create=False)
        if t is None:
            return
        try:
            await self.call("mobile", tab=t, on=on, w=int(w), h=int(h), timeout=8)
        except Exception:
            pass

    async def wait_released(self, task: int, limit: float = 900) -> None:
        t0 = time.time()
        while task in self.held and time.time() - t0 < limit:
            await asyncio.sleep(1)
        self.held.discard(task)

    @staticmethod
    def restart_quiet() -> None:
        """Restart Chrome the way Yolkee starts it: no "debugging this browser" bar, pages that keep drawing out of
        sight, and hidden, so it never jumps in front of you (Chrome reopens your windows if it's set to continue
        where you left off; click Chrome in the Dock to see them)."""
        import subprocess
        subprocess.run(["osascript", "-e", 'tell application "Google Chrome" to quit'], timeout=20)
        for _ in range(30):                   # wait until it has really gone, or the new one just pokes the old
            if chrome_drawing_flags() is None:
                break
            time.sleep(0.5)
        open_chrome("--args", *CHROME_FLAGS, back=True)

    # ---- you, inside the app: the page shown live, your taps and typing go to it (Chrome stays in the back) ------
    YOU = -1                                     # the tab you sign in with (adding an insurer, a site): not an AI task
    KEYS = {"Enter": ("Enter", 13, "\r"), "Backspace": ("Backspace", 8, ""), "Tab": ("Tab", 9, ""), "Escape": ("Escape", 27, ""),
            "Delete": ("Delete", 46, ""), "ArrowLeft": ("ArrowLeft", 37, ""), "ArrowRight": ("ArrowRight", 39, ""),
            "ArrowUp": ("ArrowUp", 38, ""), "ArrowDown": ("ArrowDown", 40, "")}

    async def show(self, task: int, url: str = "") -> dict:
        """Open a page for you (or the task's page) in Chrome's assistant window, behind everything."""
        t = await self.tab(task)
        if url:
            from . import netguard
            if not re.match(r"^https?://", url):
                url = "https://" + url.lstrip("/")
            url = await asyncio.to_thread(netguard.check, url)
            await self.call("navigate", tab=t, url=url)
            await self._settle(t, 1.0)
        return {"ok": True, "url": await self._url(t)}

    async def _size(self, t: int) -> tuple[float, float]:
        try:
            m = await self.cdp(t, "Page.getLayoutMetrics", {})
        except Blocked as e:
            if not self._walled(e):
                raise
            v = ((await self.call("fbSize", tab=t, timeout=10)) or {}).get("value") or {}
            return float(v.get("w") or 1280), float(v.get("h") or 860)
        v = m.get("cssVisualViewport") or m.get("visualViewport") or {}
        return float(v.get("clientWidth") or 1280), float(v.get("clientHeight") or 860)

    async def you_tap(self, task: int, fx: float, fy: float) -> None:
        t = await self.tab(task, create=False)
        if t is None:
            raise Blocked("No page.")
        w, h = await self._size(t)
        await self._click_at(t, max(0.0, min(1.0, fx)) * w, max(0.0, min(1.0, fy)) * h)

    async def you_type(self, task: int, text: str = "", key: str = "") -> None:
        """What you type in the app goes into the field you tapped (your own typing: passwords included)."""
        t = await self.tab(task, create=False)
        if t is None:
            raise Blocked("No page.")
        try:
            await self._cdp_type(t, text, key)
        except Blocked as e:
            if not self._walled(e):
                raise
            await self.call("fbType", tab=t, text=text[:500], key=key if key in self.KEYS else "", timeout=10)

    async def _cdp_type(self, t: int, text: str, key: str) -> None:
        if text:
            await self.cdp(t, "Input.insertText", {"text": text[:500]})
        if key in self.KEYS:
            k, code, txt = self.KEYS[key]
            await self.cdp(t, "Input.dispatchKeyEvent", {"type": "keyDown", "key": k, "code": k, "windowsVirtualKeyCode": code, **({"text": txt} if txt else {})})
            await self.cdp(t, "Input.dispatchKeyEvent", {"type": "keyUp", "key": k, "code": k, "windowsVirtualKeyCode": code})

    async def you_scroll(self, task: int, dy: float, fx: float = 0.5, fy: float = 0.5, dx: float = 0) -> None:
        """Scroll where your pointer (or finger) is, as in Chrome: the page itself, or the map or list under it."""
        t = await self.tab(task, create=False)
        if t is None:
            raise Blocked("No page.")
        w, h = await self._size(t)
        d, e = max(-3000, min(3000, dy)), max(-3000, min(3000, dx))
        x, y = max(0.0, min(1.0, fx)) * w, max(0.0, min(1.0, fy)) * h
        try:
            await self.cdp(t, "Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": e, "deltaY": d})
        except Blocked as e:
            if not self._walled(e):
                raise
            await self.call("fbScroll", tab=t, dy=d, timeout=10)

    async def you_nav(self, task: int, where: str) -> None:
        """Back, Forward or Reload on your tab (you, from the app's Browser)."""
        t = await self.tab(task, create=False)
        if t is None:
            raise Blocked("No page.")
        js = {"back": "history.back()", "forward": "history.forward()", "reload": "location.reload()"}.get(where)
        if not js:
            raise Blocked("Unknown.")
        await self.cdp(t, "Runtime.evaluate", {"expression": js})

    async def you_view(self, task: int, phone: bool, height: int = 900) -> None:
        """Watching from the iPhone: the page lays itself out for a phone's width, so it's readable there (not a
        shrunken desktop page). From the Mac, its usual width again. Only Yolkee's own tab changes."""
        t = await self.tab(task, create=False)
        if t is None:
            return
        if phone:
            await self.cdp(t, "Emulation.setDeviceMetricsOverride",
                           {"width": 430, "height": max(500, min(1200, int(height))), "deviceScaleFactor": 2, "mobile": True})
        else:
            await self.cdp(t, "Emulation.clearDeviceMetricsOverride", {})

    async def you_close(self) -> None:
        t = self.tabs.pop(self.YOU, None)
        if t is not None:
            try:
                await self.call("close", tab=t, timeout=10)
            except Exception:
                pass

    # ---- sign-in codes texted / emailed to you: typed in by Yolkee, never shown to the AI ----------------------
    async def code_tabs(self) -> list[tuple[int, int, str]]:
        out = []
        for task, t in list(self.tabs.items()):
            try:
                if await self.eval(t, Browser.CODE_JS):
                    out.append((task, t, await self._url(t)))
            except Exception:
                pass
        return out

    async def enter_code(self, tab: int, code: str) -> dict:
        async with self.lock:
            if not await self.eval(tab, CODE_FOCUS_JS):
                return {"ok": False}
            try:
                await self.cdp(tab, "Input.insertText", {"text": re.sub(r"\s", "", code)})
            except Blocked as e:
                if not self._walled(e):
                    raise
                await self.call("fbType", tab=tab, text=re.sub(r"\s", "", code), key="", timeout=10)
            await self._enter(tab)
            await self._settle(tab)
            return {"ok": True}
