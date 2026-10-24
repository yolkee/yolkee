"""Yolkee's own web browser on your Mac, for tasks like ordering coffee or booking a table.

- It's a separate Chrome window with its own profile (~/Yolkee/browser). Your normal Chrome, its cookies and
  saved passwords are never touched.
- Sign-ins happen on your phone: you type (or pick from Apple Passwords) your username and password in Yolkee,
  and they go straight into the website's login form. The AI never sees them, and Yolkee doesn't store them;
  the website keeps you signed in inside Yolkee's browser, like any browser would.
- Buying: the AI can fill a cart, but clicking "Place order" / "Pay" is blocked until you approve the exact
  order on your phone.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from pathlib import Path

from . import switches, voice

PORTAL_OK = re.compile(r"^\s*(sign ?in|log ?in|sign on|log on|continue|next|verify|submit code|send code|confirm code|i'?m not a robot|done|ok|got it|close|dismiss|accept (all )?cookies|reject (all )?cookies|view|show|open|download|print|see|more|expand|search|filter|go)\b", re.I)
PORTAL_CHANGE = re.compile(r"\b(send|submit|reply|schedule|book|cancel|reschedule|pay|e-?sign|sign (?:and|&)|confirm|"
                           r"delete|remove|save|update|refill|renew|check.?in|agree|accept)\b", re.I)


def _portal(url: str) -> bool:
    try:
        from . import healthrecords
        return healthrecords.is_portal(url)
    except Exception:
        return False




def mac_chrome_ua() -> str:
    """The user agent of the installed Chrome on a Mac (version from the app itself)."""
    import plistlib
    ver = "141"
    try:
        with open(Path(CHROME).parents[1] / "Info.plist", "rb") as f:
            ver = str(plistlib.load(f).get("CFBundleShortVersionString", ver)).split(".")[0] or ver
    except (OSError, ValueError):
        pass
    return (f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{ver}.0.0.0 Safari/537.36")


log = logging.getLogger("yolkee.browser")

PROFILE = Path(os.environ.get("WORK_ROOT", str(Path.home() / "Yolkee"))).expanduser() / "browser"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# The button that actually commits the order (spends the one approval)…
PURCHASE = re.compile(r"place (your |my |the )?order|\bpay (now|\$|€|£|¥|\d)|\bpay\s*$|^\s*pay\b(?!\s+(with|in|by|using|later|over|via)\b)|complete (order|purchase|booking|payment)|"
                      r"submit (order|payment)|confirm (and pay|order|purchase|booking|reservation|payment)|order now|"
                      r"buy now|book now|reserve now|^\s*reserve\s*$|^\s*purchase\s*$|^\s*buy\s*$|(?<!un)subscribe\b|start (my |your )?(subscription|membership)|"
                      r"^\s*request (an? )?(uber\w*|lyft\w*|ride|pickup)\b|place (a |your )?bid|^\s*rent( now)?\s*$|^\s*upgrade( now)?\s*$|"
                      r"donate|apple ?pay|google ?pay|\u4e0b\u5355|\u7acb\u5373\u652f\u4ed8|\u786e\u8ba4\u652f\u4ed8|\u4ed8\u6b3e|\u8d2d\u4e70|\u63d0\u4ea4\u8ba2\u5355|\u786e\u8ba4\u8ba2\u5355|\u7acb\u5373\u9884\u8ba2", re.I)
APPLE_PAY_JS = r"""() => !!(document.querySelector('apple-pay-button,.apple-pay-button,[class*="apple-pay" i],[id*="apple-pay" i],[aria-label*="Apple Pay" i],[data-testid*="apple-pay" i]')
  || [...document.querySelectorAll('button,[role=button],a')].some(e => /apple\s?pay/i.test((e.innerText || '') + ' ' + (e.getAttribute('aria-label') || ''))))"""
# Checkout steps (continue to payment, review) don't commit anything and aren't gated; on a checkout page that shows a
# total, a plain "Submit"/"Confirm"/"Complete" is treated as the final button.
# buttons that send, post, delete or move money: Yolkee never presses them in a browser (email and texts go through
# send_email / send_message, which ask you first; you tap the rest yourself)
SENDS_OK = re.compile(r"\b(code|verification|verify|otp|one.?time|passcode|link to (sign|log)|sign.?in link|magic link|"
                      r"send (me|it to me))\b", re.I)                    # only ever excuses a send/request button
CART_OK = re.compile(r"^\s*((delete|remove)( this)?( item)? from (the |your )?(cart|bag|basket)|remove (coupon|promo( code)?|gift card))\s*$", re.I)
CART_URL = re.compile(r"/cart|/bag|basket|checkout|/gp/cart|/gp/buy", re.I)   # on a cart page, Delete/Remove is a cart line
NOT_CART = re.compile(r"\b(account|card|address|payment|all|everything|forever|permanently|passcode|password|verification|profile)\b", re.I)
SENDS = re.compile(r"^\s*(send|post|publish|tweet|reply( all)?|delete|remove|trash|move to (the )?trash|unsubscribe|transfer|wire|"
                   r"withdraw|move money|close (my |this )?account|deactivate|erase|yes,? (delete|remove|cancel)|"
                   r"cancel (my |your |the )?(order|subscription|membership|account|plan))\b|"
                   r"\b(send (now|money|message|email|payment)|delete (my )?(account|forever|permanently|all)|to send|"
                   r"transfer (funds|money)|confirm (transfer|deletion|payment|cancel\w*))\b", re.I)
# A text box where Enter sends (a chat, a comment, a post), not a search box: Yolkee types there but never presses Enter
CHATBOX = r"""(e) => { if (!e) return false;
  const t = ['aria-label', 'placeholder', 'name', 'id', 'data-testid', 'title'].map(a => e.getAttribute(a) || '').join(' ');
  if (e.type === 'search' || /^(searchbox|combobox)$/.test(e.getAttribute('role') || '') || e.closest('form[role=search],[role=search]')
      || /search|find|where|destination|zip|postal|city|address|location|query|\bq\b|keyword/i.test(t)) return false;
  return e.tagName === 'TEXTAREA' || !!e.isContentEditable || /message|reply|comment|write|post|tweet|chat|caption|status|compose/i.test(t); }"""
# "Yes" / "OK" / "Confirm" in a pop-up that asks about deleting or cancelling: the same as the delete button itself
CONFIRM_DIALOG = r"""(e) => { if (!e) return false; const d = e.closest('[role=dialog],[role=alertdialog],dialog,[aria-modal=true]');
  if (!d) return false; const lab = (e.getAttribute('aria-label') || e.innerText || e.value || '').trim();
  return /^(yes|ok|okay|confirm|continue|proceed|i understand|i'm sure|sure)\b/i.test(lab)
    && /\b(delete|remove|erase|permanently|unsubscribe|cancel (your |my |the |this )?(order|subscription|membership|account|plan|booking|reservation)|close (your |my )?account)\b/i.test((d.innerText || '').slice(0, 3000)); }"""
# Enter in a field submits its form: what would that form's own button do? (and is the field in a "Delete this?" pop-up)
FORM_RISK = r"""(e) => { if (!e) return null;
  const btns = e.form ? [...e.form.querySelectorAll('button, input[type=submit]')].filter(b => (b.type || 'submit') === 'submit') : [];
  const labels = btns.slice(0, 8).map(b => [(b.getAttribute('aria-label') || b.innerText || b.value || '').trim().slice(0, 80),
                                             b.getAttribute('title') || '', b.getAttribute('data-testid') || '']);
  const d = e.closest('[role=dialog],[role=alertdialog],dialog,[aria-modal=true]');
  const dialog = !!d && /\b(delete|remove|erase|permanently|unsubscribe|cancel (your |my |the |this )?(order|subscription|membership|account|plan|booking|reservation)|close (your |my )?account)\b/i.test((d.innerText || '').slice(0, 3000));
  return {labels, dialog}; }"""
FORM_ENTER = ("Enter here would submit a form that sends, deletes or moves money. Yolkee doesn't do that: tell the user "
              "to press the button themselves.")


def form_risky(info, url: str = "") -> bool:
    """From FORM_RISK's answer. No answer (the page couldn't be asked): risky, so Enter isn't pressed blind."""
    if not isinstance(info, dict):
        return True
    if info.get("dialog"):
        return True
    return any(sends_button(str(l[0]), [str(x) for x in l[1:]], url) for l in (info.get("labels") or []) if l)


DELETE_DIALOG = ("That confirms deleting or cancelling something. Yolkee doesn't press it: tell the user to tap it themselves.")


def sends_button(label: str, extra, url: str = "") -> bool:
    """A button that sends, posts, deletes or moves money, by its own words, its tooltip or its test id (each on its own).
    Asking for a code or a sign-in link is fine; so is removing a line from a cart."""
    from urllib.parse import urlparse
    parts = [" ".join(str(x).split()) for x in [label, *(extra if isinstance(extra, (list, tuple)) else [extra])] if x]
    path = urlparse(url or "").path
    for p in parts:
        if not SENDS.search(p[:80]) or CART_OK.search(p[:80]):
            continue
        if re.match(r"\s*(send|request|resend|email|text)\b", p, re.I) and SENDS_OK.search(p[:80]):
            continue                                    # "Send code", "Send me a link"
        if CART_URL.search(path) and re.match(r"\s*(delete|remove)\b", p, re.I) and not NOT_CART.search(p):
            continue                                    # Amazon's "Delete" next to a product in the cart
        return True
    return False


CHAT_ENTER = ("Enter here would send the message or post. Yolkee doesn't send for you in a browser: leave the text "
              "typed and tell the user to press send themselves (or use send_email / send_message, which ask first).")


def own_site(url: str) -> bool:
    """A page on this Mac or your own network (Yolkee itself, your router…): never read or pressed by Yolkee."""
    import ipaddress
    from urllib.parse import urlparse
    from . import netguard
    host = (urlparse(url or "").hostname or "").lower()
    if not host:
        return False
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".ts.net", ".lan", ".home")):
        return True
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return netguard._private(host)


COMMITISH = re.compile(r"^\s*(submit|confirm|complete|finish|pay|place|done)\b", re.I)
CHECKOUT_STEP = re.compile(r"\bpay|payment|purchase|checkout|check out|proceed|continue|confirm|submit|review|order|\u7ed3\u7b97|\u7ee7\u7eed|\u786e\u8ba4|\u63d0\u4ea4", re.I)
CHECKOUT_URL = re.compile(r"checkout|/cart|basket|/buy|payment|/pay|/order|purchase|/booking|/reserve|/gp/buy|spc", re.I)
PAY_HOSTS = ("stripe.com", "stripe.network", "braintreegateway.com", "braintree-api.com", "adyen.com", "adyenpayments.com",
             "paypal.com", "paypalobjects.com", "squareup.com", "squarecdn.com", "checkout.com", "klarna.com",
             "affirm.com", "afterpay.com", "authorize.net", "cybersource.com", "worldpay.com", "shopifycs.com",
             "shopify.com", "recurly.com", "chargebee.com", "spreedly.com", "cardinalcommerce.com", "globalpay.com")
