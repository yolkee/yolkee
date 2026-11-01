// Yolkee for Chrome: a small bridge between the Yolkee app on this Mac and your own Chrome.
// - It talks only to Yolkee on this Mac (127.0.0.1), with the key in config.js (made for your Mac, never shared).
// - It works only in tabs it opened itself (grouped under your assistant's name). Your own tabs are never read or touched.
// - It never reads cookies or saved passwords. Yolkee itself refuses to type passwords or card numbers.
importScripts("config.js");   // const YOLKEE = {port, key}
let AGENT = "Yolkee", COLOR = "yellow", STATE = "";   // your assistant's name and colour, for its tab group, and what it's doing
let ws = null, mine = new Set(), win = null, group = null, idle = {}, next = {}, yours = null;

async function loadMine() {
  try { const s = await chrome.storage.session.get(["mine", "win", "group"]); mine = new Set(s.mine || []); win = s.win || null; group = s.group || null; } catch {}
}
const saveMine = () => chrome.storage.session.set({mine: [...mine], win, group}).catch(() => {});

// Whatever listens on Yolkee's port must prove it's your Yolkee (it knows this Mac's key) before a single command is
// obeyed: while Yolkee restarts, another program could take the port. The key itself never goes over the link.
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
async function hmac(text) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(YOLKEE.key), {name: "HMAC", hash: "SHA-256"}, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(text)));
}
let since = 0;
function connect() {
  if (ws && ws.readyState === 1) return;
  if (ws && ws.readyState === 0 && Date.now() - since < 10000) return;   // stuck connecting (Yolkee hung mid-restart): start over
  try { if (ws) ws.close(); } catch {}
  since = Date.now();
  let sock; try { sock = ws = new WebSocket(`ws://127.0.0.1:${YOLKEE.port}/chrome/link`); } catch { return; }
  const nonce = hex(crypto.getRandomValues(new Uint8Array(16)).buffer);
  let trusted = false;
  sock.onopen = async () => {
    let email = "";
    try { email = (await chrome.identity.getProfileUserInfo({accountStatus: "ANY"})).email || ""; } catch {}
    sock.send(JSON.stringify({hello: 1, v: 2, nonce, ver: (chrome.runtime.getManifest?.() || {}).version || "", email}));
  };
  sock.onmessage = async ev => {
    let m; try { m = JSON.parse(ev.data); } catch { return; }
    if (!trusted) {                                   // the first answer must be the proof; anything else: hang up
      if (m.proof && m.snonce && m.proof === await hmac("server|" + nonce)) {
        trusted = true;
        sock.send(JSON.stringify({auth: await hmac("client|" + m.snonce)}));
      } else { try { sock.close(); } catch {} }
      return;
    }
    if (m.ping) { ws.send(JSON.stringify({pong: 1})); return; }
    if (m.agent) { AGENT = String(m.agent).slice(0, 30); if (m.color) COLOR = String(m.color);
      if (typeof m.state === "string") STATE = STATES.includes(m.state) ? m.state : "";
      recolorGroups(); return; }
    try { ws.send(JSON.stringify({id: m.id, ok: true, result: await run(m)})); }
    catch (e) { try { ws.send(JSON.stringify({id: m.id, ok: false, error: String(e && e.message || e)})); } catch {} }
  };
  ws.onclose = () => { ws = null; };
  ws.onerror = () => {};
}

function own(tabId) {
  if (!mine.has(tabId)) throw new Error("Not one of its tabs");
  return tabId;
}

// Yolkee's window never takes your place: whatever window you were in (Yolkee in Chrome, say) stays in front
async function keepFocus(fn) {
  let prev = null;
  try { const f = await chrome.windows.getLastFocused(); if (f && f.focused && f.id !== win) prev = f.id; } catch {}
  const r = await fn();
  if (prev != null) for (const ms of [0, 150, 500]) {
    setTimeout(() => chrome.windows.update(prev, {focused: true}).catch(() => {}), ms);
  }
  return r;
}

