const CT={list:[],icons:{},colors:{},cur:null};   // your own tabs (see ctLoad)

const $=s=>document.querySelector(s);
const AI_SHORT={claude:"Claude",codex:"ChatGPT"};
const S={online:false,authed:false,st:null,chatId:null,chats:[],chat:null,msgs:[],open:new Set(),setup:null,ai:null,jobs:{},lastDone:null};
S.chatId=null;   // the Chat tab always opens fresh; earlier conversations are in Activity

/* ---------- Yolkee ---------- */
const PERSONAS={   // personality → colour and voice (rate, pitch)
  calm:{name:"Calm",c:["#9fd0ff","#4c94ff","#2a68f2","#2258e0"],sh:"34,88,224",v:[1,1]},
  sunny:{name:"Sunny",c:["#fff0b8","#ffc94d","#ffa41b","#f28a00"],sh:"240,140,0",v:[1.08,1.18]},
  playful:{name:"Playful",c:["#e7d4ff","#b085ff","#8352ff","#6a35ea"],sh:"110,60,230",v:[1.06,1.12]},
  caring:{name:"Caring",c:["#ffd6e5","#ff94b8","#f45d92","#de4479"],sh:"220,70,120",v:[.96,1.06]},
  direct:{name:"Direct",c:["#c3f7e7","#45d6ac","#16b48b","#0f9874"],sh:"15,150,115",v:[1.12,.92]},
  thoughtful:{name:"Thoughtful",c:["#e1e4ea","#9aa2b0","#69727f","#525a66"],sh:"80,90,105",v:[.92,.95]},
};
const COLORS={   // how it looks, picked by you; the icon, bubbles and header all follow it
  yellow:{name:"Yellow",c:["#fff0b8","#ffd84d","#ffc21b","#f2a800"],sh:"230,165,0"},
  blue:{name:"Blue",c:["#9fd0ff","#4c94ff","#2a68f2","#2258e0"],sh:"34,88,224"},
  purple:{name:"Purple",c:["#e7d4ff","#b085ff","#8352ff","#6a35ea"],sh:"110,60,230"},
  pink:{name:"Pink",c:["#ffd6e5","#ff94b8","#f45d92","#de4479"],sh:"220,70,120"},
  orange:{name:"Orange",c:["#ffe0bf","#ffab5c","#ff8a1f","#ef6f00"],sh:"240,120,20"},
  green:{name:"Green",c:["#d4f7c9","#6fdc7a","#34c759","#239a43"],sh:"40,160,70"},
  rainbow:{name:"Rainbow",c:["#ffd1dc","#ffb86b","#7ed6a0","#7b8cff"],sh:"10,132,255",rainbow:["#ff6f8e","#ffa45e","#ffd54f","#72d39a","#5eaefc","#a283ff"]},
  gray:{name:"Gray",c:["#e1e4ea","#9aa2b0","#69727f","#525a66"],sh:"80,90,105"},
};
function persona(){return PERSONAS[S.st?.agent?.persona]||PERSONAS.calm;}
function look(){let k=S.st?.agent?.color;if(!k)try{k=localStorage.getItem("yolkee.color")||"";}catch{}   // your color everywhere, even before the Mac answers
  return COLORS[k==="teal"?"green":k]||COLORS.yellow;}   // teal retired (too close to green); yellow, a yolk, is the default
const ACCENT={blue:"#2a68f2",purple:"#7a45f0",pink:"#e8457f",orange:"#f07a12",yellow:"#e39400",green:"#2aa84b",teal:"#2aa84b",rainbow:"#0a84ff",gray:"#5f6875"};
function applyAccent(){   // your color is the app's color: buttons, links and your own messages (Rainbow keeps the calm blue)
  let k=S.st?.agent?.color;if(!k)try{k=localStorage.getItem("yolkee.color")||"";}catch{}
  k=k==="teal"?"green":k;const R=document.documentElement.style,dark=THEME.dark(),c=k&&k!=="rainbow"?ACCENT[k]:"";
  if(c){R.setProperty("--tint",c);R.setProperty("--me",c);R.setProperty("--me-ink",k==="yellow"?"#2b2100":"#fff");
    R.setProperty("--tint-soft",`color-mix(in srgb, ${c} ${dark?26:12}%, ${dark?"#000":"#fff"})`);}
  else["--tint","--me","--me-ink","--tint-soft"].forEach(v=>R.removeProperty(v));   // the stylesheet's blue
  const m=document.querySelector('meta[name="theme-color"]');if(m&&!dark)m.setAttribute("content","#f6f6f3");   // the paper, same as the bottom
  dockIcon(k||"yellow");}
function dockIcon(k){   // on the Mac app: the Dock shows Yolkee in your color too (the window app swaps its icon)
  const h=window.webkit?.messageHandlers?.yolkeeMac;if(!h||S.dockColor===k)return;S.dockColor=k;
  fetch("/mac-icon.png?c="+encodeURIComponent(k),{credentials:"same-origin"}).then(r=>r.ok?r.blob():null).then(b=>{if(!b)return;
    const fr=new FileReader();fr.onload=()=>{try{h.postMessage({icon:String(fr.result).split(",")[1]});}catch{}};fr.readAsDataURL(b);}).catch(()=>{S.dockColor="";});}
const RB_CONIC="conic-gradient(from 0deg,#ff6f8e,#ffa45e,#ffd54f,#72d39a,#5eaefc,#a283ff,#ff6f8e)";
function rbRing(dash){   // rainbow progress ring for the 160-box "know" ring: 48 colored arcs, masked by the progress stroke
  const id="r"+Math.random().toString(36).slice(2,8),R=COLORS.rainbow.rainbow.concat([COLORS.rainbow.rainbow[0]]),n=48;
  const mix=(a,b,t)=>{const h=x=>[1,3,5].map(i=>parseInt(x.slice(i,i+2),16)),A=h(a),Bc=h(b);return `rgb(${A.map((v,i)=>Math.round(v+(Bc[i]-v)*t)).join(",")})`;};
  const col=i=>{const f=i/n*(R.length-1),k=Math.floor(f);return mix(R[k],R[Math.min(k+1,R.length-1)],f-k);};
  const arcs=Array.from({length:n},(_,i)=>{const a0=(i/n)*2*Math.PI-Math.PI/2,a1=((i+1.08)/n)*2*Math.PI-Math.PI/2,p=a=>`${(80+74*Math.cos(a)).toFixed(2)} ${(80+74*Math.sin(a)).toFixed(2)}`;
    return `<path d="M${p(a0)} A74 74 0 0 1 ${p(a1)}" stroke="${col(i)}"/>`;}).join("");
  return `<defs><mask id="${id}m"><circle cx="80" cy="80" r="74" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-dasharray="${dash}" transform="rotate(-90 80 80)" class="rb-dash"/></mask></defs>
    <g fill="none" stroke-width="6" opacity=".2">${arcs}</g><g fill="none" stroke-width="6" mask="url(#${id}m)">${arcs}</g>`;}
function yolkee(size=40, state="idle", ck){
  const id="o"+Math.random().toString(36).slice(2,8), P=COLORS[ck]||look(), C=P.c;
  return `<svg class="yolkee ${state}" width="${size}" height="${size}" viewBox="0 0 120 120" aria-hidden="true">
  <defs>
    ${P.rainbow?`<linearGradient id="${id}b" x1="0" y1="0.12" x2="0" y2="0.95">${P.rainbow.map((c,i)=>`<stop offset="${(i/(P.rainbow.length-1)).toFixed(2)}" stop-color="${c}"/>`).join("")}</linearGradient>
      <radialGradient id="${id}h" cx=".36" cy=".26" r=".62"><stop offset="0" stop-color="#fff" stop-opacity=".72"/><stop offset=".45" stop-color="#fff" stop-opacity=".22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
      <radialGradient id="${id}e" cx=".5" cy=".42" r=".62"><stop offset=".62" stop-color="#3a1f6b" stop-opacity="0"/><stop offset="1" stop-color="#3a1f6b" stop-opacity=".26"/></radialGradient>`
      :`<radialGradient id="${id}b" cx=".36" cy=".28" r=".9"><stop offset="0" stop-color="${C[0]}"/><stop offset=".42" stop-color="${C[1]}"/><stop offset=".85" stop-color="${C[2]}"/><stop offset="1" stop-color="${C[3]}"/></radialGradient>`}
    <filter id="${id}z" x="-10%" y="-10%" width="120%" height="120%">
      <feTurbulence type="fractalNoise" baseFrequency="1.4" numOctaves="2" seed="5" result="n"/>
      <feDisplacementMap in="SourceGraphic" in2="n" scale="1.8" result="d"/>
      <feTurbulence type="fractalNoise" baseFrequency="2.6" numOctaves="1" seed="2" result="g"/>
      <feColorMatrix in="g" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .14 -.04" result="s"/>
      <feComposite in="s" in2="d" operator="in" result="s2"/>
      <feMerge><feMergeNode in="d"/><feMergeNode in="s2"/></feMerge>
    </filter>
  </defs>
  <ellipse class="shadow" cx="60" cy="109" rx="34" ry="3.6" fill="rgba(${P.sh},.18)"/>
  <g class="whole"><g class="body">
    ${P.rainbow?`<g filter="url(#${id}z)"><path d="M60 20 C89 20 107 43 107 69 C107 93 87 105 60 105 C33 105 13 93 13 69 C13 43 31 20 60 20 Z" fill="url(#${id}b)"/><path d="M60 20 C89 20 107 43 107 69 C107 93 87 105 60 105 C33 105 13 93 13 69 C13 43 31 20 60 20 Z" fill="url(#${id}e)"/><path d="M60 20 C89 20 107 43 107 69 C107 93 87 105 60 105 C33 105 13 93 13 69 C13 43 31 20 60 20 Z" fill="url(#${id}h)"/></g>`:`<path d="M60 20 C89 20 107 43 107 69 C107 93 87 105 60 105 C33 105 13 93 13 69 C13 43 31 20 60 20 Z" fill="url(#${id}b)" filter="url(#${id}z)"/>`}
    <g class="eyes"><ellipse class="eye l" cx="48.5" cy="62" rx="4.6" ry="7.2" fill="#0e1424"/><ellipse class="eye r" cx="71.5" cy="62" rx="4.6" ry="7.2" fill="#0e1424"/></g>
    <path class="squint" d="M43 63 Q48.5 56.5 54 63 M66 63 Q71.5 56.5 77 63" stroke="#0e1424" stroke-width="3.4" fill="none" stroke-linecap="round"/>
    <path class="shut" d="M43 61 Q48.5 65.5 54 61 M66 61 Q71.5 65.5 77 61" stroke="#0e1424" stroke-width="3.2" fill="none" stroke-linecap="round"/>
  </g></g></svg>`;
}

