/* ---------- live updates ---------- */
let es=null,rT=null;
function refresh(){clearTimeout(rT);rT=setTimeout(()=>{loadState();devCheck();const t=tab();if(t==="chat")loadChat();else if(t==="chats")showChatsPage();loadSideChats();
  if(matchMedia("(max-width:899px)").matches&&t!=="chats")loadChats().catch(()=>{});},250);}   // the phone has no sidebar: still hear when a chat is done
function connectStream(){if(es)es.close();const s=es=new EventSource("/api/stream");
  s.onopen=()=>{S.online=true;paint();if(s.back)refresh();s.back=1;};   // back after a drop: catch up on what finished meanwhile
  es.onmessage=ev=>{const m=JSON.parse(ev.data);if(m.type==="control_ask"){ctlAskCheck();return;}   // another of your devices asks to take control
    if(m.type==="mail"){if(m.new)SND.play("in");loadImportant();loadMailRec();
    if(document.querySelector("[data-reg]")){const t=tab();if(t==="calendar"){CAL.cache={};loadCalendar();}else if(t==="home")loadHome();}   // a confirmation may have brought the Join link
    return;}
    if(m.type==="step"&&/^Ask you to (approve|sign in)/.test(m.text||""))SND.play("ask");
    if(m.type==="approval"&&m.message&&/^(Email sent|Sent)/.test(m.message))SND.play("sent");if(m.type==="home"){loadHome();loadImportant();loadBriefs();if(tab()==="inbox")loadMailRec();return;}if(m.type==="approval"&&m.message&&!/^(Email sent|Sent)/.test(m.message))toast(m.message);if(m.type==="approval"&&/^(Email sent|Sent)/.test(m.message||""))try{navigator.vibrate?.(12);}catch{}refresh();};es.onerror=()=>ping();}
document.addEventListener("visibilitychange",()=>{if(!document.hidden)ping().then(()=>{if(S.authed){connectStream();refresh();}});});
// A chat shows Working: look again now and then, so Home never says Working after it's done
function workCheck(){if(!S.authed)return;if((S.chats||[]).some(c=>c.active))loadChats().catch(()=>{});if(devWork().length)devCheck();}
setInterval(()=>{if(S.online){ping();workCheck();}},30000);
addEventListener("online",()=>ping());     // the phone's network is back (Wi-Fi ⇄ cellular): reconnect right away

async function quietUpdateCheck(){
  try{const last=+store.get("yolkee.updchk")||0;if(Date.now()-last<6*3600e3&&!S.upd)return;store.set("yolkee.updchk",String(Date.now()));
    S.upd=await api("/api/update");const t=document.querySelector('[data-tab="yolkee"]');
    if(t&&S.upd.available&&!t.querySelector(".dot"))t.insertAdjacentHTML("beforeend",'<span class="badge dot"></span>');}catch{}
}

