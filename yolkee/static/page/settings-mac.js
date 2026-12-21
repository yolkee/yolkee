/* ---------- Settings ---------- */
const CHEV='<svg class="chev" viewBox="0 0 8 14"><path d="M1 1l6 6-6 6" stroke="currentColor" stroke-width="2" fill="none"/></svg>';
// One way to add anything, the same on the Mac and the phone: an iPhone or iPad (a QR code), another Mac (a code it
// types in, to open Yolkee as a window), or a computer that shares its files with Yolkee (last: few people need it)
function addDeviceSheet(){
  const opt=(id,icon,title,sub,quiet)=>`<button class="row tap" id="${id}">${ico(icon)}<span class="txt"><b${quiet?' style="font-weight:400"':""}>${title}</b><small>${sub}</small></span>${CHEV}</button>`;
  sheet({title:"Add a Device",body:`<div class="section" style="margin-top:14px"><div class="list">
      ${opt("adPhone","phone","iPhone or iPad","Scan a code with its camera")}
      ${opt("adMac","mac","Another Mac","Type a code to open Yolkee there")}</div></div>
    <div class="section"><div class="list">${opt("adShare","folder","Share a computer's files","Yolkee can use its files",true)}</div></div>`,
    onOpen:(sh,close)=>{const go=fn=>()=>{close();fn();};
      sh.querySelector("#adPhone").onclick=go(showQr);sh.querySelector("#adMac").onclick=go(addMacSheet);sh.querySelector("#adShare").onclick=go(nodeInviteSheet);}});
}
// Another Mac of yours types this code in to open Yolkee as a window (it keeps nothing; this Mac stays the main one)
async function addMacSheet(){
  try{const j=await api("/api/setup/qr"),code=new URL(j.url).searchParams.get("code")||"";
    sheet({title:"Add a Mac",left:"Done",body:`<div class="section" style="margin-top:14px"><div class="list" style="padding:22px 16px;text-align:center">
        <small style="color:var(--label2)">Sign-in code · 10 minutes</small><div style="font:700 34px/1.2 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.06em;margin-top:6px;user-select:all">${esc(code)}</div></div>
      <div class="list" style="margin-top:12px">
        <div class="row"><span class="txt"><b>1. On the other Mac, install Yolkee and open it</b><small>It finds ${esc(S.dev?.mac||"your main Mac")} by itself (same Tailscale)</small></span></div>
        <div class="row"><span class="txt"><b>2. Choose Use ${esc(S.dev?.mac||"your main Mac")}, then Open Yolkee</b></span></div>
        <div class="row"><span class="txt"><b>3. Type this code</b><small>That Mac keeps nothing; its files aren't read</small></span></div></div></div>`});
  }catch(e){toast(e.message);}
}
async function loadSettings(){
  const el=$("#setBox"); if(!el)return;
  if(!S.setup){try{const c=JSON.parse(store.get("yolkee.settings")||"null");if(c){[S.setup,S.ai,S.dev,S.perms]=c;S.here=S.dev?.here;}}catch{}}
  if(S.setup&&S.ai&&S.dev){try{renderSettings();}catch{}}
  else el.innerHTML=`<div class="empty" style="padding:30px 0">Checking your Mac…</div>`;
  try{ [S.setup,S.ai,S.dev,S.perms]=await Promise.all([api("/api/setup"),api("/api/ai"),api("/api/devices"),api("/api/perms").catch(()=>null),PUSH.refresh()]); S.here=S.dev.here;
    store.set("yolkee.settings",JSON.stringify([S.setup,S.ai,S.dev,S.perms])); if($("#setBox"))renderSettings(); loadState();
    api("/api/macs").then(m=>{const had=(S.macs?.mains||[]).length;S.macs=m;if((m.mains||[]).length!==had&&$("#setBox"))renderSettings();}).catch(()=>{});   // another main Mac? say so
    api("/api/tailscale/lock").then(t=>{const was=JSON.stringify(S.tslock||{});S.tslock=t;if(JSON.stringify(t)!==was&&$("#setBox"))renderSettings();}).catch(()=>{});
    api("/api/nodes").then(n=>{const was=JSON.stringify(S.nodes||[]);S.nodes=n.nodes||[];if(JSON.stringify(S.nodes)!==was&&$("#setBox"))renderSettings();}).catch(()=>{}); }   // computers that share files: listed under Devices
  catch(e){el.innerHTML=`${failHTML(e)}`;failBind(el,()=>loadSettings());}
}
const SW=(id,on,dis)=>`<label class="switch" onclick="event.stopPropagation()"><input type="checkbox" data-sw="${id}" ${on?"checked":""} ${dis?"disabled":""}><span></span></label>`;
function stepHead(n,title,done,sub){
  return `<div class="ed-h"><h3>${esc(title)}</h3></div>`;
}
function macRow(i){
  const id=i.id==="power"?"keep_awake":i.id;
  return `<div class="row">${ico(i.id)}<span class="txt"><b>${esc(i.title)}</b>${i.detail?`<small>${esc(i.detail)}</small>`:""}<div class="out" id="out-${i.id}"></div></span>${SW(id,i.status==="ok")}</div>`;
}
const PERM_ITEMS=[["files","Files"],["full_disk","Full Disk Access"],["mail","Mail"],["messages","Messages"],["notes","Notes"],["contacts","Contacts"],["calendar","Calendar"],["reminders","Reminders"],["screen","Screen"]];
function permsRow(){
  const P=S.perms; if(!P) return "";
  const n=PERM_ITEMS.filter(([k])=>P[k]).length, all=n===PERM_ITEMS.length;
  return `<button class="row tap" id="allowAll">${ico("allow")}<span class="txt"><b ${all?"":'style="color:var(--tint)"'}>${all?"Everything allowed":"Allow All"}</b>${all?"":``}</span><span class="val">${all?'<span class="ok">✓</span>':`${n} of ${PERM_ITEMS.length}`}</span>${CHEV}</button>`;
}
function allowAllSheet(){
  const draw=P=>`<div class="section" style="margin-top:12px"><div class="list">${PERM_ITEMS.map(([k,l])=>`<div class="row"><span class="txt"><b>${l}</b></span><span class="val">${P[k]?'<span class="ok">✓</span>':"—"}</span></div>`).join("")}</div></div>`;
  const sh=sheet({title:"Allow All",left:"Done",body:`<div id="permList">${draw(S.perms||{})}</div>
    <div style="padding:4px 16px 8px"><button class="btn-wide" id="permGo">Allow All</button></div>
    <p class="foot" id="permMsg">${S.here?"Click Allow on each pop-up.":"Do this on your Mac."}</p>`,
    onOpen:(el,close)=>{
      api("/api/perms").then(P=>{S.perms=P;el.querySelector("#permList").innerHTML=draw(P);}).catch(()=>{});
      el.querySelector("#permGo").onclick=async e=>{e.target.disabled=true;const msg=el.querySelector("#permMsg");
        try{let j=await post("/api/setup/action",{action:"allow_all"});
          while(j.status==="running"){msg.textContent=j.message||"Working…";await new Promise(r=>setTimeout(r,1000));j=await api("/api/setup/jobs/"+j.id);
            try{S.perms=await api("/api/perms?fresh=1");el.querySelector("#permList").innerHTML=draw(S.perms);}catch{}}
          msg.textContent=j.message||"";S.setup=null;loadSettings();
        }catch(err){msg.textContent=err.message;}
        e.target.disabled=false;};
    }});
}
async function updateFlow(){
  const sub=$("#updSub")||{textContent:""};   // the sheet may have closed while it checks
  try{
    if(!S.upd?.available){sub.textContent="Checking…";S.upd=await api("/api/update?now=1");
      if(S.upd.error){sub.textContent=S.upd.error;return;}
      if(S.upd.unsupported){sub.textContent=`Version ${S.upd.latest} needs macOS ${S.upd.min_macos}. This Mac stays on ${S.upd.current}.`;return;}
      if(!S.upd.configured){sub.textContent="No updates yet.";return;}
      if(!S.upd.available){sub.textContent="You're up to date.";return;}
      renderSettings();return updateFlow();}
    actionSheet({title:`Update to ${S.upd.latest}?`,message:S.upd.notes||"",
      actions:[{label:"Update Now",fn:async()=>{
        try{let j=await post("/api/setup/action",{action:"update"});const s2=()=>$("#updSub");
          while(j.status==="running"){if(s2())s2().textContent=j.message||"Updating…";await new Promise(r=>setTimeout(r,1000));
            try{j=await api("/api/setup/jobs/"+j.id);}catch{break;}}            // the Mac restarts: wait for it
          if(j.status==="failed"){if(s2())s2().textContent=j.message;return;}
          if(s2())s2().textContent="Restarting…";
          for(let i=0;i<90;i++){await new Promise(r=>setTimeout(r,2000));try{const r=await fetch("/api/ping",{cache:"no-store"});if(r.ok){location.reload();return;}}catch{}}
        }catch(e){toast(e.message);}}},{label:"Later",style:"cancel"}]});
  }catch(e){sub.textContent=e.message;}
}
function locRow(){return `<div class="row">${ico("loc")}<span class="txt"><b>Location</b><div class="out" id="out-loc"></div></span>${SW("dev:loc",LOC.on(),!navigator.geolocation)}</div>`;}
function devGroups(D){   // one row per physical device (Safari + Home Screen on the same iPhone = one iPhone)
  const by={};
  for(const d of D.devices||[]){
    let kind=(d.name||"").split(" · ")[0]||"Browser"; if(/^(This Mac|Mac)$/.test(kind)) continue;   // the Mac is its own row
    const g=by[kind]||(by[kind]={kind,sessions:[],last_seen:0,current:false});
    g.sessions.push(d); g.last_seen=Math.max(g.last_seen,d.last_seen); g.current=g.current||d.current;
  }
  return Object.values(by).sort((a,b)=>b.current-a.current||b.last_seen-a.last_seen);
}
const SIC={   // [tile colour, icon]
  activity:["#34c759",'<path d="M3 12h4l3-7 4 14 3-7h4"/>'],
  plugins:["#5e5ce6",'<path d="M9 3v4M15 3v4M7 7h10v4a5 5 0 0 1-10 0zM12 16v5"/>'],
  claude:["#d97757",'<path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6 5.6 18.4"/>'],
  codex:["#111",'<path d="M8 9l-3 3 3 3M16 9l3 3-3 3M13.5 6.5l-3 11"/>'],
  apple:["linear-gradient(135deg,#ff7a59,#c45cf0 55%,#4f8cff)",'<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z"/>'],
  cloud:["#0a84ff",'<path d="M7 18h10a4 4 0 0 0 .6-8A6 6 0 0 0 6.2 9.5 4.3 4.3 0 0 0 7 18z"/>'],
  local:["#34c759",'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M9 9h6v6H9zM9 2v2M15 2v2M9 20v2M15 20v2M2 9h2M2 15h2M20 9h2M20 15h2"/>'],
  api:["#8e8e93",'<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 7l3 3"/>'],
  fast:["#ffb400",'<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>'],
  mail:["#1a8cff",'<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7l8.5 6 8.5-6"/>'],
  keep:["#34c759",'<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M8 12l3 3 5-6"/>'],
  def:["#8e8e93",'<path d="M4 6h16M4 12h10M4 18h6"/>'],
  link:["#30b566",'<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'],
  mac:["#636366",'<rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M2 19.5h20"/>'],
  phone:["#007aff",'<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>'],
  add:["#007aff",'<path d="M12 5v14M5 12h14"/>'],
  folder:["#8e8e93",'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'],
  allow:["#30b566",'<path d="M12 3l7 3v6c0 4.4-3 7.7-7 9-4-1.3-7-4.6-7-9V6z"/><path d="M9 12l2 2 4-4"/>'],
  loc:["#007aff",'<path d="M3 11l18-8-8 18-2-8z"/>'],
  browser:["#5ac8fa",'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>'],
  screen:["#5856d6",'<rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M9 20.5h6M12 16.5v4"/>'],
  voice:["#ff2d55",'<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>'],
  autostart:["#ff9500",'<path d="M12 3v9"/><path d="M6.3 7.5a8 8 0 1 0 11.4 0"/>'],
  power:["#ffb400",'<path d="M21 13.5A8.5 8.5 0 1 1 10.5 3a7 7 0 0 0 10.5 10.5z"/>'],
  push:["#ff3b30",'<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>'],
  face:["#30b566",'<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2"/><path d="M9 9v1.5M15 9v1.5M12 9v4h-1M9.5 15.5a4 4 0 0 0 5 0"/>'],
  daily:["#ff9500",'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'],
  siri:["linear-gradient(135deg,#1e1e28,#5b3cc4 60%,#ff4f9a)",'<path d="M4 12c2-5 4-5 5 0s3 5 5 0 3-5 5 0"/>'],
  dev:["#3a3a3c",'<path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/>'],
  upd:["#ffc21b",'<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>'],bug:["#ff9500",'<path d="M9 9V7a3 3 0 0 1 6 0v2M7 11a5 5 0 0 1 10 0v3a5 5 0 0 1-10 0zM12 13v6M3 13h4M17 13h4M4 7l3 3M20 7l-3 3M4 20l3-3M20 20l-3-3"/>'],
};
const MACI={claude:"claude",codex:"chatgpt",apple:"siri",mail:"mail",link:"tailscale",allow:"settings",browser:"browser",screen:"screen",voice:"voice",siri:"shortcuts",mac:"mac",phone:"iphone",daily:"calendar"};
const macIcon=k=>{const m=MACI[k]||k;return (S.st?.mac_icons||[]).includes(m)?m:"";};   // the app's real icon when it's on the Mac
const ico=k=>{const m=macIcon(k), c=SIC[k];if(!c&&!m)return "";
  return `<span class="icon${m?" mac":""}" style="background:${c?c[0]:"var(--fill2)"}">${m?`<img alt="" src="/api/mac-icon/${m}" onerror="this.parentNode.classList.remove('mac');this.remove()">`:""}${c?I(c[1]):""}</span>`;};