// Is its window minimized? (Then there's nothing to show; Yolkee says so instead of popping Chrome back up.)
async function winState(tabId) {
  try { const t = await chrome.tabs.get(tabId); return (await chrome.windows.get(t.windowId)).state || ""; } catch { return ""; }
}

// Its tab group, found by name: after an update or a Chrome restart it carries on in the same group and window,
// instead of one more "Pumpkin" group each time. Groups left over from before are folded into one.
// Its title is the name and what it's doing ("Pumpkin · Needs you"), so a group is found by the name in front.
const STATES = ["Working", "Needs you", "You're driving", "Done"];
const title = () => (AGENT || "Yolkee") + (STATE ? " · " + STATE : "");
async function ourGroups() {
  try { const names = [AGENT || "Yolkee", "Yolkee"];
        return (await chrome.tabGroups.query({})).filter(g => names.some(n => g.title === n || (g.title || "").startsWith(n + " · "))); } catch { return []; }
}

async function tidy(gs) {
  for (const g of gs.slice(1)) {
    try { const ids = (await chrome.tabs.query({groupId: g.id})).map(t => t.id);
          if (ids.length) await chrome.tabs.group({groupId: gs[0].id, tabIds: ids}); } catch {}
  }
}

async function window_() {
  if (win != null) { try { await chrome.windows.get(win); return win; } catch { win = null; } }
  const gs = await ourGroups();
  if (gs.length) { win = gs[0].windowId; group = gs[0].id; await tidy(gs); saveMine(); return win; }
  const w = await chrome.windows.create({url: "about:blank", focused: false, width: 1280, height: 860, left: 60, top: 60});
  win = w.id; mine.add(w.tabs[0].id); group = null; saveMine();
  return win;
}

async function recolorGroups() {   // groups made before (or in another colour) follow along
  for (const g of await ourGroups()) { try { await chrome.tabGroups.update(g.id, {title: title(), color: COLOR}); } catch {} }
}

async function grouped(tabId) {
  try {
    if (group != null) { await chrome.tabs.group({groupId: group, tabIds: [tabId]}); return; }
  } catch { group = null; }
  const gs = (await ourGroups()).filter(g => g.windowId === win);
  if (gs.length) { try { group = gs[0].id; await chrome.tabs.group({groupId: group, tabIds: [tabId]}); await tidy(gs); saveMine(); return; } catch { group = null; } }
  try { group = await chrome.tabs.group({tabIds: [tabId], createProperties: {windowId: win}});
        await chrome.tabGroups.update(group, {title: title(), color: COLOR}); saveMine(); } catch {}
}

async function attach(tabId) {
  idle[tabId] = Date.now();
  try { await chrome.debugger.attach({tabId}, "1.3"); }
  catch (e) { if (!/already attached/i.test(String(e.message || e))) throw e; }
}

// The live view: while you watch a page in the Yolkee app, Chrome sends a picture each time the page changes
// (screencast) instead of Yolkee asking for one over and over. It stops by itself when nobody renews it.
const live = {};
async function liveOn(tabId, o) {
  await attach(tabId); live[tabId] = Date.now();
  try { await chrome.debugger.sendCommand({tabId}, "Page.stopScreencast", {}); } catch {}   // renewing: never "already active"
  await chrome.debugger.sendCommand({tabId}, "Page.startScreencast",
    {format: "jpeg", quality: Math.max(30, Math.min(80, o.quality || 60)), maxWidth: Math.min(2560, o.maxWidth || 1600),
     maxHeight: Math.min(2560, o.maxHeight || 1600), everyNthFrame: 1});
}
async function liveOff(tabId) {
  delete live[tabId];
  try { await chrome.debugger.sendCommand({tabId}, "Page.stopScreencast", {}); } catch {}
}
chrome.debugger.onEvent.addListener((src, method, params) => {
  if (method !== "Page.screencastFrame" || !(src.tabId in live) || !mine.has(src.tabId)) return;
  chrome.debugger.sendCommand({tabId: src.tabId}, "Page.screencastFrameAck", {sessionId: params.sessionId}).catch(() => {});
  idle[src.tabId] = Date.now();
  if (!ws || ws.readyState !== 1 || ws.bufferedAmount > 1500000) return;   // a slow link: skip a frame, never pile up
  const md = params.metadata || {};
  ws.send(JSON.stringify({ev: "frame", tab: src.tabId, data: params.data, w: md.deviceWidth || 0, h: md.deviceHeight || 0}));
});