/* ---------- first run on the Mac: name → AI → permissions → mail → iPhone → first look ---------- */
const ST={i:0,timer:0,steps:["hello","ai","mac","mail","chrome","phone","scan"]};
function startNeeded(){return S.authed&&S.st&&!S.st.start_done&&S.start?.here;}
async function startRefresh(){try{S.start=await api("/api/start");}catch{}return S.start;}
function startShell(inner,{mascot="idle",title="",sub="",primary="Continue",skip=true,primaryOff=false}={}){
  const n=ST.steps.length, pct=Math.round((ST.i+1)/n*100);
  $("#v-start").innerHTML=`<div class="st-top"><div class="st-prog"><i style="width:${pct}%"></i></div>
    <div class="st-count"><span>Step ${ST.i+1} of ${n}</span>${ST.i>0&&ST.steps[ST.i]!=="scan"?'<button id="stBack">Back</button>':"<span></span>"}</div></div>
    <div class="st-body">${yolkee(96,mascot)}<h1>${esc(title)}</h1>${sub?`<p class="sub">${esc(sub)}</p>`:""}${inner}<p class="st-msg" id="stMsg"></p></div>
    <div class="st-foot"><button class="btn-wide" id="stGo" ${primaryOff?"disabled":""}>${esc(primary)}</button>${skip?'<button class="linkbtn" id="stSkip">Skip for now</button>':""}</div>`;
  const b=$("#stBack"); if(b) b.onclick=()=>startGo(ST.i-1);
  const k=$("#stSkip"); if(k) k.onclick=()=>startGo(ST.i+1);
}
function startGo(i){clearInterval(ST.timer);ST.dir=i<ST.i?-1:1;ST.i=Math.max(0,Math.min(ST.steps.length-1,i));startDraw();}
const startSkip=()=>startGo(ST.i+(ST.dir<0&&ST.i>0?-1:1));   // a step with nothing to do steps aside the way you were going (Back keeps going back)
// Another Mac of yours already has Yolkee: this one can just open it (one main Mac; this one keeps nothing)
async function macsCheck(){if(ST.macs!==undefined)return ST.macs;try{ST.macs=await api("/api/macs");}catch{ST.macs=null;}return ST.macs;}
function windowDraw(M){const el=$("#v-start");el.hidden=false;const m=M.main||{},nm=m.name||"your main Mac";
  el.innerHTML=`<div class="st-body">${yolkee(96,m.online?"happy":"sleep")}<h1>This Mac opens Yolkee on ${esc(nm)}</h1>
    <p class="sub">${esc(nm)} is your main Mac: your mail, calendar, memory and files are there, and only it does things for you. This ${esc(M.mac||"Mac")} keeps nothing, and its files aren't read.</p>
    <div class="section"><div class="list">
      <div class="row">${I('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>')}<span class="txt"><b>${esc(nm)}</b><small>Main Mac · ${m.online?"online":"not reachable right now"}</small></span></div>
      <div class="row">${I('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>')}<span class="txt"><b>This ${esc(M.mac||"Mac")}</b><small>Opens it · nothing is kept here</small></span></div></div>
    <p class="st-note">The first time, it asks for a code: on your iPhone, open Yolkee, then Profile → Devices → Add a Mac.</p></div></div>
    <div class="st-foot"><a class="btn-wide" id="wnGo" href="${esc(m.url+"/?mac="+encodeURIComponent(M.mac||"Mac"))}" target="_blank" rel="noopener" style="text-decoration:none;display:flex;justify-content:center;align-items:center">Open Yolkee</a>
      <button class="linkbtn" id="wnOwn">Set up this Mac as its own instead</button></div>`;
  $("#wnOwn").onclick=async()=>{if(!confirm(`Set up this Mac as its own Yolkee? Then two Macs would each read your mail. Usually one main Mac is best.`))return;
    try{await post("/api/macs/own",{});S.st.mac_role="new";ST.macs=undefined;ST.own=true;startGo(0);}catch(e){toast(e.message);}};}
// Nothing found on Tailscale. Don't quietly become a second main Mac: ask, then help this Mac reach the main one.
function connectAsk(M){
  startShell("",{mascot:"happy",title:"Already use Yolkee on another computer?",
    sub:"Then this one just opens it: the same chats and memory, nothing copied. If this is your first, set it up here.",primary:"Yes, connect to it",skip:false});
  $(".st-foot").insertAdjacentHTML("beforeend",'<button class="linkbtn" id="cnNo">No, this is my first Yolkee</button>');
  $("#cnNo").onclick=()=>{ST.own=true;startDraw();};
  $("#stGo").onclick=()=>connectHelp(M);}