/* ---------- helpers ---------- */
function esc(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function linkify(s){   // links, email addresses and phone numbers are tappable (call, write, open)
  const keep=[], hold=h=>{keep.push(h);return `\u0001${keep.length-1}\u0002`;};
  let t=esc(s).replace(/\[([^\]\n]{1,60})\]\(\/?#\/([\w\/-]{1,80})\)/g,(_,l,p)=>hold(`<a class="in-link" href="#/${p}">${l}</a>`))   // "See the details": a tap, not raw text
    .replace(/\[([^\]\n]{1,80})\]\((https?:\/\/[^\s)]+)\)/g,(_,l,u)=>hold(`<a href="${u}" target="_blank" rel="noopener noreferrer">${l}</a>`))
    .replace(/https?:\/\/[^\s<>"')\]]+/g,u=>hold(`<a href="${u}" target="_blank" rel="noopener noreferrer">${u.replace(/^https?:\/\/(www\.)?/,"").slice(0,48)}${u.length>56?"…":""}</a>`));
  t=t.replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g,e=>hold(`<a href="mailto:${e}">${e}</a>`));
  t=t.replace(/(?<![\w+])(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?!\d)|(?<![\w+])\+\d{1,3}[\s.-]?\d[\d\s.-]{6,14}\d(?!\d)/g,
    p=>hold(`<a href="tel:${p.replace(/[^\d+]/g,"")}">${p}</a>`));
  return t.replace(/\*\*([^*]+)\*\*/g,"<b>$1</b>").replace(/\u0001(\d+)\u0002/g,(_,i)=>keep[+i]);}
function dayWord(d){d=d instanceof Date?d:new Date(d);if(isNaN(d))return "";const n=new Date(),k=x=>x.toDateString();
  if(k(d)===k(n))return "Today";if(k(d)===k(new Date(n-864e5)))return "Yesterday";if(k(d)===k(new Date(+n+864e5)))return "Tomorrow";
  return d.toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric",...(d.getFullYear()!==n.getFullYear()?{year:"numeric"}:{})});}
function fmtWhen(x,timeToo=true){const d=typeof x==="number"?new Date(x<1e12?x*1000:x):new Date(x);if(isNaN(d))return String(x||"");
  const day=dayWord(d),t=d.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
  return !timeToo?day:/^(Today|Yesterday|Tomorrow)$/.test(day)?`${day} ${t}`:`${day} · ${t}`;}
function when(ts){const d=new Date(ts*1000),n=new Date();if(d.toDateString()===n.toDateString())return d.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});const y=new Date(n-864e5);if(d.toDateString()===y.toDateString())return"Yesterday";return d.toLocaleDateString("en-US",{month:"short",day:"numeric"});}
function size(n){return n<1024?n+" B":n<1048576?(n/1024).toFixed(0)+" KB":(n/1048576).toFixed(1)+" MB";}
function name(){return S.st?.agent?.name||"Yolkee";}
function aiLabel(a){return S.st?.ai_labels?.[a]||AI_SHORT[a]||a||"";}
function aiShort(a){if(!a)return"";if(AI_SHORT[a])return AI_SHORT[a];const l=aiLabel(a);return l.split(" · ")[0];}
let toastT;
// A problem always comes with the way out: errors that name a fix get a button that does it.
// a page that couldn't load: the sleepy mascot, what happened, and Try Again (plus the fix when there is one)
function failHTML(e){const m=String(e?.message||e||""),net=/load failed|failed to fetch|networkerror|can.t reach|aborted/i.test(m),fx=fixFor(m);
  return `<div class="fail">${yolkee(80,"sleep")}<b>${net?"Couldn't reach your Mac":"That didn't load"}</b><small>${esc(net?"It may be asleep or offline.":m)}</small>
    <div class="fail-b">${fx&&fx.label!=="Try Again"?`<button class="btn-wide" data-ffix>${esc(fx.label)}</button>`:""}<button class="btn-wide ${fx&&fx.label!=="Try Again"?"alt":""}" data-fretry>Try Again</button></div></div>`;}
function failBind(el,retry){const b=el.querySelector("[data-fretry]");if(b)b.onclick=()=>{b.disabled=true;b.textContent="Trying…";retry();};
  const f=el.querySelector("[data-ffix]");if(f){const fx=fixFor(el.querySelector(".fail small")?.textContent||"");if(fx)f.onclick=fx.fn;}}
function fixFor(m){m=String(m||"");
  const toProfile=id=>()=>{nav("#/yolkee");setTimeout(()=>$(id)?.scrollIntoView({behavior:"smooth",block:"center"}),450);};
  if(/web browser (is off|isn.t installed)|browser is off/i.test(m))return {label:"Turn On",fn:()=>flip("browser",true)};
  if(/private link is off/i.test(m))return {label:"Set Up",fn:toProfile("#pf-devices")};
  if(/voice is off/i.test(m))return {label:"Turn On",fn:()=>flip("voice",true)};
  if(/face id lock/i.test(m))return {label:"Turn On",fn:()=>flip("dev:face",true)};
  if(/screen view is off/i.test(m))return {label:"Turn On",fn:()=>flip("screen",true)};
  if(/isn.t allowed to use|privacy & security|allow (calendar|mail|contacts|reminders)|permission|location isn.t known/i.test(m))return {label:"Allow",fn:()=>allowAllSheet()};
  if(/connected apps|isn.t connected/i.test(m))return {label:"Open",fn:()=>{nav("#/accounts");}};
  if(/address/i.test(m)&&/add|missing|need/i.test(m))return {label:"Add",fn:toProfile("#aboutYou")};
  if(/load failed|failed to fetch|networkerror|can.t reach|timed out|something went wrong/i.test(m))return {label:"Try Again",fn:()=>{try{reloadTab();}catch{route();}}};
  return null;}