const hsLink=(url,kind,id)=>url?`<div class="hs-link"><code>${esc(url.replace(new RegExp("/hook/"+kind+"/.+$"),"/hook/"+kind+"/••••••"))}</code><button class="hs-copy" id="${id}">Copy</button></div>`
  :`<div class="hs-link"><code>The private link is off.</code><button class="hs-copy" onclick="(fixFor('private link is off')||{fn(){}}).fn()">Set Up</button></div>`;
function guide(o){   // {tile:[bg,svg,fg], title, sub, chips, steps:[[title,small]], go:[id,label], more:[[id,label]]}
  const t=o.tile||["#fff",HEART_I,"#ff2d55"], mi=o.mac&&(S.st?.mac_icons||[]).includes(o.mac);
  return `<div class="hs">${o.title?`<div class="hs-hero"><span class="hs-app ${t[1]===HEART_I?"fillheart":""} ${mi?"mac":""}" style="background:${t[0]==="#fff"?"var(--app-white)":t[0]};color:${t[2]||"#fff"}">${mi?`<img alt="" src="/api/mac-icon/${o.mac}" onerror="this.parentNode.classList.remove('mac');this.remove()">`:""}${I(t[1])}</span><h1>${o.title}</h1>${o.sub?`<p>${o.sub}</p>`:""}
      ${o.chips?`<div class="hs-chips">${o.chips.map(([l,c])=>`<span style="--c:${c}"><i></i>${l}</span>`).join("")}</div>`:""}</div>`:""}
    ${o.steps?`<div class="hs-card">${o.label?`<div class="hs-label">${o.label}</div>`:""}<ol class="hs-steps">${o.steps.map(([a,b])=>`<li><b>${a}</b>${b?`<small>${b}</small>`:""}</li>`).join("")}</ol>
      ${o.note?`<p class="hs-note">${o.note}</p>`:""}${o.extra||""}${o.go?`<button class="hs-go" id="${o.go[0]}">${o.go[1]}</button>`:""}</div>`
      :o.go?`<div class="hs-solo"><button class="hs-go" id="${o.go[0]}">${o.go[1]}</button></div>`:""}
    ${o.more?`<div class="hs-more">${o.more.map(([id,l])=>`<button id="${id}">${l}</button>`).join("<span>·</span>")}</div>`:""}</div>`;
}
const SIRI_I='<path d="M3 12c1.6-4 3.2-4 4.5 0s2.9 4 4.5 0 2.9-4 4.5 0 2.9 4 4.5 0"/>', SPARK_I='<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z"/><path d="M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/>';
/* One cloud AI and at most one on this Mac (whichai.py): two rows, each opens a picker with one checkmark.
   Everything goes to the cloud AI; nothing switches by itself. */
const aiPick=()=>S.st?.ai_choice||{cloud:"",local:"",found:[]};
const aiName=id=>(aiPick().found.find(f=>f.id===id)||{}).name||aiShort(id);
const aiWhere=id=>(aiPick().found.find(f=>f.id===id)||{}).where||"cloud";
function aiRows(){const c=aiPick();
  return `<button class="row tap ai-one" id="cloudAi">${ico("cloud")}<span class="txt"><b>Cloud AI</b></span><span class="val">${esc(c.cloud?aiName(c.cloud):"None")}</span>${CHEV}</button>
    <button class="row tap ai-one" id="localAi">${ico("local")}<span class="txt"><b>Local AI</b></span><span class="val">${esc(c.local?aiName(c.local):"Off")}</span>${CHEV}</button>`;}