function connectHelp(M,msg){const T=M.tailscale||{};
  const s=!T.installed?["Install Tailscale","It's free. It's how your own computers find each other, privately."]
    :!T.running?["Open Tailscale and sign in","Use the same account as on your main Mac."]
    :["Your main Mac isn't visible yet","Is it on and awake, and signed in to the same Tailscale account?"];
  startShell(`<div class="section"><div class="list"><div class="row"><span class="txt"><b>${esc(s[0])}</b><small>${esc(s[1])}</small></span></div></div>
    ${!T.installed?'<p class="st-note"><a href="https://tailscale.com/download" target="_blank" rel="noopener">Get Tailscale</a>, sign in, then tap Check again.</p>':""}</div>`,
    {mascot:T.running?"sleep":"idle",title:"Connect to your main Yolkee",sub:"Your main Mac and this one need the same Tailscale account.",primary:"Check again",skip:false});
  if(msg)$("#stMsg").textContent=msg;
  $(".st-foot").insertAdjacentHTML("beforeend",'<button class="linkbtn" id="cnOwn">Set up this Mac as its own instead</button>');
  $("#cnOwn").onclick=()=>{ST.own=true;startDraw();};
  $("#stGo").onclick=async()=>{$("#stGo").disabled=true;
    try{const M2=await api("/api/macs?fresh=1");ST.macs=M2;if((M2.mains||[])[0]){startDraw();return;}connectHelp(M2,"Not found yet. Check that your main Mac is on and awake.");}
    catch(e){$("#stGo").disabled=false;$("#stMsg").textContent=e.message;}};}