const CDP_OK = new Set(["Runtime.evaluate", "Input.dispatchMouseEvent", "Input.dispatchKeyEvent", "Input.insertText",
  "Emulation.setFocusEmulationEnabled", "Emulation.setDeviceMetricsOverride", "Emulation.clearDeviceMetricsOverride",
  "Page.captureScreenshot", "Page.getLayoutMetrics"]);

async function run(m) {
  switch (m.cmd) {
    case "newTab": return keepFocus(async () => {
      const w = await window_();
      const blank = (await chrome.tabs.query({windowId: w})).find(t => mine.has(t.id) && t.url === "about:blank" && !t.pendingUrl);
      const t = blank ? await chrome.tabs.update(blank.id, {url: m.url || "about:blank", active: true})
                      : await chrome.tabs.create({windowId: w, url: m.url || "about:blank", active: true});
      mine.add(t.id); saveMine(); await grouped(t.id);
      return {tab: t.id};
    });
    case "navigate": return keepFocus(async () => { await chrome.tabs.update(own(m.tab), {url: m.url, active: true}); return {}; });
    case "tab": { const n = newest(m.tab), t = await chrome.tabs.get(mine.has(m.tab) ? m.tab : own(n));   // reopened: the new one
      return {url: t.url || t.pendingUrl || "", title: t.title || "", status: t.status, ...(n !== m.tab ? {next: n} : {})}; }
    case "tabs": return {tabs: [...mine]};
    case "reload": setTimeout(() => chrome.runtime.reload(), 200); return {};   // Yolkee updated: load the new files
    case "close": {   // tree: Close Tabs on a finished task, so the pages it opened (a sign-in pop-up) go with it
      const ids = [m.tab]; if (m.tree) { let n = m.tab, k = 0; while (next[n] != null && k++ < 10) { n = next[n]; if (mine.has(n)) ids.push(n); } }
      for (const id of ids) { if (!mine.has(id) && id !== m.tab) continue; mine.delete(id); try { await chrome.tabs.remove(id); } catch {} }
      saveMine(); return {}; }
    case "cdp": {
      // Only what Yolkee's page actions need: looking, clicking, typing, scrolling. Never cookies, storage or the
      // network (Network.*, Storage.*), whatever the service asks for.
      if (!CDP_OK.has(m.method)) throw new Error("Yolkee doesn't use " + String(m.method));
      own(m.tab); await attach(m.tab);
      return await chrome.debugger.sendCommand({tabId: m.tab}, m.method, m.params || {});
    }
    // A second way in, for pages where Chrome won't let us attach (another extension's frame is on the page, e.g. a
    // password manager's menu): plain page actions instead of the debugger. Still only in Yolkee's own tabs.
    case "fn": {   // a page action by name (pagefns.js, made by Yolkee), for tabs Chrome's debugger can't reach
      const tabId = own(m.tab), has = m.arg !== undefined && m.arg !== null;
      await chrome.scripting.executeScript({target: {tabId}, files: ["pagefns.js"]});
      const r = await chrome.scripting.executeScript({target: {tabId}, args: [m.name, has ? m.arg : 0, has],
        func: async (name, arg, has) => {
          const f = (self.PAGEFNS || {})[name];
          if (!f) return {__err: "Unknown page action " + name};
          try { return {v: await (has ? f(arg) : f())}; } catch (e) { return {__err: String(e && e.message || e)}; }
        }});
      const out = r && r[0] ? r[0].result : null;
      if (!out || out.__err) throw new Error("The page didn't let Yolkee read it: " + (out ? out.__err : "no answer"));
      return {value: out.v === undefined ? null : out.v};
    }
    case "fbTap": return run1(own(m.tab), (x, y) => { const el = document.elementFromPoint(x, y); if (!el) return false;
        const o = {bubbles: true, cancelable: true, clientX: x, clientY: y, view: window};
        for (const t of ["pointerdown", "mousedown"]) el.dispatchEvent(new (t.startsWith("pointer") ? PointerEvent : MouseEvent)(t, o));
        if (el.focus) el.focus();
        for (const t of ["pointerup", "mouseup", "click"]) el.dispatchEvent(new (t.startsWith("pointer") ? PointerEvent : MouseEvent)(t, o));
        return true; }, [m.x, m.y]);
    case "fbType": return run1(own(m.tab), (text, key) => { const el = document.activeElement;
        if (text) document.execCommand("insertText", false, text);
        if (key === "Backspace") document.execCommand("delete");
        if (key === "Enter") { for (const t of ["keydown", "keypress", "keyup"]) el?.dispatchEvent(new KeyboardEvent(t, {key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true}));
          if (el?.form) { el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit(); } }
        if (key === "Tab") { const f = [...document.querySelectorAll("input,select,textarea,button,a[href],[tabindex]:not([tabindex='-1'])")].filter(e => e.offsetParent !== null && !e.disabled);
          const i = f.indexOf(el); if (f[i + 1]) f[i + 1].focus(); }
        return true; }, [m.text || "", m.key || ""]);
    case "fbScroll": return run1(own(m.tab), dy => { (document.scrollingElement || document.body).scrollBy(0, dy); return true; }, [m.dy || 0]);
    case "fbBlur": return run1(own(m.tab), () => { document.activeElement?.blur?.(); document.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true})); return true; }, []);
    case "fbSize": return run1(own(m.tab), () => ({w: innerWidth, h: innerHeight}), []);
    case "winState": return {state: await winState(own(m.tab))};
    case "live": { const tabId = own(m.tab); if (m.on) await liveOn(tabId, m); else await liveOff(tabId); return {}; }
    case "fbShot": { const tabId = own(m.tab);
        try { await attach(tabId);                     // the page itself, whatever tab is in front of that window
              const r = await chrome.debugger.sendCommand({tabId}, "Page.captureScreenshot", {format: "jpeg", quality: 55});
              if (r && r.data) return {data: r.data}; } catch {}
        const t = await chrome.tabs.get(tabId);      // no debugger: bring it to the front of its own window, then look
        if (!t.active) { try { await chrome.tabs.update(tabId, {active: true}); await new Promise(r => setTimeout(r, 150)); } catch {} }
        const url = await chrome.tabs.captureVisibleTab(t.windowId, {format: "jpeg", quality: 55}); return {data: url.split(",")[1] || ""}; }
    case "mobile": { const tabId = own(m.tab); await attach(tabId);   // taken over on a phone: the site's phone layout
        if (m.on) {
          await chrome.debugger.sendCommand({tabId}, "Emulation.setDeviceMetricsOverride",
            {width: Math.max(320, Math.min(500, m.w || 390)), height: Math.max(480, Math.min(1000, m.h || 760)), deviceScaleFactor: 3, mobile: true});
          await chrome.debugger.sendCommand({tabId}, "Emulation.setTouchEmulationEnabled", {enabled: true, maxTouchPoints: 5});
          await chrome.debugger.sendCommand({tabId}, "Emulation.setUserAgentOverride",
            {userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"});
        } else {
          for (const c of ["Emulation.clearDeviceMetricsOverride"]) { try { await chrome.debugger.sendCommand({tabId}, c, {}); } catch {} }
          try { await chrome.debugger.sendCommand({tabId}, "Emulation.setTouchEmulationEnabled", {enabled: false}); } catch {}
          try { await chrome.debugger.sendCommand({tabId}, "Emulation.setUserAgentOverride", {userAgent: ""}); } catch {}
        }
        return {}; }
    default: throw new Error("Unknown command");
  }
}

