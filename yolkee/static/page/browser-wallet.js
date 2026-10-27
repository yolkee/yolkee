/* ---------- Mac → Browser: the live page (same engine as the sign-in screen). Tap a box and type right into it,
   swipe to scroll. Signing in yourself saves the login to Accounts by itself. Ask Yolkee shrinks the page to the top
   and shows the answer below. ---------- */
/* ---------- Browser = your own Chrome on the Mac, live here (signed in to everything, as you): the page fills the
   screen, tap and scroll it, type in the bar below. From the iPhone the page lays itself out for a phone. ---------- */
const CP_YOU={url:""};   // your own page in Browser (a task's page keeps its own)
async function chromePane(box,alive,task){   // task: a task's own page (the side panel in Chat); locked until you take control
  const phone=IS_PHONE||innerWidth<700, T=task||-1, CP=task?{url:""}:CP_YOU;
  box.innerHTML=`<div class="cp">
      <div class="cp-bar"><button class="cp-i" data-nav="back" aria-label="Back">${I('<path d="M15 5l-7 7 7 7"/>')}</button>
        <form class="cp-addr" id="cpF"><input id="cpU" inputmode="url" enterkeyhint="go" autocapitalize="off" autocomplete="off" spellcheck="false" placeholder="Search or enter website"></form>
        <button class="cp-i cp-pin" id="cpPin" aria-label="Keep this site" title="Keep this site" hidden>${I('<path d="M9 3h6l-1 6 4 4H6l4-4z"/><path d="M12 13v8"/>')}</button>
        <button class="cp-i" data-nav="reload" aria-label="Reload">${I('<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>')}</button></div>
      <div class="cp-screen" id="cpS"><img id="cpImg" alt=""><div class="cp-msg" id="cpMsg" hidden></div>${phone?"":`<textarea class="cp-in" id="cpIn" aria-label="Type into the page" autocapitalize="off" autocomplete="off" autocorrect="off" spellcheck="false"></textarea>`}</div>
      <form class="cp-keys" id="cpK" autocomplete="on"><button type="button" class="cp-k" id="cpPw" aria-label="Password">${I('<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l2 2M14 9l2 2"/>')}</button>
        <input id="cpT" name="username" placeholder="Tap the page, then type" autocomplete="username" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="go">
        <button type="button" class="cp-k" data-k="Backspace" aria-label="Delete">${I('<path d="M21 5H9l-6 7 6 7h12z"/><path d="M12 9l6 6M18 9l-6 6"/>')}</button>
        <button type="submit" class="cp-go">Go</button></form>
      <div class="cp-sites" id="cpSites"></div></div>`;
  const q=x=>box.querySelector(x), img=q("#cpImg"), msg=q("#cpMsg"), url=q("#cpU"), inp=q("#cpT");
  const say=t=>{msg.textContent=t||"";msg.hidden=!t;};
  // only a Chrome you opened yourself stops drawing when minimized: one calm line, and one way to fix it for good
  // (Yolkee never pops Chrome up by itself)
  const tucked=(t,restores)=>{if(msg.querySelector("#cpShow"))return;msg.hidden=false;
    msg.innerHTML=`<span>${esc(t)}</span><small>${restores===false?"Save your work in Chrome first":""}</small><button class="cp-show" id="cpShow">Restart Chrome</button>`;
    msg.querySelector("#cpShow").onclick=()=>{const b=msg.querySelector("#cpShow");b.disabled=true;b.textContent="Restarting…";act({op:"restart_chrome"}).catch(()=>{b.disabled=false;b.textContent="Restart Chrome";});quick=8;};};
  // the live link: pictures come down as the page changes; taps, typing and scrolling go up the same way, at once
  let lw=null,polling=false,fails=0;const FAST=new Set(["tap","type","scroll","back","forward","reload"]);
  const act=b=>{if(task&&!S.held?.[task]&&b.op!=="view")return Promise.resolve({ok:false});   // the agent's page: yours only after Take Control
    if(lw&&lw.readyState===1&&FAST.has(b.op)){lw.send(JSON.stringify(b));return Promise.resolve({ok:true});}
    return post("/api/chrome/act",{task:T,...b}).catch(e=>{toast(e.message);throw e;});};
  let n=0,quick=0,opened=false;
  // from the iPhone, the page is laid out at a phone's width and exactly as tall as the room here, so it fills it
  const view=()=>{if(!phone)return {op:"view",phone:false};const s=q("#cpS").getBoundingClientRect();
    const room=Math.max(320,innerHeight-s.top-150);return {op:"view",phone:true,h:Math.round(Math.min(1200,Math.max(500,430*room/Math.max(1,s.width))))};};
  const go=async raw=>{let u=String(raw||"").trim();if(!u)return;
    if(!/^https?:\/\//i.test(u))u=/^[\w-]+(\.[\w-]+)+(\/.*)?$/.test(u)?"https://"+u:"https://www.google.com/search?q="+encodeURIComponent(u);
    say("Opening…");url.blur();try{await act({op:"open",url:u});opened=true;await act(view()).catch(()=>{});quick=6;}catch{}};
  q("#cpF").onsubmit=e=>{e.preventDefault();if(!task)go(url.value);};
  if(task){url.readOnly=true;box.classList.add("cp-task");}
  box.querySelectorAll("[data-nav]").forEach(b=>b.onclick=()=>{act({op:b.dataset.nav}).catch(()=>{});quick=6;});
  // the picture: a fresh one about every 0.7 s (faster right after you do something), slower when the app is hidden
  const loop=async()=>{while(alive()){try{const r=await fetch(`/api/chrome/shot?task=${T}&n=${n++}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
        if(r.ok){const u=URL.createObjectURL(await r.blob()),old=img.src;img.src=u;say("");if(old.startsWith("blob:"))setTimeout(()=>URL.revokeObjectURL(old),2000);}
        else{const j=await r.json().catch(()=>({}));if(!opened)say("");else if(/minimized/i.test(j.error||""))tucked(j.error,j.restores);else say(j.error||"Page not available");}}catch{say("Can't reach your Mac.");}
      await new Promise(r=>setTimeout(r,document.hidden?3000:quick-->0?250:700));}};
  const show=blob=>{const u=URL.createObjectURL(blob),old=img.src;img.src=u;say("");if(old.startsWith("blob:"))setTimeout(()=>URL.revokeObjectURL(old),1000);};
  const liveGo=()=>{if(typeof WebSocket==="undefined"||!alive())return false;let s;
    try{s=new WebSocket(`${location.protocol==="https:"?"wss":"ws"}://${location.host}/api/chrome/live?task=${T}${phone?"&phone=1":""}`);}catch{return false;}
    s.binaryType="blob";lw=s;s.onopen=()=>{fails=0;};
    s.onmessage=e=>{if(typeof e.data!=="string"){opened=true;show(e.data);return;}let j={};try{j=JSON.parse(e.data);}catch{}
      if(j.fallback){polling=true;s.close();loop();}else if(j.note){if(/minimized/i.test(j.note))tucked(j.note,j.restores);else if(opened)say(j.note);}else if(j.error)toast(j.error);};
    s.onclose=()=>{if(lw===s)lw=null;if(!alive()||polling)return;if(++fails>3){polling=true;loop();}else setTimeout(liveGo,700*fails);};
    return true;};
  const where=async()=>{while(alive()){try{const j=await api(`/api/chrome/url?task=${T}`);if(j.url){opened=true;CP.url=j.url;if(document.activeElement!==url)url.value=j.url.replace(/^https:\/\//,"").replace(/\/$/,"");}}catch{}
      await new Promise(r=>setTimeout(r,2500));}};
  url.onfocus=()=>{if(CP.url)url.value=CP.url;url.select?.();};
  // scrolling goes where your pointer or finger is (the page, or the map or list under it), gathered into one
  // step about every 70 ms, so a trackpad swipe is a smooth scroll instead of a hundred little requests
  let y0=null,moved=0,sd={dx:0,dy:0,x:.5,y:.5},st=null;
  const at=(cx,cy)=>{const r=img.getBoundingClientRect();return {x:Math.max(0,Math.min(1,(cx-r.left)/Math.max(1,r.width))),y:Math.max(0,Math.min(1,(cy-r.top)/Math.max(1,r.height)))};};
  const scrollBy=(dx,dy,p)=>{sd.dx+=dx;sd.dy+=dy;sd.x=p.x;sd.y=p.y;if(st)return;
    st=setTimeout(()=>{const s=sd;sd={dx:0,dy:0,x:s.x,y:s.y};st=null;if(Math.abs(s.dy)+Math.abs(s.dx)<1)return;
      act({op:"scroll",dy:Math.round(s.dy),dx:Math.round(s.dx),x:s.x,y:s.y}).catch(()=>{});quick=4;},70);};
  img.addEventListener("touchstart",e=>{y0=e.touches[0].clientY;moved=0;},{passive:true});
  img.addEventListener("touchmove",e=>{if(y0==null)return;const t0=e.touches[0],dy=y0-t0.clientY;if(Math.abs(dy)>12){moved=1;scrollBy(0,dy*2.2,at(t0.clientX,t0.clientY));y0=t0.clientY;}},{passive:true});
  img.addEventListener("wheel",e=>{e.preventDefault();const k=e.deltaMode===1?32:e.deltaMode===2?600:1;scrollBy(e.deltaX*k,e.deltaY*k,at(e.clientX,e.clientY));},{passive:false});
  img.addEventListener("click",e=>{if(moved){moved=0;return;}const r=img.getBoundingClientRect();if(phone)inp.focus();   // in the tap itself: iOS only brings the keyboard up inside a tap
    act({op:"tap",x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height}).catch(()=>{});quick=6;});
  q("#cpPw").onclick=()=>{const pw=inp.type!=="password";inp.type=pw?"password":"text";inp.name=pw?"password":"username";   // the iPhone fills it in; it goes to the page, never to the AI
    inp.autocomplete=pw?"current-password":"username";inp.placeholder=pw?"Password":"Tap the page, then type";q("#cpPw").classList.toggle("on",pw);inp.focus();};
  box.querySelectorAll("[data-k]").forEach(b=>b.onclick=()=>{const t=inp.value;inp.value="";act({op:"type",text:t,key:b.dataset.k}).catch(()=>{});quick=4;});
  q("#cpK").onsubmit=e=>{e.preventDefault();const t=inp.value;inp.value="";act({op:"type",text:t,key:"Enter"}).catch(()=>{});quick=6;};
  if(!phone){   // on the Mac: click the page and type, like in Chrome itself (no extra bar). The keys land in a hidden box
    // where you clicked, so input methods (pinyin, kana), dictation and paste work, and their word list shows right there
    const scr=q("#cpS"),ta=q("#cpIn");q("#cpK").hidden=true;
    const KEYS=["Enter","Backspace","Tab","Escape","Delete","ArrowLeft","ArrowRight","ArrowUp","ArrowDown"];
    let buf="",tm=null;const flush=()=>{clearTimeout(tm);if(buf){const t=buf;buf="";act({op:"type",text:t.slice(0,500)}).catch(()=>{});quick=4;}};
    const take=()=>{const v=ta.value;ta.value="";if(v){buf+=v;clearTimeout(tm);tm=setTimeout(flush,120);}};
    img.addEventListener("click",e=>{const r=scr.getBoundingClientRect();ta.style.left=Math.round(e.clientX-r.left)+"px";ta.style.top=Math.round(e.clientY-r.top)+"px";ta.focus({preventScroll:true});});
    ta.addEventListener("input",e=>{if(!e.isComposing)take();});
    ta.addEventListener("compositionend",()=>setTimeout(take,0));
    ta.addEventListener("keydown",e=>{if(e.isComposing||e.keyCode===229||e.metaKey||e.ctrlKey||e.altKey)return;
      if(KEYS.includes(e.key)){e.preventDefault();take();flush();act({op:"type",text:"",key:e.key}).catch(()=>{});quick=6;}});
    ta.addEventListener("focus",()=>scr.classList.add("typing"));ta.addEventListener("blur",()=>{take();flush();scr.classList.remove("typing");});}
  // kept sites: signed in somewhere (Starbucks), tap the pin and it stays here, on the Mac and the iPhone; a tap opens
  // it in your Chrome on the last page you were on there
  let kept=[];const hostOf=u=>{try{return new URL(u).hostname.replace(/^www\./,"");}catch{return "";}};
  const pinBtn=q("#cpPin"),sitesEl=q("#cpSites");
  const paint=()=>{const h=hostOf(CP.url),on=!!h&&kept.some(s=>s.host===h);pinBtn.hidden=!h;pinBtn.classList.toggle("on",on);
    pinBtn.setAttribute("aria-label",on?"Stop keeping this site":"Keep this site");pinBtn.title=pinBtn.getAttribute("aria-label");
    sitesEl.innerHTML=kept.length?`<div class="cp-sl">Kept sites</div><div class="cp-sr">${kept.map(s=>`<button class="cp-site ${s.host===h?"cur":""}" data-site="${esc(s.host)}">${siteBadge(s.host,24,s.title)}<span>${esc(s.title)}</span></button>`).join("")}</div>`
      :(opened?`<div class="cp-sl dim"></div>`:"");
    sitesEl.querySelectorAll("[data-site]").forEach(b=>b.onclick=()=>{const s=kept.find(x=>x.host===b.dataset.site);if(s)go(s.url);});};
  const loadKept=async()=>{try{kept=(await api("/api/chrome/sites")).sites||[];}catch{}paint();};
  pinBtn.onclick=async()=>{const h=hostOf(CP.url);if(!h)return;const on=kept.some(s=>s.host===h);
    try{const j=on?await del("/api/chrome/sites?host="+encodeURIComponent(h)):await post("/api/chrome/sites",{url:CP.url});kept=j.sites||[];paint();if(!on)toast("Pinned");}catch(e){toast(e.message);}};
  let lastHost="";const iv=setInterval(()=>{if(!alive()){if(lw)lw.close();return clearInterval(iv);}if(hostOf(CP.url)!==lastHost){lastHost=hostOf(CP.url);paint();}},1000);
  if(!task)loadKept();
  try{const j=await api(`/api/chrome/url?task=${T}`);if(j.url){opened=true;CP.url=j.url;url.value=j.url.replace(/^https:\/\//,"").replace(/\/$/,"");act(view()).catch(()=>{});}}catch{}
  if(!opened){say("");img.removeAttribute("src");q("#cpS").classList.add("empty");if(!task)setTimeout(()=>url.focus(),200);}
  const obs=new MutationObserver(()=>{if(opened)q("#cpS").classList.remove("empty");});obs.observe(img,{attributes:true,attributeFilter:["src"]});
  if(!liveGo())loop();where();
}
async function browserPane(box){
  const my=++webLoop, alive=()=>my===webLoop&&box.isConnected&&!box.closest("[hidden]");
  const ch=S.chrome;   // known from loadState (never wait on it here)
  if(ch&&ch.ready&&ch.use)return chromePane(box,alive);   // your Chrome does the web, live here, signed in as you
  let st={}; try{st=await api("/api/browser/state");}catch{}
  if(!alive())return;
  if(!st.enabled){box.innerHTML=`<div class="mac-off">${yolkee(90,"sleep")}<h2>Browser is off</h2><p class="mac-sub"></p><button class="btn-wide" id="brOn">Turn On</button><div class="out" id="out-browser"></div></div>`;
    box.querySelector("#brOn").onclick=async()=>{await flip("browser",true);setTimeout(()=>{if(tab()==="mac")loadMac();},1500);};return;}
  const phone=IS_PHONE||innerWidth<700;
  const blankUrl=u=>!u||u==="about:blank"||u.startsWith("chrome://");
  const pageOpen=st.open&&!blankUrl(st.url);
  box.innerHTML=`<div class="bp-bar2">
      <div class="bp-tabs" id="bpTabs"></div>
      <div class="bp-row"><form class="bp-addr" id="bpForm"><span class="bp-ic" id="bpIc">${I('<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>')}</span>
          <input id="bpUrl" inputmode="url" enterkeyhint="go" autocapitalize="off" autocomplete="off" spellcheck="false" placeholder="Search or enter website" value="${esc(pageOpen?st.url||"":"")}"></form>
        <button class="bp-out" id="bpOut" title="Sound" aria-label="Sound">${I('<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>')}</button>
        <button class="bp-fab" id="bpAsk" title="Ask ${esc(name())}" aria-label="${esc(name())}: take over this page">${yolkee(36,"idle")}</button>
        <div class="bp-hint" id="bpHint" hidden>Ask me about this page</div></div>
      ${phone?`<div class="seg bp-mode"><button data-bpm="simple">Simple</button><button data-bpm="page">Page</button></div>`:""}
      <div id="bpSi"></div><div id="bpChips"></div><div id="bpPk"></div></div>
    <div class="bp" id="bp">
      <div class="bp-reader" id="bpReader" hidden></div>
      <div class="ws-screen ${phone?"phone":""} bp-screen" id="bpScreen" tabindex="0"${pageOpen?"":" hidden"}><img id="bpShot" alt=""><div class="ws-msg" id="bpMsg">${yolkee(46,"typing")}<span>Loading…</span></div><div class="ws-code" id="bpCode" hidden></div><span class="bp-caps" id="bpCaps" hidden>⇪ Caps Lock</span>
        <div class="bp-lock" id="bpLock" hidden><div class="bp-lock-c">${yolkee(64,"typing")}<b>${esc(name())} is working on this page</b><small id="bpLockStep">Hands off for a moment, I'm on it.</small>
          <div class="bp-lock-b"><button id="bpUnlock">${I('<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 7.6-1.7"/>')}Take back</button><button class="alt" id="bpLockChat">See chat</button></div></div></div></div>
      <label class="bp-type" id="bpType"><span>${I('<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>')}</span><input class="ws-keys" id="bpKeys" autocapitalize="off" autocorrect="off" autocomplete="off" spellcheck="false" enterkeyhint="go" placeholder=""></label>
    </div>
    <div id="bpStart"${pageOpen?" hidden":""}></div>
    <div class="bp-ai" id="bpAi" hidden><div class="bp-ai-h">${yolkee(24,"typing")}<b>${esc(name())}</b><button class="bp-x" id="bpAiX" aria-label="Close">${I('<path d="M6 6l12 12M18 6 6 18"/>')}</button></div><div class="bp-ai-t" id="bpAiT"></div><div class="hs-more" id="bpAiMore" hidden><button id="bpAiChat">Continue in Chat</button></div></div>`;
  const q=x=>box.querySelector(x), img=q("#bpShot"), scr=q("#bpScreen"), msg=q("#bpMsg"), kb=q("#bpKeys");
  const tcard=q("#bpType");
  // while Yolkee works in a tab, a yellow curtain covers it: nothing you tap or type reaches the page until you take it back
  let locked=0;const lockEl=q("#bpLock");
  ["beforeinput","keydown","input","paste"].forEach(ev=>kb.addEventListener(ev,e=>{if(locked){e.preventDefault();e.stopImmediatePropagation();}},true));
  ["click","pointerdown","touchstart","touchend","wheel"].forEach(ev=>lockEl.addEventListener(ev,e=>e.stopPropagation(),{passive:true}));
  const setLock=task=>{if(task===locked)return;locked=task;lockEl.hidden=!task;scr.classList.toggle("locked",!!task);if(task){kb.blur();q("#bpLockStep").textContent="Hands off for a moment, I'm on it.";}};
  const lockStep=()=>{if(!locked)return;const me=locked;api("/api/tasks/"+me).then(t=>{if(me!==locked)return;const last=(t.steps||[]).slice(-1)[0];
    if(last&&last.text)q("#bpLockStep").textContent=last.text.slice(0,110);if(t.status==="awaiting_approval")q("#bpLockStep").textContent="Waiting for your OK in the chat.";}).catch(()=>{});};
  q("#bpUnlock").onclick=e=>{e.stopPropagation();post("/api/browser/tabs",{op:"take",id:curTab}).then(()=>{setLock(0);tabsKey="";toast("It's yours again. "+name()+" stopped here.",true);}).catch(er=>toast(er.message));};
  q("#bpLockChat").onclick=e=>{e.stopPropagation();const me=locked;api("/api/tasks/"+me).then(t=>{nav("#/chat/"+(t.thread_id||""));}).catch(()=>{});};
  // iPhone: the Simple view (the page as native text, buttons and fields) or the live Page view
  const rdr=q("#bpReader");let bpMode=phone?(store.get("yolkee.bpmode")||"simple"):"page",rdUrl="",rdBusy=false;
  const drawMode=()=>{box.querySelectorAll("[data-bpm]").forEach(b=>b.classList.toggle("on",b.dataset.bpm===bpMode));};
  const rdRender=d=>{if(!d)return;rdUrl=d.url;const host=((d.url||"").split("/")[2]||"").replace(/^www\./,"");
    const E=d.elements||[], lab=e=>e.label||"";
    const fields=E.filter(e=>(e.tag==="input"||e.tag==="textarea"||e.tag==="select")&&!e.password&&!/^(hidden|submit|button|image|reset|file|checkbox|radio)$/.test(e.kind)&&lab(e));
    const checks=E.filter(e=>e.tag==="input"&&/^(checkbox|radio)$/.test(e.kind)&&lab(e));
    const buttons=E.filter(e=>(e.tag==="button"||e.kind==="submit"||e.kind==="button"||e.kind==="role"||/^(button|tab|menuitem|option)$/.test(e.kind))&&e.tag!=="a"&&lab(e)&&!fields.includes(e)&&!checks.includes(e));
    const links=E.filter(e=>e.tag==="a"&&lab(e)).filter((e,i,a)=>a.findIndex(x=>x.label===e.label)===i);
    const paras=(d.text||"").split(/\n+/).map(t=>t.trim()).filter(t=>t.length>1);
    const tx=paras.join("\n"), short=tx.length>900;
    const ftype=e=>/email/.test(e.kind)?"email":/tel/.test(e.kind)?"tel":/search/.test(e.kind)?"search":/number/.test(e.kind)?"number":/url/.test(e.kind)?"url":/date/.test(e.kind)?"date":"text";
    rdr.innerHTML=`<div class="rd-head"><b>${esc(d.title||host)}</b><small>${esc(host)}</small></div>
      ${d.ai_task?`<div class="rd-note">${esc(name())} is working on this page.</div>`:""}
      ${d.login_form?`<button class="rd-login" id="rdLogin">${I('<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l2 2M14 9l2 2"/>')}Sign in to ${esc(siteName(host)||host)}</button>`:""}
      ${fields.length?`<div class="rd-sec"><div class="list">${fields.slice(0,30).map(e=>`<label class="row rd-f"><span class="rd-fl">${esc(lab(e))}${e.filled?` <i class="rd-ok">✓</i>`:""}</span>${e.tag==="textarea"?`<textarea data-rf="${+e.ref|0}" rows="2" placeholder="${esc(lab(e))}"></textarea>`:`<input data-rf="${+e.ref|0}" type="${ftype(e)}" placeholder="${e.filled?"(filled)":esc(lab(e))}" enterkeyhint="go" autocomplete="on">`}</label>`).join("")}</div></div>`:""}
      ${checks.length?`<div class="rd-sec"><div class="list">${checks.slice(0,20).map(e=>`<div class="row"><span class="txt"><b style="font-weight:400">${esc(lab(e))}</b></span><label class="switch"><input type="checkbox" data-rc="${+e.ref|0}" ${e.checked?"checked":""}><span></span></label></div>`).join("")}</div></div>`:""}
      ${buttons.length?`<div class="rd-btns">${buttons.slice(0,24).map(e=>`<button class="rd-b" data-rb="${+e.ref|0}">${esc(lab(e))}</button>`).join("")}</div>`:""}
      ${tx?`<div class="rd-text ${short?"clip":""}">${paras.slice(0,120).map(t=>`<p>${esc(t)}</p>`).join("")}</div>${short?`<button class="rd-more" id="rdMore">Read more</button>`:""}`:""}
      ${links.length?`<div class="rd-sec">${secH("Links")}<div class="list">${links.slice(0,40).map(e=>`<button class="row tap" data-rb="${+e.ref|0}"><span class="txt"><b style="font-weight:400">${esc(lab(e))}</b></span>${CHEV}</button>`).join("")}</div></div>`:""}`;
    const doAct=async(body)=>{if(rdBusy)return;rdBusy=true;rdr.classList.add("busy");
      try{const j=await post("/api/browser/act",body);rdRender(j);}catch(e){toast(e.message);}rdBusy=false;rdr.classList.remove("busy");};
    rdr.querySelectorAll("[data-rb]").forEach(b=>b.onclick=()=>doAct({op:"click",ref:+b.dataset.rb}));
    rdr.querySelectorAll("[data-rc]").forEach(c=>c.onchange=()=>doAct({op:"check",ref:+c.dataset.rc,value:c.checked}));
    rdr.querySelectorAll("[data-rf]").forEach(f=>{f.onchange=()=>{if(f.value)post("/api/browser/act",{op:"fill",ref:+f.dataset.rf,value:f.value}).catch(e=>toast(e.message));};
      f.onkeydown=e=>{if(e.key==="Enter"&&f.tagName==="INPUT"){e.preventDefault();f.blur();doAct({op:"fill",ref:+f.dataset.rf,value:f.value,submit:true});}};});
    const lg=rdr.querySelector("#rdLogin");if(lg)lg.onclick=()=>loginCard({site:host,url:d.url,after:()=>loadReader()});
    const mo=rdr.querySelector("#rdMore");if(mo)mo.onclick=()=>{rdr.querySelector(".rd-text").classList.remove("clip");mo.remove();};};
  const loadReader=async()=>{if(rdBusy)return;rdBusy=true;if(!rdr.innerHTML)rdr.innerHTML=`<div class="ws-msg">${yolkee(46,"typing")}<span>Loading…</span></div>`;
    try{rdRender(await api("/api/browser/reader"));}catch(e){rdr.innerHTML=`${failHTML(e)}`;failBind(rdr,()=>loadReader());}rdBusy=false;};
  const showPage=()=>{q("#bpStart").hidden=true;if(bpMode==="simple"){scr.hidden=true;rdr.hidden=false;loadReader();}else{rdr.hidden=true;scr.hidden=false;}};
  box.querySelectorAll("[data-bpm]").forEach(b=>b.onclick=()=>{bpMode=b.dataset.bpm;store.set("yolkee.bpmode",bpMode);drawMode();if(q("#bpStart").hidden)showPage();});drawMode();
  if(pageOpen&&bpMode==="simple")showPage();

  // the same logins as Accounts (one list on this Mac), fetched fresh each time the start page shows
  const showStart=()=>{scr.hidden=true;rdr.hidden=true;q("#bpStart").hidden=false;};
  const open=async u=>{if(!/[.]/.test(u)||/\s/.test(u))u="https://duckduckgo.com/?q="+encodeURIComponent(u);else if(!/^https?:/.test(u))u="https://"+u;
    showPage();msg.hidden=false;try{await post("/api/browser/open",{url:u});}catch(e){toast(e.message);}};
  let soundOn=true;const drawSound=on=>{soundOn=on;const b=q("#bpOut");if(b){b.innerHTML=I(on?'<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>':'<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M16 9.5l5 5M21 9.5l-5 5"/>');b.classList.toggle("off",!on);b.title=on?"Sound on":"Sound off";}};
  q("#bpOut").onclick=()=>{const on=!soundOn;drawSound(on);post("/api/browser/sound",{on}).catch(()=>{});
    if(on&&!S.here)toast("Plays on your Mac");};
  // signing in for a task or an account: a banner with Done; the task's tab comes to the front once
  let siSwitched=false;
  const drawSignin=s2=>{const el=q("#bpSi");if(!el)return;const P=S.signinPending;
    if(!P){el.innerHTML="";return;}
    if(P.task&&!siSwitched&&s2.tabs){siSwitched=true;const tb=s2.tabs.find(x=>x.task===P.task);if(tb&&!tb.active)post("/api/browser/tabs",{op:"switch",id:tb.id}).catch(()=>{});}
    if(el.dataset.k===P.site)return;el.dataset.k=P.site;
    el.innerHTML=`<div class="bp-pk">${I('<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>')}<span><b>Sign in${P.site?` to ${esc(siteName(P.site)||P.site)}`:""}</b><small>Then tap Done.</small></span><button class="alt" id="siNo">Cancel</button><button id="siDone">Done</button></div>`;
    const end=async ok=>{const P2=S.signinPending;S.signinPending=null;el.innerHTML="";el.dataset.k="";
      const r=await post("/api/browser/save_login",{save:ok}).catch(()=>({}));
      if(ok&&r.saved)toast(`Saved your ${r.site} login`,true);
      if(P2?.id)await post(`/api/approvals/${P2.id}/${ok?"approve":"reject"}`,{hash:P2.hash}).catch(()=>{});
      if(ok&&P2?.after)try{P2.after();}catch{}
      if(P2?.back&&P2.back!=="#/mac")nav(P2.back);};
    el.querySelector("#siDone").onclick=()=>end(true);el.querySelector("#siNo").onclick=()=>end(false);};
  // passkeys: macOS only shows its Touch ID sheet on a real window, so for that moment the page opens in one on your Mac
  let pkKey="",pkOut=0;
  const drawPasskey=s2=>{const el=q("#bpPk");if(!el)return;
    const k=s2.passkey_window?"win":s2.passkey?"ask":"";
    if(s2.passkey_window){const signinLike=s2.login_form||/sign.?in|log.?in|auth|identifier|challenge|passkey|webauthn/i.test(s2.url||"");
      pkOut=signinLike?0:pkOut+1;if(pkOut>=3){pkOut=0;post("/api/browser/passkey",{on:false}).then(()=>toast("Signed in. Back to normal.",true)).catch(()=>{});}}
    if(k===pkKey)return;pkKey=k;
    if(!k){el.innerHTML="";return;}
    el.innerHTML=k==="win"?`<div class="bp-pk">${I('<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l2 2M14 9l2 2"/>')}<span><b>Finish with Touch ID</b><small>In the window that opened.</small></span><button id="pkDone">Done</button></div>`
      :S.here?`<div class="bp-pk">${I('<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l2 2M14 9l2 2"/>')}<span><b>Use your passkey?</b><small>Opens a window for Touch ID.</small></span><button id="pkGo">Use Touch ID</button></div>`
      :`<div class="bp-pk">${I('<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l2 2M14 9l2 2"/>')}<span><b>Passkey needed</b><small>Finish on your Mac</small></span></div>`;
    const go=el.querySelector("#pkGo"),dn=el.querySelector("#pkDone");
    if(go)go.onclick=()=>{go.disabled=true;go.textContent="Opening…";post("/api/browser/passkey",{on:true}).catch(e=>toast(e.message));};
    if(dn)dn.onclick=()=>{dn.disabled=true;post("/api/browser/passkey",{on:false}).catch(e=>toast(e.message));};};
  // the first few times, make sure people notice Yolkee up there
  {const n=+(store.get("yolkee.askHint")||0);const fb=q("#bpAsk");fb.classList.add("hello");setTimeout(()=>fb.classList.remove("hello"),7000);
    if(n<4){store.set("yolkee.askHint",n+1);const h=q("#bpHint");setTimeout(()=>{if(h)h.hidden=false;},600);setTimeout(()=>{if(h)h.hidden=true;},7000);}}
  q("#bpForm").onsubmit=e=>{e.preventDefault();const u=q("#bpUrl").value.trim();if(u){q("#bpUrl").blur();open(u);}};
  box.querySelectorAll("[data-bws]").forEach(b=>b.onclick=()=>{q("#bpUrl").value=BROWSE_SITES[+b.dataset.bws][1];open(BROWSE_SITES[+b.dataset.bws][1]);});
  post("/api/browser/view",{phone}).catch(()=>{});
  let tabsKey="", seq=0;
  let curTab="";
  const drawTabs=T0=>{let T=T0||[];curTab=(T.find(t=>t.active)||{}).id||"";   // Yolkee's tabs stay, in yellow, locked
    const key=JSON.stringify(T.map(t=>[t.id,t.title,t.active]));if(key===tabsKey)return;tabsKey=key;
    const el=q("#bpTabs");if(!el)return;
    T=(T||[]).filter(t=>!t.task||t.given);   // Yolkee's own tabs live in its chat, not in your Browser
    el.innerHTML=(T||[]).map(t=>{const host=(t.url||"").split("/")[2]||"";return `<button class="bp-tab ${t.active?"on":""} ${t.task?"ai":""}" data-tab-id="${t.id}" title="${esc(t.title)}">
        ${host?siteBadge(brandOf(host),18,t.title):`<span class="bp-blank"></span>`}<span class="bp-tt">${esc(t.task?name()+" · "+t.title:t.title||"New Tab")}</span>${t.task?`<i class="bp-ai-dot">${yolkee(16,"typing")}</i>`:t.active&&(T||[]).length>1?`<span class="bp-close" data-close="${t.id}" aria-label="Close tab">×</span>`:""}</button>`;}).join("")
      +`<button class="bp-tab bp-new" id="bpNew" aria-label="New tab">${I('<path d="M12 5v14M5 12h14"/>')}</button>`;
    el.querySelectorAll("[data-tab-id]").forEach(b=>b.onclick=async e=>{const c=e.target.closest("[data-close]");
      try{const j=await post("/api/browser/tabs",c?{op:"close",id:c.dataset.close}:{op:"switch",id:b.dataset.tabId});drawTabs(j.tabs);seq=0;}catch(err){toast(err.message);}});
    el.querySelector("#bpNew").onclick=async()=>{try{const j=await post("/api/browser/tabs",{op:"new"});drawTabs(j.tabs);q("#bpUrl").value="";showStart();seq=0;}catch(err){toast(err.message);}};
    el.querySelector(".bp-tab.on")?.scrollIntoView({inline:"nearest",block:"nearest"});};
  // keys go out in order; letters typed while one is on its way travel together (smooth, never out of order)
  let lastKey=0; const Q=[]; let sending=false;
  const pump=async()=>{if(sending||!Q.length)return;sending=true;let it=Q.shift();while(it.text&&Q.length&&Q[0].text)it={text:it.text+Q.shift().text};
    try{await post("/api/browser/keys",it);}catch{}sending=false;pump();};
  const k=b=>{lastKey=Date.now();Q.push(b);pump();};
  img.onclick=async e=>{const rc=img.getBoundingClientRect();
    await post("/api/browser/tap",{x:(e.clientX-rc.left)/rc.width,y:(e.clientY-rc.top)/rc.height}).catch(err=>toast(err.message));
    try{const s2=await api("/api/browser/state");if(s2.input_focus){kb.type=s2.password_focus?"password":"text";kb.autocomplete=s2.password_focus?"current-password":"username";
      kb.placeholder=s2.password_focus?"Password":"Type into the page";if(phone)kb.focus();else scr.focus();}}catch{}};
  kb.addEventListener("beforeinput",e=>{e.preventDefault();if(e.inputType==="deleteContentBackward")return k({key:"Backspace"});if(e.inputType==="insertLineBreak")return k({key:"Enter"});
    const t=e.data||(e.dataTransfer&&e.dataTransfer.getData("text"))||"";if(t)k({text:t});});
  kb.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();k({key:"Enter"});}else if(e.key==="Tab"){e.preventDefault();k({key:"Tab"});}});
  const capsB=q("#bpCaps"), caps=e=>{try{capsB.hidden=!e.getModifierState("CapsLock");}catch{}};
  scr.addEventListener("keydown",e=>{caps(e);if(e.metaKey||e.ctrlKey)return;const sp=["Enter","Backspace","Tab","Escape","ArrowDown","ArrowUp","ArrowLeft","ArrowRight","Delete"];
    if(sp.includes(e.key)){e.preventDefault();k({key:e.key});}else if(e.key.length===1){e.preventDefault();k({text:e.key});}});   // e.key already carries Caps Lock / Shift
  scr.addEventListener("keyup",caps);
  scr.addEventListener("paste",e=>{const t=e.clipboardData?.getData("text");if(t){e.preventDefault();k({text:t});}});
  scr.addEventListener("wheel",e=>{e.preventDefault();post("/api/browser/scroll",{dy:Math.round(e.deltaY*2)}).catch(()=>{});},{passive:false});
  let y0=null;scr.addEventListener("touchstart",e=>{y0=e.touches[0].clientY;},{passive:true});
  scr.addEventListener("touchend",e=>{if(y0==null)return;const dy=y0-e.changedTouches[0].clientY;y0=null;if(Math.abs(dy)>30)post("/api/browser/scroll",{dy:Math.round(dy*3)}).catch(()=>{});},{passive:true});
  // Ask: the page shrinks to the top, the answer shows underneath
  let aiTask=0;
  const aiRun=async(ask,act)=>{const u=q("#bpUrl").value;const ai=q("#bpAi"),t=q("#bpAiT");ai.hidden=false;q("#bpAiMore").hidden=true;t.innerHTML=`<span class="bp-dim">Reading the page…</span>`;
    try{const j=await post("/api/tasks",{prompt:act?`Work on the page that's open in your browser right now${u?" ("+u+")":""}: start with browser_read, then ${ask}`
        :`Use browser_read to read the page that's open in your browser right now${u?" ("+u+")":""} (don't open anything new, don't click or type), then ${ask}`,new_chat:true,label:String(ask).slice(0,80)});
      aiTask=j.id;const me=aiTask;if(curTab)post("/api/browser/tabs",{op:"give",id:curTab,task:j.id}).catch(()=>{});q("#bpAiChat").onclick=()=>{nav("#/chat/"+(j.chat_id||""));};
      while(alive()&&me===aiTask){await new Promise(r=>setTimeout(r,1200));const tk=await api("/api/tasks/"+me).catch(()=>null);if(!tk)continue;
        if(["done","failed","cancelled","awaiting_approval"].includes(tk.status)){t.innerHTML=tk.status==="done"?linkify(parseCards(tk.result||"").text||"Done."):`<span class="bp-dim">${tk.status==="awaiting_approval"?"Waiting for your OK in Chat.":"That didn't work. Try again."}</span>`;q("#bpAiMore").hidden=false;break;}
        const last=(tk.steps||[]).slice(-1)[0];if(last)t.innerHTML=`<span class="bp-dim">${esc(last.text.slice(0,120))}</span>`;}}
    catch(e){t.innerHTML=`<span class="bp-dim">${esc(e.message)}</span>`;}};
  q("#bpAiX").onclick=()=>{aiTask=0;q("#bpAi").hidden=true;};
  const fab=q("#bpAsk");
  const takeOver=async job=>{const u=q("#bpUrl").value, tid=curTab;
    try{const j=await post("/api/tasks",{prompt:`Work on the page that's open in your browser${u?" ("+u+")":""}: start with browser_read, then do this: ${job}. You may click and type on this page and the pages it leads to. Ask me first before anything that pays, books, sends a message, signs up or deletes; never type a password.`,new_chat:true,label:String(job).slice(0,80)});
      if(tid)await post("/api/browser/tabs",{op:"give",id:tid,task:j.id}).catch(()=>{});
      tabsKey="";nav("#/chat/"+(j.chat_id||""));}
    catch(e){toast(e.message);}};
  fab.onclick=e=>{e.stopPropagation();q("#bpHint").hidden=true;fab.classList.remove("hello");store.set("yolkee.askHint","9");
    const hostNow=(q("#bpUrl").value.split("/")[2]||"").replace(/^www\./,"");
    sheet({title:"",left:"Cancel",body:`<div class="to-hd">${yolkee(44,"happy")}<div><b>What should I do?</b>${hostNow?`<small>on ${esc(hostNow)}</small>`:""}</div></div>
      <div class="to-cmp"><textarea id="toJob" rows="1" placeholder="Ask ${esc(name())} anything about this page" enterkeyhint="go"></textarea>
        <button class="to-send" id="toGo" aria-label="Go" disabled>${I('<path d="M12 19V5M5.5 11.5L12 5l6.5 6.5"/>')}</button></div>
      <div class="to-chips">${[["Summarize","sum",'<path d="M5 7h14M5 12h14M5 17h9"/>'],["Fill the form","form",'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 9h8M8 13h8M8 17h4"/>'],["Better price","price",'<path d="M3 12l9-9h8v8l-9 9z"/><circle cx="15.5" cy="8.5" r="1.3"/>']].map(([l,k,ic])=>`<button data-to="${k}">${I(ic)}${l}</button>`).join("")}</div>`,
      onOpen:(el,close)=>{const go=()=>{const v=el.querySelector("#toJob").value.trim();if(!v)return toast("Tell me what to do");close();takeOver(v);};
        const ta=el.querySelector("#toJob"),sb=el.querySelector("#toGo");el.querySelector("#toGo").onclick=go;
        ta.oninput=()=>{sb.disabled=!ta.value.trim();ta.style.height="auto";ta.style.height=Math.min(ta.scrollHeight,140)+"px";};
        ta.onkeydown=e2=>{if(e2.key==="Enter"&&!e2.shiftKey&&!e2.isComposing){e2.preventDefault();go();}};setTimeout(()=>el.querySelector("#toJob").focus(),200);
        el.querySelectorAll("[data-to]").forEach(b2=>b2.onclick=()=>{close();const k2=b2.dataset.to;
          takeOver({sum:"summarize this page in a few short lines",key:"list the key points, names, dates and numbers that matter",
            form:"fill in the form on this page with what you know about me (leave anything you're unsure of empty and tell me), but don't submit it",
            price:"find this same thing cheaper elsewhere and tell me where, with links"}[k2]);});}});};
  // the page's state: address bar, sign-in pages (offer saved logins; save a new one by itself), codes from mail/texts
  let armedFor="", seen=0, saved=false, chipsFor="", codeSince=0, usedCode="";
  (async()=>{while(alive()){try{const s2=await api("/api/browser/state");
      if(s2.open){drawTabs(s2.tabs);setLock(s2.ai_task||0);lockStep();if(blankUrl(s2.url)){if(!q("#bpStart").hidden||document.activeElement===q("#bpUrl"));else showStart();}else if(scr.hidden&&rdr.hidden)showPage();else if(!rdr.hidden&&s2.url!==rdUrl&&!rdBusy)loadReader();
        const ic=q("#bpIc");if(ic)ic.innerHTML=(s2.url||"").startsWith("https:")?I('<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'):I('<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>');const ui=q("#bpUrl");if(ui&&document.activeElement!==ui)ui.value=s2.url||"";
        drawPasskey(s2);drawSignin(s2);
        const host=(s2.url||"").split("/")[2]||"";if(typeof s2.sound==="boolean"&&s2.sound!==soundOn)drawSound(s2.sound);
        const signinPage=s2.login_form||/sign.?in|log.?in|signup|auth|account|identifier|challenge/i.test(s2.url||"");
        if(signinPage&&armedFor!==host){armedFor=host;saved=false;}
        if(s2.login_form||signinPage){
          if(chipsFor!==host){chipsFor=host;const c0=q("#bpChips");
            if(c0&&!c0.querySelector(".bp-login")){c0.insertAdjacentHTML("afterbegin",`<div class="bp-pk bp-login">${I('<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l2 2M14 9l2 2"/>')}<span><b>Sign in to ${esc(siteName(host.replace(/^www\./,""))||host)}</b><small>With your saved passwords</small></span><button id="bpLogin">Sign In</button></div>`);
              q("#bpLogin").onclick=()=>loginCard({site:host,url:s2.url,aid:S.signinPending?.id||0,hash:S.signinPending?.hash,task:S.signinPending?.task||0,after:()=>{if(S.signinPending?.id){S.signinPending=null;q("#bpSi").innerHTML="";}}});
              if(IS_PHONE&&!(S.lcAuto||{})[host]){S.lcAuto={...(S.lcAuto||{}),[host]:1};setTimeout(()=>q("#bpLogin")?.click(),400);}}
          }}
        else if(chipsFor){chipsFor="";const c=q("#bpChips");if(c)c.innerHTML="";}
        {const c=q("#bpChips");if(c&&s2.save_offer&&!c.querySelector(".bp-saved,.bp-offer")){
          c.insertAdjacentHTML("afterbegin",`<div class="bp-pk bp-offer">${I('<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>')}<span><b>Save this login?</b><small>${esc(s2.save_offer)}</small></span><button class="alt" data-sv="0">Not Now</button><button data-sv="1">Save</button></div>`);
          c.querySelectorAll("[data-sv]").forEach(b=>b.onclick=async()=>{const r=await post("/api/browser/save_login",{save:b.dataset.sv==="1"}).catch(er=>({error:er.message}));
            c.querySelector(".bp-offer")?.remove();if(r.error)toast(r.error);else if(r.saved){chipsFor="";toast(`Saved your ${r.site} login`,true);}});}
          if(c&&!s2.save_offer)c.querySelector(".bp-offer")?.remove();
          if(!s2.save_error)c?.querySelector(".bp-err")?.remove();   // saved after all: the note goes
          if(s2.save_error&&c&&!c.querySelector(".bp-err"))c.insertAdjacentHTML("afterbegin",`<div class="bp-pk bp-err"><span><b>Couldn't save the login</b><small>Try signing in again</small></span></div>`);}
        if(s2.saved_login&&saved!==s2.saved_login){chipsFor="";saved=s2.saved_login;S.siteAdd=null;const c=q("#bpChips");   // the Mac saved the login that just worked
          if(c){c.innerHTML=`<div class="bp-saved">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}<span>Saved your <b>${esc(s2.saved_login.replace(/^www\./,""))}</b> login to Accounts</span><a href="#/accounts">View</a></div>`;setTimeout(()=>{if(c.querySelector(".bp-saved"))c.innerHTML="";},8000);}}
        if(s2.code_field){if(!codeSince)codeSince=Date.now()/1000-120;const c=await api(`/api/browser/otp?since=${codeSince}`).catch(()=>({}));
          if(c.code&&c.code!==usedCode){usedCode=c.code;const pill=q("#bpCode");pill.innerHTML=`<span>${c.from?`Code filled in from ${esc(c.from)}`:"Code filled in"}</span>`;pill.hidden=false;setTimeout(()=>{pill.hidden=true;},6000);}}
        else if(!s2.code_field)codeSince=0;}}catch{}
    await new Promise(r=>setTimeout(r,1200));}})();
  // the live picture
  let shotUrl="";
  while(alive()){
    if(scr.hidden){await new Promise(r=>setTimeout(r,700));continue;}
    try{const rr=await fetch(`/api/browser/frame?after=${seq}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
      if(rr.status===200){seq=+(rr.headers.get("X-Seq")||seq+1);const u=URL.createObjectURL(await rr.blob());img.onload=()=>{if(shotUrl&&shotUrl!==u)URL.revokeObjectURL(shotUrl);shotUrl=u;};img.src=u;msg.hidden=true;}
      else if(rr.status!==204)await new Promise(r=>setTimeout(r,1000));}
    catch{await new Promise(r=>setTimeout(r,1000));}
    if(document.hidden)await new Promise(r=>setTimeout(r,1500));
  }
}

async function webPanel(box){
  const my=++webLoop, alive=()=>my===webLoop&&box.isConnected&&!box.closest("[hidden]");
  let st={}; try{st=await api("/api/browser/state");}catch{}
  if(!alive()) return;
  const q=sel=>box.querySelector(sel);
  if(!st.enabled){box.innerHTML=`<div class="mac-off">${yolkee(90,"sleep")}<h2>Browser is off</h2><p class="mac-sub">Lets ${esc(name())} order and book on websites.</p><button class="btn-wide" id="brOn">Turn On</button><div class="out" id="out-browser"></div></div>`;
    q("#brOn").onclick=async()=>{await flip("browser",true);setTimeout(()=>{if(tab()==="mac")loadMac();},1500);};return;}
  box.innerHTML=`${S.siteAdd?`<div class="site-bar"><span>Sign in to <b>${esc(S.siteAdd.site)}</b> below, then tap Done.</span><button class="pill-btn fill" id="siteDone">Done</button></div>`:""}<form class="br-url" id="brForm"><input id="brUrl" inputmode="url" autocapitalize="off" autocomplete="off" spellcheck="false" placeholder="Search or enter a website" value="${esc(st.url||"")}"><button class="pill-btn">Go</button></form>
    <div class="br-save" id="brSave" hidden><span>Save this login for <b id="brSaveSite"></b>?</span><button class="pill-btn" id="brNo">Not Now</button><button class="pill-btn fill" id="brYes">Save</button></div>
    <div class="screen scr-live br-view"><img id="brShot" alt=""><div class="scr-msg" id="brMsg">${st.open?"Loading…":"Type a website above, or pick one below."}</div></div>
    ${st.open?"":`<div class="browse-grid" id="brStart" style="margin-top:12px">${BROWSE_SITES.map(([n,u,dom],i)=>`<button class="browse-t" data-bws="${i}">${siteBadge(dom,40,n)}<span>${esc(n)}</span></button>`).join("")}</div>`}
    <div class="br-ask"><button class="pill-btn fill" id="brAsk">${I(SPARK_I)} Ask ${esc(name())} about this page</button></div>
    <div class="br-keys"><button class="plus" id="brUp" aria-label="Scroll up">▲</button><button class="plus" id="brDown" aria-label="Scroll down">▼</button>
      <form id="brTypeF" class="br-type"><input id="brType" placeholder="Type into the page" autocapitalize="off" autocorrect="off" autocomplete="off" spellcheck="false"><button class="pill-btn">Type</button></form>
      <button class="plus" id="brEnter" aria-label="Enter">⏎</button><button class="plus" id="brBack" aria-label="Delete">⌫</button></div>`;
  const img=q("#brShot"), msg=q("#brMsg"); let url="";
  const sd=q("#siteDone"); if(sd) sd.onclick=async()=>{sd.disabled=true;
    try{const r=await post("/api/sites/done",{site:S.siteAdd.site});S.siteAdd=null;
      toast(r.saved?`Saved. ${name()} is getting to know your account.`:`Signed in. ${name()} is getting to know your account.`,true);loadMac();}
    catch(e){toast(e.message);sd.disabled=false;}};
  const k=b=>post("/api/browser/keys",b).catch(e=>toast(e.message));
  q("#brForm").onsubmit=async e=>{e.preventDefault();let u=q("#brUrl").value.trim();if(!u)return;
    if(!/[.]/.test(u)||/\s/.test(u))u="https://duckduckgo.com/?q="+encodeURIComponent(u);
    msg.textContent="Opening…";msg.hidden=false;try{await post("/api/browser/open",{url:u});}catch(err){toast(err.message);}};
  box.querySelectorAll("[data-bws]").forEach(b=>b.onclick=async()=>{const [n,u]=BROWSE_SITES[+b.dataset.bws];msg.textContent="Opening…";msg.hidden=false;q("#brStart")?.remove();try{await post("/api/browser/open",{url:u});}catch(e){toast(e.message);}});
  q("#brAsk").onclick=()=>{const u=q("#brUrl")?.value||"",go=t=>{askChat(`Use browser_read to read the page that's open in your browser right now${u?" ("+u+")":""} (don't open anything new, don't click or type), then ${t}`,String(t).slice(0,60));};
    actionSheet({title:"Ask "+name(),actions:[{label:"Summarize This Page",fn:()=>go("summarize it in a few short lines.")},{label:"Pull Out the Key Points",fn:()=>go("list the key points, names, dates and numbers that matter.")},
      {label:"Ask Something…",fn:()=>sheet({title:"Ask About This Page",left:"Cancel",right:"Ask",body:`<div class="me-box"><input class="me-in" id="brQ" placeholder="e.g. Is this job a good fit for me?" autocomplete="off"></div>`,
        onOpen:el=>setTimeout(()=>el.querySelector("#brQ").focus(),150),onRight:el=>{const v=el.querySelector("#brQ").value.trim();if(!v)return false;go("answer: "+v);}})},{label:"Cancel",style:"cancel"}]});};
  const sv=q("#brSave"); let armedFor="";
  q("#brYes").onclick=async()=>{try{const r=await post("/api/sites/done",{site:q("#brSaveSite").textContent,save:true,learn:false});sv.hidden=true;toast(r.saved?"Saved to your Mac's Keychain":"Saved",true);}catch(e){toast(e.message);}};
  q("#brNo").onclick=async()=>{try{await post("/api/sites/done",{site:q("#brSaveSite").textContent,save:false,signed_in:true});}catch{}sv.hidden=true;};
  q("#brTypeF").onsubmit=e=>{e.preventDefault();const t=q("#brType").value;if(t){k({text:t});q("#brType").value="";}};
  q("#brEnter").onclick=()=>k({key:"Enter"}); q("#brBack").onclick=()=>k({key:"Backspace"});
  q("#brUp").onclick=()=>post("/api/browser/scroll",{dy:-500}); q("#brDown").onclick=()=>post("/api/browser/scroll",{dy:500});
  img.onclick=e=>{const r=img.getBoundingClientRect();post("/api/browser/tap",{x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height}).catch(err=>toast(err.message));};
  while(alive()){
    try{const s2=await api("/api/browser/state");
      if(s2.open){const r=await fetch("/api/browser/shot?t="+Date.now(),{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
        if(r.ok){const u=URL.createObjectURL(await r.blob());img.src=u;if(url)URL.revokeObjectURL(url);url=u;msg.hidden=true;}
        const ui=q("#brUrl");if(ui&&document.activeElement!==ui)ui.value=s2.url||"";
        if(!S.siteAdd){if(s2.login_form&&!s2.captured&&armedFor!==s2.url){armedFor=s2.url;post("/api/browser/arm",{}).catch(()=>{});}
          if(s2.captured&&sv.hidden){q("#brSaveSite").textContent=(s2.url||"").split("/")[2]?.replace(/^www\./,"")||"this site";sv.hidden=false;}}
        const ti=q("#brType");if(ti){const pw=!!s2.password_focus;if((ti.type==="password")!==pw){ti.type=pw?"password":"text";ti.placeholder=pw?"Password":"Type into the page";ti.autocomplete=pw?"current-password":"off";}}}
    }catch{}
    await new Promise(r=>setTimeout(r,document.hidden?4000:1000));
  }
  if(url)URL.revokeObjectURL(url);
}
/* ---- Wallet: cards in the Mac's Keychain, Apple Pay first. Numbers never reach the AI. ---- */
const CARD_I='<rect x="2.5" y="5.5" width="19" height="13" rx="2.5"/><path d="M2.5 10h19M6.5 14.5h4"/>';
const APPLE_I='<path d="M16.4 12.6c0-2.3 1.9-3.4 2-3.5-1.1-1.6-2.8-1.8-3.4-1.8-1.4-.1-2.8.9-3.5.9s-1.9-.9-3.1-.8c-1.6 0-3 .9-3.8 2.3-1.6 2.8-.4 7 1.2 9.3.8 1.1 1.7 2.4 2.9 2.3 1.2 0 1.6-.7 3-.7s1.8.7 3.1.7c1.3 0 2.1-1.1 2.8-2.3.9-1.3 1.3-2.6 1.3-2.6s-2.5-1-2.5-3.8zM14.2 5.8c.6-.8 1.1-1.9 1-3-1 0-2.1.7-2.8 1.5-.6.7-1.1 1.8-1 2.9 1.1.1 2.1-.6 2.8-1.4z" fill="currentColor" stroke="none"/>';
const cardRow=(c,attr)=>`<button class="row tap" ${attr}><span class="wl-card wl-${esc(c.brand.toLowerCase())}">${esc(c.brand==="Mastercard"?"MC":c.brand==="Amex"?"AMEX":c.brand.toUpperCase().slice(0,4))}</span><span class="txt"><b>${esc(c.label||c.brand)} •• ${esc(c.last4)}</b><small>${esc([c.name,"Exp "+c.exp,c.default?"Default":""].filter(Boolean).join(" · "))}</small></span>${CHEV}</button>`;
function walletAddSheet(after,agent){   // agent: the Agent Card, a card just for Yolkee with its own limits. Scan the card with the camera: your Mac reads it (no AI, photo not kept); you add the code from the back
  let sc=null,manual=false,busy=false;
  const body=()=>sc?`<div class="section" style="margin-top:14px"><div class="wl-got"><b>${esc(sc.brand||"Card")} •••• ${esc(sc.last4)}</b><small>Read on your Mac</small></div>
      <div class="list" style="padding:0 16px;margin-top:10px">
      <input class="inp" id="wnName" autocomplete="cc-name" placeholder="Name on card" value="${esc(sc.name||"")}"><div style="border-top:.5px solid var(--sep)"></div>
      <div style="display:flex;gap:12px"><input class="inp" id="wnExp" inputmode="numeric" placeholder="MM/YY" value="${esc(sc.exp||"")}" style="flex:1"><input class="inp" id="wnCvc" autocomplete="cc-csc" inputmode="numeric" maxlength="4" placeholder="Code on back" style="flex:1"></div>
      <div style="border-top:.5px solid var(--sep)"></div><input class="inp" id="wnLabel" placeholder="${agent?"Label (optional), e.g. Privacy.com":"Label (optional), e.g. Work card"}"></div>${agent?`<div class="section" style="margin-top:14px"><div class="list" style="padding:0 16px"><div class="wl-lim"><span>Each purchase up to</span><input class="inp" id="wnPer" inputmode="decimal" placeholder="$200" value="200"></div><div style="border-top:.5px solid var(--sep)"></div><div class="wl-lim"><span>Each month up to</span><input class="inp" id="wnMonth" inputmode="decimal" placeholder="$500" value="500"></div></div></div>`:""}
      <p class="foot"></p></div>`
    :manual?`<div class="section" style="margin-top:14px"><div class="list" style="padding:0 16px">
      <input class="inp" id="wnName" autocomplete="cc-name" placeholder="Name on card"><div style="border-top:.5px solid var(--sep)"></div>
      <input class="inp" id="wnNum" autocomplete="cc-number" inputmode="numeric" placeholder="Card number"><div style="border-top:.5px solid var(--sep)"></div>
      <div style="display:flex;gap:12px"><input class="inp" id="wnExp" autocomplete="cc-exp" inputmode="numeric" placeholder="MM/YY" style="flex:1"><input class="inp" id="wnCvc" autocomplete="cc-csc" inputmode="numeric" maxlength="4" placeholder="CVC" style="flex:1"></div>
      <div style="border-top:.5px solid var(--sep)"></div><input class="inp" id="wnLabel" placeholder="${agent?"Label (optional), e.g. Privacy.com":"Label (optional), e.g. Work card"}"></div>${agent?`<div class="section" style="margin-top:14px"><div class="list" style="padding:0 16px"><div class="wl-lim"><span>Each purchase up to</span><input class="inp" id="wnPer" inputmode="decimal" placeholder="$200" value="200"></div><div style="border-top:.5px solid var(--sep)"></div><div class="wl-lim"><span>Each month up to</span><input class="inp" id="wnMonth" inputmode="decimal" placeholder="$500" value="500"></div></div></div>`:""}
      <p class="foot">${agent?"Make a virtual card for this at your bank or a service like Privacy.com. ":""}Kept in your Mac's Keychain. Used only to pay after you approve an order.</p></div>`
    :`<div class="wl-scan"><button class="wl-cam" id="wnScan" ${busy?"disabled":""}>${busy?`<i class="hr-spin"></i><b>Reading your card…</b>`:`${I('<rect x="2.5" y="5.5" width="19" height="13" rx="2.5"/><path d="M2.5 9.5h19M6 15h4"/>')}<b>Scan Card</b><small>Front of the card</small>`}</button>
      <p class="foot" style="text-align:center">Your Mac reads it with Apple's own text recognition. The photo isn't kept and no AI sees your card.</p>
      <button class="linkbtn" id="wnShot">Choose a Screenshot</button><button class="linkbtn" id="wnManual">Enter manually</button></div>`;
  sheet({title:agent?"Agent Card":"Add Card",left:"Cancel",right:"Save",body:body(),
    onOpen:(sh)=>{const draw=()=>{sh.querySelector(".sheet-body").innerHTML=body();bind();};
      const bind=()=>{const m=sh.querySelector("#wnManual");if(m)m.onclick=()=>{manual=true;draw();};
        const pick=cam=>{document.getElementById("cardPick")?.remove();   // the camera, or a screenshot of a virtual card
          const inp=document.createElement("input");inp.type="file";inp.accept="image/*";if(cam)inp.setAttribute("capture","environment");inp.id="cardPick";inp.hidden=true;document.body.appendChild(inp);
          inp.onchange=async()=>{const f=inp.files[0];inp.remove();if(!f)return;busy=true;draw();
            try{const small=await shrinkPhoto(f,2000).catch(()=>null)||f;
              const r=await fetch("/api/wallet/scan",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":small.type||"image/jpeg"},body:small});
              const j=await r.json();if(!r.ok)throw new Error(j.error||"Couldn't read it");sc=j;}catch(e){toast(e.message);}
            busy=false;draw();if(sc)setTimeout(()=>sh.querySelector("#wnCvc")?.focus(),80);};
          inp.click();};
        const b=sh.querySelector("#wnScan");if(b)b.onclick=()=>pick(true);
        const bs=sh.querySelector("#wnShot");if(bs)bs.onclick=()=>pick(false);};bind();},
    onRight:async el=>{const v=id=>(el.querySelector(id)||{}).value||"";
      if(!sc&&!manual){toast("Scan the card first");return false;}
      try{await withFace(f=>post("/api/wallet",{...(sc?{scan:sc.scan}:{number:v("#wnNum")}),name:v("#wnName"),exp:v("#wnExp"),cvc:v("#wnCvc"),label:v("#wnLabel"),...(agent?{agent:true,per:v("#wnPer"),month:v("#wnMonth")}:{}),...f}));
        ["#wnNum","#wnCvc"].forEach(id=>{const x=el.querySelector(id);if(x)x.value="";});sc=null;toast(agent?"Agent Card added":"Card added",true);after?.();}catch(e){toast(e.message);return false;}}});
}
const money0=n=>"$"+Number(n||0).toLocaleString("en-US",{maximumFractionDigits:0});
function agentLine(a){return [a.per?`${money0(a.per)} a purchase`:"",a.month?`${money0(Math.max(0,a.month-a.spent))} of ${money0(a.month)} left this month`:""].filter(Boolean).join(" · ")||"No limits";}
function agentCardSheet(a,after){
  sheet({title:"Agent Card",left:"Done",right:"Save",body:`<div class="wl-ag-top"><span class="wl-card wl-${esc(a.brand.toLowerCase())}">${esc(a.brand.toUpperCase().slice(0,4))}</span><b>${esc(a.label||a.brand)} •• ${esc(a.last4)}</b><small>${esc(agentLine(a))}</small></div>
    <div class="section" style="margin-top:14px"><div class="list" style="padding:0 16px"><div class="wl-lim"><span>Each purchase up to</span><input class="inp" id="agPer" inputmode="decimal" value="${a.per||""}" placeholder="No limit"></div><div style="border-top:.5px solid var(--sep)"></div>
      <div class="wl-lim"><span>Each month up to</span><input class="inp" id="agMonth" inputmode="decimal" value="${a.month||""}" placeholder="No limit"></div></div></div>
    <div style="padding:16px"><button class="btn-wide danger" id="agRm">Remove Agent Card</button></div>`,
    onOpen:(el,close)=>{el.querySelector("#agRm").onclick=()=>actionSheet({message:"Remove the Agent Card?",actions:[{label:"Remove",style:"destructive",fn:async()=>{try{await withFace(f=>post(`/api/wallet/${a.id}/remove`,{...f}));close();toast("Removed",true);after?.();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});},
    onRight:async el=>{try{await post(`/api/wallet/${a.id}/limits`,{per:el.querySelector("#agPer").value,month:el.querySelector("#agMonth").value});toast("Saved",true);after?.();}catch(e){toast(e.message);return false;}}});}
function walletCardSheet(c,after){
  actionSheet({title:`${c.label||c.brand} •• ${c.last4}`,actions:[...(c.default?[]:[{label:"Use by Default",fn:async()=>{await post(`/api/wallet/${c.id}/default`,{});after?.();}}]),
    {label:"Remove Card",style:"destructive",fn:async()=>{try{await withFace(f=>post(`/api/wallet/${c.id}/remove`,{...f}));toast("Removed",true);after?.();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});
}
async function loadWallet(){
  const box=$("#walletBox");if(!box)return;
  let w;try{w=await api("/api/wallet");}catch{return;}
  box.innerHTML=`<div class="section">${secH("Wallet")}<div class="list">
      <div class="row"><span class="wl-ap">${I(APPLE_I)}</span><span class="txt"><b>Apple Pay First</b><small>Pay on iPhone when offered</small></span>${`<label class="switch"><input type="checkbox" id="wlAp" ${w.prefer==="applepay"?"checked":""}><span></span></label>`}</div>
      ${w.cards.map(c=>cardRow(c,`data-wc="${c.id}"`)).join("")}
      <button class="row tap add-row" id="wlAdd"><span class="txt"><b style="color:var(--tint)">Add Card…</b></span></button></div></div>
    <div class="section">${secH("Agent Card")}<div class="list">
      ${w.agent?`<button class="row tap" id="wlAg"><span class="wl-card wl-${esc(w.agent.brand.toLowerCase())} wl-agent">${esc(w.agent.brand.toUpperCase().slice(0,4))}</span><span class="txt"><b>${esc(w.agent.label||w.agent.brand)} •• ${esc(w.agent.last4)}</b><small>${esc(agentLine(w.agent))}</small></span>${CHEV}</button>`
        :`<button class="row tap" id="wlAgAdd"><span class="wl-ap">${I(CARD_I)}</span><span class="txt"><b>Add Agent Card</b><small>A card just for ${esc(name())}, with its own limits</small></span>${CHEV}</button>`}</div></div>`;
  const ag=$("#wlAg");if(ag)ag.onclick=()=>agentCardSheet(w.agent,loadWallet);
  const aa=$("#wlAgAdd");if(aa)aa.onclick=()=>walletAddSheet(loadWallet,true);
  $("#wlAp").onchange=e=>post("/api/wallet/prefer",{method:e.target.checked?"applepay":"card"}).catch(er=>toast(er.message));
  $("#wlAdd").onclick=()=>walletAddSheet(loadWallet);
  box.querySelectorAll("[data-wc]").forEach(b=>b.onclick=()=>walletCardSheet(w.cards.find(x=>x.id===b.dataset.wc),loadWallet));
}
function cardSheet(a){   // your Wallet's cards (the Agent Card first), or a new one; the numbers go into the page, not to the AI
  api("/api/wallet").then(w=>cardSheet2(a,[...(w.agent?[{...w.agent,label:"Agent Card",name:agentLine(w.agent)}]:[]),...(w.cards||[])])).catch(()=>cardSheet2(a,[]));}
function cardSheet2(a,cards){
  sheet({title:"Pay With",left:"Cancel",body:`<div class="verify">
      ${cards.length?`<div class="section" style="margin-top:14px"><div class="list">${cards.map(c=>cardRow(c,`data-use="${c.id}"`)).join("")}</div></div><div class="lc-or">or a new card</div>`:""}
      <div class="section" style="margin-top:14px"><div class="list" style="padding:0 16px">
        <input class="inp" id="ccName" autocomplete="cc-name" placeholder="Name on card">
        <div style="border-top:.5px solid var(--sep)"></div>
        <input class="inp" id="ccNum" autocomplete="cc-number" inputmode="numeric" placeholder="Card number">
        <div style="border-top:.5px solid var(--sep)"></div>
        <div style="display:flex;gap:12px"><input class="inp" id="ccExp" autocomplete="cc-exp" inputmode="numeric" placeholder="MM/YY" style="flex:1">
          <input class="inp" id="ccCvc" autocomplete="cc-csc" inputmode="numeric" maxlength="4" placeholder="CVC" style="flex:1"></div></div></div>
      <label class="cc-keep"><input type="checkbox" id="ccKeep" checked> Save to Wallet</label>
      <div style="padding:0 16px"><button class="btn-wide" id="ccGo">Continue</button></div>
      <p class="foot" id="ccMsg"></p></div>`,
    onOpen:(el,close)=>{const msg=el.querySelector("#ccMsg");
      el.querySelectorAll("[data-use]").forEach(b=>b.onclick=async()=>{b.disabled=true;msg.textContent="Adding…";
        try{const j=await withFace(f=>post("/api/browser/card",{aid:a.id,wallet_id:b.dataset.use,...f}));if(j.ok){close();toast("Card added",true);refresh();}else msg.textContent=j.message;}
        catch(err){msg.textContent=err.message;}b.disabled=false;});
      el.querySelector("#ccGo").onclick=async e=>{e.target.disabled=true;msg.textContent="Adding…";
        const v=id=>el.querySelector(id).value;
        try{const j=await withFace(f=>post("/api/browser/card",{aid:a.id,name:v("#ccName"),number:v("#ccNum"),exp:v("#ccExp"),cvc:v("#ccCvc"),save:el.querySelector("#ccKeep").checked,...f}));
          ["#ccNum","#ccCvc","#ccExp"].forEach(id=>el.querySelector(id).value="");
          if(j.ok){close();toast("Card added",true);refresh();}else msg.textContent=j.message;}
        catch(err){msg.textContent=err.message;}e.target.disabled=false;};}});
}
/* ---- Sign in: one native card with real fields, so Apple's Passwords can fill any site (key icon / "Passwords…").
   What you type goes straight into the site's form on the Mac and into the Keychain, never to the AI. ---- */
function loginCard(o={}){
  const site=(o.site||"").replace(/^www\./,""), nm=siteName(site)||site||"this site";
  sheet({title:"",left:"Cancel",body:`<div class="lc"><div class="lc-head">${site?siteBadge(brandOf(site),56,nm):yolkee(56,"happy")}<h2>Sign in to ${esc(nm)}</h2></div>
      <div id="lcSso"></div><div id="lcSaved"></div>
      <form class="lc-form" id="lcForm" autocomplete="on" onsubmit="return false">
        <input class="lc-in" id="lcUser" name="username" type="text" autocomplete="username" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="Email or username">
        <input class="lc-in" id="lcPass" name="password" type="password" autocomplete="current-password" placeholder="Password">
        <input class="lc-in" id="lcCode" name="code" inputmode="numeric" autocomplete="one-time-code" placeholder="Code" hidden>
        <button class="hs-go" id="lcGo" type="submit">Sign In</button></form>
      <p class="lc-msg" id="lcMsg"></p>
      <div class="hs-more"><button id="lcPage">Type on the page instead</button></div></div>`,
    onOpen:(el,close)=>{el.classList.add("lc-sheet");
      const u=el.querySelector("#lcUser"),pw=el.querySelector("#lcPass"),code=el.querySelector("#lcCode"),go=el.querySelector("#lcGo"),msg=el.querySelector("#lcMsg");
      let step="pw";
      const done=()=>{close();toast(`Signed in to ${nm}`,true);if(o.after)try{o.after();}catch{};try{refresh();}catch{}};
      // fastest: the page offers Google / Apple (no password at all) → one tap here, Yolkee taps it there
      api("/api/browser/sso"+(o.aid?"?aid="+o.aid:"")).then(j=>{const O=j.options||[];if(!O.length)return;
        const G='<svg viewBox="0 0 24 24" width="18" height="18"><path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.4h6.5a5.6 5.6 0 0 1-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.7z"/><path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.4 1.2-4.1 1.2-3.1 0-5.8-2.1-6.7-5H1.3v3.1A12 12 0 0 0 12 24z"/><path fill="#FBBC05" d="M5.3 14.3a7.2 7.2 0 0 1 0-4.6V6.6h-4a12 12 0 0 0 0 10.8z"/><path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4A12 12 0 0 0 1.3 6.6l4 3.1c.9-2.9 3.6-4.9 6.7-4.9z"/></svg>';
        const A='<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M16.4 12.6c0-2.6 2.1-3.8 2.2-3.9-1.2-1.8-3.1-2-3.7-2-1.6-.2-3.1.9-3.9.9s-2.1-.9-3.4-.9a5 5 0 0 0-4.3 2.6c-1.8 3.2-.5 7.9 1.3 10.5.9 1.3 1.9 2.7 3.3 2.6 1.3-.1 1.8-.9 3.4-.9s2 .9 3.4.8c1.4 0 2.3-1.3 3.2-2.6a11 11 0 0 0 1.4-3c0 .1-2.9-1.1-2.9-4.1zM13.9 4.9c.7-.9 1.2-2.1 1.1-3.3-1 0-2.3.7-3 1.6-.7.8-1.3 2-1.1 3.2 1.1.1 2.3-.6 3-1.5z"/></svg>';
        el.querySelector("#lcSso").innerHTML=`<div class="lc-sso">${O.map(x=>`<button class="lc-sso-b ${x.kind}" data-sso="${x.kind}">${x.kind==="google"?G:A}<span>${esc(x.label)}</span></button>`).join("")}</div><div class="lc-or"><span>or</span></div>`;
        el.querySelectorAll("[data-sso]").forEach(b=>b.onclick=async()=>{msg.textContent="Signing in…";b.disabled=true;
          try{const r=await post("/api/browser/sso",{kind:b.dataset.sso,aid:o.aid||0});if(r.ok&&r.moved!==false)return done();msg.textContent=r.message||"";if(r.ok)setTimeout(done,1500);}
          catch(e){msg.textContent=e.message;}b.disabled=false;});}).catch(()=>{});
      api("/api/logins"+(o.url||site?"?url="+encodeURIComponent(o.url||("https://"+site)):"")).then(j=>{const L=(j.logins||[]).filter(l=>!l.nopw).slice(0,3);if(!L.length)return;
        el.querySelector("#lcSaved").innerHTML=`<div class="list lc-saved">${L.map(l=>`<button class="row tap" data-lid="${l.id}">${I('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>')}<span class="txt"><b>${esc(l.username||siteName(l.site))}</b><small>Saved · ${esc(siteName(l.site))}</small></span>${CHEV}</button>`).join("")}</div><div class="lc-or">or</div>`;
        el.querySelectorAll("[data-lid]").forEach(b=>b.onclick=async()=>{msg.textContent="Signing in…";b.disabled=true;
          try{const r=await withFace(f=>post("/api/browser/signin_saved",{id:b.dataset.lid,aid:o.aid||0,...f}));
            if(r.ok)return done();if(r.need_code){step="code";code.hidden=false;code.focus();msg.textContent=r.message||"Enter the code the site sent you.";return;}
            msg.textContent=r.message||"That didn't work. Try typing it.";}catch(e){msg.textContent=e.message;}b.disabled=false;});}).catch(()=>{});
      el.querySelector("#lcPage").onclick=()=>{close();setTimeout(()=>webSheet({site,label:nm,mode:"signin",aid:o.aid||0,hash:o.hash,after:o.after}),300);};
      el.querySelector("#lcForm").onsubmit=async e=>{e.preventDefault();msg.textContent="";go.disabled=true;
        try{if(step==="code"){const r=await post("/api/browser/code",{code:code.value.trim(),aid:o.aid||0});if(r.ok)return done();msg.textContent=r.message||"That code didn't work.";go.disabled=false;return;}
          if(!pw.value){msg.textContent="Enter your password";go.disabled=false;pw.focus();return;}
          go.textContent="Signing in…";
          const body={username:u.value.trim(),password:pw.value,aid:o.aid||0,hash:o.hash,save:true};
          const r=o.aid?await withFace(f=>post("/api/browser/signin",{...body,...f})):await post("/api/browser/signin",body);
          pw.value="";body.password="";go.textContent="Sign In";go.disabled=false;
          if(r.ok)return done();
          if(r.need_code){step="code";u.hidden=true;pw.hidden=true;code.hidden=false;go.textContent="Continue";msg.textContent=r.message||"Enter the code the site sent you.";code.focus();return;}
          if(r.need_human){msg.textContent=r.message;return;}
          msg.textContent=r.message||"That didn't work. Check the password and try again.";}
        catch(er){msg.textContent=er.message;go.textContent="Sign In";go.disabled=false;}};
      setTimeout(()=>(u.value?pw:u).focus(),250);}});
}
function importLoginsSheet(){
  sheet({title:"Import Passwords",left:"Cancel",body:`<div class="hs" style="padding-top:8px">${guide({title:"Bring your passwords",sub:"From Apple's Passwords app, Chrome or another password manager. They go into this Mac's Keychain.",
      steps:[["Export them","Passwords app → File → Export All Passwords…  (Chrome: Settings → Passwords → Export)"],["Choose the file here","It's read once; nothing else keeps it"],["Delete the exported file","It holds your passwords in plain text"]],go:["imPick","Choose File…"]})}
      <input type="file" id="imFile" accept=".csv,text/csv" hidden></div>`,
    onOpen:(el,close)=>{const f=el.querySelector("#imFile");el.querySelector("#imPick").onclick=()=>f.click();
      f.onchange=async()=>{const file=f.files[0];if(!file)return;const b=el.querySelector("#imPick");b.disabled=true;b.textContent="Importing…";
        try{const r=await fetch("/api/logins/import",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":"text/csv"},body:await file.text()});
          const j=await r.json().catch(()=>({}));f.value="";if(!r.ok)throw new Error(j.error||"Couldn't import");
          close();loadAccounts();actionSheet({title:`Imported ${j.imported} password${j.imported===1?"":"s"}`,message:"Now delete the exported file",actions:[{label:"OK",style:"cancel"}]});}
        catch(e){toast(e.message);b.disabled=false;b.textContent="Choose File…";}};}});
}
function signInOnMac(a){   // you sign in yourself on the real page, in a window right here (Browser is only for your own browsing)
  signInWebSheet(a);
}
/* Your Chrome, inside the app: the page live, your taps and typing go to it. Chrome itself stays in the back. */
function chromeView({task=-1,url="",title="",onDone}={}){
  let n=0;const T=task;
  sheet({title:title||"Sign In",left:"Close",right:"Done",body:`<div class="cv">
      <div class="cv-screen" id="cvS"><img id="cvImg" alt=""><div class="cv-wait" id="cvWait">${yolkee(44,"typing")}<span>Opening…</span></div></div>
      <form class="cv-type" id="cvF" autocomplete="on"><button type="button" class="cv-k" id="cvPw" aria-label="Password">🔑</button>
        <input id="cvT" name="username" placeholder="Tap a field on the page, then type" autocomplete="username" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="go">
        <button type="button" class="cv-k" data-k="Backspace" aria-label="Delete">⌫</button><button type="button" class="cv-k" data-k="Tab" aria-label="Next field">⇥</button><button class="cv-go" type="submit">Go</button></form></div>`,
    onRight:()=>{onDone?.();},
    onOpen:(el)=>{el.classList.add("cv-sheet");const img=el.querySelector("#cvImg"),wait=el.querySelector("#cvWait"),inp=el.querySelector("#cvT");
      const act=b=>post("/api/chrome/act",{task:T,...b}).catch(e=>toast(e.message));
      const loop=async()=>{while(el.isConnected){try{const r=await fetch(`/api/chrome/shot?task=${T}&n=${n++}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
          if(r.ok){const u=URL.createObjectURL(await r.blob()),old=img.src;img.src=u;wait.hidden=true;if(old.startsWith("blob:"))setTimeout(()=>URL.revokeObjectURL(old),2000);}}catch{}
        await new Promise(r=>setTimeout(r,document.hidden?3000:700));}};
      (url?post("/api/chrome/act",{op:"open",url}).catch(e=>{toast(e.message);}):Promise.resolve()).then(loop);
      let y0=null,moved=0;
      img.addEventListener("touchstart",e=>{y0=e.touches[0].clientY;moved=0;},{passive:true});
      img.addEventListener("touchmove",e=>{if(y0==null)return;const dy=y0-e.touches[0].clientY;if(Math.abs(dy)>12){moved=1;act({op:"scroll",dy:dy*2.2});y0=e.touches[0].clientY;}},{passive:true});
      img.addEventListener("wheel",e=>{e.preventDefault();act({op:"scroll",dy:e.deltaY});},{passive:false});
      img.addEventListener("click",e=>{if(moved){moved=0;return;}const r=img.getBoundingClientRect();inp.focus();act({op:"tap",x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height});});   // focus first: the keyboard comes up
      el.querySelector("#cvPw").onclick=()=>{const pw=inp.type!=="password";inp.type=pw?"password":"text";inp.name=pw?"password":"username";
        inp.autocomplete=pw?"current-password":"username";inp.placeholder=pw?"Password":"Tap a field on the page, then type";el.querySelector("#cvPw").classList.toggle("on",pw);inp.focus();};
      el.querySelectorAll("[data-k]").forEach(b=>b.onclick=()=>{const t=inp.value;inp.value="";act({op:"type",text:t,key:b.dataset.k});});
      el.querySelector("#cvF").onsubmit=e=>{e.preventDefault();const t=inp.value;inp.value="";act({op:"type",text:t,key:"Enter"});};}});
}
async function macSignin(o){   // Insurance, Health portals, Accounts…: one place only, an agent chat with the page live
  let c=S.chrome;if(!c){c=await api("/api/chrome").catch(()=>null);if(c)S.chrome=c;}
  if(c&&(c.set||c.connected)&&!c.use){c=await post("/api/chrome",{use:true}).catch(()=>c);S.chrome=c;}   // Chrome is set up: logins live there
  if(c&&c.ready&&c.use){   // your Chrome: the job runs in its own agent chat (the page live there; Take Over to sign in)
    if(o.after)return o.after(true);
    const u=o.url||("https://"+o.site), nm=siteName(o.site||"")||o.site;
    return askChat(`Open ${u} in my Chrome and check I'm signed in. If it asks me to sign in, ask me to take over (one short line), then wait. When I'm in, tell me in one line.`,`Sign in to ${nm}`);}
  if(o.after)return o.after(true);           // no Chrome: Yolkee's own browser, still in its own chat (Take Over there to sign in)
  const u=o.url||("https://"+o.site), nm=siteName(o.site||"")||o.site;
  return askChat(`Open ${u} and check I'm signed in. If it asks me to sign in, ask me to take over (one short line), then wait. When I'm in, tell me in one line.`,`Sign in to ${nm}`);
}
function signInWebSheet(a){   // you sign in on the real page inside Yolkee; it goes straight to the website, not to the AI
  const p=a.payload||{};
  webSheet({site:p.site||"",label:p.site||"",mode:"signin",aid:a.status==="pending"?a.id:0,hash:a.hash});
}
const SIGNIN={claude:"Claude",codex:"ChatGPT"};
const ROT_SVG='<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px"><path d="M3 12a9 9 0 0 1 15.5-6.2L21 8"/><path d="M21 3v5h-5"/><rect x="7" y="11" width="10" height="7" rx="1.5"/></svg>';
function signInSheet(action,item,existing){   // one clean place to sign in, on whichever device you're holding
  const who=SIGNIN[item]||"";
  let job=existing||null, closed=false, key="";
  const sh=sheet({title:"Sign In to "+who,left:"Cancel",body:`<div class="signin"><div class="si-yolkee"></div><div class="si-body"></div></div>`});
  const box=sh.el.querySelector(".si-body"), face=sh.el.querySelector(".si-yolkee");
  const watch=new MutationObserver(()=>{if(!document.body.contains(sh.el)){closed=true;watch.disconnect();}});watch.observe(document.body,{childList:true,subtree:true});
  const draw=(k,mood,html,bind)=>{if(k===key)return;key=k;face.innerHTML=yolkee(84,mood);box.innerHTML=html;bind&&bind();};
  const render=j=>{
    if(j.status==="done") return draw("done","happy",`<h2>You're signed in</h2>`);
    if(j.status==="failed") return draw("fail"+j.message,"idle",`<h2>That didn't work</h2><p>${esc(j.message||"Try again.")}</p>
      ${j.fix?`<a class="btn-wide" href="${esc(j.fix)}" target="_blank" rel="noopener">Open ChatGPT Settings</a>`:""}<button class="btn-wide ${j.fix?"ghost":""}" id="siRetry">Try Again</button>`,
      ()=>{sh.el.querySelector("#siRetry").onclick=()=>{job=null;key="";start();};});
    if(j.code) return draw("code"+j.code,"waiting",`<p>Copy this code, then enter it on the next page.</p><div class="si-code">${esc(j.code)}</div>
      <a class="btn-wide" id="siGo" href="${esc(j.link||"#")}" target="_blank" rel="noopener">Copy Code &amp; Continue</a><p class="si-note">Come back when you're done.</p>`,
      ()=>{sh.el.querySelector("#siGo").addEventListener("click",()=>{navigator.clipboard?.writeText(j.code).catch(()=>{});});});
    if(j.link&&j.ask) return draw("paste"+j.link,"waiting",`<p>${S.here?"Approve in your browser. If it shows a code, paste it here.":"Tap Continue, approve, then paste the code you see."}</p>
      <a class="btn-wide" href="${esc(j.link)}" target="_blank" rel="noopener">Continue to ${who}</a>
      <div class="si-paste"><input class="inp" id="siCode" placeholder="Paste code" autocapitalize="off" autocomplete="off" spellcheck="false"><button class="pill-btn fill" id="siDone">Done</button></div>`,
      ()=>{const inp=sh.el.querySelector("#siCode"),b=sh.el.querySelector("#siDone");
        const go=async()=>{const t=inp.value.trim();if(!t)return;b.disabled=true;try{await post(`/api/setup/jobs/${j.id}/input`,{text:t});key="";draw("check","typing",`<p>Checking…</p>`);}catch(e){toast(e.message);b.disabled=false;}};
        b.onclick=go;inp.onkeydown=e=>{if(e.key==="Enter")go();};});
    if(j.status==="waiting") return draw("wait","waiting",`<p>${esc(j.message||"Finish on your Mac.")}</p>`);
    return draw(S.here&&action==="login_codex"?"browser":"ready","typing",`<p>${S.here&&action==="login_codex"?"Finish in your browser.":"One moment…"}</p>`);
  };
  async function start(){
    render({status:"running"});
    try{ if(!job) job=await post("/api/setup/action",{action}); S.jobs[job.id]={status:job.status,item,polling:true}; }
    catch(e){ return render({status:"failed",message:e.message}); }
    while(!closed){
      let j; try{j=await api("/api/setup/jobs/"+job.id);}catch{break;}
      render(j);
      if(j.status==="done"){S.jobs[job.id].status="done";setTimeout(()=>{sh.close();S.setup=null;loadSettings();},1100);break;}
      if(j.status==="failed"){S.jobs[job.id].status="failed";break;}
      await new Promise(r=>setTimeout(r,1200));
    }
  }
  start();
}
function showJob(j,item){   // same progress on the phone and the Mac
  if(j.action==="login_claude"||j.action==="login_codex"){   // sign-in lives in its sheet; the row just offers to continue
    const o=$("#out-"+item);if(!o)return;
    if(j.status==="running"&&(j.link||j.code)){o.className="out warn";o.innerHTML=`Signing in… <button class="linkbtn" style="padding:0;font-size:13px">Continue</button>`;o.querySelector("button").onclick=()=>signInSheet(j.action,item,j);}
    else if(j.status==="failed"){o.className="out bad";o.textContent=j.message;}
    else o.textContent="";
    return;
  }
  const o=$("#out-"+item);if(!o)return;
  o.className="out job "+(j.status==="done"?"ok":j.status==="failed"?"bad":"warn");
  if(!o.querySelector(".jmsg"))o.innerHTML=`<div class="jmsg"></div><div class="jx"></div>`;
  o.querySelector(".jmsg").textContent=j.message||j.last||"Working…";
  const key=[j.id,j.link,j.code,j.ask].join("|"), x=o.querySelector(".jx");
  if(x.dataset.key===key)return; x.dataset.key=key;
  x.innerHTML=(j.code?`<div class="jcode"><b>${esc(j.code)}</b><button class="pill-btn" data-copy="${esc(j.code)}">Copy</button></div>`:"")
    +(j.link?`<a class="pill-btn fill jlink" href="${esc(j.link)}" target="_blank" rel="noopener">${esc(j.link_label||"Open Page")}</a>`:"")
    +(j.ask?`<div class="jask"><input class="inp" placeholder="${esc(j.ask)}" autocapitalize="off" autocomplete="off" spellcheck="false"><button class="pill-btn fill">Done</button></div>`:"");
  const c=x.querySelector("[data-copy]"); if(c) c.onclick=()=>{navigator.clipboard?.writeText(c.dataset.copy).then(()=>toast("Copied",true)).catch(()=>{});};
  const a=x.querySelector(".jask"); if(a){const inp=a.querySelector("input"),b=a.querySelector("button");
    const go=async()=>{const t=inp.value.trim();if(!t)return;b.disabled=true;try{await post(`/api/setup/jobs/${j.id}/input`,{text:t});inp.value="";}catch(e){toast(e.message);}b.disabled=false;};
    b.onclick=go;inp.onkeydown=e=>{if(e.key==="Enter")go();};}
}
async function poll(jid,item){
  if(!S.jobs[jid])S.jobs[jid]={item};
  if(S.jobs[jid].sheet)return;
  if(S.jobs[jid].polling)return;S.jobs[jid].polling=true;
  while(true){let j;try{j=await api("/api/setup/jobs/"+jid);}catch{break;}
    S.jobs[jid].status=j.status;showJob(j,item);
    if(j.status==="done"||j.status==="failed"){S.jobs[jid].polling=false;if(j.status==="done")setTimeout(()=>{S.setup=null;loadSettings();},1200);break;}
    if(j.status==="waiting"&&!j.link&&!j.code&&!j.ask){S.jobs[jid].polling=false;break;}
    await new Promise(r=>setTimeout(r,1500));}
}
async function syncJobs(){   // pick up anything started on the other device
  try{const {jobs,here}=await api("/api/setup/jobs");S.here=here;
    for(const j of jobs){if(!j.item)continue;const known=S.jobs[j.id];
      if(!known){S.jobs[j.id]={status:j.status,item:j.item};}
      showJob(j,j.item);if(j.status==="running"||j.status==="waiting")poll(j.id,j.item);}
  }catch{}
}
setInterval(()=>{if(!document.hidden&&tab()==="yolkee"&&S.setup)syncJobs();},4000);
function providerSheet(p){
  const opts=(m)=>m.map(x=>`<option ${x===p.model?"selected":""}>${esc(x)}</option>`).join("");
  sheet({title:p.name,right:p.configured?"Done":"Save",body:`<div style="text-align:center;padding:10px 24px 0;color:var(--label2);font-size:15px">${esc(p.blurb)}</div>
    <div class="section"><div class="list" style="padding:0 16px">
      ${p.custom?`<input class="inp" id="pBase" placeholder="Endpoint, e.g. https://api.example.com/v1" value="${esc(p.base||"")}" autocapitalize="off" spellcheck="false"><div style="border-top:.5px solid var(--sep)"></div>`:""}
      ${p.no_key?`<div class="row" style="padding:0"><span class="txt"><b>No key needed</b><small>Install Ollama first</small></span></div>`:`<input class="inp" id="pKey" type="password" placeholder="${p.configured?"Key saved "+esc(p.key_hint)+" · paste to replace":"Paste your API key"}" autocomplete="off" autocapitalize="off" spellcheck="false">`}
      <div style="border-top:.5px solid var(--sep)"></div>
      <div class="row" style="padding:0"><span class="txt"><b>Model</b></span><select class="inp" id="pModel" style="width:auto;max-width:60%;text-align:right;color:var(--label2)">${opts(p.models.length?p.models:[p.model||"(choose after saving)"])}</select></div>
    </div>
    <p class="foot">${p.key_url?`Get a key at <a href="${esc(p.key_url)}" target="_blank" rel="noopener">${esc(p.key_url.replace(/^https?:\/\//,""))}</a>. `:""}</p>
    <div class="out" id="pOut" style="margin:10px 16px"></div></div>
    <div class="section"><div class="list">
      ${p.configured?'<button class="row tap" id="pRemove"><span class="txt"><b style="color:var(--red)">Remove</b></span></button>':""}
    </div></div>`,
  onOpen:async(sh,close)=>{
    if(p.configured){try{const j=await api(`/api/ai/${p.id}/models`);sh.querySelector("#pModel").innerHTML=opts(j.models);}catch{}}
    const rm=sh.querySelector("#pRemove"); if(rm) rm.onclick=()=>actionSheet({message:`Remove ${p.name}?`,actions:[{label:"Remove",style:"destructive",fn:async()=>{await del("/api/ai/"+p.id);close();toast(`${p.name} removed`);S.setup=null;loadSettings();}},{label:"Cancel",style:"cancel"}]});
  },
  onRight:async sh=>{const o=sh.querySelector("#pOut");o.className="out warn";o.textContent="Connecting…";
    try{await save(sh);const j=await post(`/api/ai/${p.id}/test`);if(!j.ok){o.className="out bad";o.textContent=j.message;return false;}
      toast(`${p.name} is connected`,true);S.setup=null;loadSettings();}catch(e){o.className="out bad";o.textContent=e.message;return false;}}});
  async function save(sh){
    const key=sh.querySelector("#pKey")?.value.trim()||"", base=sh.querySelector("#pBase")?.value.trim(), model=sh.querySelector("#pModel").value;
    if(!p.configured||key||base){const j=await post(`/api/ai/${p.id}/key`,{key,base,model:model.startsWith("(")?"":model});p.configured=true;
      const sel=sh.querySelector("#pModel");sel.innerHTML=opts(j.models);sel.value=j.model;}
    else await post(`/api/ai/${p.id}/model`,{model});
  }
}
async function showQr(){
  try{const j=await api("/api/setup/qr");
    sheet({title:"Add a Device",left:"Done",body:`<div class="qr">${j.svg}</div>
      <div class="section"><div class="list">
        <div class="row"><span class="txt"><b>1. Open the Camera on your iPhone</b></span></div>
        <div class="row"><span class="txt"><b>2. Point it at this code and tap the link</b><small>Valid for 10 minutes</small></span></div>
        <div class="row"><span class="txt"><b>3. Follow the steps on your iPhone</b></span></div></div></div>`,
      onOpen:(sh,close)=>{const t=setInterval(async()=>{if(!document.body.contains(sh)){clearInterval(t);return;}  // close by itself once the phone signs in
        try{const d=await api("/api/devices");if((d.devices||[]).length>(S.dev?.devices||[]).length){clearInterval(t);close();toast("Device added",true);S.setup=null;loadSettings();}}catch{}},2500);}});
  }catch(e){toast(e.message);}
}