# Sites where many people host their own pages under one domain: saved logins match only the exact host there.
MULTI_TENANT = ("sites.google.com", "googleusercontent.com", "github.io", "herokuapp.com", "vercel.app", "netlify.app",
                "pages.dev", "blogspot.com", "wordpress.com", "web.app", "firebaseapp.com", "glitch.me", "repl.co",
                "notion.site", "wixsite.com", "squarespace.com", "myshopify.com", "azurewebsites.net", "cloudfront.net",
                "amazonaws.com", "appspot.com", "carrd.co", "webflow.io", "framer.website", "substack.com")
TOTAL_JS = r"""() => {
  const txt = (document.body ? document.body.innerText : '').slice(0, 20000);
  const lines = txt.split('\n').map(s => s.trim()).filter(Boolean);
  const money = /([$€£¥]|USD|EUR|GBP)\s?([\d.,]+\d)|([\d.,]+\d)\s?(USD|EUR|GBP|€)/i;
  const lab = /^(order total|grand total|total( due| to pay| \(incl.*\))?|amount due|you pay|estimated total|total price|payment total|\u5408\u8ba1|\u603b\u8ba1|\u5b9e\u4ed8\u6b3e|\u5e94\u4ed8)\b/i;
  let best = null;
  for (let i = 0; i < lines.length; i++) {
    if (!lab.test(lines[i])) continue;
    const m = (lines[i].match(money) || (lines[i + 1] || '').match(money));
    if (m) best = (m[1] ? m[1] : '') + (m[2] || m[3]);          // the last labelled total on the page wins
  }
  return best;
}"""


def money_value(s) -> float | None:
    if not s:
        return None
    m = re.search(r"(\d[\d.,]*)", str(s))
    if not m:
        return None
    t = m.group(1)
    if re.search(r",\d{2}$", t) and "." not in t[-3:]:      # 1.234,56 (Europe)
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", "")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


def host_of(url: str) -> str:
    from urllib.parse import urlsplit
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def host_ok(page_host: str, login_host: str, login_site: str) -> bool:
    """May a saved login be typed on this host? The exact host where it was saved; otherwise the same site, but
    never on shared hosting domains where anyone can make a page."""
    from .logins import site_of
    if not page_host:
        return False
    if login_host and page_host == login_host:
        return True
    if any(page_host == m or page_host.endswith("." + m) for m in MULTI_TENANT):
        return False
    return bool(login_site) and site_of("https://" + page_host) == login_site

READ_JS = r"""() => {
  document.querySelectorAll('[data-yolkee-ref]').forEach(e => e.removeAttribute('data-yolkee-ref'));
  const q = 'a,button,input,select,textarea,summary,[role=button],[role=link],[role=tab],[role=menuitem],[role=option],[role=checkbox],[role=radio],[onclick],[contenteditable=true]';
  const out = []; let n = 0;
  for (const e of document.querySelectorAll(q)) {
    const r = e.getBoundingClientRect(), st = getComputedStyle(e);
    if (r.width < 2 || r.height < 2 || st.visibility === 'hidden' || st.display === 'none') continue;
    if (r.bottom < -50 || r.top > innerHeight * 2.5) continue;
    n++; e.setAttribute('data-yolkee-ref', String(n));
    const ac = (e.getAttribute('autocomplete') || '') + ' ' + (e.getAttribute('name') || '') + ' ' + (e.id || '');
    const secretish = e.type === 'password' || /cc-|card|cvv|cvc|one-time-code|otp|security.?code/i.test(ac);
    const isField = e.tagName === 'INPUT' || e.tagName === 'TEXTAREA';
    // Never hand the AI what's typed into fields: only buttons/links show their text, fields show their label.
    const editable = isField || e.isContentEditable;
    const label = (e.getAttribute('aria-label') || (editable ? '' : e.innerText) || e.placeholder ||
                   (isField ? '' : (e.value || '')) || e.getAttribute('name') || e.title || e.getAttribute('alt') || '')
                  .trim().replace(/\s+/g, ' ').slice(0, 90);
    const filled = isField && !!e.value;
    out.push({ref: n, tag: e.tagName.toLowerCase(), kind: e.type || e.getAttribute('role') || '', label,
              password: e.type === 'password', secret: secretish, filled, checked: !!e.checked});
    if (n >= 160) break;
  }
  let text = (document.body ? document.body.innerText : '').replace(/\n{3,}/g, '\n\n');
  const luhn = s => { const d = s.replace(/\D/g, ''); let sum = 0, alt = false;
    for (let i = d.length - 1; i >= 0; i--) { let n = +d[i]; if (alt) { n *= 2; if (n > 9) n -= 9; } sum += n; alt = !alt; }
    return d.length >= 13 && d.length <= 19 && sum % 10 === 0; };
  text = text.replace(/\b(?:\d[ -]?){13,19}\b/g, m => luhn(m) ? '[card number]' : m).slice(0, 6000);
  return {url: location.href, title: document.title, elements: out, text};
}"""

# The whole page for your own Simple view on the iPhone (not just what's on screen); field values stay hidden here too.
READER_JS = READ_JS.replace("if (r.bottom < -50 || r.top > innerHeight * 2.5) continue;", "").replace("if (n >= 160) break;", "if (n >= 320) break;").replace(".slice(0, 6000)", ".slice(0, 14000)")

USER_SEL = ("input[autocomplete=username]:visible, input[type=email]:visible, input[name*=user i]:visible, "
            "input[name*=email i]:visible, input[id*=user i]:visible, input[id*=email i]:visible, "
            "input[type=tel]:visible, input[type=text]:visible")
PASS_SEL = "input[type=password]:visible"
CARD_FIELDS = {   # where the iPhone's card values go; checked in every frame (payment forms often live in iframes)
    "number": "input[autocomplete=cc-number], input[name*=cardnumber i], input[name*=card_number i], input[id*=cardnumber i], input[id*=card-number i], input[name=number], input[data-elements-stable-field-name=cardNumber]",
    "exp": "input[autocomplete=cc-exp], input[name*=exp i], input[id*=exp i], input[placeholder*=MM i]",
    "exp_month": "select[autocomplete=cc-exp-month], input[autocomplete=cc-exp-month], select[name*=month i]",
    "exp_year": "select[autocomplete=cc-exp-year], input[autocomplete=cc-exp-year], select[name*=year i]",
    "cvc": "input[autocomplete=cc-csc], input[name*=cvc i], input[name*=cvv i], input[id*=cvc i], input[id*=cvv i], input[name*=security i]",
    "name": "input[autocomplete=cc-name], input[name*=cardholder i], input[name*=nameoncard i], input[id*=cardholder i]",
}
CARDISH = re.compile(r"cc-|card|cvv|cvc|security.?code|expir", re.I)


SUBMIT_NAMES = re.compile(r"^\s*(sign in|log in|login|continue|next|submit|verify|\u767b\u5f55|\u7ee7\u7eed|\u4e0b\u4e00\u6b65|\u786e\u8ba4)\s*$", re.I)
KEEP_ME = re.compile(r"keep me signed in|remember me|stay signed in|\u4fdd\u6301\u767b\u5f55|\u8bb0\u4f4f\u6211", re.I)
CODE_SEL = ("input[autocomplete=one-time-code]:visible, input[name*=code i]:visible, input[id*=code i]:visible, "
            "input[inputmode=numeric]:visible, input[name*=pin i]:visible, input[id*=pin i]:visible, input[type=tel]:visible")


def _luhn(d: str) -> bool:
    s, alt = 0, False
    for ch in reversed(d):
        n = int(ch)
        if alt:
            n = n * 2 - 9 if n > 4 else n * 2
        s += n
        alt = not alt
    return s % 10 == 0


def quiet_profile() -> None:
    """Turn off Chrome's own password and sign-in pop-ups in Yolkee's profile: they sit on top of the page where
    nothing can click them (Yolkee does the signing in itself)."""
    import json
    pref = PROFILE / "Default" / "Preferences"
    pref.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(pref.read_text())
    except (OSError, ValueError):
        data = {}
    data["credentials_enable_service"] = False
    data["credentials_enable_autosignin"] = False
    data.setdefault("profile", {})["password_manager_enabled"] = False
    data["profile"]["password_manager_leak_detection"] = False
    data.setdefault("autofill", {}).update({"profile_enabled": False, "credit_card_enabled": False})
    data.setdefault("browser", {})["check_default_browser"] = False
    # PDFs (lab results, visit summaries) download instead of opening in Chrome's viewer, which nothing can read;
    # a download from a health account becomes a health record, and Yolkee reads its text
    data.setdefault("plugins", {})["always_open_pdf_externally"] = True
    data.setdefault("download", {}).update({"prompt_for_download": False})
    if not switches.get("browser_window"):          # Chrome reopens where it was last: keep it off your screen
        data["browser"]["window_placement"] = {"left": -32000, "top": -32000, "right": -30720, "bottom": -31100,
                                               "maximized": False, "work_area_left": 0, "work_area_top": 0}
    pref.write_text(json.dumps(data))


def clean_reader(raw) -> dict:
    """What a page's own script handed back, rebuilt with only the fields and types the Simple view uses. The page
    can rewrite the objects READER_JS builds before they're returned, so a "ref" could be HTML; here it's a number."""
    raw = raw if isinstance(raw, dict) else {}

    def el(e):
        try:
            ref = int(e.get("ref"))
        except (TypeError, ValueError, AttributeError):
            return None
        return {"ref": ref, "tag": str(e.get("tag", ""))[:16], "kind": str(e.get("kind", ""))[:24],
                "label": str(e.get("label", ""))[:200], "type": str(e.get("type", ""))[:24],
                "password": bool(e.get("password")), "secret": bool(e.get("secret")), "filled": bool(e.get("filled")),
                "checked": bool(e.get("checked")),
                **({"options": [str(o)[:120] for o in e["options"][:60]]} if isinstance(e.get("options"), list) else {})}
    elements = [x for x in (el(e) for e in (raw.get("elements") or [])[:400] if isinstance(e, dict)) if x]
    out = {k: str(raw.get(k, ""))[:200_000 if k == "text" else 2000] for k in ("title", "url", "text") if k in raw}
    return {**out, "elements": elements}


class BrowserOff(RuntimeError):
    pass


class Blocked(RuntimeError):
    pass