// the AI it'll use from now on: the server puts it in the cloud or the local slot by where it runs
async function aiUse(id){await post("/api/settings",{default_ai:id});await loadState();}
function aiPicker(kind){
  const c=aiPick(), cur=c[kind], mine=c.found.filter(f=>f.where===kind), it=id=>(S.setup?.items||[]).find(i=>i.id===id);
  const step=id=>{const i=it(id);return i&&i.status!=="ok"?(i.actions||[]).find(a=>a.primary):null;};   // still needs Sign In
  // a plan you added that isn't on this Mac yet: listed with its next step (Install, Sign In)
  const added=kind==="cloud"?["claude","codex"].map(it).filter(i=>i&&i.listed&&!mine.some(f=>f.id===i.id)):[];
  const CK=`<span class="ai-ck">${I('<path d="M5 12.5l4.2 4.2L19 7"/>')}</span>`;
  const icon=id=>ico(SIC[id]?id:kind==="local"?"local":"api");
  const row=(id,nm,fact,right)=>`<button class="row tap ai-opt" data-pick="${esc(id)}">${icon(id)}<span class="txt"><b>${esc(nm)}</b>${fact?`<small>${esc(fact)}</small>`:""}</span>${right}</button>`;
  const pill=(a,id)=>`<span class="pill-btn fill" data-step="${esc(a.action)}" data-item="${esc(id)}">${esc(a.label)}</span>`;
  const rows=mine.map(f=>{const a=step(f.id);return row(f.id,f.name,f.fact,f.id===cur?CK:a?pill(a,f.id):"");})
    .concat(added.map(i=>{const a=(i.actions||[]).find(x=>x.primary);return row(i.id,i.title,i.detail,a?pill(a,i.id):"");}))
    .concat(kind==="local"?[row("off","Off","",cur?"":CK)]:[]);
  sheet({title:kind==="cloud"?"Cloud AI":"Local AI",left:"Done",body:`
    ${mine.length?`<p class="ai-found">Found on this Mac: ${esc(mine.map(f=>f.name).join(", "))}</p>`:""}
    <div class="section"><div class="list">${rows.join("")}
      <button class="row tap add-row" id="aiAdd"><span class="txt"><b style="color:var(--tint)">Add AI…</b></span></button></div></div>`,
    onOpen:(sh,close)=>{
      sh.querySelectorAll("[data-step]").forEach(b=>b.onclick=e=>{e.stopPropagation();close();runAction(b.dataset.step,"",b.dataset.item);});
      sh.querySelectorAll("[data-pick]").forEach(b=>b.onclick=async()=>{const id=b.dataset.pick;
        if(id===cur&&id!=="off"){close();return aiDetail(id);}                 // the one in use: its usage, model, Remove
        if(id==="off"&&!cur)return close();
        const a=step(id)||(added.some(i=>i.id===id)?(it(id).actions||[]).find(x=>x.primary):null);if(a){close();return runAction(a.action,"",id);}
        try{await post("/api/settings",id==="off"?{local_ai:""}:{[kind+"_ai"]:id});await loadState();close();renderSettings();
          toast(id==="off"?"Local AI off":`Using ${aiName(id)}`,true);}catch(e){toast(e.message);}});
      sh.querySelector("#aiAdd").onclick=()=>{close();setTimeout(()=>kind==="local"?localAiSheet((S.ai?.providers||[]).filter(p=>!p.configured)):addAiSheet(),320);};
    }});
}
function aiDetail(id){
  if(/^api:/.test(id)){const p=(S.ai?.providers||[]).find(x=>"api:"+x.id===id);return p&&providerSheet(p);}
  const i=(S.setup?.items||[]).find(x=>x.id===id)||{actions:[],title:aiName(id)},sw=(i.actions||[]).find(a=>!a.primary);
  actionSheet({title:i.title,actions:[{label:"Usage",fn:()=>usageSheet(id,i.title)}].concat(sw?[{label:sw.label,fn:()=>runAction(sw.action,"",id)}]:[]).concat(id==="claude"&&S.here?[{label:"Sign In with Terminal",fn:()=>runAction("login_claude_terminal","",id)}]:[]).concat([{label:"Remove",style:"destructive",fn:()=>flip("remove:"+id,false)},{label:"Cancel",style:"cancel"}])});
}
function renderSettings(){
  const D=S.dev||{};
  const s=S.setup, el=$("#setBox"), it=id=>s.items.find(i=>i.id===id); if(!el)return;
  // the last render's sections live in Profile's panels: clear them first, so every button below is wired to the new copy
  ["ai","devices","macset","thisdev","routines","help-upd"].forEach(k=>{const t=$("#pf-"+k);if(t&&t.querySelector("[data-pf]"))t.innerHTML="";});
  const provs=S.ai.providers;
  const live=S.st?.ais||[];
  const aiDone=live.length>0, link=it("tailscale")||{status:"",actions:[],detail:""}, linkDone=link.status==="ok";   // a setup list without one: no crash
  const mail=it("mail")||{status:""};
  const p=link.actions.find(a=>a.primary)||link.actions[0];
  el.innerHTML=`

    <div class="section step" data-pf="ai">${stepHead(1,"AI",aiDone,null)}
      <div class="list">
        ${aiRows()}
        ${live.length?`<div class="row">${ico("fast")}<span class="txt"><b>Quick Replies</b></span>${SW("fast_ai",S.st?.fast!==false)}</div>`:""}
        ${live.length?`<div class="row">${ico("mail")}<span class="txt"><b>Watch My Inbox</b></span>${SW("watch_mail",S.st?.watch_mail!==false)}</div>`:""}
        ${live.length?`<div class="row">${ico("keep")}<span class="txt"><b>Keep Mail Open</b></span>${SW("keep_mail",S.st?.keep_mail!==false)}</div>`:""}
      </div></div>

    <div class="section step" data-pf="devices">${stepHead(2,"Devices",linkDone,null)}
      <div class="list">
        <div class="row">${ico("link")}<span class="txt"><b>Private link</b><small>${esc(linkDone?"On":link.detail)}</small><div class="out" id="out-tailscale"></div></span>
          ${linkDone?`<span class="status ok">✓</span>`:p?`<button class="pill-btn fill" data-action="${p.action}" data-arg="${esc(p.arg||"")}" data-item="tailscale">${esc(p.label)}</button>`:""}</div>
        ${!D.here&&it("screen")?.status==="ok"   // from another device: what you can do with it, and one tap to see it
          ?`<div class="row tap devrow" id="macRow" role="button">${ico("mac")}<span class="txt"><b>${esc(D.mac||"Mac")}</b><small>Main Mac · Screen and control</small></span><button class="pill-btn" id="macShow">Show Screen</button></div>`
          :`<button class="row tap devrow" id="macRow">${ico("mac")}<span class="txt"><b>${esc(D.mac||"Mac")}</b><small>${[D.here?"Main Mac · this device":"Main Mac · reads your mail, calendar and files",permsLine()].filter(Boolean).join(" · ")}</small></span>${CHEV}</button>`}
        ${(S.macs?.mains||[]).map(m=>`<div class="row">${ico("mac")}<span class="txt"><b style="color:var(--orange,#ff9500)">${esc(m.mac!=="Mac"?m.mac:m.name)} has its own Yolkee too</b><small>Keep one main Mac, so nothing is done twice: on ${esc(m.name)}, choose Start Over, then Use ${esc(D.mac||"this Mac")}.</small></span></div>`).join("")}
        ${devGroups(D).map((g,i)=>{const win=g.sessions.some(x=>/ · window$/.test(x.name||""));
          return `<button class="row tap devrow" data-devg="${i}">${ico(/Mac|Browser/.test(g.kind)?"mac":"phone")}<span class="txt"><b>${esc(g.kind)}</b><small>${[win?"Opens Yolkee here · its files aren't read":"",g.current?"This device":"Last used "+when(g.last_seen)].filter(Boolean).join(" · ")}</small></span>${CHEV}</button>`;}).join("")}
        ${(S.nodes||[]).map(n=>nodeCanShow(n)
          ?`<div class="row tap devrow" data-node="${esc(n.id)}" role="button">${ico("mac")}<span class="txt"><b>${esc(n.name)}</b><small>${esc(nodeFact(n))}</small></span><button class="pill-btn" data-nshow="${esc(n.id)}">Show Screen</button></div>`
          :`<button class="row tap devrow" data-node="${esc(n.id)}">${ico("mac")}<span class="txt"><b>${esc(n.name)}</b><small>${esc(nodeFact(n))}</small></span>${CHEV}</button>`).join("")}
        ${D.here&&linkDone&&S.tslock?.available?`<div class="row">${ico("link")}<span class="txt"><b>Only my Tailscale account</b><small>${S.tslock.env?"Set by TAILSCALE_LOGIN":S.tslock.on?`Only ${esc(S.tslock.login)} can open Yolkee, even if someone shares a device into your Tailscale`:"Anyone on your Tailscale network can open the sign-in page. Turn this on if you share it."}</small></span>${SW("ts:lock",S.tslock.on||S.tslock.env,S.tslock.env)}</div>`:""}
        ${linkDone?`<button class="row tap add-row" id="addDevice"><span class="txt"><b style="color:var(--tint)">Add a Device…</b></span>${CHEV}</button>`:""}
      </div></div>

    <div class="section" data-pf="macset">${stepHead(3,"Mac",mail.status==="ok",null)}
      <div class="list">${permsRow()}${D.here?locRow():""}${["mail","browser","screen","voice","autostart","power"].map(id=>it(id)&&macRow(it(id))).join("")}</div></div>
      ${D.here?"":`<div class="section" data-pf="thisdev"><div class="ed-h"><h3>${IS_IOS?(/iPad/.test(navigator.userAgent)?"iPad":"iPhone"):"This device"}</h3></div>
      <div class="list">
        ${locRow()}
        <div class="row">${ico("push")}<span class="txt"><b>Notifications</b>${PUSH.ok()?"":`<small>${PUSH.why()}</small>`}<div class="out" id="out-push"></div></span>${SW("dev:push",S.pushOn,!PUSH.ok())}</div>
        ${FACE.ok()?`<div class="row">${ico("face")}<span class="txt"><b>${FACE.label()}</b><div class="out" id="out-face"></div></span>${SW("dev:face",FACE.on())}</div>`:""}
      </div></div>`}
    <div class="section" data-pf="routines"><div class="ed-h"><h3>Routines</h3></div><div class="list">
      <button class="row tap" id="rtAllRow">${ico("daily")}<span class="txt"><b>Routines</b><small>Morning letter and more</small></span>${CHEV}</button>
      <button class="row tap" id="actRow">${ico("activity")}<span class="txt"><b>Activity</b><small></small></span>${CHEV}</button>
      <button class="row tap" id="plugRow">${ico("plugins")}<span class="txt"><b>Plugins</b><small>Add-ons from others</small></span>${CHEV}</button>
      <button class="row tap" id="skillRow">${ico("plugins")}<span class="txt"><b>Skills</b><small></small></span>${CHEV}</button>
    </div>
    <div class="ed-h rt-reach"><h3>Reach Yolkee</h3></div><div class="list">
      <button class="row tap" id="siriRow">${ico("siri")}<span class="txt"><b>Siri &amp; Shortcuts</b></span>${CHEV}</button>
      <div class="row">${ico("msg")}<span class="txt"><b>Text Me</b><small>Chat by iMessage</small></span>${SW("text_me",!!S.st?.text_me)}</div>
    </div></div>
    <div class="section" data-pf="help-upd"><div class="list">
      <button class="row tap" id="devRow">${ico("dev")}<span class="txt"><b>Developer</b><small>${esc(devSub())}</small></span>${CHEV}</button>
    </div></div>`;
  el.querySelectorAll("[data-action]").forEach(b=>b.onclick=e=>{e.stopPropagation();runAction(b.dataset.action,b.dataset.arg,b.dataset.item,b);});
  el.querySelectorAll("[data-sw]").forEach(c=>c.onchange=()=>flip(c.dataset.sw,c.checked,c));
  $("#cloudAi").onclick=()=>aiPicker("cloud");$("#localAi").onclick=()=>aiPicker("local");
  const groups=devGroups(D);
  el.querySelectorAll("[data-devg]").forEach(b=>b.onclick=()=>deviceSheet(groups[+b.dataset.devg]));
  $("#macRow").onclick=()=>hostSheet({title:D.mac||"Your Mac",panels:["pf-macset"],
    top:`<div class="section" style="margin-top:14px"><div class="list"><button class="row tap" id="mdScreen"><span class="txt"><b>See the Screen</b><small>A live view of your Mac</small></span>${CHEV}</button></div></div>`,
    bottom:D.here?`<button class="rm-go" id="mdOver" style="margin:22px 16px 0;width:calc(100% - 32px)">Start Over on This Mac</button>
      <p class="foot">Yolkee as before its first setup: everything it keeps on this Mac is removed.</p>`:"",
    onOpen:(el2,close)=>{el2.querySelector("#mdScreen").onclick=()=>{close();setTimeout(screenSheet,300);};
      const ov=el2.querySelector("#mdOver");if(ov)ov.onclick=()=>startOver(close);}});
  const ad=$("#addDevice"); if(ad) ad.onclick=addDeviceSheet;
  el.querySelectorAll("[data-node]").forEach(b=>b.onclick=()=>{const n=(S.nodes||[]).find(x=>x.id===b.dataset.node);
    if(n)nodeSheet(n,()=>{S.nodes=S.nodes.filter(x=>x.id!==n.id);renderSettings();});});
  el.querySelectorAll("[data-nshow]").forEach(b=>b.onclick=e=>{e.stopPropagation();const n=(S.nodes||[]).find(x=>x.id===b.dataset.nshow);if(n)nodeScreen(n);});
  {const ms=$("#macShow");if(ms)ms.onclick=e=>{e.stopPropagation();screenSheet();};}
  const pa=$("#allowAll"); if(pa) pa.onclick=allowAllSheet;
  {const a=$("#actRow");if(a)a.onclick=()=>activitySheet();const pl=$("#plugRow");if(pl)pl.onclick=()=>pluginsSheet();const sk=$("#skillRow");if(sk)sk.onclick=()=>skillsSheet();}
  $("#devRow").onclick=()=>devSheet();
  pfDistribute();
  $("#rtAllRow").onclick=()=>{document.querySelectorAll(".scrim").forEach(s=>s.click());nav("#/tasks");};   // the morning letter lives in Routines now
  $("#siriRow").onclick=siriSheet;
  for(const [jid,info] of Object.entries(S.jobs)) if(info.status==="running"||info.status==="waiting") poll(jid,info.item);
  syncJobs();
  // added a subscription that just finished installing → go straight on to sign-in
  const next=S.adding&&it(S.adding); if(next&&next.status==="signin"&&!S.signinStarted){S.signinStarted=true;const a=next.actions.find(x=>x.primary);if(a)runAction(a.action,"",next.id);}
  if(next&&next.status==="ok"){S.adding=null;S.signinStarted=false;}
}
// how often Yolkee tells you what it found in your mail and elsewhere (speakup.py)
const UPD_FOOT={notify:"Yolkee looks for a new version now and then and tells you. You tap to update.",
  auto:"New versions install by themselves when nothing is running, then Yolkee restarts. Your chats, memory and sign-ins stay.",
  off:"Yolkee never looks on its own. You can still check yourself below."};
const SPEAK_FOOT={fewer:"Only what can't wait: a new sign-in, an alert you set up, a flight change.",
  normal:"What can't wait at once; the rest together, a few times a day.",more:"Each thing as soon as it's found.",
  off:"Never on its own. It's all still on Home."};