async function startDraw(){
  const step=ST.steps[ST.i], el=$("#v-start"); el.hidden=false;
  const P=S.start||{};
  if(S.st?.mac_role==="window"){const M=await macsCheck();if(M?.role==="window")return windowDraw(M);}
  if(step==="hello"&&!ST.own){const M=await macsCheck(), m=(M?.mains||[])[0];
    if(m&&M.here&&M.role==="new"){const nm=m.mac&&m.mac!=="Mac"?m.mac:m.name;
      startShell(`<div class="section"><div class="list"><div class="row">${I('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>')}<span class="txt"><b>${esc(nm)}</b><small>Your main Mac · ${esc(m.dns.split(".")[0])}</small></span></div></div>
        <p class="st-note">This Mac then just opens it: it keeps nothing, and never reads this Mac's mail or files. One main Mac means nothing is done twice.</p></div>`,
        {mascot:"happy",title:`Yolkee is already on your ${nm}`,sub:"Use it as your main Mac?",primary:`Use ${nm}`,skip:false});
      $(".st-foot").insertAdjacentHTML("beforeend",'<button class="linkbtn" id="stOwn">Set up this Mac as its own</button>');
      $("#stOwn").onclick=()=>{ST.own=true;startDraw();};
      $("#stGo").onclick=async()=>{$("#stGo").disabled=true;try{const j=await post("/api/macs/window",{url:m.url});S.st.mac_role="window";ST.macs={...M,role:"window",main:j.main};windowDraw(ST.macs);}
        catch(e){$("#stGo").disabled=false;$("#stMsg").textContent=e.message;}};
      return;}}
  if(step==="hello"&&!ST.own){const M=ST.macs;if(M&&M.here&&M.role==="new"&&!(M.mains||[])[0]&&M.tailscale)return connectAsk(M);}
  if(step==="hello"){
    startShell(`<input class="st-name" id="stYou" placeholder="Your name" autocomplete="given-name" value="${esc(P.name||S.youName||"")}">`,
      {mascot:"happy",title:`Hi, I'm ${P.agent||name()}`,sub:"What should I call you?",skip:false});
    const inp=$("#stYou"); setTimeout(()=>inp.focus(),50);
    const go=async()=>{const you=inp.value.trim();if(!you){inp.focus();return;}
      if(you!==P.name){try{await post("/api/identity/onboard",{user_name:you});S.youName=you;}catch(e){$("#stMsg").textContent=e.message;return;}}
      startGo(ST.i+1);};
    $("#stGo").onclick=go; inp.onkeydown=e=>{if(e.key==="Enter")go();};
    return;}
  if(step==="ai"){
    let setup=S.setup; if(!setup){try{setup=S.setup=await api("/api/setup");}catch{}}
    const rows=()=>["claude","codex","local"].map(id=>(S.setup?.items||[]).find(i=>i.id===id)).filter(Boolean).map(i=>{
      const pr=i.actions.find(a=>a.primary);
      const right=i.status==="ok"?'<span class="val"><span class="ok">✓</span></span>':pr?`<button class="pill-btn fill" data-action="${pr.action}" data-arg="${esc(pr.arg||"")}" data-item="${i.id}">${esc(pr.label)}</button>`:"";
      return `<div class="row"><span class="txt"><b>${esc(i.title)}</b><small>${esc(i.detail)}</small><div class="out" id="out-${i.id}"></div></span>${right}</div>`;}).join("");
    const has=()=>(S.setup?.items||[]).some(i=>["claude","codex","local"].includes(i.id)&&i.status==="ok");
    const note=()=>{const ok=id=>(S.setup?.items||[]).some(i=>i.id===id&&i.status==="ok"),cloud=ok("claude")||ok("codex");
      return cloud&&!ok("local")&&(S.setup?.items||[]).some(i=>i.id==="local")?"With a cloud AI alone, your emails, numbers and cards reach it as they are. A private model on this Mac swaps them for stand-ins first.":"";};
    startShell(`<div class="section"><div class="list" id="stAis">${rows()}</div><p class="st-note" id="stAiNote">${esc(note())}</p></div>`,
      {mascot:"waiting",title:"Choose your AI",sub:"Sign in to one you already use.",primary:has()?"Continue":"Continue without AI",skip:false});
    const bind=()=>$("#stAis").querySelectorAll("[data-action]").forEach(b=>b.onclick=e=>{e.stopPropagation();runAction(b.dataset.action,b.dataset.arg,b.dataset.item,b);});
    bind(); $("#stGo").onclick=()=>startGo(ST.i+1);
    let last=JSON.stringify((S.setup?.items||[]).map(i=>i.status));
    ST.timer=setInterval(async()=>{if(ST.steps[ST.i]!=="ai")return;try{S.setup=await api("/api/setup?fresh=1");}catch{return;}
      const now=JSON.stringify(S.setup.items.map(i=>i.status)); if(now===last)return; last=now;
      $("#stAis").innerHTML=rows();bind();$("#stAiNote").textContent=note();$("#stGo").textContent=has()?"Continue":"Continue without AI";},3000);
    return;}
  if(step==="mac"){
    const draw=Q=>PERM_ITEMS.map(([k,l])=>`<div class="row"><span class="txt"><b>${l}</b></span><span class="val">${Q[k]?'<span class="ok">✓</span>':"—"}</span></div>`).join("");
    const Q=P.perms||{}, all=PERM_ITEMS.every(([k])=>Q[k]);
    startShell(`<div class="section"><div class="list" id="stPerms">${draw(Q)}</div></div>`,
      {mascot:all?"happy":"waiting",title:"Allow me on this Mac",sub:"Click Allow on each pop-up.",primary:all?"Continue":"Allow All"});
    $("#stGo").onclick=async e=>{
      if(PERM_ITEMS.every(([k])=>(S.start?.perms||{})[k]))return startSkip();
      e.target.disabled=true;const msg=$("#stMsg");
      try{let j=await post("/api/setup/action",{action:"allow_all"});
        while(j.status==="running"){msg.textContent=j.message||"Working…";await new Promise(r=>setTimeout(r,1000));j=await api("/api/setup/jobs/"+j.id);
          try{const Q2=await api("/api/perms?fresh=1");S.start.perms=Q2;const l=$("#stPerms");if(l)l.innerHTML=draw(Q2);}catch{}}
        msg.textContent=j.message||"";
      }catch(err){msg.textContent=err.message;}
      e.target.disabled=false;
      if(ST.steps[ST.i]==="mac"){const ok=PERM_ITEMS.every(([k])=>(S.start?.perms||{})[k]);e.target.textContent=ok?"Continue":"Try Again";if(ok)$("#stMsg").textContent="All set.";}};
    return;}
  if(step==="chrome"){   // every login you have lives in Chrome: Yolkee uses it from there
    const c=await api("/api/chrome").catch(()=>({installed:false}));S.chrome=c;
    if(!c.installed&&!c.connected){startSkip();return;}
    const done=()=>`<div class="row"><span class="txt"><b>Chrome connected</b><small>${esc(S.chrome?.email||"Your Chrome")}</small></span><span class="val"><span class="ok">✓</span></span></div>`;
    startShell(`<div class="section"><div class="list" id="stCh">${c.connected?done():`
      <div class="row"><span class="g-ic" style="background:var(--tint)">1</span><span class="txt"><b>Open Chrome's Extensions</b></span><button class="pill-btn fill" id="stChGo">Open</button></div>
      <div class="row"><span class="g-ic" style="background:var(--tint)">2</span><span class="txt"><b>Turn on Developer mode</b><small>Top right</small></span></div>
      <div class="row"><span class="g-ic" style="background:var(--tint)">3</span><span class="txt"><b>Load unpacked → “Chrome Extension”</b><small>The folder Finder shows</small></span></div>`}</div></div>`,
      {mascot:"happy",title:"Your Chrome",sub:"Your signed-in sites, no passwords."});
    $("#stGo").onclick=()=>startGo(ST.i+1);
    const g=$("#stChGo");if(g)g.onclick=async()=>{try{await post("/api/chrome",{setup:true});}catch(e){$("#stMsg").textContent=e.message;}};
    ST.timer=setInterval(async()=>{if(ST.steps[ST.i]!=="chrome")return;const k=await api("/api/chrome").catch(()=>null);
      if(k&&k.connected){clearInterval(ST.timer);S.chrome=k;const b=$("#stCh");if(b)b.innerHTML=done();}},2000);
    return;
  }
  if(step==="mail"){
    startShell(`<div class="section"><div class="list" id="stAcc"><div class="row"><span class="txt"><b>Looking for your accounts…</b></span></div></div></div>`,
      {mascot:"typing",title:"Your mail and calendars",sub:"Read right here. Nothing is uploaded."});
    $("#stGo").onclick=()=>startGo(ST.i+1);
    let A; try{A=await api("/api/start/accounts");}catch{A={mail:[],calendars:[]};}
    if(ST.steps[ST.i]!=="mail")return;
    const mails=A.mail.map(m=>`<div class="row"><span class="txt"><b>${esc(m.name)}</b><small>${esc(m.emails.join(", "))}</small></span><span class="val"><span class="ok">✓</span></span></div>`).join("");
    const cal=A.calendar_allowed?`<div class="row"><span class="txt"><b>Calendar</b><small>${A.calendars.length} account${A.calendars.length===1?"":"s"}</small></span><span class="val"><span class="ok">✓</span></span></div>`
      :`<div class="row"><span class="txt"><b>Calendar</b><small>Not allowed yet</small></span><span class="val">—</span></div>`;
    const watch=`<div class="row"><span class="txt"><b>Sort my mail</b></span>${SW("mail",A.mail_on&&A.mail_allowed,!A.mail_allowed)}</div>`;
    const none=A.mail.length?"":`<div class="row"><span class="txt"><b>No mail accounts found</b><small>${A.mail_allowed?"Add Gmail, Outlook or iCloud in System Settings":"Allow Mail in the last step"}</small></span>${A.mail_allowed?'<button class="pill-btn fill" id="stAdd">Add</button>':""}</div>`;
    await PUSH.refresh();
    const notify=PUSH.ok()?`<div class="row"><span class="txt"><b>Tell me right away</b><div class="out" id="out-push"></div></span>${SW("push",S.pushOn)}</div>`:"";
    const keep=`<div class="row"><span class="txt"><b>Keep Mail open</b></span>${SW("keep_mail",A.keep_mail!==false)}</div>`;
    $("#stAcc").innerHTML=mails+none+cal+(A.mail.length?watch+keep+notify:"");
    const km=$("#stAcc").querySelector('[data-sw="keep_mail"]'); if(km) km.onchange=async()=>{try{await post("/api/switch",{name:"keep_mail",on:km.checked});}catch(e){km.checked=!km.checked;}};
    const pb=$("#stAcc").querySelector('[data-sw="push"]'); if(pb) pb.onchange=()=>PUSH.set(pb.checked,pb);
    const sw=$("#stAcc").querySelector('[data-sw="mail"]'); if(sw) sw.onchange=async()=>{try{await post("/api/switch",{name:"mail",on:sw.checked});}catch(e){sw.checked=!sw.checked;$("#stMsg").textContent=e.message;}};
    const add=$("#stAdd"); if(add) add.onclick=async()=>{try{await post("/api/accounts/google",{});$("#stMsg").textContent="Add it in the window that opened.";}catch(e){$("#stMsg").textContent=e.message;}};
    return;}
  if(step==="phone"){
    startShell(`<div id="stQr"><div class="row"><span class="txt">Making your code…</span></div></div>`,
      {mascot:"waiting",title:"Put me on your iPhone",sub:"Scan with your iPhone camera."});
    $("#stGo").onclick=()=>startGo(ST.i+1);
    const box=$("#stQr");
    const showQr=async()=>{try{const j=await api("/api/setup/qr");box.innerHTML=`<div class="qr">${j.svg}</div>`;return true;}catch(e){return e.message;}};
    const r=await showQr();
    if(r!==true){
      try{S.setup=await api("/api/setup?fresh=1");}catch{}
      const t=(S.setup?.items||[]).find(i=>i.id==="tailscale"), pr=t?.actions?.find(a=>a.primary);
      box.innerHTML=`<div class="section"><div class="list"><div class="row"><span class="txt"><b>${esc(t?.title||"Turn on your private link")}</b><small>${esc(t?.detail||"Connects your iPhone to this Mac.")}</small><div class="out" id="out-tailscale"></div></span>${pr?`<button class="pill-btn fill" data-action="${pr.action}" data-item="tailscale">${esc(pr.label)}</button>`:""}</div></div></div>`;
      box.querySelectorAll("[data-action]").forEach(b=>b.onclick=e=>{e.stopPropagation();runAction(b.dataset.action,b.dataset.arg,b.dataset.item,b);});}
    ST.timer=setInterval(async()=>{if(ST.steps[ST.i]!=="phone")return;
      if(!box.querySelector(".qr")&&(await showQr())===true)return;
      const p=await startRefresh(); if(p?.phone){$("#stMsg").innerHTML='<span class="ok">✓</span> Your iPhone is connected.';$("#stGo").textContent="Continue";}},4000);
    return;}
  if(step==="scan"){
    startShell(`<div class="section st-scan"><div class="list" id="stScan"></div></div>`,
      {mascot:"typing",title:"Getting to know you",sub:"Reading your mail and calendar.",primary:"Open Yolkee",skip:false});
    $("#stGo").onclick=startFinish;
    const draw=v=>{const l=$("#stScan");if(!l)return;
      l.innerHTML=(v.steps||[]).map(x=>`<div class="row ${x.state}"><span class="st-ic ${x.state}">${x.state==="done"?"✓":x.state==="skip"?"–":""}</span><span class="txt"><b>${esc(x.label)}</b>${x.detail?`<small>${esc(x.detail)}</small>`:""}</span></div>`).join("");
      if(v.finished){$("#v-start .yolkee").outerHTML=yolkee(96,"happy");const h=$("#v-start h1");if(h)h.textContent="All set";
        const sb=$("#v-start .sub");if(sb)sb.textContent="Your home screen is ready.";clearInterval(ST.timer);}};
    let v; try{v=await post("/api/start/scan",{});}catch(e){$("#stMsg").textContent=e.message;return;}
    draw(v);
    ST.timer=setInterval(async()=>{try{draw(await api("/api/start/scan"));}catch{}},1200);
    return;}
}
async function startFinish(){clearInterval(ST.timer);try{await post("/api/start/done",{});}catch{}
  if(S.st)S.st.start_done=true; $("#v-start").hidden=true; nav("#/"); route();}