def installed() -> bool:
    voice._ensure_path()                       # add-ons live next to the voice add-on
    try:
        import playwright  # noqa: F401
        return True
    except Exception:
        return False


class Browser:
    def __init__(self, db):
        self.db = db
        self.pw = None
        self.ctx = None
        self.page = None
        self.sound = True                 # videos play out loud on the Mac (muted while you watch on the iPhone)
        self.released: set = set()       # tasks whose tab you took back: they may not touch the browser again
        self.ai_tab: dict = {}            # page id → task id working in that tab (shown in orange on your phone)
        self.given: set = set()           # tabs you handed to a task yourself (from Browser): shared, stay open
        self.user_page = None             # the tab you're browsing in; its tabs never take it over
        self.lock = asyncio.Lock()
        self.capture_site = ""        # set only while you're adding a website from your phone
        self.captured: dict = {}
        self.capture_url = ""
        self._frame, self._seq, self._fev = b"", 0, asyncio.Event()     # the live picture (Chrome's screencast)
        self._cast_page, self._cast_cdp = None, None

    # ---- remembering a login you type yourself (like a browser's password manager) ----------------
    # Chrome's own "Sign in as…" account picker and passkey prompts open on top of the page, where nothing can
    # answer them, so the sign-in stalls (and they'd pop up on your Mac). Sites ask for them through the browser's
    # credentials API; here it politely says "none", and every site falls back to its normal email-and-password form.
    NO_PICKER_JS = r"""(() => { try {
      const none = () => Promise.resolve(null), no = () => Promise.reject(new DOMException("Not allowed", "NotAllowedError"));
      // a passkey request: tell Yolkee (so it can offer Touch ID in a real window on your Mac), then fall back
      const ask = o => { try { if (o && o.publicKey && window.__yolkeePasskey) window.__yolkeePasskey(location.href); } catch (e) {} };
      const fake = { get: o => (ask(o), (o && (o.publicKey || o.identity || o.otp)) ? no() : none()), store: c => Promise.resolve(c),
                     create: o => (ask(o), no()), preventSilentAccess: () => Promise.resolve() };
      Object.defineProperty(Navigator.prototype, "credentials", { get: () => fake, configurable: true });
      if (window.PublicKeyCredential) {
        PublicKeyCredential.isConditionalMediationAvailable = () => Promise.resolve(false);
        PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable = () => Promise.resolve(false);
      }
    } catch (e) {} })();"""

    # Videos play with sound out of the Mac's speakers while you watch on the Mac; on the iPhone (or when you turn it
    # off) every video and audio on the page is muted, so nothing blares from a Mac you're not sitting at.
    SOUND_JS = r"""(() => { if (window.__yolkeeSnd) return; window.__yolkeeSnd = 1;
      const apply = async e => { try { const on = await window.__yolkeeSound(); const m = e && e.target;
        if (m && (m.tagName === 'VIDEO' || m.tagName === 'AUDIO')) m.muted = !on; } catch (x) {} };
      document.addEventListener('play', apply, true); document.addEventListener('playing', apply, true);
    })();"""

    CAPTURE_JS = r"""(() => { if (window.__yolkeeCap) return; window.__yolkeeCap = 1;
      const vis = e => e && e.offsetParent !== null;
      const lbl = e => ((e.getAttribute('autocomplete') || '') + ' ' + (e.name || '') + ' ' + (e.id || '') + ' ' + (e.placeholder || '') + ' ' + (e.getAttribute('aria-label') || '')).toLowerCase();
      const notUser = e => /one-time|otp|code|pin|search|query|zip|postal|coupon|promo|captcha|amount|qty|quantity/.test(lbl(e)) || e.type === 'number';
      function pickUser(scope) {
        const tiers = ['input[autocomplete~=username]', 'input[autocomplete~=email]', 'input[type=email]',
                       'input[name*=user i],input[id*=user i],input[name*=email i],input[id*=email i],input[name*=login i],input[id*=login i],input[name*=account i]',
                       'input[type=tel],input[type=text],input:not([type])'];
        for (const t of tiers) {
          const u = [...scope.querySelectorAll(t)].find(i => i.value && vis(i) && !notUser(i) && i.type !== 'password');
          if (u) return u.value;
        }
        return '';
      }
      function grab() {
        try {
          const pws = [...document.querySelectorAll('input[type=password]')].filter(i => i.value);
          const cur = pws.find(i => /current-password/.test(i.getAttribute('autocomplete') || ''))
                   || pws.find(i => !/new-password/.test(i.getAttribute('autocomplete') || '')) || (pws.length === 1 ? pws[0] : null);
          const scope = (cur && cur.form) || document;
          const u = pickUser(scope);
          if (cur || u) window.__yolkeeLogin({u, p: cur ? cur.value : '', change: pws.length > 1});
        } catch (e) {}
      }
      document.addEventListener('submit', grab, true);
      document.addEventListener('click', e => { if (e.target.closest && e.target.closest('button,input[type=submit],input[type=button],[role=button],a,[jsname],[data-action]')) grab(); }, true);
      document.addEventListener('keydown', e => { if (e.key === 'Enter') grab(); }, true);
      document.addEventListener('change', e => { if (e.target && e.target.type === 'password') grab(); }, true);
      addEventListener('pagehide', grab, true);
    })();"""

    CAPTURE_TTL = 240          # an unsaved capture is forgotten after 4 minutes

    async def _on_login(self, source, data) -> None:
        """What you type into a sign-in form on your own tabs, remembered in memory until the site lets you in (then
        it goes to the Keychain) or for a few minutes. Never logged, never shown to the AI. Yolkee's own tabs don't
        count, unless it's waiting for you to sign in there."""
        if not isinstance(data, dict):
            return
        from . import logins
        page = source.get("page") if isinstance(source, dict) else None
        task = self.ai_tab.get(id(page), 0) if page is not None else 0
        if task and not self.waiting(task):
            return
        url = getattr(page, "url", "") or ""
        site, host, now = logins.site_of(url), host_of(url), time.time()
        u, p = str(data.get("u") or "")[:300], str(data.get("p") or "")[:300]
        if u and "@" not in u and not p and len(u) > 80:
            return
        cap = self.captured
        if cap and (now - cap.get("ts", 0) > self.CAPTURE_TTL or (site and cap.get("site") and site != cap["site"] and (p or not cap.get("p")))):
            cap = {}                                           # stale, or a different site: start over
        if p:
            cap = {"u": u or cap.get("u", ""), "p": p, "site": site, "host": host, "url": url.split("#")[0].split("?")[0],
                   "ts": now, "change": bool(data.get("change"))}
        elif u:
            if not cap:
                cap = {"u": u, "site": site, "host": host, "ts": now}
            elif not cap.get("p"):                             # still before the password: the username can change
                cap.update(u=u, ts=now)
            # after the password (a code page, a later form) the username stays as it was
        self.captured = cap
        self.capture_site = cap.get("site", "")

    @staticmethod
    def waiting(task: int) -> bool:      # set by the app: is this task waiting for you (sign in, an OK)?
        return False

    def arm(self, site: str) -> None:      # capture is always on for your own typing now; kept for old callers
        return None

    def take(self) -> dict:
        cap, self.captured, self.capture_site = self.captured, {}, ""
        return cap

    # ---- life cycle -----------------------------------------------------------------------------
    _force_window = False
    _passkey_mode = False      # a real Chrome window on your Mac, so macOS can show its passkey sheet (Touch ID)
    _pk_launched = False
    passkey_wanted: tuple = ("", 0.0)

    def _on_passkey(self, source, url) -> None:
        if not self._passkey_mode:
            self.passkey_wanted = (str(url or "")[:500], time.time())

    async def passkey_window(self, on: bool) -> dict:
        """Open this page in a real Chrome window on your Mac where passkeys work (you confirm with Touch ID; the
        passkey itself never leaves macOS), or go back to the windowless browser. You stay signed in either way:
        both use the same Yolkee browser profile."""
        url = ""
        try:
            if self.page and not self.page.is_closed():
                url = self.page.url
        except Exception:
            pass
        async with self.lock:
            self._passkey_mode = bool(on)
            self.passkey_wanted = ("", 0.0)
            page = await self.ensure()
            if url and url.startswith("http"):
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                except Exception:
                    pass
            if on:
                try:
                    await page.bring_to_front()
                except Exception:
                    pass
        return {"ok": True, "window": self._passkey_mode}

    def window_site(self, url: str) -> bool:
        """Sites that turn away a browser without a window (Cloudflare's bot wall): they get a real, small window."""
        from . import healthrecords
        host = healthrecords.brand_domain(url or "")
        return bool(host) and host in (switches.get("window_sites") or [])

    async def ensure(self):
        if not switches.get("browser"):
            raise BrowserOff("The web browser is off.")
        want_window = bool(switches.get("browser_window")) or self._force_window or self._passkey_mode
        if self.ctx and (self._headless == want_window or self._pk_launched != self._passkey_mode):   # switching: restart
            try:
                await self.ctx.close()
            except Exception:
                pass
            self.ctx, self.page = None, None
            self.__dict__.pop("_ua_set", None)
            self._cast_page = None
        if self.page and not self.page.is_closed():
            return self.page
        if not installed():
            raise BrowserOff("The web browser isn't installed yet.")
        from playwright.async_api import async_playwright
        if not self.pw:
            self.pw = await async_playwright().start()
        if not self.ctx:
            PROFILE.mkdir(parents=True, exist_ok=True)
            quiet_profile()
            # Your real Chrome, run without a window (Chrome's new headless mode is the full browser, it just doesn't
            # draw on your screen). You see and use it inside Yolkee: Accounts → web, and the Live view in chats.
            # macOS pulls windows moved off screen back into view, and hidden windows stop drawing (Live goes blank),
            # so no window at all is the only way that works. browser_window=True shows a normal window (debugging).
            show = want_window
            self._headless = not show
            args = ["--no-first-run", "--no-default-browser-check", "--disable-save-password-bubble",
                    "--disable-blink-features=AutomationControlled",
                    "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                    "--disable-background-timer-throttling",
                    "--disable-features=FedCm,PasswordManagerOnboarding,PasswordLeakDetection,"
                    "AutofillServerCommunication,CredentialManagementAPI"]
            self._pk_launched = self._passkey_mode
            if self._passkey_mode:                            # in front of you, so the Touch ID sheet can show
                args += ["--window-position=160,90", "--window-size=980,780"]
            elif show and not switches.get("browser_window"):   # a site that needs a window: keep it small, out of the way
                args += ["--window-position=0,10000", "--window-size=520,380"]
            if self._passkey_mode:                            # let the site reach macOS passkeys for real
                args = [a.replace("CredentialManagementAPI", "").replace(",,", ",").rstrip(",") for a in args]
            if not show:
                args += [f"--user-agent={mac_chrome_ua()}"]       # also for workers and the very first request
            kw = dict(user_data_dir=str(PROFILE), headless=not show, viewport={"width": 1280, "height": 860}, accept_downloads=True,
                      ignore_default_args=["--enable-automation", "--mute-audio"], args=args)          # no "controlled by software" bar
            if os.path.exists(CHROME):
                kw["channel"] = "chrome"           # your installed Chrome, with Yolkee's own separate profile
            if not show:                           # look like the same Chrome with a window ("HeadlessChrome" otherwise)
                kw["user_agent"] = mac_chrome_ua()
            self.ctx = await self.pw.chromium.launch_persistent_context(**kw)
            try:
                (PROFILE.parent / "browser-ua.txt").unlink()      # left over from the headless version
            except OSError:
                pass
            self.ctx.on("close", lambda *_: setattr(self, "ctx", None))
            self.ctx.on("page", self._on_new_page)
            await self.ctx.route("**/*", self._guard)
            try:
                await self.ctx.expose_binding("__yolkeeLogin", self._on_login)
                await self.ctx.add_init_script(self.CAPTURE_JS)
            except Exception:
                pass
            try:
                await self.ctx.expose_binding("__yolkeeSound", lambda *_: self.sound)
                await self.ctx.add_init_script(self.SOUND_JS)
            except Exception:
                pass
            try:
                await self.ctx.expose_binding("__yolkeePasskey", self._on_passkey)
            except Exception:
                pass
            if not self._passkey_mode:             # in the passkey window the site talks to macOS for real
                try:
                    await self.ctx.add_init_script(self.NO_PICKER_JS)
                except Exception:
                    pass
        self.page = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
        await self._same_chrome(self.page)
        self._watch_downloads(self.page)
        return self.page

    # ---- files a site hands over (a lab result PDF, a visit summary) ------------------------------------------
    @property
    def downloads(self) -> list:
        return self.__dict__.setdefault("_downloads", [])

    def _watch_downloads(self, pg) -> None:
        seen = self.__dict__.setdefault("_dl_watch", set())
        if pg in seen:
            return
        seen.add(pg)
        pg.on("download", lambda d: asyncio.get_running_loop().create_task(self._on_download(pg, d)))

    async def _on_download(self, pg, d) -> None:
        """A file the page downloaded. From a health account it goes straight into your health records (on the Mac);
        anything else is dropped (Yolkee's browser doesn't collect files)."""
        from . import healthrecords
        name = d.suggested_filename or "document.pdf"
        try:
            path = await d.path()
            data = Path(path).read_bytes() if path else b""
        except Exception as e:
            self.downloads.append({"name": name, "error": str(e)[:80]})
            return
        where = ""
        try:
            where = pg.url
        except Exception:
            pass
        if not (_portal(where) or _portal(d.url)):
            self.downloads.append({"name": name, "kept": False})
            return
        portal = next((p["name"] for p in healthrecords.portals() if _portal(where or d.url)), "portal")
        try:
            rec = await asyncio.to_thread(healthrecords.add_file, name, data, portal)
            self.downloads.append({"name": name, "kept": True, "record": rec["id"], "title": rec["title"]})
        except Exception as e:
            self.downloads.append({"name": name, "error": str(e)[:80]})
        finally:
            try:
                await d.delete()
            except Exception:
                pass

    async def fetch_link(self, ref: int) -> tuple[str, bytes, str]:
        """Fetch what a link points to with your signed-in session (a PDF, an image, a page), without opening it."""
        async with self.lock:
            page = await self.ensure()
            el = page.locator(f'[data-yolkee-ref="{int(ref)}"]').first
            if not await el.count():
                raise Blocked("That link is gone. Call browser_read again to get fresh numbers.")
            href = await el.get_attribute("href") or ""
            if not href or href.startswith(("javascript:", "#")):
                raise Blocked("That isn't a link to a file. Click it instead (downloads are saved automatically).")
            from urllib.parse import urljoin
            url = urljoin(page.url, href)
            r = await self.ctx.request.get(url, timeout=30000)
            if not r.ok:
                raise Blocked(f"The site said {r.status}.")
            body = await r.body()
            name = url.split("?")[0].rstrip("/").split("/")[-1] or "document"
            return name, body[:25 * 1024 * 1024], (r.headers.get("content-type") or "").split(";")[0]

    async def page_text(self) -> tuple[str, str]:
        """All the readable text on the current page (and its frames), for keeping a portal page as a record."""
        async with self.lock:
            page = await self.ensure()
            parts = []
            for fr in page.frames[:8]:
                try:
                    t = await fr.evaluate("() => document.body ? document.body.innerText : ''")
                    if t and t.strip():
                        parts.append(t.strip())
                except Exception:
                    continue
            return await page.title(), "\n\n".join(parts)[:40000]

    async def _same_chrome(self, pg) -> None:
        """Without a window Chrome still names itself "HeadlessChrome" in its brand list: say what it really is."""
        if not self._headless or pg in self._ua_done:
            return
        self._ua_done.add(pg)
        ua = mac_chrome_ua()
        ver = ua.split("Chrome/")[1].split(".")[0]
        try:
            cdp = await self.ctx.new_cdp_session(pg)
            await cdp.send("Emulation.setUserAgentOverride", {
                "userAgent": ua, "platform": "MacIntel", "acceptLanguage": "en-US,en",
                "userAgentMetadata": {"brands": [{"brand": "Google Chrome", "version": ver}, {"brand": "Chromium", "version": ver},
                                                 {"brand": "Not.A/Brand", "version": "99"}],
                                      "fullVersion": f"{ver}.0.0.0", "platform": "macOS", "platformVersion": "14.0.0",
                                      "architecture": "arm", "model": "", "mobile": False}})
            self._cdps.append(cdp)        # the override lasts as long as this session
        except Exception as e:
            log.info("browser ua: %s", e)

    async def _offscreen(self, pg=None) -> None:
        """Keep Yolkee's browser windows off your Mac's screen (you see them inside Yolkee instead), including
        pop-ups a site opens, like "Sign in with Google"."""
        if switches.get("browser_window"):
            return
        try:
            pg = pg or (self.ctx.pages[0] if self.ctx.pages else None)
            if not pg:
                return
            cdp = await self.ctx.new_cdp_session(pg)
            win = await cdp.send("Browser.getWindowForTarget")
            await cdp.send("Browser.setWindowBounds", {"windowId": win["windowId"], "bounds": {"windowState": "normal"}})
            await cdp.send("Browser.setWindowBounds", {"windowId": win["windowId"],
                                                       "bounds": {"left": -32000, "top": -32000, "width": 1280, "height": 900}})
            await cdp.detach()
        except Exception as e:
            log.info("browser offscreen: %s", e)

    def _on_new_page(self, p) -> None:
        """A sign-in popup (Google, Apple, a bank's window): follow it, and come back when it closes."""
        async def follow():
            await self._same_chrome(p)
            self._watch_downloads(p)
            try:
                if self.page and not self.page.is_closed():
                    prev = self.page
                    self.page = p
                    p.on("close", lambda *_: setattr(self, "page", prev if not prev.is_closed() else None))
            except Exception:
                pass
        try:
            asyncio.get_running_loop().create_task(follow())
        except RuntimeError:
            pass

    _headless = True

    @property
    def _ua_done(self) -> set:
        return self.__dict__.setdefault("_ua_set", set())

    @property
    def _cdps(self) -> list:
        return self.__dict__.setdefault("_cdp_list", [])

    async def _guard(self, route):
        """Every page load and request from Yolkee's browser: never your own network or another Tailscale device."""
        from . import netguard
        req = route.request
        try:
            if req.url.startswith(("http://", "https://")):
                await asyncio.to_thread(netguard.check, req.url, req.resource_type == "document", True)
            await route.continue_()
        except netguard.Blocked:
            await route.abort("blockedbyclient")
        except Exception:
            try:
                await route.continue_()
            except Exception:
                pass

    async def close(self):
        try:
            if self.ctx:
                await self.ctx.close()
            if self.pw:
                await self.pw.stop()
        finally:
            self.ctx = self.pw = self.page = None

    async def _settle(self, page):
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=8000)
            await page.wait_for_load_state("networkidle", timeout=4000)
        except Exception:
            pass

    # ---- what the AI can do -----------------------------------------------------------------------
    async def open(self, url: str) -> dict:
        from . import netguard
        if not re.match(r"^https?://", url):
            url = "https://" + url.lstrip("/")
        try:
            url = await asyncio.to_thread(netguard.check, url)
        except netguard.Blocked as e:
            raise Blocked(str(e))
        async with self.lock:
            self._force_window = self.window_site(url)
            page = await self.ensure()
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await self._settle(page)
            return await self._read(page)

    PRODUCTS_JS = r"""() => {
      const priceRe=/\$\s?\d[\d,]*(?:\.\d{2})?/, seen=new Set(), out=[];
      const nodes=[...document.querySelectorAll('span,div,b')].filter(e=>e.childElementCount===0&&priceRe.test(e.textContent)&&e.textContent.trim().length<26);
      for(const pn of nodes){
        let c=pn, box=null;
        for(let i=0;i<10&&c;i++){c=c.parentElement;if(!c)break;const r=c.getBoundingClientRect();
          if(c.querySelector('img')&&r.width>110&&r.height>140&&c.innerText.length<700){box=c;break;}}
        if(!box)continue;
        const lines=box.innerText.split('\n').map(s=>s.trim()).filter(Boolean);
        const h=box.querySelector('h3,h4,[role=heading]');
        const title=((h&&h.innerText)||lines.filter(l=>!priceRe.test(l)&&l.length>12).sort((a,b)=>b.length-a.length)[0]||'').trim();
        if(!title||seen.has(title))continue;
        const price=(pn.textContent.match(priceRe)||[''])[0], pi=lines.findIndex(l=>l.includes(price));
        let store='';for(const l of lines.slice(pi+1,pi+4)){if(!priceRe.test(l)&&l.length<40&&!/rating|review|shipping|delivery|free|\d\.\d|%|off/i.test(l)){store=l;break;}}
        const img=[...box.querySelectorAll('img')].map(i=>i.currentSrc||i.src).find(s=>s&&(s.startsWith('https')||s.startsWith('data:image'))&&!/favicon|gstatic.com\/favicon/.test(s))||'';
        const a=box.querySelector('a[href]'), rt=(box.innerText.match(/(\d\.\d)\s*(?:\(|out of|stars?|\u2605)/)||[])[1]||'';
        seen.add(title);
        out.push({title:title.slice(0,140),price,store:store.replace(/^(from|at|by)\s+/i,'').slice(0,40),image:img.length<250000?img:'',url:a?a.href:'',rating:rt,sponsored:/sponsored/i.test(box.innerText)});
        if(out.length>=6)break;}
      return out;}"""

    async def products(self) -> list:
        """What a shopping results page shows (Google Shopping): up to 6 products with price and store."""
        async with self.lock:
            page = await self.ensure()
            for attempt in range(3):
                try:
                    got = await self._eval(page, self.PRODUCTS_JS)
                except Exception:
                    got = []
                if got and len(got) >= 3:
                    return got
                await asyncio.sleep(1.2)
            return got or []

    async def _pick(self, task: int = 0):
        """The tab a task works in (never whichever tab you happen to be looking at), or the current one."""
        page = await self.ensure()
        if task:
            mine = next((p for p in self._pages() if self.ai_tab.get(id(p)) == task and not p.is_closed()), None)
            if mine:
                return mine
        return page

    # ---- one-tap sign-in with Google or Apple (no password at all); only ever clicked after you tap it ----
    SSO = (("google", re.compile(r"^\s*(continue|sign in|log in|login|sign up)\s+(with|using)\s+google\s*$", re.I)),
           ("apple", re.compile(r"^\s*(continue|sign in|log in|login|sign up)\s+(with|using)\s+apple\s*$", re.I)))

    async def sso_options(self, task: int = 0) -> list[dict]:
        """What the page offers: Google's own 'Continue as …' prompt, and 'Continue with Google / Apple' buttons."""
        page = await self._pick(task)
        out = []
        for fr in page.frames:
            if "accounts.google.com" in (fr.url or ""):
                try:
                    t = await fr.get_by_text(re.compile(r"^\s*Continue as\b", re.I)).first.inner_text(timeout=800)
                    out.append({"kind": "google", "label": " ".join(t.split())[:60], "onetap": True})
                    break
                except Exception:
                    pass
        for kind, pat in self.SSO:
            if any(o["kind"] == kind for o in out):
                continue
            for role in ("button", "link"):
                try:
                    loc = page.get_by_role(role, name=pat)
                    if await loc.count():
                        out.append({"kind": kind, "label": f"Continue with {kind.capitalize()}", "onetap": False})
                        break
                except Exception:
                    pass
        return out

    async def sso_click(self, kind: str, task: int = 0) -> dict:
        """You tapped 'Continue with Google/Apple' in the app: click it on the page, and follow where it goes."""
        page = await self._pick(task)
        before = page.url
        try:
            if kind == "google":
                for fr in page.frames:
                    if "accounts.google.com" in (fr.url or ""):
                        b = fr.get_by_text(re.compile(r"^\s*Continue as\b", re.I)).first
                        if await b.count():
                            await b.click(timeout=5000)
                            break
                else:
                    raise LookupError
            else:
                raise LookupError
        except Exception:
            pat = dict(self.SSO).get(kind)
            if not pat:
                return {"ok": False, "message": "That sign-in isn't on this page."}
            for role in ("button", "link"):
                loc = page.get_by_role(role, name=pat)
                if await loc.count():
                    await loc.first.click(timeout=5000)
                    break
            else:
                return {"ok": False, "message": f"I can't find Continue with {kind.capitalize()} on the page anymore."}
        await asyncio.sleep(2.5)
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            pass
        moved = page.url != before
        return {"ok": True, "moved": moved,
                "message": "" if moved else f"If {kind.capitalize()} asks which account, pick it on the page."}

    async def read(self, task: int = 0) -> dict:
        async with self.lock:
            return await self._read(await self._pick(task))

    async def _isolated(self, page, js: str):
        """Run our reading script in its own isolated world (shares the page, not its scripts), for sites that
        switch off eval in the page, like some banks."""
        cdp = await self.ctx.new_cdp_session(page)
        try:
            tree = await cdp.send("Page.getFrameTree")
            world = await cdp.send("Page.createIsolatedWorld", {"frameId": tree["frameTree"]["frame"]["id"],
                                                                 "worldName": "yolkee"})
            r = await cdp.send("Runtime.evaluate", {"expression": f"({js})()", "contextId": world["executionContextId"],
                                                    "returnByValue": True, "awaitPromise": True})
            if "exceptionDetails" in r:
                raise RuntimeError(str(r["exceptionDetails"].get("text", "script error")))
            return r["result"]["value"]
        finally:
            try:
                await cdp.detach()
            except Exception:
                pass

    async def _eval(self, page, js: str):
        try:
            return await page.evaluate(js)
        except Exception as e:
            if "eval" not in str(e).lower() and "unsafe-eval" not in str(e).lower():
                raise
            return await self._isolated(page, js)

    async def _read(self, page) -> dict:
        self._hop(page.url)
        info = await self._eval(page, READ_JS)
        info["login_form"] = any(e["password"] for e in info["elements"])
        return info

    def purchase_approval(self, task_id: int, url: str = ""):
        """The approved, unspent purchase for this task on this site (15 minutes), or None. One approval = one order."""
        if not task_id:
            return None
        import json as _j
        from .logins import site_of
        now = time.time()
        for a in self.db.approvals_for_task(task_id):
            if a["kind"] == "purchase" and a["status"] in ("approved", "used") and now - (a["decided_at"] or 0) < 900:
                p = _j.loads(a["payload"])
                if p.get("spent") or not p.get("url"):
                    continue
                if url and site_of(p["url"]) != site_of(url):
                    continue
                return {"id": a["id"], **p}
        return None

    def purchase_allowed(self, task_id: int, url: str = "") -> bool:
        return self.purchase_approval(task_id, url) is not None

    def spend_purchase(self, task_id: int, url: str, aid: int | None = None) -> None:
        import json as _j
        ap = self.db.get_approval(aid) if aid else None
        if ap is None:
            got = self.purchase_approval(task_id, url)
            ap = self.db.get_approval(got["id"]) if got else None
        if ap is None:
            return
        p = _j.loads(ap["payload"])
        p["spent"] = True
        self.db._x("UPDATE approvals SET payload=? WHERE id=?", (_j.dumps(p), ap["id"]))

    async def page_total(self, page) -> str | None:
        try:
            return await page.evaluate(TOTAL_JS)
        except Exception:
            return None

    async def checkout_facts(self, task: int = 0) -> dict:
        """What the checkout page itself says (address bar and total), read by Yolkee, not written by the AI."""
        async with self.lock:
            page = await self._pick(task)
            ap = False
            for fr in [page.main_frame] + list(page.frames)[1:8]:
                try:
                    if await fr.evaluate(APPLE_PAY_JS):
                        ap = True
                        break
                except Exception:
                    continue
            return {"url": page.url, "host": host_of(page.url), "total": await self.page_total(page), "applepay": ap}

    async def click(self, ref: int, task_id: int = 0) -> dict:
        async with self.lock:
            page = await self._pick(task_id)
            el = page.locator(f'[data-yolkee-ref="{int(ref)}"]').first
            if not await el.count():
                raise Blocked("That element is gone. Call browser_read again to get fresh numbers.")
            label = " ".join([(await el.get_attribute("aria-label")) or "", (await el.inner_text()) or "",
                              (await el.get_attribute("value")) or ""])
            extra = [(await el.get_attribute("title")) or "", (await el.get_attribute("data-testid")) or ""]
            kind = ((await el.get_attribute("type")) or "").lower()
            if _portal(page.url):              # read-only: opening pages is fine; a button that sends or changes isn't
                info = await el.evaluate("""e => ({own: (e.getAttribute('aria-label') || (e.innerText || e.value || '').split('\\n').map(x => x.trim()).find(Boolean) || '').slice(0, 80),
                    link: e.tagName === 'A' && /^https?:/i.test(e.href || ''),
                    sends: !!(e.form && [...e.form.querySelectorAll('textarea, input[type=text], input:not([type])')].some(x => (x.value || '').trim())),
                    login: !!((e.form || document).querySelector('input[type=password]')) && !/pay|send/i.test(e.innerText || e.value || '')})""")
                changes = (bool(PORTAL_CHANGE.search(info["own"] or label)) or (kind == "submit" and (info["sends"] or bool(PORTAL_CHANGE.search(label[:80]))))) \
                    and not (PORTAL_OK.search(info["own"] or "") or info.get("login"))
            else:
                info, changes = {"link": False}, False
            if changes and not info["link"]:
                raise Blocked("Health accounts are read-only for Yolkee: it never sends, books, cancels, pays or "
                              "changes anything there. Tell the user what they'd need to do themselves.")
            label = " ".join(label.split())
            if own_site(page.url):
                raise Blocked("That page is on this Mac or your own network. Yolkee doesn't use those.")
            if await self._confirms_delete(el):       # "OK" / "Yes" in a "Delete this?" pop-up: the delete itself
                raise Blocked(DELETE_DIALOG)
            if sends_button(label, extra, page.url) and not PORTAL_OK.search(label[:40]) and not PURCHASE.search(label):
                raise Blocked("This button sends, posts, deletes or moves money. Yolkee doesn't press those: tell the "
                              "user to tap it themselves (for email and texts, use send_email / send_message, which ask first).")
            final = bool(PURCHASE.search(label)) or (kind == "submit" and await self.has_card_form())
            if not final and CHECKOUT_URL.search(page.url) and COMMITISH.search(label) and await self.page_total(page):
                final = True                           # "Submit" / "Confirm" on a checkout page that shows a total
            ap = self.purchase_approval(task_id, page.url) if final else None
            if final and ap is None:
                raise Blocked("This button pays or places an order. First call browser_request_purchase on this page "
                              "(Yolkee reads the total from the page) and wait for the user's OK.")
            if final:                                  # the order the user saw: same total, or ask again
                was, now_ = money_value(ap.get("page_total")), money_value(await self.page_total(page))
                if was is None or now_ is None or abs(now_ - was) > max(0.5, was * 0.02):   # no total seen: ask again
                    raise Blocked(f"The total changed from {ap.get('page_total')} to {await self.page_total(page)} since the "
                                  "user approved. Don't place the order: call browser_request_purchase again.")
            n0 = len(self.downloads)
            await el.click(timeout=10000)
            if final:
                self.spend_purchase(task_id, page.url, ap["id"])
            await self._settle(page)
            for _ in range(10):                       # a download can take a moment to land
                if len(self.downloads) > n0:
                    break
                await asyncio.sleep(0.2)
            out = await self._read(self.page if self.page and not self.page.is_closed() else page)
            if len(self.downloads) > n0:
                out["downloaded"] = self.downloads[n0:]
            return out

    async def _confirms_delete(self, el) -> bool:
        try:
            return bool(await el.evaluate(CONFIRM_DIALOG))
        except Exception:
            return False

    async def _payment_page(self, page) -> bool:
        if await self.has_card_form():
            return True
        try:
            return await page.get_by_role("button", name=PURCHASE).count() > 0
        except Exception:
            return False

    async def type(self, ref: int, text: str, submit: bool = False, task_id: int = 0) -> dict:
        async with self.lock:
            page = await self._pick(task_id)
            if own_site(page.url):
                raise Blocked("That page is on this Mac or your own network. Yolkee doesn't use those.")
            if _portal(page.url):
                raise Blocked("Health accounts are read-only for Yolkee: it doesn't type into them (signing in uses "
                              "browser_sign_in). Read the pages instead.")
            el = page.locator(f'[data-yolkee-ref="{int(ref)}"]').first
            if not await el.count():
                raise Blocked("That field is gone. Call browser_read again.")
            if (await el.get_attribute("type") or "").lower() == "password":
                raise Blocked("Never type passwords. Call browser_sign_in so the user signs in on their phone.")
            attrs = " ".join([(await el.get_attribute(a)) or "" for a in ("autocomplete", "name", "id", "placeholder")])
            digits = re.sub(r"[\s-]", "", text)
            if CARDISH.search(attrs) or (re.fullmatch(r"\d{13,19}", digits) and _luhn(digits)):
                raise Blocked("Never type card details. After the user approves the purchase, call browser_request_card.")
            await el.fill(text, timeout=10000)
            paying = submit and await self._payment_page(page)
            if paying and not self.purchase_allowed(task_id, page.url):
                raise Blocked("Pressing Enter here could place an order. Ask with browser_request_purchase first.")
            if paying:                                 # the same total the user approved, or ask again
                ap = self.purchase_approval(task_id, page.url) or {}
                was, now_ = money_value(ap.get("page_total")), money_value(await self.page_total(page))
                if was is None or now_ is None or abs(now_ - was) > max(0.5, was * 0.02):
                    raise Blocked("The total isn't the one the user approved. Call browser_request_purchase again.")
                self.spend_purchase(task_id, page.url)
            if submit and not paying:
                try:
                    chat = bool(await el.evaluate(CHATBOX))
                except Exception:
                    chat = True                        # can't tell: don't press Enter blind
                if chat:
                    raise Blocked(CHAT_ENTER)
                try:
                    risk = await el.evaluate(FORM_RISK)
                except Exception:
                    risk = None
                if form_risky(risk, page.url):
                    raise Blocked(FORM_ENTER)
            if submit:
                await el.press("Enter")
                await self._settle(page)
            return await self._read(page)

    async def select(self, ref: int, option: str, task: int = 0) -> dict:
        async with self.lock:
            page = await self._pick(task)
            if own_site(page.url):
                raise Blocked("That page is on this Mac or your own network. Yolkee doesn't use those.")
            if _portal(page.url):
                raise Blocked("Health accounts are read-only for Yolkee: it doesn't change choices there. Read the pages instead.")
            el = page.locator(f'[data-yolkee-ref="{int(ref)}"]').first
            try:
                await el.select_option(label=option, timeout=8000)
            except Exception:
                await el.select_option(value=option, timeout=8000)
            await self._settle(page)
            return await self._read(page)

    # ---- tabs: like Chrome. Each task works in its own tab, so it never takes over the one you're on -----------

    def _pages(self) -> list:
        try:
            return [p for p in (self.ctx.pages if self.ctx else []) if not p.is_closed()]
        except Exception:
            return []

    async def tabs(self) -> list[dict]:
        out = []
        for p in self._pages():
            try:
                title = await p.title()
            except Exception:
                title = ""
            out.append({"id": str(id(p)), "url": p.url, "title": (title or p.url.split("/")[2] if "://" in p.url else title or "New Tab")[:80],
                        "active": p is self.page, "task": self.ai_tab.get(id(p), 0), "given": id(p) in self.given})
        return out

    async def new_tab(self, url: str = "") -> dict:
        async with self.lock:
            await self.ensure()
            page = await self.ctx.new_page()
            self.page = page
        if url:
            return await self.open(url)
        return {"ok": True}

    def find_tab(self, tid: str):
        return next((p for p in self._pages() if str(id(p)) == str(tid)), None)

    async def switch_tab(self, tid: str) -> bool:
        p = self.find_tab(tid)
        if not p:
            return False
        self.page = p
        try:
            await p.bring_to_front()
        except Exception:
            pass
        return True

    async def close_tab(self, tid: str) -> bool:
        p = self.find_tab(tid)
        if not p:
            return False
        rest = [x for x in self._pages() if x is not p]
        if not rest:                                  # keep one tab, blank
            await p.goto("about:blank")
            self.ai_tab.pop(id(p), None)
            return True
        if p is self.page:
            self.page = rest[-1]
        self.ai_tab.pop(id(p), None)
        await p.close()
        return True

    async def for_task(self, task: int, op: str) -> None:
        """Before an AI step: work in this task's own tab — a separate one, never the tab you're browsing in (unless
        you handed it over). Your Browser goes back to your tab after each step (back_to_user)."""
        if task in self.released:
            raise Blocked("The user took the page back and is using it now. Don't use the browser again in this task; "
                          "tell them briefly what you finished and what's left.")
        await self.ensure()
        if self.page is not None and id(self.page) not in self.ai_tab:
            self.user_page = self.page
        mine = next((p for p in self._pages() if self.ai_tab.get(id(p)) == task), None)
        if mine:
            self.page = mine
            return
        page = await self.ctx.new_page()                 # its own tab, so your Browser stays yours
        self.page = page
        self.ai_tab[id(page)] = task

    def back_to_user(self, task: int) -> None:
        """After an AI step: the browser's current tab is yours again (what your Browser shows)."""
        cur = self.page
        if cur is None or id(cur) in self.given or self.ai_tab.get(id(cur)) != task:
            return
        up = self.user_page
        if up is not None and not up.is_closed() and up in self._pages():
            self.page = up

    def take_back(self, tid: str) -> int:
        """You unlock a tab Yolkee is working in: it's yours again, and that task can't touch the browser any more."""
        p = self.find_tab(tid) if tid else self.page
        task = self.ai_tab.pop(id(p), 0) if p else 0
        if task:
            self.released.add(task)
        return task

    def task_done(self, running) -> None:
        """A task finished: its own tabs close (your tabs, and ones you handed over, stay)."""
        for k, t in list(self.ai_tab.items()):
            if t not in running:
                self.ai_tab.pop(k, None)
                if k not in self.given:
                    p = next((x for x in self._pages() if id(x) == k), None)
                    if p is not None and p is not self.user_page:
                        if self.page is p:
                            self.page = self.user_page if self.user_page is not None and not self.user_page.is_closed() else None
                        try:
                            asyncio.get_event_loop().create_task(p.close())
                        except Exception:
                            pass
                self.given.discard(k)

    # ---- what you do from your phone (never through the AI) ---------------------------------------
    async def _cast(self) -> None:
        page = self.page
        if not page or page.is_closed() or page is self._cast_page:
            return
        if self._cast_cdp:
            try:
                await self._cast_cdp.send("Page.stopScreencast")
                await self._cast_cdp.detach()
            except Exception:
                pass
        self._cast_page, self._cast_cdp = page, None
        try:
            cdp = await self.ctx.new_cdp_session(page)

            async def got(p):
                import base64
                self._frame, self._seq, self._frame_at = base64.b64decode(p["data"]), self._seq + 1, time.time()
                ev, self._fev = self._fev, asyncio.Event()
                ev.set()
                try:
                    await cdp.send("Page.screencastFrameAck", {"sessionId": p["sessionId"]})
                except Exception:
                    pass
            cdp.on("Page.screencastFrame", lambda p: asyncio.get_running_loop().create_task(got(p)))
            vp = page.viewport_size or {"width": 1280, "height": 860}
            await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 72, "maxWidth": vp["width"] * 2,
                                                    "maxHeight": vp["height"] * 2, "everyNthFrame": 1})
            self._cast_cdp = cdp
        except Exception as e:
            log.info("screencast: %s", e)

    async def next_frame(self, after: int, wait: float = 5.0) -> tuple[int, bytes]:
        """The newest picture of the page, as soon as there's one newer than `after` (or (after, b"") after a wait)."""
        await self.ensure()
        await self._cast()
        if self._seq > after and self._frame:
            return self._seq, self._frame
        if not self._frame:                       # nothing streamed yet (a still page): one plain screenshot,
            shot = await self._quick_shot()       # but never waiting behind the AI's own step for it
            if shot:
                self._frame, self._seq, self._frame_at = shot, self._seq + 1, time.time()
                return self._seq, self._frame
            return after, b""
        try:
            await asyncio.wait_for(self._fev.wait(), wait)
        except asyncio.TimeoutError:
            # The stream can stall (a page that changed while its tab wasn't drawing): look again, if it's been a while
            if time.time() - getattr(self, "_frame_at", 0) > 4:
                shot = await self._quick_shot()
                if shot and shot != self._frame:
                    self._frame, self._seq, self._frame_at = shot, self._seq + 1, time.time()
                    return self._seq, self._frame
                self._frame_at = time.time()
            return after, b""
        return self._seq, self._frame

    async def _quick_shot(self, wait: float = 2.5) -> bytes:
        """A screenshot within `wait` seconds, or b"" (the AI holds the page for a step, or the page is stuck)."""
        try:
            page = self.page if self.page and not self.page.is_closed() else await self.ensure()
            return await asyncio.wait_for(page.screenshot(type="jpeg", quality=60), wait)
        except Exception:
            return b""

    async def task_shot(self, task: int) -> bytes:
        """A picture of the tab a task is working in (or the current one), for the live view in the chat.
        Doesn't wait behind the task's own steps; a fresh picture at most every 0.8 s."""
        page = next((p for p in self._pages() if self.ai_tab.get(id(p)) == task), None) if task else None
        page = page or self.page
        if not page or page.is_closed():
            raise BrowserOff("No page open.")
        c = self.__dict__.setdefault("_shots", {})
        hit = c.get(id(page))
        if hit and time.time() - hit[0] < 0.8:
            return hit[1]
        data = await page.screenshot(type="jpeg", quality=55)
        c.clear()
        c[id(page)] = (time.time(), data)
        return data

    async def screenshot(self) -> bytes:
        async with self.lock:
            page = await self.ensure()
            return await page.screenshot(type="jpeg", quality=60)

    def _hop(self, url: str) -> None:
        """Notice when a health account sends you on to its own other address (so that one is read-only too)."""
        prev = self.__dict__.get("_prev_url", "")
        if url and url != prev:
            if prev:
                try:
                    from . import healthrecords
                    healthrecords.note_hop(prev, url)
                except Exception:
                    pass
            self._prev_url = url

    async def state(self) -> dict:
        if not (self.page and not self.page.is_closed()):
            return {"open": False}
        self._hop(self.page.url)
        try:
            f = await self.page.evaluate("""() => {
              const a = document.activeElement, tag = a ? a.tagName : '';
              const vis = e => e && e.offsetParent !== null;
              const label = e => (e.name||'')+' '+(e.id||'')+' '+(e.getAttribute('aria-label')||'');
              const codeish = e => /code|otp|pin|verif|totp|token|passcode/i.test(label(e));     // Google's box: type=tel name=Pin
              const notCode = e => !codeish(e) && (/tel|phone|zip|postal|country|promo|coupon|gift|name|email|address|search/i.test(label(e)+' '+(e.autocomplete||'')+' '+(e.placeholder||'')) || e.type === 'tel');
              const askedForCode = /(enter|check|sent|type).{0,60}code|verification code|one-time code|security code|\u9a8c\u8bc1\u7801/i.test(document.body ? document.body.innerText.slice(0, 4000) : '');
              const codeBox = [...document.querySelectorAll('input[autocomplete=one-time-code]')].some(vis)
                || (askedForCode && [...document.querySelectorAll('input[name*=code i], input[id*=code i], input[name*=otp i], input[id*=otp i], input[name*=pin i], input[id*=pin i], input[inputmode=numeric], input[type=tel], input[type=text], input[type=number], input:not([type])')]
                      .some(e => vis(e) && !notCode(e) && (!e.maxLength || e.maxLength < 0 || e.maxLength <= 10 || codeish(e))));
              const head = ((document.title || '') + ' ' + (document.body ? document.body.innerText.slice(0, 1500) : ''));
              const wall = /you have been blocked|attention required|access denied|verify you are (a )?human|checking (if the site connection is secure|your browser)|unusual traffic|are you a robot|press (&|and) hold|just a moment\\.\\.\\./i.test(head);
              const bad = /incorrect|wrong password|invalid (password|username|email|credentials|login)|(couldn.t|could not|unable to) (sign|log) you in|password (is|was) (wrong|incorrect)|try again|\u5bc6\u7801\u9519\u8bef|\u767b\u5f55\u5931\u8d25/i.test(head);
              return {wall, bad, pw: !!a && a.type === 'password',
                      input: !!a && (tag === 'INPUT' || tag === 'TEXTAREA' || a.isContentEditable || tag === 'IFRAME'),
                      login: [...document.querySelectorAll('input[type=password]')].some(vis), code: codeBox};
            }""")
        except Exception:
            f = None                                           # mid-navigation: we don't know yet
        ok = f is not None
        f = f or {}
        login = bool(f.get("login"))
        if not login:
            for fr in self.page.frames[1:6]:
                try:
                    if await fr.evaluate("() => [...document.querySelectorAll('input[type=password]')].some(e => e.offsetParent !== null)"):
                        login = True
                        break
                except Exception:
                    continue
        here = self.page.url.split("#")[0].split("?")[0]
        from .logins import site_of
        cap, now = self.captured, time.time()
        if cap and now - cap.get("ts", 0) > self.CAPTURE_TTL:
            self.captured = cap = {}
        age = now - cap.get("ts", 0)
        captured = bool(cap.get("p"))
        moved = bool(cap.get("url")) and here != cap.get("url")
        # signed in: a password went in, no password or code box is left, and either the page moved on (on the same
        # site, or quickly, as when Google sends you back to YouTube) or a one-page login quietly let you in
        looks_signin = bool(re.search(r"sign.?in|log.?in|signon|/auth|identifier|challenge|error|fail|invalid", self.page.url, re.I))
        signed_in = (captured and ok and not login and not f.get("code") and not f.get("wall") and not f.get("bad")
                     and ((moved and not looks_signin) or (not moved and age > 6)))
        # (you typing another address or switching tabs forgets what was typed, so a move here is the site's own redirect)
        return {"open": True, "url": self.page.url, "title": await self.page.title(), "password_focus": bool(f.get("pw")),
                "input_focus": bool(f.get("input")), "login_form": login, "captured": captured, "code_field": bool(f.get("code")), "blocked": bool(f.get("wall")),
                "window": not self._headless, "passkey_window": self._passkey_mode,
                "passkey": self.passkey_wanted[0] if time.time() - self.passkey_wanted[1] < 90 else "", "ai_task": self.ai_tab.get(id(self.page), 0),
                # a password went in, the page moved on and no password box is left: you're most likely signed in
                "signed_in": signed_in,
                # a password went in but the form is still there after a while: offer to save it anyway (you decide)
                "save_offer": cap.get("site", "") if (captured and login and age > 8 and not cap.get("change")) else ""}

    async def _you_first(self) -> bool:
        """Your own taps and keys never wait long behind Yolkee's work on the page (1.5 s at most)."""
        try:
            await asyncio.wait_for(self.lock.acquire(), 1.5)
            return True
        except asyncio.TimeoutError:
            return False

    async def reader(self) -> dict:
        """Your current page as plain parts (text, buttons, fields) for the iPhone's Simple view."""
        got = await self._you_first()
        try:
            page = await self.ensure()
            info = clean_reader(await self._eval(page, READER_JS))   # the page ran this: trust none of its shapes
            info["login_form"] = any(e["password"] for e in info["elements"])
            info["ai_task"] = self.ai_tab.get(id(page), 0)
            return info
        finally:
            if got:
                self.lock.release()

    async def act(self, op: str, ref: int, value: str = "", submit: bool = False) -> dict:
        """You, from the Simple view: tap a button or link, fill a field, pick an option. Your own action, on your page."""
        got = await self._you_first()
        try:
            page = await self.ensure()
            el = page.locator(f'[data-yolkee-ref="{int(ref)}"]').first
            if not await el.count():
                raise Blocked("The page changed. Pull to refresh.")
            if op == "click":
                await el.click(timeout=8000)
            elif op == "fill":
                await el.fill(str(value)[:2000], timeout=8000)
                if submit:
                    await el.press("Enter")
            elif op == "select":
                try:
                    await el.select_option(label=str(value), timeout=8000)
                except Exception:
                    await el.select_option(value=str(value), timeout=8000)
            elif op == "check":
                await el.set_checked(bool(value), timeout=8000)
            else:
                raise Blocked("Unknown action.")
        finally:
            if got:
                self.lock.release()
        try:
            await self._settle(page)
        except Exception:
            pass
        return await self.reader()

    async def tap(self, fx: float, fy: float) -> None:
        got = await self._you_first()
        try:
            page = await self.ensure()
            vp = page.viewport_size or {"width": 1280, "height": 860}
            await page.mouse.click(max(0.0, min(1.0, fx)) * vp["width"], max(0.0, min(1.0, fy)) * vp["height"])
            # no waiting for the page to settle: you're right there watching, and your next keys shouldn't queue up
        finally:
            if got:
                self.lock.release()

    async def keys(self, text: str = "", key: str = "") -> None:
        got = await self._you_first()
        try:
            page = await self.ensure()
            if key in ("Enter", "Backspace", "Tab", "Escape", "ArrowDown", "ArrowUp", "PageDown", "PageUp"):
                await page.keyboard.press(key)
            elif text:
                await page.keyboard.type(text[:500])
        finally:
            if got:
                self.lock.release()

    async def set_view(self, phone: bool) -> None:
        """Lay the page out for the screen you're looking at it on: a phone-sized page on the iPhone (readable,
        tappable), the usual desktop size otherwise."""
        async with self.lock:
            page = await self.ensure()
            size = {"width": 390, "height": 760} if phone else {"width": 1280, "height": 860}
            if page.viewport_size != size:
                await page.set_viewport_size(size)
        await self.set_sound(not phone)

    async def set_sound(self, on: bool) -> None:
        """Sound on or off for every video and audio in every tab, now and for what plays next."""
        self.sound = bool(on)
        if not self.ctx:
            return
        for pg in list(self.ctx.pages):
            for fr in pg.frames:
                try:
                    await fr.evaluate("m => document.querySelectorAll('video,audio').forEach(v => v.muted = m)", not self.sound)
                except Exception:
                    pass

    async def scroll(self, dy: int) -> None:
        async with self.lock:
            page = await self.ensure()
            await page.mouse.wheel(0, max(-3000, min(3000, int(dy))))

    async def has_card_form(self) -> bool:
        page = await self.ensure()
        for fr in page.frames:
            try:
                if await fr.locator(CARD_FIELDS["number"]).count():
                    return True
            except Exception:
                pass
        return False

    async def fill_card(self, number: str, exp: str, cvc: str, name: str = "", task: int = 0, site: str = "") -> dict:
        """Card details from your iPhone → the site's payment fields. Not stored, not logged, never shown to the AI.
        Only on the task's own tab, on the site you approved, and only into that site's or a payment provider's frames."""
        from .logins import site_of
        async with self.lock:
            page = await self._pick(task)
            if site and site_of(page.url) != site_of("https://" + site if "://" not in site else site):
                return {"ok": False, "message": "The page isn't the store you approved anymore. Nothing was filled."}
            top = site_of(page.url)

            def trusted(fr) -> bool:
                h = host_of(fr.url or "")
                return (not h or fr == page.main_frame or site_of(fr.url) == top
                        or any(h == d or h.endswith("." + d) for d in PAY_HOSTS))
            mm, yy = "", ""
            m = re.match(r"\s*(\d{1,2})\s*[/-]\s*(\d{2,4})", exp or "")
            if m:
                mm, yy = m.group(1).zfill(2), m.group(2)[-2:]
            filled = set()

            async def put(fr, key, value, select=False):
                loc = fr.locator(CARD_FIELDS[key]).first
                if key in filled or not value or not await loc.count():
                    return
                try:
                    if select or (await loc.evaluate("e => e.tagName")) == "SELECT":
                        try:
                            await loc.select_option(value=value)
                        except Exception:
                            await loc.select_option(label=value)
                    else:
                        await loc.fill(value)
                    filled.add(key)
                except Exception:
                    pass
            for fr in page.frames:
                if not trusted(fr):
                    continue
                try:
                    await put(fr, "number", re.sub(r"\D", "", number))
                    await put(fr, "exp", f"{mm}/{yy}" if mm else exp)
                    await put(fr, "exp_month", mm)
                    await put(fr, "exp_year", "20" + yy if yy else "")
                    await put(fr, "cvc", re.sub(r"\D", "", cvc))
                    await put(fr, "name", name)
                except Exception:
                    continue
            ok = "number" in filled
            return {"ok": ok, "message": "Card added." if ok else
                    "Couldn't find the card fields. Finish this step in the Browser view."}

    async def _submit(self, page, field) -> None:
        """Click the form's own button (Sign in / Continue), in the same frame as the field; fall back to Enter."""
        try:
            scope = field.locator("xpath=ancestor::form[1]")
            if not await scope.count():
                scope = page
        except Exception:
            scope = page
        for loc in (scope.locator("button[type=submit]:visible, input[type=submit]:visible").first,
                    scope.get_by_role("button", name=SUBMIT_NAMES).first,
                    page.locator("button[type=submit]:visible, input[type=submit]:visible").first,
                    page.get_by_role("button", name=SUBMIT_NAMES).first):
            try:
                if await loc.count():
                    await loc.click(timeout=4000)
                    return
            except Exception:
                continue
        await field.press("Enter")

    async def _keep_signed_in(self, page) -> None:
        try:
            box = page.get_by_label(KEEP_ME).first
            if await box.count() and not await box.is_checked():
                await box.check(timeout=2000)
        except Exception:
            pass

    async def _after_submit(self, page, before_url: str) -> dict:
        """Wait until the login form is gone, a code is asked for, or the site shows an error."""
        for _ in range(36):
            await asyncio.sleep(0.5)
            try:
                if await self._bot_wall(page):
                    return {"ok": False, "need_human": True, "url": page.url,
                            "message": "The site wants to check you're a person. Do this step yourself below, then tap Done."}
                if await self._form(page, CODE_SEL) and not await self._form(page, PASS_SEL):
                    txt = (await page.inner_text("body"))[:3000].lower()
                    if any(w in txt for w in ("code", "verify", "\u9a8c\u8bc1\u7801", "verification")):
                        return {"ok": False, "need_code": True, "url": page.url,
                                "message": "Enter the code the site just sent you."}
                if not await self._form(page, PASS_SEL) and page.url != before_url:
                    await self._settle(page)
                    return {"ok": True, "url": page.url, "message": "Signed in."}
            except Exception:
                pass
        err = ""
        try:
            err = await page.locator("[role=alert]:visible, .error:visible, [class*=error]:visible").first.inner_text(timeout=1000)
        except Exception:
            pass
        still = bool(await self._form(page, PASS_SEL))
        if not still:
            return {"ok": True, "url": page.url, "message": "Signed in."}
        return {"ok": False, "url": page.url,
                "message": (err.strip()[:160] or "The site didn't accept that. Check the password and try again.")}

    SIGN_IN_LINK = re.compile(r"^\s*(sign ?in|log ?in|my account|account|member log ?in|\u767b\u5f55|\u767b\u5165)\s*$", re.I)

    async def read_article(self, url: str) -> dict:
        """A story to read inside Yolkee: open it in a separate background tab, keep the text, close the tab."""
        from . import netguard
        if not re.match(r"^https://", url):
            raise Blocked("Only secure links open here.")
        await asyncio.to_thread(netguard.check, url)
        await self.ensure()
        page = await self.ctx.new_page()
        try:
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            except Exception:
                pass
            for _ in range(12):                       # news links often redirect a couple of times
                await asyncio.sleep(0.5)
                if "news.google.com" not in page.url:
                    break
            await asyncio.sleep(1.0)
            title = (await page.title()) or ""
            loc = page.locator("article p")
            paras = await loc.all_inner_texts() if await loc.count() >= 3 else await page.locator("main p, p").all_inner_texts()
            seen, out = set(), []
            for p_ in paras:
                t = " ".join(p_.split())
                if len(t) >= 40 and t not in seen and not re.search(r"cookie|subscribe now|sign up for|newsletter|all rights reserved", t, re.I):
                    seen.add(t)
                    out.append(t)
            img = ""
            try:
                img = await page.locator('meta[property="og:image"]').first.get_attribute("content", timeout=1000) or ""
            except Exception:
                pass
            return {"title": title[:300], "url": page.url, "paragraphs": out[:80],
                    "image": img if img.startswith("https://") else ""}
        finally:
            await page.close()

    async def find_sign_in(self) -> None:
        """On a home page, follow its "Sign in" / "Log in" link so the login form is showing."""
        async with self.lock:
            await self._find_sign_in(await self.ensure())

    async def _form(self, page, sel: str):
        """The first visible match in the page or in its same-site frames (many sites put the login in an iframe);
        never in another site's embedded frame."""
        from .logins import site_of
        top = site_of(page.url)
        for fr in [page.main_frame] + [f for f in page.frames if f != page.main_frame and (not host_of(f.url or "") or site_of(f.url) == top)]:
            try:
                loc = fr.locator(sel).first
                if await loc.count():
                    return loc
            except Exception:
                continue
        return None

    async def _find_sign_in(self, page) -> None:
        if await self._form(page, PASS_SEL) or await self._form(page, USER_SEL):
            return
        for role in ("link", "button"):
            el = page.get_by_role(role, name=self.SIGN_IN_LINK).first
            try:
                if await el.count():
                    await el.click(timeout=5000)
                    await self._settle(page)
                    for _ in range(16):                  # the form often appears a moment after the page
                        if await self._form(page, f"{PASS_SEL}, {USER_SEL}"):
                            break
                        await asyncio.sleep(0.5)
                    return
            except Exception:
                continue

    async def _human_type(self, loc, text: str) -> None:
        """Type like a person (sites that watch for bots often ignore pasted values); check it stuck."""
        import random
        try:
            await loc.click(timeout=4000)
        except Exception:
            pass
        try:
            await loc.fill("", timeout=4000)
            await loc.press_sequentially(text, delay=random.randint(35, 85), timeout=8000)
            if (await loc.input_value(timeout=2000)) == text:
                return
        except Exception:
            pass
        await loc.fill(text, timeout=4000)               # fall back to setting it directly (never hold the page long)

    BOT_WALL = re.compile(r"access denied|unusual (activity|traffic)|verify (that )?you are (a )?human|are you a robot|"
                          r"press (and|&) hold|captcha|security check|request (was )?blocked|\u4eba\u673a\u9a8c\u8bc1|\u5b89\u5168\u9a8c\u8bc1", re.I)

    async def _bot_wall(self, page) -> bool:
        try:
            txt = (await page.inner_text("body", timeout=2000))[:4000]
        except Exception:
            return False
        if self.BOT_WALL.search(txt):
            return True
        try:
            return bool(await page.locator("iframe[src*=captcha], iframe[src*=challenge], iframe[title*=challenge i]").count())
        except Exception:
            return False

    async def sign_in(self, username: str, password: str, host: str = "", site: str = "", task: int = 0) -> dict:
        """Fill the site's own login form and press its button. The values go from your phone into the page only, and
        only on the site the login belongs to."""
        async with self.lock:
            page = await self._pick(task)
            if (host or site) and not host_ok(host_of(page.url), host, site):
                return {"ok": False, "message": "This login belongs to another site. Nothing was typed."}
            await self._settle(page)
            await asyncio.sleep(0.6)                          # let the page's own scripts finish setting up the form
            if await self._bot_wall(page):
                return {"ok": False, "need_human": True, "url": page.url,
                        "message": "The site wants to check you're a person. Do this step yourself in the window below, then tap Done."}
            before = page.url
            if not await self._form(page, PASS_SEL) and not await self._form(page, USER_SEL):
                await self._find_sign_in(page)                # still on the home page: open its sign-in page
                before = page.url
                if (host or site) and not host_ok(host_of(page.url), host, site):
                    return {"ok": False, "message": "The sign-in link went to another site. Nothing was typed."}
            pw = await self._form(page, PASS_SEL)
            if not pw:                                        # email first, password on the next screen
                user = await self._form(page, USER_SEL)
                if not user:
                    return {"ok": False, "need_human": True, "url": page.url,
                            "message": "I couldn't find where to sign in on this page. Tap the sign-in fields below and type them yourself; I'll remember them."}
                if username:
                    await self._human_type(user, username)
                    await self._submit(page, user)
                for _ in range(24):
                    pw = await self._form(page, PASS_SEL)
                    if pw:
                        break
                    if await self._bot_wall(page):
                        return {"ok": False, "need_human": True, "url": page.url,
                                "message": "The site wants to check you're a person. Do this step yourself below, then tap Done."}
                    if await self._form(page, CODE_SEL):     # passwordless: the site emailed or texted a code
                        return {"ok": False, "need_code": True, "url": page.url, "message": "Enter the code the site just sent you."}
                    await asyncio.sleep(0.5)
                if not pw:
                    return {"ok": False, "need_human": True, "url": page.url,
                            "message": "The password step didn't appear. Finish signing in below; I'll remember it."}
            elif username:
                user = await self._form(page, USER_SEL)
                if user and (await user.input_value()) != username:
                    await self._human_type(user, username)
            await self._human_type(pw, password)
            await self._keep_signed_in(page)
            await self._submit(page, pw)
            return await self._after_submit(page, before)

    CODE_JS = """() => {                                  // the page is asking for a texted / emailed code
      const vis = e => e && e.offsetParent !== null;
      const label = e => (e.name||'')+' '+(e.id||'')+' '+(e.getAttribute('aria-label')||'');
      const codeish = e => /code|otp|pin|verif|totp|token|passcode/i.test(label(e));
      const notCode = e => !codeish(e) && (/tel|phone|zip|postal|country|promo|coupon|gift|name|email|address|search/i.test(label(e)+' '+(e.autocomplete||'')+' '+(e.placeholder||'')) || e.type === 'tel');
      const asked = /(enter|check|sent|type).{0,60}code|verification code|one-time code|security code|\u9a8c\u8bc1\u7801/i.test(document.body ? document.body.innerText.slice(0, 4000) : '');
      return [...document.querySelectorAll('input[autocomplete=one-time-code]')].some(vis)
        || (asked && [...document.querySelectorAll('input[name*=code i], input[id*=code i], input[name*=otp i], input[id*=otp i], input[name*=pin i], input[id*=pin i], input[inputmode=numeric], input[type=tel], input[type=text], input[type=number], input:not([type])')]
              .some(e => vis(e) && !notCode(e) && (!e.maxLength || e.maxLength < 0 || e.maxLength <= 10 || codeish(e))));
    }"""

    async def code_tabs(self) -> list:
        """Every open tab (yours or one Yolkee is working in) that's waiting for a sign-in code."""
        out = []
        for p in self._pages():
            try:
                if await p.evaluate(self.CODE_JS):
                    out.append(p)
            except Exception:
                pass
        return out

    async def enter_code(self, code: str, page=None) -> dict:
        async with self.lock:
            page = page if page is not None and not page.is_closed() else await self.ensure()
            box = await self._form(page, CODE_SEL)
            if not box:
                raise Blocked("The code box isn't on the page anymore.")
            before = page.url
            await self._human_type(box, re.sub(r"\s", "", code))
            await self._submit(page, box)
            res = await self._after_submit(page, before)
            if not res["ok"] and not res.get("need_code") and not res.get("need_human") and not await self._form(page, PASS_SEL):
                res = {"ok": True, "url": page.url, "message": "Signed in."}
            return res