async function run1(tabId, func, args) {
  const r = await chrome.scripting.executeScript({target: {tabId}, func, args});
  return {value: r && r[0] ? r[0].result : null};
}

// Yolkee's window closed while it was working: it comes back by itself, behind your windows, on the same pages,
// and each task follows its page into the new tab (Chrome lets no extension stop a window closing, so it returns)
const lastUrl = {}, reopen = [];
chrome.tabs.onUpdated?.addListener((id, ch, t) => { if (mine.has(id) && t.url && /^https?:/.test(t.url)) lastUrl[id] = t.url; });
chrome.tabs.onRemoved.addListener((id, info) => {
  if (info && info.isWindowClosing && info.windowId === win && mine.has(id) && lastUrl[id] && Date.now() - (idle[id] || 0) < 180000)
    reopen.push({old: id, url: lastUrl[id]});
  if (mine.delete(id)) saveMine();
});
chrome.windows.onRemoved?.addListener(async id => {
  if (id !== win) return;
  win = null; group = null;
  const back = reopen.splice(0);
  if (!back.length) return;
  try {
    const w = await chrome.windows.create({url: back.map(b => b.url), focused: false, width: 1280, height: 860, left: 60, top: 60});
    win = w.id;
    w.tabs.forEach((t, i) => { mine.add(t.id); next[back[i].old] = t.id; idle[t.id] = Date.now(); grouped(t.id); });
    saveMine();
  } catch {}
});
// The window you're in (Yolkee, say), so a page Yolkee works on never takes your place
chrome.windows.onFocusChanged?.addListener(id => { if (id !== chrome.windows.WINDOW_ID_NONE && id !== win) yours = id; });
// A Yolkee page opens another (a "Sign in" link with target=_blank, a login pop-up): it's Yolkee's too.
// It joins the assistant window, the chat shows it, and your window stays in front.
chrome.tabs.onCreated?.addListener(async t => {
  if (t.openerTabId == null || !mine.has(t.openerTabId)) return;
  mine.add(t.id); next[t.openerTabId] = t.id; saveMine();
  try {
    const w = await chrome.windows.get(t.windowId);
    if (win != null && t.windowId !== win && w.type === "normal") await chrome.tabs.move(t.id, {windowId: win, index: -1});
    await grouped(t.id);
  } catch {}
  if (yours != null) for (const ms of [0, 150, 500]) setTimeout(() => chrome.windows.update(yours, {focused: true}).catch(() => {}), ms);
});
const newest = id => { let n = id, k = 0; while (next[n] != null && mine.has(next[n]) && k++ < 10) n = next[n]; return n; };
chrome.debugger.onDetach.addListener(src => { delete idle[src.tabId]; delete live[src.tabId]; });
chrome.alarms.create("yolkee", {periodInMinutes: 0.5});
chrome.alarms.onAlarm.addListener(async () => {
  connect();
  for (const [t, at] of Object.entries(live))     // nobody watching any more (Yolkee renews it while you are)
    if (Date.now() - at > 30000) await liveOff(+t);
  for (const [t, at] of Object.entries(idle))     // let go of a tab after a few quiet seconds (Chrome's bar goes away)
    if (!(t in live) && Date.now() - at > 15000) { delete idle[t]; try { await chrome.debugger.detach({tabId: +t}); } catch {} }
});
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(connect);
loadMine().then(connect);