(async function init(){
  {const sp=document.querySelector("#splash svg.yolkee");if(sp&&look()!==COLORS.yellow){sp.outerHTML=yolkee(112,"idle");}const s2=document.querySelector("#splash svg.yolkee");if(s2)s2.style.visibility="";}
  if(navigator.serviceWorker)navigator.serviceWorker.register("/sw.js").catch(()=>{});
  splashAt(30,"Finding your Mac…");
  const kept=(()=>{try{return JSON.parse(store.get("yolkee.st")||"null");}catch{return null;}})();
  if(kept&&store.get("yolkee.wasAuthed")==="1"){S.st=kept;S.authed=true;if(kept.you)S.youName=kept.you;}   // last time's state: no "Hi, I'm Yolkee" while away
  const first=ping();
  if(kept&&S.authed){await Promise.race([first,new Promise(r=>setTimeout(r,2500))]);   // don't sit on the splash: show it, connect behind
    if(S.online===undefined){S.online=false;first.then(()=>{if(S.online){loadState();connectStream();route();}});}}
  else await first;
  if(S.online===false&&kept&&store.get("yolkee.wasAuthed")==="1")S.authed=true;
  if(S.authed){devFlag();devicePrefs();}
  splashAt(S.online?60:90,S.online?"Getting your things…":"");
  if(location.pathname==="/setup"&&!location.hash)history.replaceState(null,"",location.search+"#/settings");
  const code=new URLSearchParams(location.search).get("code");
  const standalone=navigator.standalone||matchMedia("(display-mode: standalone)").matches;
  // a fresh code from the Mac's QR signs this browser in anew, even if an older sign-in here is locked
  if(code&&(!S.authed||S.locked)){$("#code").value=code;const wasLocked=S.locked;
    const ok=await doLogin(code,{pair:(IS_IOS||/Android/.test(navigator.userAgent))&&!standalone&&location.protocol==="https:"});
    if(ok){S.locked=false;S.unlockedAt=Date.now();return;}
    if(wasLocked){history.replaceState(null,"","/"+location.hash);route();return;}
    return;}
  if(code&&S.authed&&!standalone&&IS_IOS){$('link[rel="manifest"]').href="/manifest.webmanifest?code="+encodeURIComponent(code);S.welcome=true;}  // reloaded the guide
  else if(code) history.replaceState(null,"","/"+location.hash);
  if(S.authed){await loadState();splashAt(85,"Almost there…");connectStream();
    if(S.st&&!S.st.start_done){await startRefresh();if(S.start?.done)S.st.start_done=true;}
    try{const id=await api("/api/identity");const m=(id.memory||[]).map(x=>x.text).find(t=>/^(The user's name is |Name: )/.test(t));if(m)S.youName=m.replace(/^(The user's name is |Name: )/,"").replace(/\.$/,"");}catch{}
    if(!location.hash&&!(S.st?.ais?.length))history.replaceState(null,"","#/settings");
    setTimeout(quietUpdateCheck,4000);}
  route();hideSplash();
})();

window.__ykReady=1;try{sessionStorage.removeItem("yolkee.bootTry");}catch(e){}   // the app started: the boot guard stands down