// Never show a browser's technical error ("The string did not match the expected pattern", "Load failed"…):
// say it like a person, and quietly note the real one in the Mac's log so it can be fixed
function clientLog(m){try{fetch("/api/client-log",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":"application/json"},body:JSON.stringify({m:String(m).slice(0,300),h:location.hash})});}catch{}}   // into the Mac's log
function human(m){m=String(m??"");
  if(/did not match the expected pattern|SyntaxError|Unexpected (token|end)|JSON|is not (a function|an object|defined)|undefined|null|Cannot read|TypeError|DOMException|InvalidStateError|NotSupportedError|AbortError/i.test(m)){
    clientLog("toast: "+m.slice(0,300));
    return "That didn't work. Please try again.";}
  if(/Load failed|Failed to fetch|NetworkError|network connection|timed out/i.test(m))return `Can't reach ${typeof name==="function"?name():"Yolkee"} on your Mac right now. Try again in a moment.`;
  return m;}
function toast(m,good,act){
  // a dropped connection isn't a pop-up: the top already says "away", and it catches up by itself when it's back
  if(!good&&/Load failed|Failed to fetch|NetworkError|network connection|timed out|can.t reach/i.test(String(m??""))){try{macLost();}catch{}return;}
  m=human(m);const l=$("#layer");l.querySelectorAll(".toast").forEach(t=>t.remove());const t=document.createElement("div");t.className="toast";
  if(!good&&act===undefined)act=fixFor(m);
  t.innerHTML=(good?yolkee(26,"happy"):"")+`<span>${esc(m)}</span>`+(act?`<button class="toast-act">${esc(act.label)}</button>`:"");
  if(act)t.querySelector(".toast-act").onclick=e=>{e.stopPropagation();t.remove();act.fn();};
  l.appendChild(t);clearTimeout(toastT);toastT=setTimeout(()=>t.remove(),act?6500:3200);}
/* pages open instantly: show what we had a moment ago, then quietly swap in the fresh answer */
const MEM={};
async function apiFast(path,onNew){
  const c=MEM[path];
  if(c){if(Date.now()-c.t>3000){api(path).then(j=>{const js=JSON.stringify(j),old=c.js;MEM[path]={v:j,js,t:Date.now()};if(js!==old&&onNew)onNew(j);}).catch(()=>{});}
    return c.v;}
  const j=await api(path);MEM[path]={v:j,js:JSON.stringify(j),t:Date.now()};return j;
}
function memDrop(prefix){for(const k of Object.keys(MEM))if(k.startsWith(prefix))delete MEM[k];}
/* ---------- This phone keeps its own copy of every page you open, so the app still opens when the Mac is off.
   Kept in this browser only (never uploaded). Not kept: passwords, wallet, money, the private-info vault, health
   documents, approvals. Turn off under Profile; forgotten when you sign out. ---------- */
const DEV={
  // kept for offline: everyday pages only. Never lab results, mental health, insurance, your profile, money or passwords
  ok:p=>/^\/api\/(state|tabs|chats|home|daily|weather|feed|mail-important|mail|messages|goals|food|shopping|purchases|travel|booking|news|briefing|notebook|calendar|health\/(overview|meals|metric|me|wearables)|friends|people|style|snapshot)(\/|\?|$)/.test(p)&&!/\/(search|stream|audio|photo)\b/.test(p),
  off(){return store.get("yolkee.snapoff")==="1";},
  idx(){try{return JSON.parse(store.get("yolkee.devidx")||"{}");}catch{return {};}},
  has(prefix){return Object.keys(this.idx()).some(k=>k.startsWith(prefix));},
  open(){return this._db||(this._db=new Promise((res,rej)=>{if(!window.indexedDB)return rej(new Error("no idb"));const r=indexedDB.open("yolkee-device",1);
    r.onupgradeneeded=()=>r.result.createObjectStore("api");r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);}));},
  async tx(mode,fn){const db=await this.open();return new Promise((res,rej)=>{const t=db.transaction("api",mode),q=fn(t.objectStore("api"));t.oncomplete=()=>res(q?.result);t.onerror=()=>rej(t.error);});},
  async put(p,v){if(this.off())return;try{await this.tx("readwrite",o=>o.put({v,t:Date.now()},p));const i=this.idx();i[p]=Date.now();
    const keep=Object.entries(i).sort((a,b)=>b[1]-a[1]),drop=keep.slice(600);if(drop.length)await this.tx("readwrite",o=>{drop.forEach(([k])=>o.delete(k));});
    store.set("yolkee.devidx",JSON.stringify(Object.fromEntries(keep.slice(0,600))));}catch{}},
  async get(p){try{const c=await this.tx("readonly",o=>o.get(p));if(c&&Date.now()-(c.t||0)>14*864e5){this.tx("readwrite",o=>o.delete(p)).catch(()=>{});return null;}return c;}catch{return null;}},   // two weeks, then gone
  async patch(p,fn){const c=await this.get(p);if(c){try{fn(c.v);await this.tx("readwrite",o=>o.put(c,p));}catch{}}},
  async clear(){store.set("yolkee.devidx",null);try{await this.tx("readwrite",o=>o.clear());}catch{}},
};
/* small things you do with the Mac off wait here and go through when it's back (nothing that sends, buys or deletes) */
const WQ={
  ok:p=>/^\/api\/goals\/[\w-]+\/check$/.test(p),
  q(){try{return JSON.parse(store.get("yolkee.wq")||"[]");}catch{return [];}},
  add(path,body){const q=WQ.q().filter(x=>!(x.path===path));q.push({path,body,ts:Date.now()});store.set("yolkee.wq",JSON.stringify(q));
    const g=path.match(/^\/api\/goals\/([\w-]+)\/check$/);
    if(g){let st="";try{st=JSON.parse(body||"{}").status||"";}catch{}
      DEV.patch("/api/goals",v=>{const it=[...(v.goals||[])].find(x=>String(x.id)===g[1]);if(it)it.today=st;});memDrop("/api/goals");}
    toast("Saved. Syncs when your Mac is back.",true);},
  async flush(){const q=WQ.q();if(!q.length||WQ.busy)return 0;WQ.busy=true;let n=0;
    try{for(const it of q){try{await api(it.path,{method:"POST",body:it.body,_noq:true});n++;}catch(e){if(!e.status)break;}
      store.set("yolkee.wq",JSON.stringify(WQ.q().filter(x=>!(x.path===it.path&&x.ts===it.ts))));}}finally{WQ.busy=false;}
    if(n)memDrop("/api/goals");return n;}};
async function api(path,opts={}){
  const get=!opts.method||opts.method==="GET", keep=get&&DEV.ok(path), t0=Date.now();
  let r;
  try{const ac=keep&&S.online!==true&&DEV.idx()[path]?new AbortController():null, tm=ac&&setTimeout(()=>ac.abort(),4000);   // Mac known off: don't hang, use the copy
    r=await fetch(path,{credentials:"same-origin",...(ac?{signal:ac.signal}:{}),...opts,headers:{"X-Yolkee":"1","Content-Type":"application/json",...(opts.headers||{})}});
    if(tm)clearTimeout(tm);
    if(r.status>=502&&r.status<=504)throw new TypeError("Load failed");}
  catch(e){
    if(keep){const c=await DEV.get(path);if(c){macLost();S.saved=Math.min(S.saved||Infinity,c.t);paint();return c.v;}}
    if(!get&&!opts._noq&&WQ.ok(path)){WQ.add(path,opts.body);return {ok:true,queued:true};}
    throw e.name==="AbortError"?new TypeError("Load failed"):e;}
  const sv=+(r.headers?.get?.("X-Yolkee-Saved")||0)||0;   // iPhone app: the Mac is off, this is the copy the phone kept
  if(sv){macLost();S.saved=Math.min(S.saved||Infinity,sv);paint();}
  let j={};try{j=await r.json();}catch{}
  if(r.status===401){S.authed=false;DEV.clear();store.set("yolkee.snap",null);store.set("yolkee.views",null);store.set("yolkee.fy",null);FY=null;route();throw new Error("Please sign in");}   // signed out: forget what was kept
  if(r.status===423){if(!S.locked&&t0>(S.unlockedAt||0)){S.locked=true;route();}throw new Error("Locked");}   // sent before you unlocked: stale, not a new lock
  if(!r.ok){const e=new Error(j.error||j.message||("Something went wrong ("+r.status+")"));e.data=j;e.status=r.status;throw e;}
  if(keep&&!sv)DEV.put(path,j);
  return j;
}
const post=(p,b={})=>{if(/^\/api\/(money|friends|profile|identity|vault|briefing|style)/.test(p))memDrop("/api/"+p.split("/")[2]);return api(p,{method:"POST",body:JSON.stringify(b)});}, del=p=>{memDrop(p.split("/").slice(0,3).join("/"));return api(p,{method:"DELETE"});};
function setChat(id){if(id!==S.chatId){S.chat=null;S.msgs=[];}if(id)S.chatCtx=null;S.chatId=id;}

/* action sheet + sheet */
function actionSheet({title,message,actions}){
  const l=$("#layer"), scrim=document.createElement("div"), box=document.createElement("div");
  scrim.className="scrim"; box.className="asheet";
  const main=actions.filter(a=>a.style!=="cancel"), cancel=actions.find(a=>a.style==="cancel")||{label:"Cancel"};
  box.innerHTML=`<div class="grp">${title||message?`<div class="msg">${title?`<b>${esc(title)}</b>`:""}${esc(message||"")}</div>`:""}${main.map((a,i)=>`<button data-i="${i}" class="${a.style||""}">${esc(a.label)}</button>`).join("")}</div><div class="grp" style="background:none;backdrop-filter:none"><button class="cancel">${esc(cancel.label)}</button></div>`;
  const close=()=>{scrim.remove();box.remove();};
  scrim.onclick=()=>{close();cancel.fn&&cancel.fn();}; box.querySelector(".cancel").onclick=()=>{close();cancel.fn&&cancel.fn();};
  box.querySelectorAll("[data-i]").forEach(b=>b.onclick=()=>{close();const f=main[+b.dataset.i].fn;   // a failure says why, never silence
    if(f)Promise.resolve().then(f).catch(e=>toast(e?.message||"Something went wrong."));});
  l.append(scrim,box);
}
// Birthday: type it any way ("March 14", "3/14", "14 Mar", "3\u670814\u65e5"); no year needed. Remove it if it's wrong.
const MONTHS=[...Array(12)].map((_,i)=>new Date(2000,i,15).toLocaleDateString("en-US",{month:"long"}));
function bdayParse(t){t=String(t||"").trim().toLowerCase();if(!t)return "";let m=0,d=0,x;
  if((x=t.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$/)))[m,d]=[+x[2],+x[3]];
  else if((x=t.match(/(\d{1,2})\s*\u6708\s*(\d{1,2})/)))[m,d]=[+x[1],+x[2]];
  else if((x=t.match(/^(\d{1,2})\s*[-/.]\s*(\d{1,2})(?:\s*[-/.]\s*\d{2,4})?$/)))[m,d]=[+x[1],+x[2]];
  else{const mi=MONTHS.findIndex((n,k)=>t.includes(n.toLowerCase().slice(0,3))||t.includes(new Date(2000,k,15).toLocaleDateString("en-US",{month:"short"}).toLowerCase()));
    const dn=t.match(/\d{1,2}/);if(mi>=0&&dn)[m,d]=[mi+1,+dn[0]];}
  if(!(m>=1&&m<=12&&d>=1&&d<=new Date(2000,m,0).getDate()))return null;
  return `${String(m).padStart(2,"0")}-${String(d).padStart(2,"0")}`;}
const bdayLabel=v=>{const [m,d]=String(v||"").split("-").map(Number);return m&&d?`${MONTHS[m-1]} ${d}`:"";};
function bornParse(t){t=String(t||"").trim();if(!t)return "";const y=(t.match(/(19|20)\d\d/)||[])[0];if(!y)return null;
  const md=bdayParse(t.replace(/^\s*(19|20)\d\d\s*[-/.]\s*/,"").replace(/[,\s/.-]*(19|20)\d\d\s*\u5e74?/,"").trim());return md?`${y}-${md}`:null;}
function bdaySheet(who,cur,save){
  sheet({title:"Birthday",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list">
      <div class="row"><span class="txt"><b>${esc(who||"")}</b></span></div>
      <div class="row"><input class="cal-name" id="bdT" value="${esc(bdayLabel(cur))}" placeholder="e.g. March 14" autocomplete="off" enterkeyhint="done"></div></div>
      <p class="foot" id="bdP"></p>
      ${cur?`<div class="list" style="margin-top:12px"><button class="row tap" id="bdDel"><span class="txt"><b style="color:var(--red);font-weight:400">Remove Birthday</b></span></button></div>`:""}</div>`,
    onOpen:(sh,close)=>{const inp=sh.querySelector("#bdT"),p=sh.querySelector("#bdP");
      const show=()=>{const v=bdayParse(inp.value);p.textContent=v?`Saves as ${bdayLabel(v)}`:inp.value.trim()?"Try something like March 14 or 3/14":"";p.style.color=v===null?"var(--red)":"";};
      inp.oninput=show;show();setTimeout(()=>inp.focus(),80);
      inp.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();sh.querySelector(".navbtn.r").click();}};
      const dl=sh.querySelector("#bdDel");if(dl)dl.onclick=()=>{close();save("");};},
    onRight:sh=>{const v=bdayParse(sh.querySelector("#bdT").value);if(v===null){toast("Try something like March 14");return false;}save(v);}});}
async function copyText(text){   // the clipboard, or the page's own copy where it isn't allowed, or a sheet to hold and copy
  try{await navigator.clipboard.writeText(text);return true;}catch{}
  const t=document.createElement("textarea");t.value=text;t.readOnly=true;t.style.cssText="position:fixed;top:0;left:0;opacity:0;font-size:16px";
  document.body.appendChild(t);t.focus();t.setSelectionRange(0,text.length);let ok=false;try{ok=document.execCommand("copy");}catch{}t.remove();
  if(!ok)copySheet(text);return ok;}
function copySheet(text){sheet({title:"Copy",left:"Done",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:12px 16px"><textarea class="inp" readonly rows="3" style="width:100%;resize:none">${esc(text)}</textarea></div><p class="foot">Press and hold to copy.</p></div>`,
  onOpen:sh=>{const t=sh.querySelector("textarea");setTimeout(()=>{t.focus();t.select();},50);}});}
function sheet({title,left="Cancel",right,onRight,body,onOpen,share}){
  const l=$("#layer"), scrim=document.createElement("div"), sh=document.createElement("div");
  scrim.className="scrim"; sh.className="sheet";
  sh.innerHTML=`<div class="grabber"></div><div class="sheet-nav"><button class="navbtn l">${esc(left)}</button><b>${esc(title||"")}</b>${right?`<button class="navbtn r">${esc(right)}</button>`:share?`<button class="navbtn r icon sh-btn" aria-label="Share">${I(SHARE_I)}</button>`:"<span></span>"}</div><div class="sheet-body">${body}</div>`;
  const close=()=>{scrim.remove();sh.remove();};
  scrim.onclick=close; sh.querySelector(".l").onclick=close;
  if(right) sh.querySelector(".r").onclick=async()=>{ let ok;   // a failure says why and keeps the sheet open
    try{ok=await onRight?.(sh);}catch(e){toast(e?.message||"Something went wrong.");return;} if(ok!==false) close(); };
  else if(share) sh.querySelector(".sh-btn").onclick=()=>share(sh);
  l.append(scrim,sh); onOpen?.(sh,close); return {el:sh,close};
}
// One way to remove anything, everywhere: swipe a row left to reveal Delete (like Mail), or long-press / right-click it.
// Swiping a row never moves the page; a sideways swipe anywhere else opens the side drawer.
function swipeable(el, onDelete, msg){
  const front=el.querySelector(".front"), del=el.querySelector(".del"), label=(del?.textContent||"Delete").trim();
  const ask=()=>msg===false?onDelete():actionSheet({message:msg||"",   // false: onDelete asks for itself
    actions:[{label,style:"destructive",fn:onDelete},{label:"Cancel",style:"cancel"}]});
  let t=null,fired=false,x0=0,y0=0,dx=0,open=false,horiz=null;
  const shut=()=>{open=false;front.style.transition="";front.style.transform="";el.classList.remove("open");};
  front.addEventListener("touchstart",e=>{fired=false;x0=e.touches[0].clientX;y0=e.touches[0].clientY;dx=0;horiz=null;front.style.transition="none";clearTimeout(t);
    t=setTimeout(()=>{if(horiz)return;fired=true;try{navigator.vibrate?.(10);}catch{}ask();},480);},{passive:true});
  front.addEventListener("touchmove",e=>{const mx=e.touches[0].clientX-x0,my=e.touches[0].clientY-y0;
    if(horiz===null&&(Math.abs(mx)>8||Math.abs(my)>8)){horiz=Math.abs(mx)>Math.abs(my);clearTimeout(t);}
    if(!horiz)return;dx=Math.min(0,mx+(open?-84:0));front.style.transform=`translateX(${Math.max(dx,-120)}px)`;},{passive:true});
  front.addEventListener("touchend",()=>{clearTimeout(t);front.style.transition="";if(horiz){fired=true;open=dx<-42;front.style.transform=open?"translateX(-84px)":"";el.classList.toggle("open",open);}
    setTimeout(()=>{horiz=null;},0);},{passive:true});
  front.addEventListener("click",e=>{if(fired||open){e.preventDefault();e.stopPropagation();fired=false;if(open)shut();}},true);
  front.addEventListener("contextmenu",e=>{e.preventDefault();ask();});
  if(del)del.onclick=()=>{shut();onDelete();};
  el.querySelectorAll(".trash").forEach(x=>x.onclick=e=>{e.stopPropagation();ask();});
}
/* in-app moves replace the page instead of stacking history, so the browser's own swipe never turns pages */
function nav(h){if(location.hash===h)return;try{location.replace(h);}catch{location.hash=h;}}
document.addEventListener("click",e=>{   // the Chat tab: your conversation, from anywhere; tapped again in it, your History
  const ct=e.target.closest?.('.tabs .tab[data-tab="chat"]');if(!ct||e.defaultPrevented)return;e.preventDefault();e.stopPropagation();
  if(inChat()){nav("#/chats");return;}
  nav("#/chat/main");if(location.hash.startsWith("#/chat/main"))route();},true);
document.addEventListener("click",e=>{if(e.defaultPrevented||e.metaKey||e.ctrlKey||e.shiftKey)return;
  const a=e.target.closest?.('a[href^="#/"]');if(!a||a.target)return;e.preventDefault();nav(a.getAttribute("href"));});

/* ---------- status & routing ---------- */
function tab(){const h=location.hash;if(h.startsWith("#/group/"))return"group";if(h.startsWith("#/t/"))return"ct";if(h.startsWith("#/activity"))return"chats";if(h.startsWith("#/yolkee"))return"yolkee";if(h.startsWith("#/accounts"))return"accounts";if(h.startsWith("#/calendar"))return"calendar";if(h.startsWith("#/inbox")||h.startsWith("#/feed"))return"inbox";if(h.startsWith("#/notes"))return"notes";if(h.startsWith("#/drive"))return"drive";if(h.startsWith("#/money"))return"money";if(h.startsWith("#/shopping"))return"shopping";if(h.startsWith("#/food"))return"food";if(h.startsWith("#/health"))return"health";if(h.startsWith("#/goals"))return"goals";if(h.startsWith("#/friends"))return"friends";if(h.startsWith("#/travel"))return"travel";if(h.startsWith("#/news"))return"news";if(h.startsWith("#/insurance"))return"health";if(h.startsWith("#/dev"))return"dev";if(h.startsWith("#/tasks"))return"tasks";if(h.startsWith("#/mac"))return"mac";if(h.startsWith("#/settings")||h.startsWith("#/setup"))return"yolkee";if(h.startsWith("#/chats"))return"chats";if(h.startsWith("#/memory"))return"yolkee";return"chat";}
// Chat is one conversation you keep going (the same on every device); Home is the brief at the top of your day
function inChat(){return tab()==="chat"&&(!!S.chatId||!!S.chatNew);}
function navKey(){const t=tab();return t==="chat"?(inChat()?"chat":"home"):t==="chats"?"chat":t==="settings"?"yolkee":t;}
// the message field: always in Chat (and the Developer's own chat). On other pages it waits behind a small Ask
// button, so the page has the room; tap it (or have something typed) and it comes up, still knowing the page
const NO_ASK=new Set(["mac","yolkee","accounts","settings","group","chats"]);
function composerOn(){return tab()!=="group";}   // asked from any page, it goes to Chat (knowing the page)
function compSync(full){const c=$("#composer"),on=!full&&composerOn();c.hidden=!on;document.body.classList.toggle("chatdock",on);
  const f=$("#askFab");if(f)f.hidden=true;
  if(on)requestAnimationFrame(()=>{try{grow();}catch{}});try{askRowPaint();}catch{}}
function paint(){{const nd=$("#navDev");if(nd)nd.hidden=!S.devm?.on;}
  try{const P=look(),R=document.documentElement.style;R.setProperty("--p-soft",`rgba(${P.sh},.11)`);R.setProperty("--p-rgb",P.sh);R.setProperty("--p1",P.c[1]);applyAccent();}catch{}
  const st=S.st, t=tab(), sub=$("#navSub"), em=sub.querySelector("em");
  const busy=st?.current&&t==="chat"&&S.msgs.some(m=>m.status==="running");
  sub.className=!S.online?"off":(st?.current?"busy":"");
  const agoS=S.saved&&isFinite(S.saved)?OFF.ago(S.saved/1000):"";
  em.textContent=!S.online?(agoS?`Saved ${agoS}`:"Connecting…"):busy?`${name()} is typing…`:"";
  sub.hidden=true;   // nothing under the title: "working…" lives in the message field, and how old the saved copy is, in Profile
  const ob=$("#offline");ob.hidden=S.online!==false||!!(offSnap()||S.saved||(S.chatId&&CHATS.get(S.chatId)));   // something saved: just use it, no banner
  const ago=S.saved&&isFinite(S.saved)?OFF.ago(S.saved/1000):"";
  ob.classList.toggle("soft",!!ago);ob.textContent="Connecting to your Mac…";
  const titles={tasks:"Routines",ct:CT.cur?.title||"",chat:name(),inbox:"Inbox",notes:"Notes",drive:"Drive",calendar:"Calendar",money:"Finance",shopping:"Shopping",food:"Food",health:"Health",goals:"Goals",friends:"People",travel:"Travel",news:"News",insurance:"Insurance",dev:"Developer",mac:"Browser",yolkee:"Profile",accounts:"Accounts",settings:"Settings",chats:"History"};
  if(document.title!=="Yolkee")document.title="Yolkee";   // the window bar shows the app; the page name is already on the page
  const working=!!st?.current;
  const talking=t==="chat"&&(S.msgs||[]).length>0;   // fresh chat: the big hello is the header
  const cs=talking?chatStatus():null;   // under the name: what's going on, honestly (tap: Tasks)
  $("#navTitle").innerHTML=t==="chat"?(talking?`<span class="hd-av">${yolkee(34,working?"typing":cs.c==="need"?"waiting":"idle")}</span><span class="hd-tx"><span class="hd-name">${esc(name())}</span>${cs.t?`<span class="hd-st ${cs.c}" role="link" tabindex="0">${esc(cs.t)}</span>`:""}</span>`:""):esc(titles[t]);
  $("#nav").classList.toggle("chathead",talking);
  document.body.classList.toggle("mac-br",t==="mac"&&S.macSeg==="browser");   // the browser fills the screen: no title bar
  if(t==="chat"&&S.online){sub.hidden=true;em.innerHTML="";sub.className="";}
  $("#navC").classList.toggle("tap",t==="chat");
  updateBadges();
  {try{devLock();}catch{}const inp=$("#input");inp.dataset.ph=t==="dev"&&S.devm?.on?(location.hash.startsWith("#/dev/")?"Answer, or say what to change":"Tell the developer what to change"):AA_SEARCH.has(AA_TAB[t])?`Search or ask ${name()}`:`Ask ${name()}`;if(!inp.disabled&&!S.devTo)inp.placeholder=st?.current?`${name()} is working…`:inChat()&&jobOf(S.chatId)?"Tell it what to do better":inp.dataset.ph;}  $("#mic").setAttribute("aria-label","Talk to "+name());
  $("#tabYolkee").innerHTML=yolkee(26, !S.online?"sleep":st?.current?"typing":"idle");
  {const sy=$("#sideYolkee");if(sy)sy.innerHTML=yolkee(22, !S.online?"sleep":st?.current?"typing":"idle");}   // Profile's little Yolkee in the sidebar
  if($("#drawer"))drawDrawer();
  {const k=navKey();document.querySelectorAll("[data-tab],[data-nav]").forEach(a=>a.classList.toggle("active",(a.dataset.tab||a.dataset.nav)===k));}
  // nav buttons
  // Browser is a tab of its own now (no way "back" to Profile)
  $("#navL").innerHTML="";   // no menu button: swipe right for the drawer, and the page gets the room
  const THEME_I={auto:'<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v17a8.5 8.5 0 0 0 0-17z" fill="currentColor" stroke="none"/>',
    light:'<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>',
    dark:'<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>'};
  $("#navR").innerHTML=t==="yolkee"?`<button class="navbtn icon" id="themeBtn" aria-label="Appearance: ${THEME.get()}">${I(THEME_I[THEME.get()]||THEME_I.auto)}</button>`:inChat()&&S.chatId?`<button class="navbtn icon" id="newBtn" aria-label="New conversation" title="New conversation"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg></button>`:t==="feed"?`<button class="navbtn icon" id="feedRefresh" aria-label="Refresh" style="font-size:22px">↻</button>`:"";
  {const tb=$("#themeBtn");if(tb)tb.onclick=()=>{const nx={auto:"light",light:"dark",dark:"auto"}[THEME.get()]||"auto";THEME.set(nx);
    tb.innerHTML=I(THEME_I[nx]);tb.setAttribute("aria-label","Appearance: "+nx);toast({auto:"Automatic",light:"Light",dark:"Dark"}[nx],true);};}
  const nb=$("#newBtn"); if(nb) nb.onclick=async()=>{try{const j=await post("/api/chats/main",{id:"new"});S.mainChat=j.main;setChat(j.main);nav("#/chat/"+j.main);setTimeout(()=>$("#input").focus(),80);}catch(e){toast(e.message);}};   // this one stays in History: no need to ask
  document.body.classList.toggle("grouped",t!=="chat");
}
function clearChats(){actionSheet({message:"Delete all chats? Nothing is sent.",actions:[{label:"Clear All",style:"destructive",fn:async()=>{try{const j=await post("/api/activity/clear");toast(j.deleted?"Cleared":"Nothing to clear",true);setChat(null);S.chats=[];CHATS.all&&store.set("yolkee.chats","{}");if(tab()==="chats")showChatsPage();loadSideChats();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});}
function macLost(){if(S.online!==false){S.online=false;paint();}   // a request fell back to the kept copy: check the Mac again soon,
  if(!macLost.t)macLost.t=setTimeout(()=>{macLost.t=0;ping();},1500);}   // so "Offline" never sticks once it answers again
async function ping(){const was=S.online,t0=Date.now();try{const ac=new AbortController(),tm=setTimeout(()=>ac.abort(),12000);   // Tailscale on cellular can take a few seconds to wake
  const j=await (await fetch("/api/ping",{cache:"no-store",signal:ac.signal})).json();clearTimeout(tm);S.online=true;S.authed=j.authed;
  store.set("yolkee.wasAuthed",j.authed?"1":null);
  if(j.build){if(S.build&&j.build!==S.build){store.set("yolkee.updated","1");pageReload();return;}S.build=j.build;newCheck();}
  if(j.locked&&!S.locked&&t0>(S.unlockedAt||0)){S.locked=true;route();}
  updShow(j.upd||null);if(j.upd){clearTimeout(ping.fast);ping.fast=setTimeout(ping,1500);}}   // an update going on: watch it closely
  catch{S.online=false;if(UPD.last&&UPD.last.pct>=85)updShow({...UPD.last,step:"Restarting",pct:98,restarting:true});}paint();
  if(S.online&&S.authed===false){store.set("yolkee.snap",null);store.set("yolkee.views",null);store.set("yolkee.fy",null);store.set("yolkee.queue",null);store.set("yolkee.wq",null);DEV.clear();}   // signed out: forget the copy
  if(S.online&&S.saved){S.saved=0;paint();}
  if(S.online&&S.authed&&!was)WQ.flush().then(n=>{if(n){toast(`Your Mac is back. Synced ${n} change${n>1?"s":""}.`,true);if(tab()==="goals")loadGoals();}});
  if(S.online&&S.authed&&(S.offView||was===false)){if(S.offView)route();OFF.flush();OFF.save();}
  if(!S.online&&was&&OFF.snap()&&!S.offView)route();
  clearTimeout(ping.again);if(!S.online){ping.n=(ping.n||0)+1;ping.again=setTimeout(ping,Math.min(15000,2000*ping.n));}else ping.n=0;}   // away: try again soon, not in 30 s
const TINTS={yellow:["#e07b00","#ff9f2e"],orange:["#ea6a00","#ff8c2e"],blue:["#2a68f2","#4c91ff"],purple:["#7a4af0","#a585ff"],
  pink:["#d93f74","#ff7aa5"],green:["#23964a","#4cc76a"],teal:["#23964a","#4cc76a"],rainbow:["#0a7aff","#409cff"],gray:["#5d6573","#a7aebb"]};
function applyLook(){   // only when you chose an accent in Profile; otherwise the calm system blue
  try{if(S.st?.agent)window.YOLKEE_NATIVE?.icon?.(S.st.agent.color||"yellow");}catch{}   // iPhone app: the Home Screen icon follows
  const k=S.st?.agent?.accent||""; if(!TINTS[k]){["--tint","--me","--tint-soft","--me-ink"].forEach(v=>document.documentElement.style.removeProperty(v));return;}
  const t=TINTS[k], dark=THEME.dark(), c=dark?t[1]:t[0];
  const r=document.documentElement.style, sh=(COLORS[k]||COLORS.yellow).sh;
  r.setProperty("--tint",c);r.setProperty("--me",c);r.setProperty("--tint-soft",`rgba(${sh},${dark?.22:.12})`);
  r.setProperty("--me-ink",dark&&["yellow","orange"].includes(k)?"#1f1406":"#ffffff");}
let warmed=false;
function warmPages(){if(warmed)return;warmed=true;setTimeout(()=>{["/api/connectors","/api/logins","/api/accounts","/api/identity"].forEach(p=>apiFast(p).catch(()=>{}));},2500);}
function pageReload(){   // never under the user's fingers: only with nothing typed and nothing open, else when they leave
  const busy=()=>!!(document.querySelector(".sheet,.sheet-bg,.action-sheet,.asheet,#callView")||[...document.querySelectorAll("textarea,input[type=text],input:not([type])")].some(e=>e.value&&e.value.trim()));
  if(CALL.on)return setTimeout(pageReload,5000);   // on a call: never, not even when the phone locks; after you hang up
  if(!busy())return setTimeout(()=>{if(!busy())location.reload();else pageReload();},1500);
  if(!pageReload.wait){pageReload.wait=true;document.addEventListener("visibilitychange",()=>{if(document.hidden&&!CALL.on)location.reload();},{once:true});}
}
function pageIsCurrent(want){   // the iPhone app fetches the new page while showing the kept one: give it time, try 3 times, never loop
  const have=document.querySelector('meta[name="yolkee-page"]')?.content||"";
  if(have===want)return true;
  let t={};try{t=JSON.parse(sessionStorage.getItem("yolkee.pageTry")||"{}");}catch{return true;}
  const n=t.tag===want?t.n:0;if(n>=3)return true;
  try{sessionStorage.setItem("yolkee.pageTry",JSON.stringify({tag:want,n:n+1}));}catch{return true;}
  pageIsCurrent.wait=location.protocol==="yolkee:"?[6000,15000,30000][n]:0;
  return false;
}
// loadState also fetches, once, the shortcuts above Chat's field and the pages kept on Home, current from the Mac
async function loadState(){try{S.st=await api("/api/state");setTimeout(()=>{try{tabDots();}catch{}},1500);if(S.st.you)S.youName=S.st.you;if(!S.askLoaded){S.askLoaded=1;askLoad();loadTabOrder();}try{if(S.st?.agent?.color)localStorage.setItem("yolkee.color",S.st.agent.color);}catch{}S.stFresh=!!S.online;store.set("yolkee.st",JSON.stringify(S.st));applyLook();warmPages();if(S.st.onboarded&&!S.knowAsked){S.knowAsked=1;knowInvite();}   /* once per open, so Home has the answer before it draws */if(!S.chromeAt||Date.now()-S.chromeAt>60000){S.chromeAt=Date.now();api("/api/chrome").then(c=>{S.chrome=c;}).catch(()=>{});}
  if(S.st.version){if(S.ver&&S.ver!==S.st.version){pageReload();return;}S.ver=S.st.version;}   // Mac updated: phones follow
  if(S.st.page&&!pageIsCurrent(S.st.page)){setTimeout(pageReload,pageIsCurrent.wait);if(pageIsCurrent.wait)paint();return;}   // an older page kept on this phone: get the new one
  paint();}catch{}}
// the message field at the bottom knows the page: these filter as you type, and each tells Yolkee where you asked from
const AA_TAB={inbox:"inbox",calendar:"calendar",notes:"notes",health:"health",food:"food",travel:"travel",goals:"goals",insurance:"insurance",money:"money",friends:"people",news:"news"};
const AA_SEARCH=new Set(["inbox","notes","health","money","people","news","travel"]);
/* Pages open at once: the last look at each page is kept on this device (like the offline copies, everyday pages
   only, cleared on sign out); opening it shows that right away and the fresh page takes its place when it arrives.
   Until then the kept one can't be tapped, so nothing old is acted on. */
const VIEWS={ok:new Set(["calendar","health","news","shopping","food","travel","friends","tasks","notes","goals","inbox"]),
  all(){try{return JSON.parse(store.get("yolkee.views")||"{}");}catch{return {};}},
  keep(t){if(!this.ok.has(t)||DEV.off())return;const el=$("#v-"+t);if(!el||el.classList.contains("snap"))return;
    const h=el.innerHTML;if(!h||h.length>250000||/class="fail|Loading…/.test(h.slice(0,4000)))return;
    const a=this.all();a[t]=h;try{store.set("yolkee.views",JSON.stringify(a));}catch{}},
  show(t){if(!this.ok.has(t)||DEV.off())return;const el=$("#v-"+t);if(!el||el.children.length)return;
    const h=this.all()[t];if(!h)return;el.innerHTML=h;el.classList.add("snap");
    const live=()=>{el.classList.remove("snap");mo.disconnect();clearTimeout(tm);};   // the last look shows at once but can't be
    const mo=new MutationObserver(live);mo.observe(el,{childList:true,subtree:true});const tm=setTimeout(live,4000);}};   // tapped: until any part is fresh (or 4 s)
addEventListener("pagehide",()=>{try{VIEWS.keep(tab());}catch{}});
document.addEventListener("visibilitychange",()=>{if(document.hidden)try{VIEWS.keep(tab());}catch{}});   // a Home Screen app leaving
function route(){
  const login=S.online&&!S.authed, lock=!login&&S.locked, wel=!login&&!lock&&S.welcome, first=!login&&!lock&&!wel&&S.online&&startNeeded(), full=login||lock||wel||first, t=tab();
  $("#v-start").hidden=!first;
  $("#v-login").hidden=!login; $("#v-lock").hidden=!lock; $("#v-welcome").hidden=!wel;
  $("#nav").hidden=full; $("#tabs").hidden=full; $("#side").style.visibility=full?"hidden":"";
  if(S.lastTab&&S.lastTab!==t)try{VIEWS.keep(S.lastTab);}catch{}   // the page you're leaving: kept for next time
  S.lastTab=t;if(!full)try{VIEWS.show(t);}catch{}                 // the page you're opening: its last look, at once
  for(const v of ["chat","tasks","inbox","notes","drive","calendar","money","food","shopping","health","insurance","dev","goals","friends","travel","news","mac","yolkee","accounts","settings","chats","ct","group"]) $("#v-"+v).hidden=full||t!==v;
  try{taskPaneSync();}catch{}   // the side browser belongs to Chat only
  if(location.hash.startsWith("#/chat/main")){   // Chat: your one conversation (none yet: an empty one, made with your first message)
    if(S.mainChat){history.replaceState(null,"","#/chat/"+S.mainChat);S.chatNew=false;}
    else{S.chatNew=true;if(!S.mainAsked){S.mainAsked=true;loadChats().then(()=>{S.mainAsked=false;if(S.mainChat&&location.hash.startsWith("#/chat/main"))route();}).catch(()=>{S.mainAsked=false;});}}}
  else if(location.hash.startsWith("#/chat/new"))S.chatNew=true;   // a chat opened from a store or an app: it asks first
  else if(!/^#\/chat\/\d+/.test(location.hash)){S.chatNew=false;S.chatCtx=null;}
  [0,300,1200].forEach(ms=>setTimeout(heroTop,ms));   // the hero is the title at the top of each tab
  [0,800].forEach(ms=>setTimeout(pageFilter,ms));   // what's in the field still filters the page you go to
  compSync(full); nbBar(false);   // the field is where you talk: Chat; elsewhere behind the Ask button (a group chat has its own)
  try{pageTalk();}catch{}   // asked from a page: the chat it opens takes over from the hello
  $("#layer").innerHTML="";
  if(login){ $("#loginYolkee").innerHTML=yolkee(120,"idle"); return; }
  if(lock){ document.documentElement.style.setProperty("--p-rgb",look().sh); $("#lockYolkee").innerHTML=yolkee(72,"sleep"); $("#lockTitle").textContent=`${name()} is Locked`; lockShown(); return; }
  if(wel){ renderWelcome(); return; }
  if(first){ if(S.online!==undefined)hideSplash(); if(!$("#v-start").innerHTML)startDraw(); return; }
  const rp=location.hash.match(/^#\/report\/([\w-]+)/); if(rp&&S.online&&S.authed){history.replaceState(null,"","#/chat");setTimeout(()=>reportSheet(rp[1]),300);}
  const m=location.hash.match(/^#\/chat\/(\d+)/); if(m) setChat(+m[1]); else if(t==="chat"){setChat(null);S.chat=null;if(!S.sending)S.msgs=[];S.fromActivity=false;}   // a first message on its way stays
  paint();
  if(S.online!==undefined)hideSplash();
  if(!S.online&&t==="chat"&&S.chatId&&CHATS.get(S.chatId)){S.offView=true;S.chat=CHATS.get(S.chatId);S.msgs=[...(S.chat.messages||[]),...OFF.mine(S.chatId)];renderChat();return;}
  if(!S.online&&OFF.snap()&&t==="chat"&&!DEV.has("/api/home")){S.offView=true;offlineView(t);return;}   // the Mac is off and this phone kept no pages yet
  S.offView=false;
  ({group:loadGroupChat,tasks:loadTasks,chat:loadChat,inbox:loadInbox,notes:loadNotes,drive:loadDrive,calendar:loadCalendar,money:loadMoney,shopping:loadShopping,food:loadFood,health:loadHealth,dev:loadDev,ct:loadCTab,goals:loadGoals,friends:loadFriends,travel:loadTravel,news:loadNews,mac:loadMac,yolkee:loadYolkee,accounts:loadAccountsTab,settings:loadSettings,chats:showChatsPage})[t]();
  loadSideChats();
}
addEventListener("hashchange",()=>{if(window.scrollY)scrollTo(0,0);S.compOpen=false;route();});
/* ---------- search: a field under the title of Inbox, Notes, Money and Health. Filters what's on the page as you
   type, and looks further on the Mac (all mail and texts, every note, all transactions, every record). ---------- */
$("#navC").addEventListener("click",e=>{if(tab()!=="chat"||!S.authed)return;   // the name: who Yolkee is; the line under it: where it's waiting
  if(e.target.closest(".hd-st")){const g=chatStatus().go;if(g&&g!==S.chatId){setChat(g);nav("#/chat/"+g);}else scrollTo({top:document.documentElement.scrollHeight,behavior:"smooth"});return;}
  nav("#/yolkee");});
// the line under the name in Chat: this conversation first (waiting on you, working), then anything elsewhere in Tasks
function chatStatus(){const here=S.msgs||[],rows=(typeof TK!=="undefined"&&TK.rows)||[],mine=new Set(here.map(m=>m.id));
  if(here.some(m=>(m.approvals||[]).some(a=>a.status==="pending")))return {c:"need",t:"waiting for you"};
  const run=here.find(m=>m.id>0&&["running","queued"].includes(m.status));if(run)return {c:"work",t:"typing…"};
  const need=rows.filter(x=>!mine.has(x.id)&&["awaiting_approval","waiting"].includes(x.status)).length,work=rows.filter(x=>!mine.has(x.id)&&["running","queued"].includes(x.status)).length;
  const elsewhere=st=>rows.find(x=>!mine.has(x.id)&&st.includes(x.status))?.thread_id||null;
  if(need)return {c:"need",t:"waiting for you",go:elsewhere(["awaiting_approval","waiting"])};
  if(work)return {c:"work",t:"working on something",go:elsewhere(["running","queued"])};
  return {c:"",t:S.online===false?"away":""};}   // idle: just the name, like a person (no tagline)   // like any chat app: tap the name to see who you're talking to
// Like Apple's apps: the big title sits under a clear bar; once it slides under the bar, the small title shows there instead
function heroTop(){const v=document.querySelector(".view:not([hidden])>.large"),on=!!v&&getComputedStyle(v).display!=="none";
  document.body.classList.toggle("nav-bare",!$("#navL")?.children.length&&!$("#navR")?.children.length&&!!document.querySelector(".view:not([hidden])>.large"));   // no buttons: the bar is just the status bar
  for(const k of ["l","r"])document.documentElement.style.setProperty("--nav-"+k,($("#nav"+k.toUpperCase())?.offsetWidth||0)+"px");   // the title on the buttons' row leaves them room
  document.documentElement.style.setProperty("--nav-h",($("#nav")?.offsetHeight||0)+"px");   // and the page moves up by just the bar: no buttons, a short bar
  document.body.classList.toggle("hero",on);
  const nh=$("#nav").offsetHeight,row=on&&v.offsetTop<nh;   // row: the title is on the buttons' row (iPhone), not under them
  document.body.classList.toggle("hero-top",on&&(row?v.offsetTop-scrollY+(parseFloat(getComputedStyle(v).lineHeight)||41)>24:scrollY<v.offsetTop+v.offsetHeight-nh-8));}   // its own line still in sight (not the note under it): the small title in the bar stays hidden
new MutationObserver(()=>{clearTimeout(heroTop._t);heroTop._t=setTimeout(heroTop,30);}).observe(document.documentElement,{subtree:true,attributes:true,attributeFilter:["hidden"],childList:true});
addEventListener("scroll",()=>{$("#nav").classList.toggle("line",scrollY>2);heroTop();},{passive:true});

const IS_IOS=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1);
// Opened from another Mac of yours (a window onto this one): the sign-in screen says where the code is
addEventListener("DOMContentLoaded",()=>{const wm=new URLSearchParams(location.search).get("mac");const p=document.querySelector("#v-login p");
  if(wm&&p)p.textContent="Type the code from your iPhone: Profile → Devices → Add a Mac.";});
function deviceLabel(){
  const ua=navigator.userAgent, home=navigator.standalone||matchMedia("(display-mode: standalone)").matches;
  const kind=/iPhone/.test(ua)?"iPhone":/iPad/.test(ua)||IS_IOS&&!/iPhone/.test(ua)&&navigator.maxTouchPoints>1?"iPad":/Android/.test(ua)?"Android phone":/Macintosh/.test(ua)?"Mac":"Computer";
  if(["127.0.0.1","localhost"].includes(location.hostname)) return "This Mac · Yolkee window";
  const wm=(new URLSearchParams(location.search).get("mac")||"").replace(/[^\w ,.'-]/g,"").slice(0,30);
  if(wm&&/Macintosh/.test(ua)) return `${wm} · window`;   // another Mac of yours, opening this one
  return kind+(home?" · Home Screen":/CriOS|Chrome\//.test(ua)?" · Chrome":" · Safari");
}
async function doLogin(code,opts={}){
  $("#loginErr").textContent="";
  try{const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code,device:deviceLabel(),pair:!!opts.pair})});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||"That didn't work");
    S.authed=true;
    if(j.home_code){  // the Home Screen copy signs in with its own one-time code (iPhone keeps them separate)
      $('link[rel="manifest"]').href="/manifest.webmanifest?code="+encodeURIComponent(j.home_code);
      history.replaceState(null,"","/?code="+encodeURIComponent(j.home_code));
      S.welcome=true;
    }else{history.replaceState(null,"","/"+(location.hash||(location.pathname==="/setup"?"#/settings":"")));
      if(/Android/.test(navigator.userAgent)&&!matchMedia("(display-mode: standalone)").matches&&opts.pair)S.welcome=true;}
    S.locked=false;S.unlockedAt=Date.now();await loadState();if(S.st&&!S.st.start_done)await startRefresh();connectStream();route();loadTabOrder();return true;
  }catch(e){$("#loginErr").textContent=e.message.includes("wrong or expired")&&(navigator.standalone)?"This sign-in expired. Scan a new code from your Mac.":e.message;}
}
const SHARE_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15V3M7.5 7.5L12 3l4.5 4.5"/><path d="M6 11H5a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-8a1 1 0 0 0-1-1h-1"/></svg>';
const ADD_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8.5v7M8.5 12h7"/></svg>';
const DOTS_SVG='<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="5" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="12" cy="19" r="2"/></svg>';
const ARROW_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v15M6 13l6 6 6-6"/></svg>';
let installPrompt=null; addEventListener("beforeinstallprompt",e=>{e.preventDefault();installPrompt=e;if(S.welcome)renderWelcome();});
function renderWelcome(){   // the browser you opened decides the steps; the pulsing arrow points at the button
  const ua=navigator.userAgent, android=/Android/.test(ua);
  let first, where;
  if(android){ first=["Tap",DOTS_SVG,"Menu"]; where="tr"; }
  else if(/CriOS/.test(ua)){ first=["Tap",SHARE_SVG,"Share"]; where="tr"; }
  else if(/FxiOS|EdgiOS/.test(ua)){ first=["Tap",DOTS_SVG,"Menu"]; where="br"; }
  else { first=["Tap",SHARE_SVG,"Share"]; where="tl"; }
  const step=(icon,label)=>`<div class="wstep"><span class="wico">${icon}</span><b>${label}</b></div>`;
  $("#v-welcome").innerHTML=`${yolkee(96,"happy")}<h1>Add Yolkee to<br>your Home Screen</h1>
    ${installPrompt?`<button class="btn-wide btn-install" id="wInstall">Add Yolkee</button>`:
    `<div class="wflow">${step(first[1],first[2])}<span class="wthen">›</span>${step(ADD_SVG,android?"Add to Home screen":"Add to Home Screen")}</div>
    <div class="wpoint ${where}"><span class="ring"></span><span class="arrow">${ARROW_SVG}</span></div>`}`;
  const b=$("#wInstall"); if(b) b.onclick=async()=>{installPrompt.prompt();await installPrompt.userChoice.catch(()=>{});installPrompt=null;renderWelcome();};
}
$("#unlockBtn").onclick=()=>unlockFaceID();
$("#loginBtn").onclick=()=>doLogin($("#code").value.trim());
$("#code").addEventListener("keydown",e=>{if(e.key==="Enter")doLogin($("#code").value.trim());});

/* ---------- chats list ---------- */
async function loadChats(){const j=await api("/api/chats");S.chats=j.chats;S.mainChat=j.main||null;if(S.chatId&&tab()==="chat"&&!document.hidden){const c=S.chats.find(x=>x.id===S.chatId);if(c&&c.unread)chatSeen();}updateBadges();chatArrivals();goPaint();return S.chats;}
// A chat you're not looking at got an answer (or needs your OK): a banner and a sound, wherever you are
function chatArrivals(){if(!ARR)return;const news=S.chats.filter(c=>unreadOf(c)&&!c.active), ids=new Set(news.map(c=>c.id));
  const fresh=ARR.ch?news.filter(c=>!ARR.ch.has(c.id)):[];ARR.ch=ids;if(fresh.length&&tab()!=="chats")arrivalBanner(fresh,"chat");}
// Unread: answers (and Yolkee's own messages) that came after you last looked at that chat
const unreadOf=c=>c&&!(S.chatId===c.id&&tab()==="chat"&&!document.hidden)?Math.min(1,c.unread||0):0;   // one +1 per chat
let seenT=null;function chatSeen(){const id=S.chatId;if(!id)return;const c=(S.chats||[]).find(x=>x.id===id);if(c)c.unread=0;updateBadges();
  clearTimeout(seenT);seenT=setTimeout(()=>post(`/api/chats/${id}/seen`,{}).catch(()=>{}),600);}
// A chat still working says so; a finished one is plain (a new answer gets its +1)
const workTag=c=>c&&c.active?`<i class="cr-work">Working</i>`:"";
function chatRowHTML(c){const u=unreadOf(c);return `<div class="swipe ${u?"unread":""}" data-id="${c.id}"><div class="front"><button class="row tap" data-open="${c.id}" style="min-height:72px">
  <span style="width:44px;height:44px;flex:none">${yolkee(44,c.active?"typing":c.pending?"waiting":"idle")}</span>
  <span class="txt"><b style="font-weight:600">${esc(c.title)}</b><small style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${c.pending?'<span style="color:var(--tint)">Needs your OK · </span>':""}${esc(c.last_prompt||"No messages yet")}</small></span>
  <span class="val cr-r"><span>${when(c.updated_at)}</span>${c.active?workTag(c):u?`<i class="cr-n">${u}</i>`:""}</span>
  <span class="trash" aria-label="Delete">${trashSVG()}</span></button></div><button class="del">Delete</button></div>`;}
function trashSVG(){return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/></svg>';}
function bindChatRows(root){
  root.querySelectorAll(".swipe[data-id]").forEach(el=>{
    const id=+el.dataset.id;
    el.querySelector("[data-open]").onclick=()=>{S.fromActivity=true;setChat(id);nav("#/chat/"+id);};
    swipeable(el,async()=>{await del("/api/chats/"+id);if(S.chatId===id)setChat(null);route();toast("Chat deleted");},"This chat and its files will be deleted.");
  });
}
async function showChatsPage(){
  const el=$("#v-chats");   // one row per chat; drafts and OKs live inside their chat, not repeated here
  try{await Promise.all([loadChats(),loadGroups()]);}catch(e){el.innerHTML=`${failHTML(e)}`;failBind(el,()=>showChatsPage());return;}
  el.innerHTML=`<div class="large">History</div>
    <div class="section" style="margin-top:6px"><div class="list">${S.groups.map(groupRowHTML).join("")}${S.chats.length?S.chats.map(chatRowHTML).join(""):S.groups.length?"":`<div class="empty">No chats yet.</div>`}</div></div>
    ${S.chats.length?`<button id="chatsClear">Clear All</button>`:""}`;   // bottom right, where a thumb reaches
  bindChatRows(el);bindGroupRows(el);
  const cb=$("#chatsClear"); if(cb) cb.onclick=()=>clearChats();
}
async function loadSideChats(){
  if(matchMedia("(max-width:899px)").matches) return;
  const [cs,gs]=await Promise.all([loadChats().catch(()=>[]),loadGroups()]); const box=$("#sideChats");
  box.innerHTML=gs.map(g=>`<div class="chatrow gprow ${location.hash==="#/group/"+g.id?"active":""}" data-gid="${esc(g.id)}"><b>${esc(g.name)}</b><span class="gp-tag">Group</span></div>`).join("")+cs.map(c=>`<div class="chatrow ${c.id===S.chatId&&tab()==="chat"?"active":""} ${unreadOf(c)?"unread":""} ${c.active||Date.now()/1000-(c.updated_at||0)<600?"live":""}" data-id="${c.id}"><b>${esc(c.title)}</b>${c.active?workTag(c):unreadOf(c)?`<i class="cr-n">${unreadOf(c)}</i>`:c.pending?'<span class="dot"></span>':""}</div>`).join("")||'<div class="empty" style="padding:8px 10px;text-align:left">No chats yet</div>';
  box.querySelectorAll(".chatrow[data-gid]").forEach(r=>r.onclick=()=>nav("#/group/"+r.dataset.gid));
  box.querySelectorAll(".chatrow:not([data-gid])").forEach(r=>{r.onclick=()=>{setChat(+r.dataset.id);nav("#/chat/"+r.dataset.id);};
    r.oncontextmenu=e=>{e.preventDefault();actionSheet({message:"This chat and its files will be deleted.",actions:[{label:"Delete Chat",style:"destructive",fn:async()=>{await del("/api/chats/"+r.dataset.id);if(S.chatId==r.dataset.id)setChat(null);route();}},{label:"Cancel",style:"cancel"}]});};});
}
$("#sideNew").onclick=()=>{nav("#/chat");};
$("#sideClear").onclick=()=>clearChats();
// Conversations start folded on the Mac (a clean sidebar); the badge still shows what's new. Opens when you tap, and stays open if you leave it so.
try{if(localStorage.getItem("yolkee.sidechats2")==="1")$("#side").classList.add("chats-open");}catch{}
$("#sideFold").onclick=()=>{const o=!$("#side").classList.contains("chats-open");$("#side").classList.toggle("chats-open",o);try{localStorage.setItem("yolkee.sidechats2",o?"1":"0");}catch{}};
async function newChat(){const {id}=await post("/api/chats",{});setChat(id);nav("#/chat/"+id);if(tab()==="chat")loadChat();setTimeout(()=>$("#input").focus(),50);}
// A web page Yolkee made (a poster, a report) opens in a sheet right here: as a download it went nowhere on a phone.
// Drawn from its text in a sandboxed frame, so its scripts never run; a page made wider than the phone is scaled to
// fit its width, whole, so it can be read and screenshotted.
async function htmlView(link,title){let src;
  try{const r=await fetch(link,{credentials:"same-origin"});if(!r.ok)throw new Error("Couldn't open this page.");src=await r.text();}catch(e){toast(e.message);return;}
  const f=document.createElement("iframe");f.className="html-view";f.setAttribute("sandbox","allow-same-origin");f.srcdoc=src;
  f.onload=()=>{try{const d=f.contentDocument,h=d.documentElement,w=Math.max(h.scrollWidth,d.body?.scrollWidth||0),k=f.clientWidth/w;
    if(w>f.clientWidth+2&&k>0)h.style.zoom=String(k);}catch{}};
  sheet({title,left:"Done",body:"",onOpen:sh=>sh.querySelector(".sheet-body").append(f)});}
document.addEventListener("click",e=>{
  const a=e.target.closest?.('a.file[href$=".html"],a.file[href$=".htm"]');if(!a)return;e.preventDefault();e.stopImmediatePropagation();
  htmlView(a.getAttribute("href"),a.querySelector(".nm")?.firstChild?.textContent||"Page");},true);
// The iPhone app (yolkee://): a file opens outside it, where the session isn't, so it gets a five-minute link to
// that one file (/api/share-link) and opens in the iPhone's own viewer.
if(location.protocol==="yolkee:")document.addEventListener("click",async e=>{
  const a=e.target.closest?.('a[href^="/api/files/"],a[href^="/api/uploads/"]');if(!a)return;e.preventDefault();
  try{const j=await post("/api/share-link",{path:a.getAttribute("href")});window.open(j.abs||j.url,"_blank");}catch(err){toast(err.message);}},true);