async function dailySheet(){
  let d; try{d=await api("/api/daily");}catch(e){toast(e.message);return;}
  const save=async b=>{try{d=await post("/api/daily",b);}catch(e){toast(e.message);}};
  const sw=(k,on)=>`<label class="switch"><input type="checkbox" data-dk="${k}" ${on?"checked":""}><span></span></label>`;
  let past=[]; try{past=(await api("/api/reports")).reports||[];}catch{}
  sheet({title:"Morning Letter",left:"Done",body:`<div class="section" style="margin-top:12px"><h3>Daily report</h3><div class="list">
      <label class="row"><span class="txt"><b>Morning</b></span><input class="inp t-in" type="time" id="dMorn" value="${esc(d.brief_morning||"")}"></label>
      <label class="row"><span class="txt"><b>Evening</b></span><input class="inp t-in" type="time" id="dEve" value="${esc(d.brief_evening||"")}"></label>
      <button class="row tap" id="dNow"><span class="txt"><b style="color:var(--tint)">Make a Report Now</b></span></button>
      <div class="row"><span class="txt"><b>Sunday money review</b></span>${sw("weekly_money",d.weekly_money)}</div></div></div>
    <div id="calPrefs"></div>
    ${past.length?`<div class="section"><h3>Past reports</h3><div class="list">${past.slice(0,7).map(r=>`<button class="row tap" data-rp="${esc(r.id)}"><span class="txt"><b style="font-weight:400">${new Date(r.date+"T12:00").toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"})} · ${r.kind==="evening"?"Evening":"Morning"}</b><small>${esc(r.summary)}</small></span>${CHEV}</button>`).join("")}</div></div>`:""}
    <div class="section"><h3>Weather</h3><div class="seg" style="margin:0 16px 10px">${[["auto","Automatic"],["F","°F"],["C","°C"]].map(([k,l])=>`<button data-unit="${k}" class="${(d.temp_unit||"auto")===k?"on":""}">${l}</button>`).join("")}</div>
      <div class="list" style="padding:0 16px"><input class="inp" id="dCity" placeholder="${esc(d.city_guess||"Your city")}" value="${esc(d.weather_city||"")}"></div></div>
    <div class="section"><h3>On the go</h3><div class="list">
      <div class="row"><span class="txt"><b>Time to leave alerts</b></span>${sw("leave_alerts",d.leave_alerts)}</div>
      <div class="seg" style="margin:8px 16px 10px">${[["driving","Drive"],["transit","Transit"],["walking","Walk"]].map(([k,l])=>`<button data-mode="${k}" class="${d.travel_mode===k?"on":""}">${l}</button>`).join("")}</div></div></div>
    <div class="section"><h3>Speak up</h3><div class="seg" style="margin:0 16px 6px">${[["fewer","Fewer"],["normal","Normal"],["more","More"],["off","Off"]].map(([k,l])=>`<button data-speak="${k}" class="${(d.speak_up||"normal")===k?"on":""}">${l}</button>`).join("")}</div>
      <p class="foot" id="speakFoot" style="margin:0 16px 10px">${esc(SPEAK_FOOT[d.speak_up||"normal"])}</p></div>
    <div class="section"><h3>Updates</h3><div class="seg" style="margin:0 16px 6px">${[["notify","Ask me"],["auto","Automatic"],["off","Off"]].map(([k,l])=>`<button data-updmode="${k}" class="${(d.update_mode||"notify")===k?"on":""}">${l}</button>`).join("")}</div>
      <p class="foot" id="updFoot" style="margin:0 16px 10px">${esc(UPD_FOOT[d.update_mode||"notify"])}</p></div>
    <div class="section"><h3>Keep track</h3><div class="list">
      <div class="row"><span class="txt"><b>No-reply follow-ups</b></span>${sw("followups",d.followups)}</div>
      <div class="row"><span class="txt"><b>Waiting on me</b></span>${sw("on_you",d.on_you)}</div>
      <div class="row"><span class="txt"><b>Deliveries</b></span>${sw("packages",d.packages)}</div></div></div>`,
    onOpen:el=>{
      el.querySelector("#dMorn").onchange=e=>save({brief_morning:e.target.value});
      calendarPrefs(el.querySelector("#calPrefs"));
      el.querySelector("#dNow").onclick=async e=>{const b=e.currentTarget;b.disabled=true;b.querySelector("b").textContent="Making your report…";
        try{const r=await post("/api/reports/now",{});reportSheet(r.id);}catch(err){toast(err.message);}b.disabled=false;b.querySelector("b").textContent="Make a Report Now";};
      el.querySelectorAll("[data-rp]").forEach(b=>b.onclick=()=>reportSheet(b.dataset.rp));
      el.querySelector("#dEve").onchange=e=>save({brief_evening:e.target.value});
      el.querySelector("#dCity").onchange=e=>save({weather_city:e.target.value});
      el.querySelectorAll("[data-dk]").forEach(c=>c.onchange=()=>save({[c.dataset.dk]:c.checked}));
      el.querySelectorAll("[data-speak]").forEach(b=>b.onclick=()=>{el.querySelectorAll("[data-speak]").forEach(x=>x.classList.toggle("on",x===b));
        el.querySelector("#speakFoot").textContent=SPEAK_FOOT[b.dataset.speak];save({speak_up:b.dataset.speak});});
      el.querySelectorAll("[data-updmode]").forEach(b=>b.onclick=()=>{el.querySelectorAll("[data-updmode]").forEach(x=>x.classList.toggle("on",x===b));
        el.querySelector("#updFoot").textContent=UPD_FOOT[b.dataset.updmode];save({update_mode:b.dataset.updmode});});
      el.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>{el.querySelectorAll("[data-mode]").forEach(x=>x.classList.toggle("on",x===b));save({travel_mode:b.dataset.mode});});
      el.querySelectorAll("[data-unit]").forEach(b=>b.onclick=()=>{el.querySelectorAll("[data-unit]").forEach(x=>x.classList.toggle("on",x===b));save({temp_unit:b.dataset.unit}).then(()=>loadHome());});}});
}
async function siriSheet(){
  let d; try{d=await api("/api/siri");}catch(e){toast(e.message);return;}
  const nm=esc(name());
  const hand=()=>sheet({title:"Build by Hand",left:"Done",body:guide({steps:[["New Shortcut",`Shortcuts → + → name it Ask ${nm}`],["Ask for Input","Text"],["Get Contents of URL","The link below · POST · JSON, key text = Provided Input"],["Speak Text","With Contents of URL"]],extra:hsLink(d.url,"ask","siriCopy")}),
    onOpen:sh=>{(sh.querySelector("#siriCopy")||{}).onclick=async()=>{if(!d.url)return;try{await navigator.clipboard.writeText(d.url);toast("Copied",true);}catch{copySheet(d.url);}};}});
  sheet({title:"",left:"Done",body:guide({mac:"shortcuts",tile:["linear-gradient(135deg,#1e1e28,#5b3cc4 60%,#ff4f9a)",SIRI_I,"#fff"],title:"Ask by voice",sub:`“Hey Siri, Ask ${nm}”`,
      steps:[["Add the Shortcut",IS_PHONE?"Tap Add to Siri on your iPhone":"Syncs to your iPhone"],[`Say “Ask ${nm}”`,"Ask anything"],["Approvals wait for you","You approve in the app"]],
      go:["siriAdd","Add to Siri"],more:[["siriHand","Build by hand"],["siriNew","New link"]]})
    +`<details class="hs-fold"><summary>When your Mac is off</summary><div class="hs" style="padding-top:8px">${guide({steps:[["New Shortcut","Shortcuts → + → name it Yolkee Offline"],["Use Model","On-Device or Private Cloud Compute · prompt: Shortcut Input"],["Copy to Clipboard","So the answer comes back to Yolkee"],["Show Result","Or Speak Text"],["Receive Text","ⓘ → Receive input from Text"]],
      note:"Then tap Ask iPhone's AI on the home screen."}).replace(/^<div class="hs">|<\/div>$/g,"")}</div></details>`+`
    <div class="section" style="max-width:552px;margin:4px auto 30px;padding:0 16px;box-sizing:border-box"><h3>Runs Without Asking</h3><div class="list">
      ${(d.always||[]).length?d.always.map(n=>`<div class="row"><span class="txt"><b style="font-weight:400">${esc(n)}</b></span><button class="pill-btn" data-unalways="${esc(n)}">Ask First</button></div>`).join("")
        :`<div class="row"><span class="txt"><small>No Shortcuts yet</small></span></div>`}
    </div></div>`,
    onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelector("#siriAdd").onclick=async e=>{const b=e.currentTarget;b.disabled=true;b.textContent="One moment…";
        try{if(!IS_PHONE){await post("/api/siri/shortcut/mac",{});b.textContent="Click Add Shortcut on your Mac";b.classList.add("done");return;}   // iCloud brings it to the iPhone
          const j=await post("/api/siri/shortcut",{});const w=window.open(location.origin+j.url,"_blank");if(!w)location.href=j.url;}
        catch(err){toast(err.message);hand();}b.textContent="Add to Siri";b.disabled=false;};
      el.querySelector("#siriHand").onclick=hand;
      el.querySelector("#siriNew").onclick=()=>actionSheet({message:"The old link stops working. Add the Shortcut again.",actions:[{label:"Make a New Link",style:"destructive",fn:async()=>{try{const j=await withFace(f=>post("/api/siri/new-link",f));d.url=j.url;toast("New link ready",true);}catch(e2){toast(e2.message);}}},{label:"Cancel",style:"cancel"}]});
      el.querySelectorAll("[data-unalways]").forEach(b=>b.onclick=async()=>{try{await post("/api/siri/always",{name:b.dataset.unalways,on:false});b.closest(".row").remove();}catch(e){toast(e.message);}});}});
}
const fmtTok=n=>n>=1e6?(n/1e6).toFixed(1).replace(/\.0$/,"")+"M":n>=1e3?Math.round(n/1e3)+"k":String(n);
const fmtAt=t=>new Date(t*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
async function fillUsage(el){let u;try{u=await api("/api/usage");}catch{return;}S.usage=u;
  el.querySelectorAll("[data-use]").forEach(x=>{const a=u.ais[x.dataset.use];if(!a||!a.week){x.innerHTML="";return;}
    const pct=a.limit?Math.min(100,Math.round(a.window/a.limit*100)):0;
    x.innerHTML=`${a.limit?`<span class="use-bar"><i style="width:${pct}%;background:${pct>85?"var(--red)":pct>60?"var(--orange)":"var(--green)"}"></i></span>`:""}
      <small>${fmtTok(a.window)} tokens in the last 5 h${a.limit?` · about ${pct}% of your limit`:""}${a.resets_at&&a.window?` · resets ${fmtAt(a.resets_at)}`:""}</small>`;});}
async function usageSheet(ai,title){
  let u=S.usage;try{u=await api("/api/usage");}catch{}
  const a=u?.ais?.[ai];
  if(!a){toast("No usage yet. It shows up after the first task.");return;}
  const pct=a.limit?Math.min(100,Math.round(a.window/a.limit*100)):0, dmax=Math.max(1,...a.days.map(d=>d.tokens));
  const fmax=Math.max(1,...a.features.map(f=>f.tokens));
  sheet({title:`${title} · Usage`,left:"Done",body:`<div style="padding:18px 20px 4px">
      <div class="use-big">${fmtTok(a.window)}<span> tokens in the last 5 hours</span></div>
      ${a.limit?`<span class="use-bar big"><i style="width:${pct}%;background:${pct>85?"var(--red)":pct>60?"var(--orange)":"var(--green)"}"></i></span>
        <div class="use-sub">About ${pct}% of your limit (${fmtTok(a.limit)}, learned from the last time you hit it)</div>`
        :`<div class="use-sub"> ${esc(name())} learns roughly where it is and shows a bar here.</div>`}
      ${a.resets_at&&a.window?`<div class="use-sub">This window resets around ${fmtAt(a.resets_at)}.</div>`:""}
    </div>
    <div class="section"><h3>Last 7 days</h3><div class="use-days">${a.days.map(d=>`<div><i style="height:${Math.max(2,d.tokens/dmax*70)}px"></i><span>${new Date(d.day+"T12:00").toLocaleDateString("en-US",{weekday:"narrow"})}</span></div>`).join("")}</div>
      <p class="foot">Today ${fmtTok(a.today)} · this week ${fmtTok(a.week)} over ${a.runs} run${a.runs!==1?"s":""}${a.usd_week?` · the same at API prices would be about $${a.usd_week.toFixed(2)} (you pay nothing extra on your plan)`:""}</p></div>
    <div class="section"><h3>What used it this week</h3><div class="list">${a.features.map(f=>`<div class="row mbar"><span class="txt"><b style="font-weight:400">${esc(f.label)}</b><i style="width:${Math.max(3,f.tokens/fmax*100)}%;background:var(--tint)"></i></span><span class="val">${fmtTok(f.tokens)}</span></div>`).join("")}</div></div>`});
}
function appleAiSheet(){
  sheet({title:"",left:"Done",onOpen:el=>el.classList.add("pg-sheet"),body:guide({mac:"siri",tile:["linear-gradient(135deg,#ff7a59,#c45cf0 55%,#4f8cff)",SPARK_I,"#fff"],title:"Apple Intelligence",sub:"Free and private, on your Mac.",
    steps:[["macOS 26 or later","Apple Intelligence on in System Settings"],["New Shortcut","Shortcuts → + → name it Yolkee AI"],["Use Model","Private Cloud Compute or On-Device · prompt: Shortcut Input"],["Stop and Output","With the model's Response"],["Receive Text","Turn it on in the shortcut's details"]]})});
}
async function addAiSheet(subs,keys){
  if(!subs||!keys){   // opened from anywhere (home, an error in chat): work out what can be added
    try{[S.setup,S.ai]=await Promise.all([api("/api/setup"),api("/api/ai")]);}catch(e){return toast(e.message);}
    const it=id=>S.setup.items.find(x=>x.id===id);
    subs=["claude","codex","apple"].map(it).filter(Boolean).filter(i=>i.status!=="ok"||!i.listed);keys=(S.ai.providers||[]).filter(p=>!p.configured);}
  const local=keys.filter(p=>p.free||p.no_key), paid=keys.filter(p=>!(p.free||p.no_key));
  const row=(attr,title,sub)=>`<button class="row tap" ${attr}><span class="txt"><b>${esc(title)}</b><small>${esc(sub)}</small></span>${CHEV}</button>`;
  sheet({title:"Add AI",left:"Cancel",body:`
    ${subs.filter(i=>i.id!=="apple").length?`<div class="section"><h3>Subscription</h3><div class="list">${subs.filter(i=>i.id!=="apple").map(i=>row(`data-addsub="${i.id}"`,i.title,i.id==="claude"?"Pro or Max plan":"Plus or Pro plan")).join("")}</div></div>`:""}
    <div class="section"><h3>Built into your Apple devices</h3><div class="list">${row(`data-addsub="apple"`,"Apple Intelligence","Free and private")}</div></div>
    ${paid.length?`<div class="section"><h3>API key</h3><div class="list">${paid.map(p=>row(`data-addkey="${p.id}"`,p.name,"")).join("")}</div><p class="foot">Pay per use.</p></div>`:""}
    <div class="section"><h3>On this Mac</h3><div class="list">${row("data-addlocal","Local AI",S.st?.local_hint?`${S.st.local_hint.name} fits this Mac (${S.st.local_hint.ram} GB) · free and private`:"Free and private")}</div></div>`,
  onOpen:(sh,close)=>{
    sh.querySelectorAll("[data-addsub]").forEach(b=>b.onclick=()=>{close();const id=b.dataset.addsub;S.adding=id;S.signinStarted=false;
      setTimeout(()=>aiSetupFlow(id),320);});
    sh.querySelectorAll("[data-addkey]").forEach(b=>b.onclick=()=>{close();setTimeout(()=>providerSheet(keys.find(p=>p.id===b.dataset.addkey)),320);});
    sh.querySelector("[data-addlocal]").onclick=()=>{close();setTimeout(()=>localAiSheet(keys),320);};
  }});
}

/* Adding an AI is one guided flow, wherever you start it: install if needed, then sign in, then "ready".
   Progress stays in front of you; a failure says why and offers Try Again. */
async function aiSetupFlow(id){
  const nm={claude:"Claude",codex:"ChatGPT",apple:"Apple Intelligence"}[id]||id;
  let closeIt=()=>{},el=null,alive=true;
  sheet({title:"",left:"Close",body:`<div class="aif">${yolkee(72,"typing")}<b id="aifT">Adding ${esc(nm)}…</b><small id="aifS">One moment.</small>
      <div class="aif-bar" id="aifBar"><i></i></div><div class="fail-b"><button class="btn-wide" id="aifGo" hidden>Try Again</button></div></div>`,
    onOpen:(e,close)=>{el=e;closeIt=()=>{alive=false;close();};const mo=new MutationObserver(()=>{if(!e.isConnected){alive=false;mo.disconnect();}});mo.observe($("#layer"),{childList:true});}});
  await new Promise(r=>setTimeout(r,50));
  const set=(t,sub,state)=>{if(!el)return;el.querySelector("#aifT").textContent=t;el.querySelector("#aifS").textContent=sub||"";
    el.querySelector("#aifBar").hidden=state!=="busy";const g=el.querySelector("#aifGo");g.hidden=state!=="fail";g.onclick=()=>{closeIt();setTimeout(()=>aiSetupFlow(id),300);};
    const y=el.querySelector(".aif .yolkee, .aif svg");};
  try{await post("/api/switch",{name:"add:"+id,on:true});}catch(e){return set(`Couldn't add ${nm}`,e.message,"fail");}
  for(let step=0;step<4&&alive;step++){
    let i;try{S.setup=await api("/api/setup");i=S.setup.items.find(x=>x.id===id);}catch(e){return set(`Couldn't reach your Mac`,e.message,"fail");}
    if(!i)return set(`${nm} isn't available here`,"","fail");
    if(i.status==="ok"){set(`${nm} is ready`,"You can talk to it now.","done");try{await aiUse(id);if(typeof loadSettings==="function"){S.setup=null;loadSettings();}}catch{}setTimeout(()=>{if(alive)closeIt();},1400);return;}
    const a=(i.actions||[]).find(x=>x.primary)||(i.actions||[])[0];
    if(id==="apple"){closeIt();return appleAiSheet();}
    if(!a)return set(`${nm} needs a step on your Mac`,i.detail||"","fail");
    if(a.action==="login_claude"||a.action==="login_codex"){closeIt();S.adding=id;S.signinStarted=true;return signInSheet(a.action,id);}
    set(`${a.label==="Install"?"Installing":"Setting up"} ${nm}…`,"This takes a minute or two. You can leave this open.","busy");
    let j;try{j=await post("/api/setup/action",{action:a.action,arg:""});}catch(e){return set(`Couldn't set up ${nm}`,e.message,"fail");}
    while(alive&&j.status==="running"){await new Promise(r=>setTimeout(r,1200));try{j=await api("/api/setup/jobs/"+j.id);}catch{}
      if(j.message)el&&(el.querySelector("#aifS").textContent=j.message);}
    if(j.status==="failed")return set(`Couldn't install ${nm}`,j.message||"Something went wrong.","fail");
  }
}
/* ---------- local AI: suggested models that fit this Mac, one tap to install; or use what's already here ---------- */
const LA_CHECK='<path d="M5 12.5l4.2 4.2L19 7"/>';
async function localAiSheet(keys){
  let d; try{d=await api("/api/localai");}catch(e){toast(e.message);return;}
  const gb=x=>x>=10?Math.round(x)+" GB":x+" GB";
  const have=[...d.installed.map(m=>({kind:"ollama",model:m.tag,sub:`Ollama · ${gb(m.size_gb)}`})),...d.lmstudio.map(m=>({kind:"lmstudio",model:m,sub:"LM Studio"}))];
  const rec=d.suggested.find(m=>m.recommended)||d.suggested[0], known=new Set(d.suggested.map(m=>m.tag));
  const meta=m=>m.fit==="no"?`Needs ${m.ram} GB`:m.fit==="disk"?`Needs ${Math.ceil(m.size_gb+2)} GB free`:m.fit==="tight"?`${gb(m.size_gb)} · Tight fit`:gb(m.size_gb);
  const btn=m=>m.in_use?`<span class="la-ready">${I(LA_CHECK)}In Use</span>`:m.installed?`<button class="pill-btn" data-lause="${esc(m.tag)}">Use</button>`:
    m.fit==="no"||m.fit==="disk"?"":`<button class="pill-btn" data-lainst="${esc(m.tag)}">Install</button>`;
  const mrow=m=>`<div class="row la-m ${m.fit}" title="${esc(m.note)}"><span class="txt"><b>${esc(m.name)}</b><small>${esc(meta(m))}</small>
      <div class="out" id="out-la-${m.tag.replace(/[^a-z0-9]/g,"")}"></div></span>${btn(m)}</div>`;
  const tiers=Object.entries(d.tiers||{}).map(([k,label])=>{const ms=d.suggested.filter(m=>m.tier===k&&m!==rec);return ms.length?`<div class="section"><h3>${esc(label)}</h3><div class="list">${ms.map(mrow).join("")}</div></div>`:"";}).join("");
  const others=have.filter(h=>!(h.kind==="ollama"&&known.has(h.model)));
  const sub=[`${d.ram||"?"} GB Mac`,d.tested&&d.tested.total?`passed ${d.tested.passed}/${d.tested.total} tests`:""].filter(Boolean).join(" · ");
  sheet({title:"Local AI",left:"Done",body:`
    <div class="la-hero">${yolkee(64,"happy")}<b>${esc(rec.name)}</b><small>Best for this ${esc(sub)}</small>
      ${rec.in_use?`<div class="la-ready big">${I(LA_CHECK)}Ready</div>`:rec.installed?`<button class="btn-wide" data-lause="${esc(rec.tag)}">Use</button>`:`<button class="btn-wide" data-lainst="${esc(rec.tag)}">Install · ${gb(rec.size_gb)}</button>`}
      <div class="out" id="out-la-${rec.tag.replace(/[^a-z0-9]/g,"")}x"></div></div>
    ${tiers}
    ${others.length?`<div class="section"><h3>On this Mac</h3><div class="list">${others.map(h=>`<div class="row"><span class="txt"><b>${esc(h.model)}</b><small>${esc(h.sub)}</small></span>${h.kind==="ollama"&&h.model===d.in_use?`<span class="la-ready">${I(LA_CHECK)}In Use</span>`:`<button class="pill-btn" data-hkind="${h.kind}" data-hmodel="${esc(h.model)}">Use</button>`}</div>`).join("")}</div></div>`:""}
    <details class="la-more"><summary>More</summary>
      <div class="section"><div class="list">
        <div class="row" style="gap:8px"><input class="inp" id="laTag" placeholder="Any Ollama model" autocapitalize="off" autocorrect="off" style="flex:1"><button class="pill-btn" id="laGo">Install</button></div>
        <div class="out" id="out-la-other" style="padding:0 16px"></div>
        <button class="row tap" id="laCustom"><span class="txt"><b>Other local server</b></span>${CHEV}</button></div></div>
    </details>`,
    onOpen:(sh,close)=>{
      const install=async(tag,outId,btn)=>{btn&&(btn.disabled=true);const o=sh.querySelector("#"+outId);
        try{let j=await post("/api/setup/action",{action:"local_ai",arg:tag});
          while(j.status==="running"){if(o){o.className="out warn";o.textContent=j.message||"Working…";}await new Promise(r=>setTimeout(r,1000));j=await api("/api/setup/jobs/"+j.id);}
          if(o){o.className="out "+(j.status==="done"?"ok":"bad");o.textContent=j.message||"";}
          if(j.status==="done"){toast(`${tag} is ready`,true);await aiUse("api:ollama").catch(()=>{});S.setup=null;loadSettings();}
        }catch(e){if(o){o.className="out bad";o.textContent=e.message;}}
        btn&&(btn.disabled=false);};
      sh.querySelectorAll("[data-lainst]").forEach(b=>b.onclick=()=>install(b.dataset.lainst,"out-la-"+b.dataset.lainst.replace(/[^a-z0-9]/g,"")+(b.closest(".la-hero")?"x":""),b));
      const use=async(kind,model)=>{try{await post("/api/localai/use",{kind,model});toast(`Using ${model}`,true);close();S.setup=null;loadSettings();}catch(e){toast(e.message);}};
      sh.querySelectorAll("[data-lause]").forEach(b=>b.onclick=()=>use("ollama",b.dataset.lause));
      sh.querySelectorAll("[data-hkind]").forEach(b=>b.onclick=()=>use(b.dataset.hkind,b.dataset.hmodel));
      sh.querySelector("#laGo").onclick=e=>{const t=sh.querySelector("#laTag").value.trim().toLowerCase();if(t)install(t,"out-la-other",e.currentTarget);};
      sh.querySelector("#laCustom").onclick=()=>{close();setTimeout(()=>providerSheet(keys.find(p=>p.id==="custom")||{id:"custom",name:"Other",custom:true}),320);};
    }});
}
async function flip(name,on,box){
  if(name==="ts:lock"){try{S.tslock=await post("/api/tailscale/lock",{on});}catch(e){box.checked=!on;toast(e.message);}return;}
  if(name==="dev:loc") return LOC.set(on,box);
  if(name==="dev:push") return PUSH.set(on,box);
  if(name==="dev:face") return FACE.set(on,box);
  const item=name==="keep_awake"?"power":name.replace(/^(ai:|add:|remove:)/,"");
  const o=$("#out-"+item); if(o){o.className="out warn";o.textContent=name==="mail"&&on?(S.here?"Click OK if your Mac asks.":"Click OK on your Mac if it asks."):"";}
  try{const j=await post("/api/switch",{name,on});
    if(j.job){S.jobs[j.job.id]={status:j.job.status,item};if(!outShown(item)){S.jobs[j.job.id].sheet=true;return jobSheet(j.job,item,()=>flip(name,on,box));}
      showJob(j.job,item);poll(j.job.id,item);return;}
    if(j.restarting){if(o){o.className="out warn";o.textContent=j.message;}
      for(let i=0;i<30;i++){await new Promise(r=>setTimeout(r,1000));try{const r=await fetch("/api/ping",{cache:"no-store"});if(r.ok)break;}catch{}}
      await new Promise(r=>setTimeout(r,1500));S.setup=null;loadSettings();return;}
    if(o){o.className="out ok";o.textContent=j.message||"";}
    await loadState();[S.setup,S.ai]=await Promise.all([api("/api/setup"),api("/api/ai")]);renderSettings();
    if(j.message){const o2=$("#out-"+item);if(o2){o2.className="out ok";o2.textContent=j.message;}}
  }catch(e){if(box)box.checked=!on;const o2=$("#out-"+item);if(o2){o2.className="out bad";o2.textContent=e.message;}}
}
// A setup step started from somewhere its progress row isn't on screen (a toast's Turn On, a chat card…):
// show the progress in front of you, end with "ready" or with why it failed and Try Again.
const JOB_NAMES={browser:"the web browser",voice:"Voice",screen:"Screen View",mail:"Mail",tailscale:"the private link",power:"Keep Awake",
  claude:"Claude",codex:"ChatGPT",localai:"Local AI",autostart:"Start at Login",update:"the update"};
function outShown(item){const o=$("#out-"+item);return !!(o&&o.isConnected&&!o.closest("[hidden]")&&o.getClientRects().length);}
function jobSheet(j,item,retry){
  const nm=JOB_NAMES[item]||item;let alive=true,el=null,closeIt=()=>{};
  sheet({title:"",left:"Close",body:`<div class="aif">${yolkee(72,"typing")}<b id="aifT">Setting up ${esc(nm)}…</b><small id="aifS">${esc(j.message||"This takes a minute or two.")}</small>
      <div class="aif-bar" id="aifBar"><i></i></div><div class="fail-b"><button class="btn-wide" id="aifGo" hidden>Try Again</button></div></div>`,
    onOpen:(e,close)=>{el=e;closeIt=()=>{alive=false;close();};const mo=new MutationObserver(()=>{if(!e.isConnected){alive=false;mo.disconnect();}});mo.observe($("#layer"),{childList:true});}});
  (async()=>{while(alive&&j.status==="running"){await new Promise(r=>setTimeout(r,1200));try{j=await api("/api/setup/jobs/"+j.id);}catch{}
      if(el&&j.message)el.querySelector("#aifS").textContent=j.message;}
    if(!el)return;el.querySelector("#aifBar").hidden=true;
    if(j.status==="done"){el.querySelector("#aifT").textContent=`${nm[0].toUpperCase()+nm.slice(1)} is ready`;el.querySelector("#aifS").textContent=j.message||"";
      try{await loadState();S.setup=null;if(tab()==="yolkee")loadSettings();else reloadTab();}catch{}setTimeout(()=>{if(alive)closeIt();},1400);}
    else{el.querySelector("#aifT").textContent=`Couldn't set up ${nm}`;el.querySelector("#aifS").textContent=j.message||"Something went wrong.";
      const g=el.querySelector("#aifGo");g.hidden=false;g.onclick=()=>{closeIt();if(retry)setTimeout(retry,300);};}})();
}
async function runAction(action,arg,item,btn){
  if(action==="login_claude"||action==="login_codex") return signInSheet(action,item);
  if(action==="apple_guide") return appleAiSheet();
  if(btn) btn.disabled=true;
  try{const j=await post("/api/setup/action",{action,arg});S.jobs[j.id]={status:j.status,item};
    if(!outShown(item)&&j.status==="running"){S.jobs[j.id].sheet=true;return jobSheet(j,item,()=>runAction(action,arg,item));}
    showJob(j,item);poll(j.id,item);}
  catch(e){const o=$("#out-"+item);if(o){o.className="out bad";o.textContent=e.message;}if(btn)btn.disabled=false;}
}
/* ---------- Mac tab: watch the screen, see what Yolkee is doing ---------- */
let macLoop=0;

/* ---------- your Mac's state, on the phone: lid, screen, lock, power, last used ---------- */
const MST={get last(){try{return JSON.parse(store.get("yolkee.macstat")||"null");}catch{return null;}},set last(v){store.set("yolkee.macstat",JSON.stringify(v));}};
function agoMin(sec){if(sec==null)return "";if(sec<90)return "just now";const m=Math.round(sec/60);return m<60?`${m} min ago`:m<1440?`${Math.round(m/60)} h ago`:`${Math.round(m/1440)} d ago`;}
function macChips(s,online=true){   // just what decides whether you can see your Mac: green is good
  const c=(ok,t)=>`<span class="mchip"><i class="${ok?"":"bad"}"></i>${t}</span>`;
  if(!online) return c(false,"Offline");
  if(!s) return c(true,"Online");
  const p=s.power||{};
  return c(true,"Online")+c(!s.lid_closed,s.lid_closed?"Lid closed":"Lid open")+c(!(s.lid_closed||s.display_asleep),s.lid_closed||s.display_asleep?"Screen off":"Screen on")
    +(p.source?c(p.source!=="battery",p.source==="battery"?`Battery${p.percent!=null?" "+p.percent+"%":""}`:"Plugged in"):"");}
async function macStatus(){try{const d=await api("/api/mac/status");MST.last={data:d,ts:Date.now()};return d;}catch{return null;}}
async function loadMac(){
  const el=$("#v-mac"), my=++macLoop;
  try{[S.setup,S.dev]=await Promise.all([api("/api/setup"),api("/api/devices")]);S.macName=S.dev.mac;S.here=S.dev.here;paint();}catch{}
  if(S.here)S.macSeg="browser";
  if(IS_PHONE){S.macSeg="screen";ctlAskCheck();}   // opened from "Allow … to control?": ask right here   // the iPhone: your Mac's screen only (no Browser on the phone)
  const seg=S.here||IS_PHONE?"":`<div class="seg hx-seg mac-seg"><button data-mseg="screen" class="${S.macSeg!=="browser"?"on":""}">Screen</button><button data-mseg="browser" class="${S.macSeg==="browser"?"on":""}">Browser</button></div>`;
  el.classList.toggle("br-wide",S.macSeg==="browser");document.body.classList.toggle("mac-br",S.macSeg==="browser");
  if(S.macSeg==="browser"){el.innerHTML=`${seg}<div class="section" style="margin-top:12px"><div id="webBox"></div></div><div style="height:24px"></div>`;
    el.querySelectorAll("[data-mseg]").forEach(b=>b.onclick=()=>{S.macSeg=b.dataset.mseg;loadMac();});browserPane($("#webBox"));return;}
  if(S.here){el.innerHTML=`<div class="mac-off">${yolkee(90,"idle")}<h2>You're on this Mac</h2></div>`;return;}
  const on=!!S.setup?.items?.find(i=>i.id==="screen"&&i.status==="ok");
  const cur=S.st?.current;
  const siP=IS_PHONE&&S.signinPending?`<div class="bp-pk" id="macSi">${I('<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>')}<span><b>Sign in${S.signinPending.site?" to "+esc(siteName(S.signinPending.site)||S.signinPending.site):""}</b><small>Take over below, sign in, then tap Done.</small></span><button class="alt" id="msNo">Cancel</button><button id="msDone">Done</button></div>`:"";
  el.innerHTML=`${seg}${siP}<div class="mac-now" id="macNow">${yolkee(28,cur?"typing":"idle")}<span>${IS_PHONE?`Lives on ${esc(S.macName||"your Mac")} · `:""}${cur?"Working":"Free"}</span></div>
    <div class="mstat" id="macStat">${macChips(MST.last?.data)}</div>
    ${on?`<div class="screen scr-live" id="macBox"><div class="scr-wrap" id="macWrap"><img id="macScr" alt="" draggable="false"><i class="tapdot" id="macDot"></i></div><canvas id="macCan" hidden></canvas><div class="scr-msg" id="macMsg">Connecting…</div></div>
      <div class="mac-tools" id="macTools"></div><div id="ctlBar"></div>`
      :`<div class="mac-off">${yolkee(90,"sleep")}<h2>Screen View is off</h2><button class="btn-wide" id="macOn">Turn On</button><div class="out" id="out-screen"></div></div>`}`;
  const b=$("#macOn"); if(b) b.onclick=async()=>{await flip("screen",true);if(tab()==="mac")loadMac();};
  {const sd=$("#msDone"),sn=$("#msNo");const fin=async ok=>{const P=S.signinPending;S.signinPending=null;$("#macSi")?.remove();
      const r=await post("/api/browser/save_login",{save:ok}).catch(()=>({}));if(ok&&r.saved)toast(`Saved your ${r.site} login`,true);
      if(P?.id)await post(`/api/approvals/${P.id}/${ok?"approve":"reject"}`,{hash:P.hash}).catch(()=>{});if(ok&&P?.after)try{P.after();}catch{}
      if(P?.back&&P.back!=="#/mac")nav(P.back);};
    if(sd)sd.onclick=()=>fin(true);if(sn)sn.onclick=()=>fin(false);}
  el.querySelectorAll("[data-mseg]").forEach(x=>x.onclick=()=>{S.macSeg=x.dataset.mseg;loadMac();});
  const drawStat=(d,online=true)=>{const x=$("#macStat");if(x)x.innerHTML=macChips(d,online);};
  drawStat(MST.last?.data); macStatus().then(d=>{if(d&&my===macLoop)drawStat(d);});
  if(!on) return;
  const img=$("#macScr"), msg=$("#macMsg"), box=$("#macBox"), wrap=$("#macWrap"); let url="";
  try{const c=await api("/api/control");CTL.on=!!c.active;CTL.left=c.left||0;}catch{CTL.on=false;}
  const desk=CTL_DESK();box.classList.toggle("ctl-desk",desk);
  S.macRot=CTL.on||desk?false:(S.macRot??(matchMedia("(orientation: portrait)").matches&&innerWidth<700));
  const can=$("#macCan");
  const fit=()=>{
    can.hidden=!S.macRot; wrap.hidden=!!S.macRot;
    if(!S.macRot||!img.naturalWidth) return;
    can.style.width="100%"; const W=can.clientWidth||box.clientWidth-20, tabh=innerWidth<900?(parseInt(getComputedStyle(document.documentElement).getPropertyValue("--tabh"))||50):0;
    const avail=innerHeight-box.getBoundingClientRect().top-tabh-70;
    const H=Math.max(200,Math.min(avail,W*img.naturalWidth/img.naturalHeight)), dpr=devicePixelRatio||1;
    can.style.height=H+"px";can.width=W*dpr;can.height=H*dpr;
    const c=can.getContext("2d");c.save();c.translate(can.width,0);c.rotate(Math.PI/2);
    const sc=Math.min(can.height/img.naturalWidth,can.width/img.naturalHeight), dw=img.naturalWidth*sc, dh=img.naturalHeight*sc;
    c.drawImage(img,(can.height-dw)/2,(can.width-dh)/2,dw,dh);c.restore();
  };
  img.onload=fit; addEventListener("resize",fit);
  can.onclick=()=>{S.macRot=false;fit();setZoom(2);};
  const setZoom=z=>{CTL.zoom=z;img.style.width=(z*100)+"%";img.classList.toggle("zoom",z>1);};
  const tools=()=>{const t=$("#macTools");if(!t)return;
    t.innerHTML=desk?(CTL.on?`<button class="pill-btn" id="ctlEnd" style="color:var(--red)">End</button>`:`<button class="pill-btn fill" id="ctlGo">Take Control</button>`)   // a desktop window: the screen fits, no Rotate or Zoom
      :CTL.on?`<button class="pill-btn" id="macZoom">${CTL.zoom>1?"Fit":"Zoom"}</button><button class="pill-btn" id="ctlKb">⌨︎ Keyboard</button><button class="pill-btn" id="ctlEnd" style="color:var(--red)">End</button>`
      :`<button class="pill-btn" id="macRot">${ROT_SVG} Rotate</button><button class="pill-btn" id="macZoom">Zoom</button><button class="pill-btn fill" id="ctlGo">Take Control</button>`;
    const r=$("#macRot"); if(r) r.onclick=()=>{S.macRot=!S.macRot;setZoom(1);fit();};
    const z=$("#macZoom"); if(z) z.onclick=()=>{if(S.macRot){S.macRot=false;fit();}setZoom(CTL.zoom>1?1:2.2);};
    const g=$("#ctlGo"); if(g) g.onclick=()=>ctlStart();
    const e=$("#ctlEnd"); if(e) e.onclick=()=>ctlEnd();
    const k=$("#ctlKb"); if(k) k.onclick=()=>{const i=$("#ctlType");if(i){i.focus();}};
    drawBar();};
  const drawBar=()=>{const bar=$("#ctlBar");if(!bar)return;
    if(!CTL.on){bar.innerHTML="";return;}
    const take=CTL.takeover;
    if(desk){bar.innerHTML=`${take?`<div class="ctl-note"><b>${esc(take.reason||"Your turn")}</b></div>`:""}<div class="ctl-keys">${CTL_KEYS.map(([l],i)=>`<button data-ck="${i}">${l}</button>`).join("")}</div>
        ${take?`<button class="btn-wide" id="ctlDone" style="margin-top:10px">Done, Continue</button>`:""}`;
      bar.querySelectorAll("[data-ck]").forEach(x=>x.onclick=()=>{const [,k,m]=CTL_KEYS[+x.dataset.ck];ctlSend({type:"key",key:k,mods:m||[]});wrap.focus();});
      const d=$("#ctlDone"); if(d) d.onclick=async()=>{try{await post(`/api/approvals/${take.id}/approve`,{hash:take.hash});toast(`Thanks! ${name()} is continuing.`,true);}catch(err){toast(err.message);}CTL.takeover=null;ctlEnd();};
      setTimeout(()=>wrap.focus(),0);return;}
    bar.innerHTML=`<div class="ctl-note">${take?`<b>${esc(take.reason||"Your turn")}</b> · `:""}Tap = click · double-tap · hold = right-click · two fingers = scroll</div>
      <input id="ctlType" class="ctl-type" placeholder="Type on the Mac…" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" enterkeyhint="send">
      <div class="ctl-keys">${CTL_KEYS.map(([l],i)=>`<button data-ck="${i}">${l}</button>`).join("")}</div>
      ${take?`<button class="btn-wide" id="ctlDone" style="margin-top:10px">Done, Continue</button>`:""}`;
    bar.querySelectorAll("[data-ck]").forEach(x=>x.onclick=()=>{const [,k,m]=CTL_KEYS[+x.dataset.ck];ctlSend({type:"key",key:k,mods:m||[]});});
    const t=$("#ctlType");
    t.addEventListener("beforeinput",e=>{
      if(e.inputType==="insertText"&&e.data&&!e.isComposing){e.preventDefault();ctlSend({type:"text",text:e.data});}
      else if(e.inputType==="deleteContentBackward"){e.preventDefault();ctlSend({type:"key",key:"delete"});}
      else if(e.inputType==="insertLineBreak"||e.inputType==="insertParagraph"){e.preventDefault();ctlSend({type:"key",key:"return"});}});
    t.addEventListener("compositionend",e=>{if(e.data)ctlSend({type:"text",text:e.data});setTimeout(()=>{t.value="";},0);});
    t.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.isComposing){e.preventDefault();ctlSend({type:"key",key:"return"});}});
    const d=$("#ctlDone"); if(d) d.onclick=async()=>{try{await post(`/api/approvals/${take.id}/approve`,{hash:take.hash});toast(`Thanks! ${name()} is continuing.`,true);}catch(err){toast(err.message);}CTL.takeover=null;ctlEnd();};};
  // ---- gestures on the picture: tap, double-tap, hold, two-finger scroll, pinch to zoom
  const pt=(cx,cy)=>{const r=img.getBoundingClientRect();return {x:(cx-r.left)/r.width,y:(cy-r.top)/r.height};};
  const dot=(cx,cy)=>{const d=$("#macDot"),r=wrap.getBoundingClientRect();if(!d)return;d.style.left=(cx-r.left)+"px";d.style.top=(cy-r.top)+"px";d.classList.remove("go");void d.offsetWidth;d.classList.add("go");};
  let t0=null,lastTap=0,holdT=null,two=null,moved=false,tapT=null;
  wrap.addEventListener("touchstart",e=>{if(!CTL.on)return;
    if(e.touches.length===1){const t=e.touches[0];t0={x:t.clientX,y:t.clientY,time:Date.now()};moved=false;
      holdT=setTimeout(()=>{if(!moved&&t0){const p=pt(t0.x,t0.y);dot(t0.x,t0.y);ctlSend({type:"right",...p});t0=null;navigator.vibrate?.(10);}},550);}
    else if(e.touches.length===2){clearTimeout(holdT);t0=null;const [a,c]=e.touches;two={x:(a.clientX+c.clientX)/2,y:(a.clientY+c.clientY)/2,d:Math.hypot(a.clientX-c.clientX,a.clientY-c.clientY),z:CTL.zoom||1,mode:""};e.preventDefault();}},{passive:false});
  wrap.addEventListener("touchmove",e=>{if(!CTL.on)return;
    if(t0&&e.touches.length===1){const t=e.touches[0];if(Math.hypot(t.clientX-t0.x,t.clientY-t0.y)>10){moved=true;clearTimeout(holdT);}}   // one finger: pan the picture
    if(two&&e.touches.length===2){e.preventDefault();const [a,c]=e.touches,mx=(a.clientX+c.clientX)/2,my=(a.clientY+c.clientY)/2,d=Math.hypot(a.clientX-c.clientX,a.clientY-c.clientY);
      if(!two.mode)two.mode=Math.abs(d/two.d-1)>.12?"pinch":Math.hypot(mx-two.x,my-two.y)>8?"scroll":"";
      if(two.mode==="pinch")setZoom(Math.min(4,Math.max(1,two.z*d/two.d)));
      if(two.mode==="scroll"){const dx=(mx-two.x)*2.5,dy=(my-two.y)*2.5;two.x=mx;two.y=my;const p=pt(mx,my);ctlQueue({type:"scroll",dx,dy,...p});}}},{passive:false});
  wrap.addEventListener("touchend",e=>{if(!CTL.on)return;clearTimeout(holdT);
    if(two&&e.touches.length===0){two=null;return;}
    if(!t0||moved){t0=null;return;}
    const now=Date.now(),p=pt(t0.x,t0.y),x0=t0.x,y0=t0.y;t0=null;e.preventDefault();dot(x0,y0);
    if(now-lastTap<320){clearTimeout(tapT);lastTap=0;ctlSend({type:"double",...p});}
    else{lastTap=now;tapT=setTimeout(()=>ctlSend({type:"click",...p}),260);}},{passive:false});
  if(desk)ctlDesk(wrap,img);
  wrap.addEventListener("click",e=>{if(!CTL.on||desk||"ontouchstart" in window)return;const p=pt(e.clientX,e.clientY);dot(e.clientX,e.clientY);ctlSend({type:e.detail>=2?"double":"click",...p});});   // a mouse or trackpad (iPad)
  wrap.addEventListener("contextmenu",e=>{if(!CTL.on||desk)return;e.preventDefault();const p=pt(e.clientX,e.clientY);ctlSend({type:"right",...p});});
  CTL.redraw=()=>{tools();setZoom(CTL.zoom||1);};
  CTL.refresh=()=>{CTL.kick=true;};
  tools(); setZoom(CTL.on?(CTL.zoom||1):1); fit();
  if(S.takeoverPending){const t=S.takeoverPending;S.takeoverPending=null;CTL.takeover=t;if(!CTL.on)ctlStart();else tools();}
  while(my===macLoop&&tab()==="mac"){
    try{const r=await fetch("/api/screen?t="+Date.now(),{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
      if(r.ok){const u=URL.createObjectURL(await r.blob());img.src=u;if(url)URL.revokeObjectURL(url);url=u;msg.hidden=true;}
      else{const j=await r.json().catch(()=>({}));msg.textContent=j.error||"Can't see the screen right now.";msg.hidden=false;
        if(j.dark&&my===macLoop){msg.textContent=j.lid?"Lid closed":"Screen off";const d=await macStatus();if(d)drawStat(d);}}
    }catch{msg.textContent="";msg.hidden=true;drawStat(MST.last?.data,false);}
    const n=$("#macNow"); if(n) n.innerHTML=CTL.on?`<i class="ctl-live"></i><span>You're in control${CTL.left?` · ${Math.ceil(CTL.left/60)} min left`:""}</span>`:`${yolkee(28,S.st?.current?"typing":"idle")}<span>${IS_PHONE?`Lives on ${esc(S.macName||"your Mac")} · `:""}${S.st?.current?"Working":"Free"}</span>`;
    if(Date.now()-(MST.last?.ts||0)>20000) macStatus().then(d=>{if(d&&my===macLoop)drawStat(d);});
    const wait=document.hidden?4000:CTL.on?350:1200;
    for(let w=0;w<wait&&!CTL.kick;w+=50) await new Promise(r=>setTimeout(r,50));
    CTL.kick=false;
  }
  if(url)URL.revokeObjectURL(url);
}
/* ---------- control: the same for your main Mac (/api/control) and another Mac of yours (/api/nodes/<id>/control) ---------- */
function ctlLink(base){return {base,on:false,left:0,zoom:1,q:[],busy:false,takeover:null,scrollT:null,moveT:null,redraw:()=>{},refresh:()=>{}};}
const CTL=ctlLink("/api/control");
const CTL_KEYS=[["esc","escape"],["tab","tab"],["⌘Tab","tab",["cmd"]],["⌘C","c",["cmd"]],["⌘V","v",["cmd"]],["⌘Z","z",["cmd"]],["⌘A","a",["cmd"]],["⌘W","w",["cmd"]],["⌘Space","space",["cmd"]],["⌫","delete"],["←","left"],["↑","up"],["↓","down"],["→","right"],["return","return"]];
const CTL_DESK=()=>!IS_PHONE&&!matchMedia("(pointer: coarse)").matches;   // a mouse and a keyboard: a Mac window, a computer's browser
// Every start is your tap, confirmed: Face ID here, or (this device has no Face ID) Allow on the iPhone that has it
async function ctlBegin(url){
  const j=await withFace(f=>post(url,f));
  if(!j.waiting)return j;
  return await new Promise((res,rej)=>{let done=false;
    const sh=sheet({title:"",left:"Cancel",body:`<div class="ctl-wait">${yolkee(72,"idle")}<b>Allow on Your iPhone</b></div>`});
    const stop=(e,k)=>{if(done)return;done=true;sh.close();e?rej(e):res(k);};
    const quiet=()=>{const e=new Error("");e.quiet=true;stop(e);};
    sh.el.querySelector(".navbtn.l").onclick=quiet;if(sh.el.previousSibling)sh.el.previousSibling.onclick=quiet;
    (async()=>{for(let i=0;i<60&&!done;i++){await new Promise(r=>setTimeout(r,2000));if(done)return;
        try{const k=await post(url,{ask:j.ask});if(!k.waiting)return stop(null,k);}catch(e){return stop(e);}}
      stop(new Error("Not allowed in time."));})();});
}
// On the iPhone with Face ID: another of your devices asks to take control. Allow is Face ID; Not Now ends the ask.
async function ctlAskCheck(){
  if(ctlAskCheck.busy)return;ctlAskCheck.busy=1;ctlAskCheck.seen=ctlAskCheck.seen||{};
  try{const a=((await api("/api/control/asks")).asks||[]).find(x=>!ctlAskCheck.seen[x.id]);
    if(a){ctlAskCheck.seen[a.id]=1;
      actionSheet({title:`${a.device} wants to control ${a.name}`,actions:[
        {label:"Allow",fn:async()=>{await withFace(f=>post("/api/control/allow",{ask:a.id,...f}));toast("Allowed",true);}},
        {label:"Not Now",style:"cancel",fn:()=>post("/api/control/allow",{ask:a.id,yes:false}).catch(()=>{})}]});}}
  catch{}
  ctlAskCheck.busy=0;
}
async function ctlStart(){
  try{const j=await ctlBegin("/api/control/start");CTL.on=true;CTL.left=j.left;CTL.zoom=1;S.macRot=false;toast("You're in control. The Mac shows a banner while you are.",true);loadMac();}
  catch(e){if(e.quiet)return;if(e.data?.need==="accessibility")actionSheet({title:"One more permission",message:e.message+" Then come back and tap Try Again.",actions:[{label:"Try Again",fn:()=>ctlStart()},{label:"Cancel",style:"cancel"}]});
    else if(e.data?.face&&FACE.ok())toast(e.message,false,{label:"Turn On",fn:()=>flip("dev:face",true)});else toast(e.message);}
}
async function ctlEnd(L=CTL){L.on=false;L.q=[];try{await post(L.base+"/end",{});}catch{}L.redraw();toast("Control ended");}
async function ctlSend(ev,L=CTL){   // typed characters in a row travel as one
  const last=L.q[L.q.length-1];
  if(ev.type==="text"&&last&&last.type==="text"&&last.text.length<500)last.text+=ev.text;else L.q.push(ev);
  ctlFlush(L);}
function ctlQueue(ev,L=CTL){   // scrolls are merged so the Mac isn't flooded
  const last=L.q[L.q.length-1];
  if(last&&last.type==="scroll"){last.dx+=ev.dx;last.dy+=ev.dy;last.x=ev.x;last.y=ev.y;}else L.q.push(ev);
  clearTimeout(L.scrollT);L.scrollT=setTimeout(()=>ctlFlush(L),40);
}
function ctlMove(p,L=CTL){   // the pointer, at most a few times a second (menus and tooltips need it)
  const last=L.q[L.q.length-1];
  if(last&&last.type==="move"){last.x=p.x;last.y=p.y;}else L.q.push({type:"move",...p});
  if(!L.moveT)L.moveT=setTimeout(()=>{L.moveT=null;ctlFlush(L);},150);
}
async function ctlFlush(L=CTL){
  if(L.busy||!L.q.length)return;L.busy=true;
  const events=L.q.splice(0,20);
  try{const j=await post(L.base+"/input",{events});L.left=j.left;}
  catch(e){if(e.data?.ended){L.on=false;L.q=[];L.redraw();}toast(e.message);}
  L.busy=false;setTimeout(()=>L.refresh(),120);
  if(L.q.length)ctlFlush(L);
}
// The physical keyboard → the other Mac. ⌘ shortcuts go by the key itself (KeyC → c), so they work on any layout;
// ⌃⌘Q isn't sent (it would lock that Mac, and nothing can unlock it from here). The browser keeps a few (⌘W, ⌘Q, ⌘Tab):
// those are buttons under the screen.
const CTL_NAMED={Enter:"return",Tab:"tab",Backspace:"delete",Delete:"forwarddelete",Escape:"escape",ArrowLeft:"left",ArrowRight:"right",
  ArrowUp:"up",ArrowDown:"down",Home:"home",End:"end",PageUp:"pageup",PageDown:"pagedown"};
const CTL_CODES={Minus:"-",Equal:"=",BracketLeft:"[",BracketRight:"]",Semicolon:";",Quote:"'",Comma:",",Period:".",Slash:"/",Backslash:"\\",Backquote:"`",Space:"space"};
function ctlKey(e){
  if(e.isComposing||["Meta","Control","Alt","Shift","CapsLock","Fn","OS"].includes(e.key))return null;
  const mods=[e.metaKey&&"cmd",e.ctrlKey&&"ctrl",e.altKey&&"opt",e.shiftKey&&"shift"].filter(Boolean), c=e.code||"";
  if(e.metaKey&&e.ctrlKey&&(c==="KeyQ"||e.key.toLowerCase()==="q"))return null;
  const named=CTL_NAMED[e.key]||(/^F([1-9]|1[0-2])$/.test(e.key)?e.key.toLowerCase():"");
  if(named)return {type:"key",key:named,mods};
  if(e.metaKey||e.ctrlKey){const k=/^Key[A-Z]$/.test(c)?c[3].toLowerCase():/^Digit\d$/.test(c)?c[5]:CTL_CODES[c]||(e.key===" "?"space":e.key.length===1?e.key.toLowerCase():"");
    return k?{type:"key",key:k,mods}:null;}
  return e.key.length===1?{type:"text",text:e.key}:null;   // Shift and Option give their own character
}
// A mouse on the picture: click, double-click, drag, right-click, scroll, the pointer; keys once the picture is clicked
function ctlDesk(wrap,img,L=CTL){
  const pt=(cx,cy)=>{const r=img.getBoundingClientRect(),cl=v=>Math.min(1,Math.max(0,v));return {x:cl((cx-r.left)/(r.width||1)),y:cl((cy-r.top)/(r.height||1))};};
  let down=null;wrap.tabIndex=0;wrap.classList.add("ctl-desk-wrap");
  wrap.addEventListener("mousedown",e=>{if(!L.on||e.button!==0)return;e.preventDefault();wrap.focus();down={x:e.clientX,y:e.clientY,p:pt(e.clientX,e.clientY)};});
  wrap.addEventListener("mousemove",e=>{if(L.on&&!down)ctlMove(pt(e.clientX,e.clientY),L);});
  wrap.addEventListener("mouseup",e=>{if(!L.on||!down||e.button!==0)return;const p=pt(e.clientX,e.clientY),d=down;down=null;
    if(Math.hypot(e.clientX-d.x,e.clientY-d.y)>4)ctlSend({type:"drag",x0:d.p.x,y0:d.p.y,...p},L);
    else ctlSend({type:e.detail>=2?"double":"click",...p},L);});
  wrap.addEventListener("mouseleave",()=>{down=null;});
  wrap.addEventListener("contextmenu",e=>{if(!L.on)return;e.preventDefault();wrap.focus();ctlSend({type:"right",...pt(e.clientX,e.clientY)},L);});
  wrap.addEventListener("wheel",e=>{if(!L.on)return;e.preventDefault();const k=e.deltaMode===1?16:e.deltaMode===2?400:1;
    ctlQueue({type:"scroll",dx:-e.deltaX*k,dy:-e.deltaY*k,...pt(e.clientX,e.clientY)},L);},{passive:false});
  wrap.addEventListener("keydown",e=>{if(!L.on)return;const ev=ctlKey(e);if(!ev)return;e.preventDefault();e.stopPropagation();ctlSend(ev,L);});
}
// Fingers on the picture (another Mac, from the iPhone): tap, double-tap, hold = right-click, two fingers = scroll
function ctlTouch(wrap,img,L){
  const pt=(cx,cy)=>{const r=img.getBoundingClientRect();return {x:(cx-r.left)/(r.width||1),y:(cy-r.top)/(r.height||1)};};
  let t0=null,hold=null,two=null,moved=false,lastTap=0,tapT=null;
  wrap.addEventListener("touchstart",e=>{if(!L.on)return;
    if(e.touches.length===1){const t=e.touches[0];t0={x:t.clientX,y:t.clientY};moved=false;
      hold=setTimeout(()=>{if(!moved&&t0){ctlSend({type:"right",...pt(t0.x,t0.y)},L);t0=null;}},550);}
    else if(e.touches.length===2){clearTimeout(hold);t0=null;const [a,c]=e.touches;two={x:(a.clientX+c.clientX)/2,y:(a.clientY+c.clientY)/2};e.preventDefault();}},{passive:false});
  wrap.addEventListener("touchmove",e=>{if(!L.on)return;
    if(t0&&e.touches.length===1){const t=e.touches[0];if(Math.hypot(t.clientX-t0.x,t.clientY-t0.y)>10){moved=true;clearTimeout(hold);}}
    if(two&&e.touches.length===2){e.preventDefault();const [a,c]=e.touches,mx=(a.clientX+c.clientX)/2,my=(a.clientY+c.clientY)/2;
      ctlQueue({type:"scroll",dx:(mx-two.x)*2.5,dy:(my-two.y)*2.5,...pt(mx,my)},L);two.x=mx;two.y=my;}},{passive:false});
  wrap.addEventListener("touchend",e=>{if(!L.on)return;clearTimeout(hold);
    if(two&&e.touches.length===0){two=null;return;}
    if(!t0||moved){t0=null;return;}
    const p=pt(t0.x,t0.y),now=Date.now();t0=null;e.preventDefault();
    if(now-lastTap<320){clearTimeout(tapT);lastTap=0;ctlSend({type:"double",...p},L);}
    else{lastTap=now;tapT=setTimeout(()=>ctlSend({type:"click",...p},L),260);}},{passive:false});
}
// Show Screen on another Mac of yours (it allowed it there): the tap starts it (Face ID, or Allow on the iPhone),
// then the screen fills the window, live, until End, 10 idle minutes, or Stop on that Mac
async function nodeScreen(n){
  const base=`/api/nodes/${encodeURIComponent(n.id)}`, L=ctlLink(base+"/control");
  try{const j=await ctlBegin(base+"/control/start");L.on=true;L.left=j.left||0;}
  catch(e){if(!e.quiet)toast(e.message);return null;}
  const desk=CTL_DESK(), box=document.createElement("div");
  box.className="ctl-full"+(desk?" ctl-desk":"");
  box.innerHTML=`<div class="ctl-top"><i class="ctl-live"></i><b>${esc(n.name)}</b><span id="ncLeft"></span><button class="pill-btn" id="ncEnd" style="color:var(--red)">End</button></div>
    <div class="ctl-stage"><div class="scr-wrap" id="ncWrap"><img id="ncScr" alt="" draggable="false"></div><div class="scr-msg" id="ncMsg">Connecting…</div></div>
    ${desk?"":`<input id="ncType" class="ctl-type" placeholder="Type on ${esc(n.name)}…" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" enterkeyhint="send">`}
    <div class="ctl-keys">${CTL_KEYS.map(([l],i)=>`<button data-ck="${i}">${l}</button>`).join("")}</div>`;
  document.body.appendChild(box);
  const img=box.querySelector("#ncScr"),wrap=box.querySelector("#ncWrap"),msg=box.querySelector("#ncMsg");
  let url="",open=true;
  const close=async why=>{if(!open)return;open=false;box.remove();if(url)URL.revokeObjectURL(url);
    if(L.on){L.on=false;try{await post(base+"/control/end",{});}catch{}}if(why)toast(why);};
  L.redraw=()=>{if(!L.on)close("Control ended");};L.refresh=()=>{L.kick=true;};L.close=close;
  box.querySelector("#ncEnd").onclick=()=>close("Control ended");
  box.querySelectorAll("[data-ck]").forEach(x=>x.onclick=()=>{const [,k,m]=CTL_KEYS[+x.dataset.ck];ctlSend({type:"key",key:k,mods:m||[]},L);});
  if(desk){ctlDesk(wrap,img,L);setTimeout(()=>wrap.focus(),0);}else ctlTouch(wrap,img,L);
  const t=box.querySelector("#ncType");
  if(t){t.addEventListener("beforeinput",e=>{
      if(e.inputType==="insertText"&&e.data&&!e.isComposing){e.preventDefault();ctlSend({type:"text",text:e.data},L);}
      else if(e.inputType==="deleteContentBackward"){e.preventDefault();ctlSend({type:"key",key:"delete"},L);}
      else if(e.inputType==="insertLineBreak"||e.inputType==="insertParagraph"){e.preventDefault();ctlSend({type:"key",key:"return"},L);}});
    t.addEventListener("compositionend",e=>{if(e.data)ctlSend({type:"text",text:e.data},L);setTimeout(()=>{t.value="";},0);});}
  (async()=>{while(open){
      try{const r=await fetch(base+"/screen?t="+Date.now(),{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
        if(r.ok){const u=URL.createObjectURL(await r.blob());img.src=u;if(url)URL.revokeObjectURL(url);url=u;msg.hidden=true;}
        else{const j=await r.json().catch(()=>({}));if(j.ended){L.on=false;close(j.error||"Control ended");break;}msg.textContent=j.error||"Can't see the screen right now.";msg.hidden=false;}}
      catch{msg.textContent="Offline";msg.hidden=false;}
      const lf=box.querySelector("#ncLeft");if(lf)lf.textContent=L.left?`${Math.ceil(L.left/60)} min left`:"";
      const wait=document.hidden?4000:350;
      for(let w=0;w<wait&&!L.kick&&open;w+=50)await new Promise(r=>setTimeout(r,50));
      L.kick=false;}})();
  return L;
}
function screenSheet(){ nav("#/mac"); }
/* Yolkee's own browser: watch it, tap it, type into it. Only this browser window, never the rest of your Mac. */
let webLoop=0;

/* Start Over on This Mac: one confirmation, Touch ID on the Mac, then Yolkee comes back at the first step of setup */
function startOver(close){
  actionSheet({title:"Start Over on This Mac?",message:`${name()} forgets everything it keeps here: chats, memory, your people and private details, saved passwords, API keys and cards, paired phones and its Chrome sign-ins. The Yolkee folder goes to the Trash. Setup starts again.`,
    actions:[{label:"Start Over",style:"destructive",fn:async()=>{
      try{await post("/api/start/over",{});}catch(e){toast(e.message);return;}
      close?.();const w=document.createElement("div");w.className="so-wait";w.innerHTML=`<div><b>Starting over…</b><small>Yolkee is restarting. Setup opens in a moment.</small></div>`;document.body.appendChild(w);
      await new Promise(r=>setTimeout(r,2500));
      for(let i=0;i<120;i++){try{const r=await fetch("/api/ping",{cache:"no-store"});if(r.ok)break;}catch{}await new Promise(r=>setTimeout(r,1000));}
      try{localStorage.clear();sessionStorage.clear();}catch{}location.replace("/");}},{label:"Cancel",style:"cancel"}]});}
