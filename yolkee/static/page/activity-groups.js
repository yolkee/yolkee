/* ---- Activity: what Yolkee did by itself (with Undo), and what it may do without asking (your switches) ---- */
// the same thing done many times in a day ("Removed a duplicate of …" ×7) is one row with a count and one Undo
function actGroups(items){const out=[],at={};
  for(const x of items){const dup=/^Removed a duplicate of /.test(x.text||""),day=new Date(x.at*1000).toDateString(),k=(dup?"dup":x.text)+"|"+day+"|"+!!x.undone;
    if(at[k]){const g=at[k];g.n++;if(x.can_undo){g.ids.push(x.id);g.can_undo=true;}if(dup)g.text=`Removed ${g.n} duplicate events`;continue;}
    const g={...x,n:1,ids:x.can_undo?[x.id]:[]};at[k]=g;out.push(g);}
  return out;}
async function activitySheet(){let d;try{d=await api("/api/activity");}catch(e){toast(e.message);return;}
  const when=t=>{const x=new Date(t*1000),now=new Date();return x.toDateString()===now.toDateString()?x.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})
    :x.toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"});};
  const body=()=>`<div class="section" style="margin-top:8px">${secH("Without Asking")}<div class="list">
      ${d.trust.map(t=>`<div class="row"><span class="txt"><b style="font-weight:400">${esc(t.label)}</b>${t.sub?`<small>${esc(t.sub)}</small>`:""}</span><label class="switch"><input type="checkbox" data-trust="${esc(t.key)}" ${t.on?"checked":""}><span></span></label></div>`).join("")}
      <div class="row"><span class="g-ic" style="background:#8e8e93">${I('<rect x="5" y="10" width="14" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>')}</span><span class="txt"><b style="font-weight:400">${esc(d.always)}</b></span></div></div></div>
    ${(d.watching||[]).length?`<div class="section">${secH("Watching")}<div class="list">${d.watching.map(w=>`<div class="row"><span class="g-ic" style="background:#30b0c7">${I('<circle cx="12" cy="12" r="3"/><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/>')}</span>
        <span class="txt"><b style="font-weight:400">${esc(w.label)}</b><small>${w.kind==="below"?`Under $${esc(w.value)}`:w.kind==="text"?`Says “${esc(w.value)}”`:"Any change"}</small></span>
        <button class="pill-btn" data-wstop="${esc(w.id)}">Stop</button></div>`).join("")}</div></div>`:""}
    <div class="section">${secH("Done for You")}<div class="list">
      ${d.items.length?actGroups(d.items).slice(0,40).map(x=>`<div class="row"><span class="g-ic" style="background:${x.undone?"#8e8e93":"#34c759"}">${I(x.undone?'<path d="M9 14L4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3"/>':'<path d="M5 12.5l4.5 4.5L19 7"/>')}</span>
        <span class="txt"><b style="font-weight:400">${esc(x.text)}</b><small>${esc(when(x.at))}${x.undone?" · undone":""}</small></span>
        ${x.can_undo?`<button class="pill-btn" data-aundo="${esc(x.ids.join(","))}">Undo</button>`:""}</div>`).join("")
        :`<div class="row"><span class="txt"><small style="font-size:15px">Nothing yet</small></span></div>`}</div></div>`;
  sheet({title:"Activity",left:"Done",body:body(),onOpen:sh=>{const bind=()=>{
    sh.querySelectorAll("[data-trust]").forEach(c=>c.onchange=async()=>{try{d=await post("/api/activity/trust",{key:c.dataset.trust,on:c.checked});}catch(e){toast(e.message);c.checked=!c.checked;}});
    sh.querySelectorAll("[data-wstop]").forEach(b=>b.onclick=async()=>{try{await del("/api/watches/"+b.dataset.wstop);d=await api("/api/activity");
      sh.querySelector(".sheet-body").innerHTML=body();bind();}catch(e){toast(e.message);}});
    sh.querySelectorAll("[data-aundo]").forEach(b=>b.onclick=async()=>{b.disabled=true;try{for(const id of b.dataset.aundo.split(","))await post("/api/activity/undo",{id});toast("✓ Undone",true);d=await api("/api/activity");
      sh.querySelector(".sheet-body").innerHTML=body();bind();}catch(e){toast(e.message);b.disabled=false;}});};bind();}});}
/* ---- Plugins: asks and routines anyone can make (one JSON file, no code). You see what one can do before adding it. ---- */
async function pluginsSheet(){let d;try{d=await api("/api/plugins");}catch(e){toast(e.message);return;}
  const capLine=p=>p.capabilities.map(c=>({web:"Web","your-data":"Your data",notify:"Notifications"}[c]||c)).join(" · ");
  const what=p=>[p.contributes.asks.length?`${p.contributes.asks.length} ask${p.contributes.asks.length>1?"s":""}`:"",
    ...p.contributes.routines.map(r=>`${r.label} · ${r.days.length===7?"every day":r.days.map(x=>x[0].toUpperCase()+x.slice(1)).join(", ")} ${r.time}`)].filter(Boolean).join(" · ");
  const body=()=>`${d.installed.length?`<div class="section" style="margin-top:8px">${secH("Yours")}<div class="list">${d.installed.map(p=>`<div class="row">${ico("plugins")}<span class="txt"><b>${esc(p.name)}</b><small>${esc(what(p))}</small></span>
      <label class="switch"><input type="checkbox" data-pon="${esc(p.id)}" ${p.on?"checked":""}><span></span></label><button class="ny-done" data-prm="${esc(p.id)}" aria-label="Remove">✕</button></div>`).join("")}</div></div>`:""}
    ${d.catalog.length?`<div class="section"${d.installed.length?"":' style="margin-top:8px"'}>${secH("From the Community")}<div class="list">${d.catalog.map(p=>`<button class="row tap" data-pcat="${esc(p.id)}">${ico("plugins")}<span class="txt"><b>${esc(p.name)}</b><small>${esc(p.description)}</small></span><span class="pill-btn">Add</span></button>`).join("")}</div></div>`:""}
    <div class="section"><div class="list"><label class="row tap"><span class="txt"><b style="color:var(--tint);font-weight:400">Add from a File…</b><small>A yolkee-plugin.json someone shared</small></span><input type="file" id="plFile" accept=".json,application/json" hidden></label></div>
      <p class="foot">Plugins can't run code</p></div>`;
  const confirm=async(p,src,sh,redraw)=>actionSheet({title:`Add ${p.name}?`,message:`${p.description}\n\nIt can: ${p.capabilities.map(c=>d.caps[c]).join("; ")}.\n${what(p)}`,
    actions:[{label:"Add",fn:async()=>{try{await post("/api/plugins",src);toast(`✓ ${p.name} added`,true);d=await api("/api/plugins");redraw();plugAsksLoad();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});
  sheet({title:"Plugins",left:"Done",body:body(),onOpen:sh=>{const redraw=()=>{sh.querySelector(".sheet-body").innerHTML=body();bind();};const bind=()=>{
    sh.querySelectorAll("[data-pon]").forEach(c=>c.onchange=async()=>{try{d=await post("/api/plugins/"+c.dataset.pon,{on:c.checked});plugAsksLoad();}catch(e){toast(e.message);c.checked=!c.checked;}});
    sh.querySelectorAll("[data-prm]").forEach(b=>b.onclick=()=>actionSheet({message:"Remove this plugin?",actions:[{label:"Remove",style:"destructive",fn:async()=>{try{d=await post("/api/plugins/"+b.dataset.prm,{remove:true});redraw();plugAsksLoad();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]}));
    sh.querySelectorAll("[data-pcat]").forEach(b=>b.onclick=()=>{const p=d.catalog.find(x=>x.id===b.dataset.pcat);if(p)confirm(p,{id:p.id},sh,redraw);});
    const f=sh.querySelector("#plFile");if(f)f.onchange=async()=>{const file=f.files&&f.files[0];if(!file)return;if(file.size>32000)return toast("That file is too big for a plugin.");
      try{const text=await file.text();const j=await post("/api/plugins",{manifest:text,check:true});confirm(j.plugin,{manifest:text},sh,redraw);}catch(e){toast(e.message);}f.value="";};};bind();}});}
/* ---- Skills: know-how in SKILL.md files (yours in ~/Yolkee/skills, and built in), a switch each; and what it learned on
   sites (an order that went through in your Chrome, usuals.py): read it, or let it go ---- */
async function skillsSheet(){let d,us=[];try{[d,us]=await Promise.all([api("/api/skills"),api("/api/usuals").then(j=>j.usuals||[]).catch(()=>[])]);}catch(e){toast(e.message);return;}
  const row=s=>`<div class="row">${ico("plugins")}<span class="txt"><b>${esc(s.title)}</b><small>${s.source==="yours"?"Yours":"Built In"}</small></span>
      <label class="switch"><input type="checkbox" data-skon="${esc(s.name)}" ${s.on?"checked":""}><span></span></label></div>`;
  const site=u=>`<button class="row tap" data-usite="${esc(u.id)}">${ico("plugins")}<span class="txt"><b>${esc(u.title)}</b><small>${esc(u.site)}</small></span>${CHEV}</button>`;
  const body=()=>`<div class="section" style="margin-top:8px"><div class="list">${d.skills.map(row).join("")}</div>
      <p class="foot">Add your own in ${esc(d.folder)}</p></div>${us.length?`<div class="section">${secH("Sites")}<div class="list">${us.map(site).join("")}</div></div>`:""}`;
  const open=(u,sh)=>sheet({title:u.title,left:"Done",body:`<div class="section" style="margin-top:8px"><div class="list"><div class="row"><span class="txt"><b>${esc(u.what)}</b><small>${esc(u.site)}</small></span></div>
      ${(u.steps||[]).map((s,i)=>`<div class="row"><span class="txt">${i+1}. ${esc(s)}</span></div>`).join("")}</div></div>
      <div class="section"><div class="list"><button class="row" data-usrm style="color:var(--red);justify-content:center">Forget</button></div></div>`,
    onOpen:(s2,close)=>{s2.querySelector("[data-usrm]").onclick=()=>actionSheet({message:`Forget ${u.title}?`,actions:[{label:"Forget",style:"destructive",fn:async()=>{
      try{await del("/api/usuals/"+u.id);us=us.filter(x=>x.id!==u.id);close?.();sh.querySelector(".sheet-body").innerHTML=body();bind(sh);}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});}});
  const bind=sh=>{sh.querySelectorAll("[data-skon]").forEach(c=>c.onchange=async()=>{try{d=await post("/api/skills",{name:c.dataset.skon,on:c.checked});}catch(e){toast(e.message);c.checked=!c.checked;}});
    sh.querySelectorAll("[data-usite]").forEach(b=>b.onclick=()=>{const u=us.find(x=>x.id===b.dataset.usite);if(u)open(u,sh);});};
  sheet({title:"Skills",left:"Done",body:body(),onOpen:bind});}
/* ---- Computers that share files with Yolkee (python -m yolkee.node). Each one decides what it allows; they're listed under Devices ---- */
function nodeFact(n){   // what it is, in a few words: "Shares Documents · Online"
  const sh=n.shares||[], base=x=>String(x).replace(/\/+$/,"").split("/").pop()||x;
  const what=n.can.includes("screen")?"Screen and control":n.can.includes("sandbox")?"Runs a sandbox":n.can.includes("run")?"Files and commands"
    :!n.can.includes("fs.read")?"Nothing shared":sh.length===1?"Shares "+base(sh[0]):sh.length?`Shares ${sh.length} folders`:"Shares files";
  return what+" · "+(n.online?"Online":"Offline");}
const nodeCanShow=n=>!!(n&&n.online&&(n.can||[]).includes("screen"));
function nodeSheet(n,after){   // tap a computer: Show Screen (if it allows it and is on), what it shares, and Remove
  actionSheet({title:n.name,message:(n.shares||[]).join("\n"),actions:[...(nodeCanShow(n)?[{label:"Show Screen",fn:()=>nodeScreen(n)}]:[]),{label:"Remove",style:"destructive",fn:async()=>{try{await del("/api/nodes/"+n.id);after?.();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});}
function nodeInviteSheet(){   // a one-time code (Face ID first if it's on) and the one command to run on that computer
  sheet({title:"Share a Computer",right:"Next",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="ndName" placeholder="Name, like Office PC" maxlength="40"></div></div>`,onOpen:s2=>setTimeout(()=>s2.querySelector("#ndName").focus(),100),
    onRight:async s2=>{const nm=s2.querySelector("#ndName").value.trim()||"Computer";let j;
      try{j=await withFace(f=>post("/api/nodes/invite",{name:nm,...f}));}catch(e){toast(e.message);return false;}
      const cmd=`python -m yolkee.node join ${location.origin} ${j.code} --share ~/Documents`;
      sheet({title:nm,left:"Done",body:`<div class="section" style="margin-top:12px"><div class="list">
          <div class="row"><span class="txt"><b style="font:600 var(--t-title2)/1.2 var(--mono);letter-spacing:.02em">${esc(j.code)}</b><small>Works once, for ${j.minutes} minutes</small></span></div>
          <div class="row"><span class="txt"><small style="font-family:var(--mono);user-select:all;word-break:break-all">${esc(cmd)}</small></span><button class="pill-btn" id="ndCopy">Copy</button></div></div></div>`,
        onOpen:s3=>{s3.querySelector("#ndCopy").onclick=async()=>{try{await navigator.clipboard.writeText(cmd);toast("Copied",true);}catch{toast("Couldn't copy");}};}});}});}
/* ---- People search: one list (people, then groups), each person once, all your contacts, and Yolkee one tap away ---- */
function pplSearch(v,top,q){
  const words=aaNorm(q).trim().split(" ").filter(Boolean);let box=v.querySelector("#pplRes");
  v.classList.toggle("pp-searching",!!words.length);
  if(!words.length){box?.remove();return;}
  if(!box){box=document.createElement("div");box.id="pplRes";box.className="section";if(top)top.after(box);else v.prepend(box);}
  const P=PPL||{people:[],book:[],groups:[]},seen=new Set(),hit=t=>words.every(w=>aaNorm(t).includes(w));
  const ppl=[...P.people,...P.book].filter(p=>{if(seen.has(p.key))return false;seen.add(p.key);
      return hit([p.name,p.handle,REL_L[p.relation]||"",...(p.about||[]),...(p.notes||[]).map(n=>n.text||n)].join(" "));}).slice(0,40);
  const gps=(P.groups||[]).filter(g=>hit(g.name+" "+g.members.map(m=>m.name).join(" ")));
  box.innerHTML=`<div class="list">
    ${gps.map(g=>`<button class="row tap gp-row" data-gp="${esc(g.id)}">${gpAv(g)}<span class="txt"><b>${esc(g.name)}</b><small>${esc(g.members.map(m=>m.name.split(" ")[0]).join(", "))}</small></span>${CHEV}</button>`).join("")}
    ${ppl.map(p=>`<div class="row pp-row"><button class="txt pp-open" data-pp="${esc(p.key)}">${pplAv(p,40)}<span><b>${esc(p.name)}</b>${REL_L[p.relation]?`<small>${esc(REL_L[p.relation])}</small>`:""}</span></button>${iconBtn(`data-ptext="${esc(p.key)}"`,"Text",'<path d="M4 5h16v11H8l-4 4z"/>')}</div>`).join("")}
    <button class="row tap" id="pplAskQ"><span class="g-ic" style="background:var(--tint)">${I(AA_SPARK)}</span><span class="txt"><b style="color:var(--tint)">Ask ${esc(name())}</b><small>${esc(`“${q.trim()}”`)}${ppl.length||gps.length?"":" · nobody here by that name"}</small></span></button></div>`;
  const byK=k=>P.people.find(p=>p.key===k)||P.book.find(p=>p.key===k);
  box.querySelectorAll("[data-pp]").forEach(b=>b.onclick=()=>personSheet(byK(b.dataset.pp)));
  box.querySelectorAll("[data-ptext]").forEach(b=>b.onclick=()=>pplText(byK(b.dataset.ptext)));
  box.querySelectorAll("[data-gp]").forEach(b=>b.onclick=()=>groupSheet(b.dataset.gp,[...P.people,...P.book]));
  box.querySelector("#pplAskQ").onclick=()=>{input.value="";grow();askChat(`About the people in my life: ${q.trim()}`,q.trim());};}
/* ---- Groups: a few people, one Messages group chat. You write, you tap Send; it goes from your iMessage. ---- */
const gpAv=(g,big)=>`<span class="gp-av${big?" big":""}" style="background:linear-gradient(135deg,${frColor(g.name)},${frColor(g.name+"·")})">${esc(g.members.slice(0,2).map(m=>((m.name||"?").trim()[0]||"?").toUpperCase()).join(""))}</span>`;
const gpStart=(g,text)=>{const a=document.createElement("a");   // a new group starts in Messages itself, everyone already in it
  a.href=`sms:/open?addresses=${g.members.map(m=>encodeURIComponent(m.handle)).join(",")}&body=${encodeURIComponent(text||"")}`;a.rel="noopener";document.body.append(a);a.click();a.remove();};
function groupForm(root,all,g,done){   // like Messages: type a name in To:, tap who you mean, they become a chip
  const seen=new Set(),pool=all.filter(p=>p.handle&&!seen.has(p.handle)&&seen.add(p.handle));
  const pick=new Map((g?.members||[]).map(m=>[m.handle,m.name||m.handle]));let q="";
  const match=()=>{if(!q)return [];const w=q.toLowerCase(),dg=w.replace(/\D/g,"");
    return pool.filter(p=>!pick.has(p.handle)&&(p.name.toLowerCase().split(/\s+/).some(x=>x.startsWith(w))||p.name.toLowerCase().includes(w)||(dg.length>2&&String(p.handle).replace(/\D/g,"").includes(dg))))
      .sort((x,y)=>(y.name.toLowerCase().startsWith(w))-(x.name.toLowerCase().startsWith(w))).slice(0,8);};
  root.innerHTML=`<div class="list gp-form"><div class="row"><input class="inp" id="gpName" placeholder="Name (Family, Running Club…)" value="${esc(g?.name||"")}" style="flex:1;border:0;background:none;font:inherit;font-size:17px"></div>
    <div class="row gp-to"><span class="gp-tol">To:</span><span id="gpChips" class="gp-chips"></span><input class="inp" id="gpQ" autocomplete="off" autocapitalize="words"></div>
    <div id="gpList"></div>${done.inline?`<div class="gp-acts"><button class="pill-btn" id="gpCancel">Cancel</button><button class="pill-btn fill" id="gpMake" disabled>Create</button></div>`:""}</div>`;
  const qi=root.querySelector("#gpQ"),L=root.querySelector("#gpList"),C=root.querySelector("#gpChips"),mk=root.querySelector("#gpMake");
  const paint=()=>{C.innerHTML=[...pick].map(([h,n])=>`<span class="gp-chip">${esc(n.split(" ")[0])}<button type="button" data-gx="${esc(h)}" aria-label="Remove ${esc(n)}">×</button></span>`).join("");
    const m=match();L.innerHTML=m.length?m.map(p=>`<button type="button" class="row tap gp-sug" data-gh="${esc(p.handle)}" data-gn="${esc(p.name)}">${pplAv(p,32)}<span class="txt"><b style="font-weight:500">${esc(p.name)}</b><small>${esc(p.handle)}</small></span></button>`).join("")
      :q?`<div class="row"><span class="txt"><small>No one called “${esc(q)}”</small></span></div>`:"";
    qi.placeholder=pick.size?"Add someone":"Type a name";if(mk)mk.disabled=pick.size<2;
    C.querySelectorAll("[data-gx]").forEach(x=>x.onclick=()=>{pick.delete(x.dataset.gx);paint();qi.focus();});
    L.querySelectorAll("[data-gh]").forEach(b=>b.onclick=()=>{pick.set(b.dataset.gh,b.dataset.gn);q="";qi.value="";paint();qi.focus();});};
  paint();qi.oninput=()=>{q=qi.value.trim();paint();};
  qi.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();L.querySelector("[data-gh]")?.click();}
    else if(e.key==="Backspace"&&!qi.value&&pick.size){pick.delete([...pick.keys()].pop());paint();}};
  const save=async()=>{const members=[...pick].map(([handle,name])=>({handle,name}));
    if(members.length<2){toast("Add at least two people");return false;}
    try{const j=g?await post("/api/people/groups/"+g.id,{name:root.querySelector("#gpName").value,members}):await post("/api/people/groups",{name:root.querySelector("#gpName").value,members});
      done(j);return true;}catch(e){toast(e.message);return false;}};
  if(mk)mk.onclick=save;const cc=root.querySelector("#gpCancel");if(cc)cc.onclick=()=>done(null);
  return save;}
function groupNew(all,g){   // Edit Group (and old callers): the same form, in a sheet
  let save=null;
  sheet({title:g?"Edit Group":"New Group",right:g?"Save":"Create",body:`<div class="section" style="margin-top:8px" id="gpSheet"></div>`,
    onOpen:sh=>{save=groupForm(sh.querySelector("#gpSheet"),all,g,j=>{if(!j)return;toast(g?"✓ Saved":`✓ ${j.name} is ready`,true);loadFriends();if(!g)nav("#/group/"+j.id);else if(tab()==="group")loadGroupChat();});},
    onRight:async()=>save?await save():false});}
/* ---- A group is a chat: it lives in Chat with your other chats (made in Messages, everyone in one Messages group).
   Clear All never removes it; swipe left on it, or Leave from inside it. ---- */
S.groups=S.groups||[];
async function loadGroups(){try{S.groups=(await api("/api/people/groups")).groups||[];}catch{}return S.groups;}
const GP_BYE="Hi all, I'm stepping out of this group for now. Talk soon!";
function groupRowHTML(g){return `<div class="swipe" data-gid="${esc(g.id)}"><div class="front"><button class="row tap" data-gopen="${esc(g.id)}" style="min-height:72px">
  <span style="width:44px;height:44px;flex:none;display:grid;place-items:center">${gpAv(g)}</span>
  <span class="txt"><b style="font-weight:600">${esc(g.name)}</b><small style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(g.members.map(m=>m.name.split(" ")[0]).join(", "))}</small></span>
  <span class="val cr-r"><span>${g.last?when(g.last):"Group"}</span></span>
  <span class="trash" aria-label="Delete">${trashSVG()}</span></button></div><button class="del">Delete</button></div>`;}
function bindGroupRows(root){root.querySelectorAll(".swipe[data-gid]").forEach(el=>{const id=el.dataset.gid;
  el.querySelector("[data-gopen]").onclick=()=>nav("#/group/"+id);
  swipeable(el,async()=>{await post("/api/people/groups/"+id,{delete:true});S.groups=S.groups.filter(g=>g.id!==id);route();toast("Group removed");},"This group leaves Yolkee. Its Messages chat stays.");});}
async function loadGroupChat(){
  const el=$("#v-group"),gid=(location.hash.match(/^#\/group\/([\w-]+)/)||[])[1];if(!el||!gid)return;
  let g;try{g=await api("/api/people/groups/"+gid);}catch(e){el.innerHTML=`<div class="large">Group</div>${failHTML(e)}`;failBind(el,()=>loadGroupChat());return;}
  if(tab()!=="group"||!g||!Array.isArray(g.members))return;g.messages=g.messages||[];
  const keep=el.querySelector("#gcT")?.value||"";
  el.innerHTML=`<div class="gpc-top"><button class="gpc-back" aria-label="Back">${I('<path d="M15 5l-7 7 7 7"/>')}</button>${gpAv(g)}
      <div class="gpc-t"><b>${esc(g.name)}</b><small>${esc(g.members.map(m=>m.name.split(" ")[0]).join(", "))}</small></div>
      <button class="gpc-more" aria-label="Group options">${I('<circle cx="6" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="18" cy="12" r="1.3"/>')}</button></div>
    <div class="gp-msgs gpc-msgs">${g.messages.length?g.messages.slice(-40).map(m=>`<div class="gp-m ${m.from==="me"?"me":""}">${m.from==="me"?"":`<small>${esc(m.from)}</small>`}${esc(m.text)}</div>`).join("")
      :`<div class="gpc-empty">${gpAv(g,true)}<b>${esc(g.name)}</b><small>Say hi to start</small></div>`}</div>
    <div class="gpc-foot"><button class="pill-btn" id="gcAsk">${I(AA_SPARK)}Ask Yolkee</button></div>
    <div class="gp-cmp gpc-cmp"><textarea id="gcT" rows="1" placeholder="Message ${esc(g.name)}"></textarea>
      <button class="roundbtn send" id="gcSend" aria-label="Send"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5.5 11.5L12 5l6.5 6.5"/></svg></button></div>`;
  const all=PPL?[...PPL.people,...PPL.book]:[],ta=el.querySelector("#gcT");ta.value=keep;
  ta.oninput=()=>{ta.style.height="auto";ta.style.height=Math.min(120,ta.scrollHeight)+"px";};
  el.querySelector(".gpc-back").onclick=()=>nav("#/chats");
  el.querySelector(".gpc-more").onclick=()=>actionSheet({title:g.name,actions:[{label:"Edit Group",fn:()=>groupNew(all,g)},{label:"Leave Group",style:"destructive",fn:()=>groupLeave(g)},{label:"Cancel",style:"cancel"}]});
  el.querySelector("#gcAsk").onclick=()=>askChat(`Help me with my group "${g.name}" (${g.members.map(m=>m.name).join(", ")}). Ask me what we're planning, then help: find a time, a place, or write one message to everyone. Send nothing until I say so.`,g.name);
  el.querySelector("#gcSend").onclick=async()=>{const t=ta.value.trim();if(!t)return;
    try{await post(`/api/people/groups/${g.id}/send`,{text:t});ta.value="";toast("✓ Sent",true);setTimeout(()=>tab()==="group"&&loadGroupChat(),1500);}
    catch(e){if(e.status===409||/start/i.test(e.message||"")){gpStart(g,t);ta.value="";}else toast(e.message);}};
  const box=el.querySelector(".gpc-msgs");box.scrollTop=box.scrollHeight;
  clearTimeout(loadGroupChat.t);loadGroupChat.t=setTimeout(()=>{if(tab()==="group"&&!document.hidden&&document.activeElement!==ta)loadGroupChat();},10000);}
function groupLeave(g){   // you're done with it (no more running, say): out of your chats, with or without a goodbye
  const gone=()=>{S.groups=S.groups.filter(x=>x.id!==g.id);toast(`You left ${g.name} in Yolkee. To stop its texts, open it in Messages and tap Leave This Conversation.`,true);nav("#/chats");};
  actionSheet({title:`Leave ${g.name}?`,message:`“Leave and Say Bye” sends: ${GP_BYE}`,actions:[
    {label:"Leave and Say Bye",fn:async()=>{try{await post(`/api/people/groups/${g.id}/send`,{text:GP_BYE,leave:true});gone();}
      catch(e){if(e.status===409){await post("/api/people/groups/"+g.id,{delete:true}).catch(()=>{});gone();}else toast(e.message);}}},
    {label:"Leave Quietly",style:"destructive",fn:async()=>{try{await post("/api/people/groups/"+g.id,{delete:true});gone();}catch(e){toast(e.message);}}},
    {label:"Cancel",style:"cancel"}]});}
async function groupSheet(gid,all){let g;try{g=await api("/api/people/groups/"+gid);}catch(e){toast(e.message);return;}
  if(!g||!Array.isArray(g.members))return;g.messages=g.messages||[];
  const first=g.members.map(m=>m.name.split(" ")[0]).join(", ");
  sheet({title:g.name,left:"Done",body:`<div style="text-align:center;padding:4px 0 10px">${gpAv(g,true)}<p style="margin:8px 16px 0;color:var(--label2);font-size:14px">${esc(first)}</p></div>
    ${g.messages.length?`<div class="section"><div class="list gp-msgs">${g.messages.slice(-12).map(m=>`<div class="gp-m ${m.from==="me"?"me":""}">${m.from==="me"?"":`<small>${esc(m.from)}</small>`}${esc(m.text)}</div>`).join("")}</div></div>`:""}
    <div class="section"><div class="gp-cmp"><textarea id="gpT" rows="1" placeholder="Message ${esc(g.name)}"></textarea>
      <button class="roundbtn send" id="gpSend" aria-label="Send"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5.5 11.5L12 5l6.5 6.5"/></svg></button></div>
      ${g.chat?"":`<p class="foot">The first message opens Messages with everyone in it. After that, Yolkee can text the group too.</p>`}</div>
    <div class="section"><div class="list">
      <button class="row tap" id="gpAsk"><span class="g-ic" style="background:var(--tint)">${I(AA_SPARK)}</span><span class="txt"><b style="color:var(--tint)">Ask Yolkee</b><small>Plan with everyone</small></span></button>
      <button class="row tap" id="gpEdit"><span class="txt"><b style="font-weight:400">Edit Group</b></span>${CHEV}</button>
      <button class="row tap" id="gpDel"><span class="txt"><b style="font-weight:400;color:var(--red)">Delete Group</b></span></button></div></div>`,
    onOpen:(sh,close)=>{
      const ta=sh.querySelector("#gpT");ta.oninput=()=>{ta.style.height="auto";ta.style.height=Math.min(120,ta.scrollHeight)+"px";};
      sh.querySelector("#gpSend").onclick=async()=>{const t=sh.querySelector("#gpT").value.trim();if(!t)return;
        try{await post(`/api/people/groups/${g.id}/send`,{text:t});toast("✓ Sent",true);close();}
        catch(e){if(e.status===409||/start/i.test(e.message||"")){gpStart(g,t);close();}else toast(e.message);}};
      sh.querySelector("#gpAsk").onclick=()=>{close();askChat(`Help me with my group "${g.name}" (${g.members.map(m=>m.name).join(", ")}). Ask me what we're planning, then help: find a time, a place, or write one message to everyone. Send nothing until I say so.`,g.name);};
      sh.querySelector("#gpEdit").onclick=()=>{close();groupNew(all||[],g);};
      sh.querySelector("#gpDel").onclick=()=>actionSheet({message:`Delete ${g.name}? The Messages chat stays.`,actions:[{label:"Delete Group",style:"destructive",fn:async()=>{
        try{await post("/api/people/groups/"+g.id,{delete:true});close();loadFriends();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});}});}
const pplAv=(p,sz)=>`<span class="pp-avw">${pAv(p,sz)}${p.yolkee?`<i class="pp-ykb" title="Uses Yolkee" aria-label="Uses Yolkee" style="font-size:${Math.round(sz*.3)}px">🥚</i>`:""}</span>`;
// Things your Yolkee and theirs do together. Grey until they're on Yolkee and your Yolkees are connected.
const PP_TOGETHER=[["time","Find a Time","#ff9f0a",MEET_I],["place","Pick a Place","#34c759",'<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>'],
  ["gift","Gift Hints","#ff375f",'<rect x="3" y="8" width="18" height="13" rx="2"/><path d="M3 12h18M12 8v13M12 8c-2-4-6-4-6-1.5S9 8 12 8zm0 0c2-4 6-4 6-1.5S15 8 12 8z"/>'],
  ["common","In Common","#5e5ce6",'<circle cx="9" cy="12" r="5"/><circle cx="15" cy="12" r="5"/>']];
function together(p,k){const first=p.name.split(" ")[0];
  if(!p.linked){   // not yet: invite them, or connect if they already use Yolkee
    if(p.yolkee)return actionSheet({title:`Connect with ${first}`,message:`${first} uses Yolkee. Connect your agents to do this together.`,actions:[
      {label:"Connect",fn:async()=>{try{const j=await post("/api/friends/connect",{to:p.handle});toast(j.message,true);}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});
    return actionSheet({title:`${first} isn't on Yolkee yet`,message:"Invite them, and your agents can plan things together.",actions:[
      {label:`Invite ${first}`,fn:()=>inviteSheet(p)},{label:"Cancel",style:"cancel"}]});}
  const f={handle:p.linked,name:p.name};
  if(k==="time")return planSheet(f);
  if(k==="place")return actionSheet({title:`Pick a place with ${first}`,actions:["Coffee","Lunch","Dinner","Drinks"].map(x=>({label:x,fn:async()=>{
      try{const j=await post("/api/friends/together",{handle:p.linked,what:"taste",about:x});toast(j.message,true);}catch(e){toast(e.message);}}})).concat([{label:"Cancel",style:"cancel"}])});
  if(k==="gift")return (async()=>{try{const j=await post("/api/friends/together",{handle:p.linked,what:"gift"});toast(j.message,true);}catch(e){toast(e.message);}})();
  if(k==="common"){const fr=(FRD?.friends||[]).find(x=>x.handle===p.linked)||{};
    return actionSheet({title:`You and ${first}`,message:(fr.common||[]).length?`You both like ${fr.common.join(", ")}.`:"Nothing in common yet. Add your interests and theirs show up here too.",
      actions:[...((fr.common||[]).length?[{label:`Plan Something`,fn:()=>askChat(`${first} and I both like ${fr.common.join(", ")}. Give me 3 fun ideas for us to do together soon, near me.`,`Ideas with ${first}`)}]:[]),
        {label:"Your Interests",fn:()=>interestsSheet(FRD?.my_interests||[])},{label:"Cancel",style:"cancel"}]});}}
const pplMeter=p=>p.close?`<span class="pp-meter" title="How close, from your texts" aria-label="Closeness ${p.close} of 3">${[1,2,3].map(i=>`<i class="${i<=p.close?"on":""}"></i>`).join("")}</span>`:"";
async function inviteAny(){   // the invite, already written: you pick who in Messages (or the iPhone's share sheet)
  let j;try{j=await post("/api/people/invite",{});}catch(e){toast(e.message);return;}
  if(navigator.share&&IS_PHONE){const f=await inviteImage().catch(()=>null);   // Yolkee's own picture on top of the share sheet, and in their Messages
    const d=f&&navigator.canShare?.({files:[f],text:j.text})?{files:[f],text:j.text}:{text:j.text};
    try{await navigator.share(d);}catch{}return;}
  const a=document.createElement("a");a.href="sms:&body="+encodeURIComponent(j.text);a.rel="noopener";document.body.append(a);a.click();a.remove();}
async function inviteImage(){   // a square card: your Yolkee (in its color) on a soft background
  const im=await mascotImg(S.st?.agent?.color||"yellow");if(!im)return null;
  const c=document.createElement("canvas");c.width=c.height=900;const g=c.getContext("2d");
  g.fillStyle="#f4f6fb";g.fillRect(0,0,900,900);g.drawImage(im,210,120,480,480);
  g.fillStyle="#1d1d1f";g.textAlign="center";g.font="700 64px -apple-system, system-ui, sans-serif";g.fillText("Join me on Yolkee",450,700);
  g.fillStyle="#6e6e73";g.font="400 36px -apple-system, system-ui, sans-serif";g.fillText("Your own agent, on your own Mac",450,765);
  const b=await new Promise(r=>c.toBlob(r,"image/png"));return b?new File([b],"Yolkee.png",{type:"image/png"}):null;}
async function inviteSheet(p){if(!p)return;   // you see the exact text (and can change it); it goes from your iMessage only when you tap Send
  let j;try{j=await post("/api/people/invite",{key:p.key});}catch(e){toast(e.message);return;}
  sheet({title:`Invite ${p.name.split(" ")[0]}`,right:"Send",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:12px 16px">
      <textarea class="inp" id="ivT" rows="4" style="width:100%;border:0;background:none;padding:0;resize:none;font:inherit">${esc(j.text)}</textarea></div>
      </div>`,
    onRight:async sh=>{try{await post("/api/people/invite",{key:p.key,send:true,text:sh.querySelector("#ivT").value});toast("Invite sent",true);}catch(e){toast(e.message);return false;}}});}
function personSheet(p){if(!p)return;
  const chips=(a,attr)=>`<div class="hs-chips fr-tags" style="margin:10px 16px 0">${a.map(x=>`<button class="chip" ${attr}="${esc(x)}">${esc(x)}</button>`).join("")}</div>`;
  const known=(p.about||[]).length||(p.likes||[]).length;
  sheet({title:"",left:"Done",body:`<div class="pg" style="text-align:center;padding-top:6px">${pplAv(p,84)}<h1 style="margin:10px 0 2px">${esc(p.name)}</h1>
      ${REL_L[p.relation]||p.close?`<small style="color:var(--label2);display:inline-flex;align-items:center;gap:8px">${p.close?pplMeter(p):""}${esc(REL_L[p.relation]||"")}</small>`:""}
      <div class="nb-acts pp-top" style="margin-top:16px"><button class="nb-act" id="psText"><span class="nb-ai" style="background:#34c759">${I('<path d="M4 5h16v11H8l-4 4z"/>')}</span><span><b>Text</b></span></button>
        <a class="nb-act" id="psCall" href="${esc(telOf(p.handle))}"><span class="nb-ai" style="background:#0a84ff">${I(CALL_I)}</span><span><b>Call</b></span></a>
        <button class="nb-act" id="psMeet"><span class="nb-ai" style="background:#ff9f0a">${I(MEET_I)}</span><span><b>Meet Up</b></span></button></div></div>
    <div class="section">${secH("With Their Agent")}<div class="nb-acts pp-tg ${p.linked?"":"off"}">
      ${PP_TOGETHER.map(([k,t,c,ic])=>`<button class="nb-act" data-tg="${k}"><span class="nb-ai" style="background:${c}">${I(ic)}</span><span><b>${t}</b></span></button>`).join("")}</div></div>
    ${(p.phones||[]).length||(p.emails||[]).length?`<div class="section">${secH("Contact")}<div class="list">
      ${(p.phones||[]).map(n=>`<div class="row pp-way"><span class="txt"><b>${esc(fmtPhone(n))}</b></span>${iconBtn(`data-pnum="${esc(n)}"`,"Text",'<path d="M4 5h16v11H8l-4 4z"/>')}${iconBtn(`href="${esc(telOf(n))}"`,"Call",CALL_I,"a")}</div>`).join("")}
      ${(p.emails||[]).map(e=>`<div class="row pp-way"><span class="txt"><b>${esc(e)}</b></span>${iconBtn(`href="mailto:${esc(e)}"`,"Email",'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>',"a")}</div>`).join("")}
    </div></div>`:""}
    ${known?`${(p.about||[]).length?`<div class="section">${secH("Going On")}<div class="list">${p.about.map(x=>`<div class="row" style="cursor:default"><span class="txt"><b style="font-weight:400">${esc(x)}</b></span></div>`).join("")}</div></div>`:""}
      ${(p.likes||[]).length?`<div class="section">${secH("Likes")}${chips(p.likes,"data-pl")}</div>`:""}
      <div class="section">${secH("Gift Ideas")}${chips(p.gifts&&p.gifts.length?p.gifts:["Find a gift"],"data-pg")}</div>`
      :`<div class="section"><div class="list"><button class="row tap" id="psCatch"><span class="g-ic" style="background:var(--tint)">${I(AA_SPARK)}</span><span class="txt"><b style="color:var(--tint)">${p.catching?"Reading your texts…":"Catch Me Up"}</b></span></button></div></div>`}
    <div class="section"><div class="list"><div class="row"><span class="txt"><b>Keep at Top</b></span><label class="switch"><input type="checkbox" id="psPin" ${p.pinned?"checked":""}><span></span></label></div>
      <button class="row tap" id="psBday"><span class="txt"><b>Birthday</b></span><span class="val">${p.birthday?esc(bdayDate(p.birthday)):"Add"}</span>${CHEV}</button>
      ${p.birthday?`<button class="row tap" id="psRemind"><span class="txt"><b>Remind Me</b></span><span class="val">${esc(BD_REMIND[PPL?.remind??7]||"1 Week Before")}</span>${CHEV}</button>`:""}
      ${p.yolkee?"":`<button class="row tap" id="psInvite"><span class="txt"><b>Invite to Yolkee</b></span>${CHEV}</button>`}</div></div>
    <div class="section">${secH("Your Notes")}<div class="list">${(p.notes||[]).map(n=>`<div class="row" style="cursor:default"><span class="txt"><b style="font-weight:400">${esc(n.text)}</b></span></div>`).join("")}
      <div class="row"><input class="inp" id="psNote" placeholder="Add a note" style="border:0;background:none;padding:0" enterkeyhint="done"></div></div></div>
    <button class="rm-go" id="psHide" style="margin-top:18px">Not someone close</button>`,
    onOpen:(el,close)=>{const K="/api/people/"+encodeURIComponent(p.key);
      el.querySelector("#psText").onclick=()=>{close();pplText(p);};
      el.querySelectorAll("[data-tg]").forEach(b=>b.onclick=()=>{close();setTimeout(()=>together(p,b.dataset.tg),280);});
      el.querySelectorAll("[data-pnum]").forEach(b=>b.onclick=()=>{close();pplText({...p,handle:b.dataset.pnum});});
      el.querySelector("#psMeet").onclick=()=>{close();askChat(`Help me find a time to meet up with ${p.name}${(p.likes||[]).length?` (they like ${p.likes.slice(0,3).join(", ")})`:""}: look at my calendar, suggest 2–3 times and a place that fits us, and draft a text I can send. Send nothing without my OK.`,`Meet ${p.name}`);};
      const cu=el.querySelector("#psCatch");if(cu)cu.onclick=async()=>{if(cu.disabled)return;cu.disabled=true;cu.querySelector("b").textContent="Reading your texts…";
        try{await post(K+"/catchup",{});const P2=await api("/api/people");PPL=P2;close();setTimeout(()=>personSheet((P2.people||[]).find(x=>x.key===p.key)||p),280);}
        catch(e){cu.disabled=false;cu.querySelector("b").textContent="Catch Me Up";toast(e.message);}};
      el.querySelectorAll("[data-pg]").forEach(b=>b.onclick=()=>{close();b.dataset.pg==="Find a gift"?pplGift(p):shopGuide(`${b.dataset.pg} as a gift for ${p.name}`);});
      el.querySelectorAll("[data-pl]").forEach(b=>b.onclick=()=>{close();askChat(`${p.name} likes ${b.dataset.pl}. Give me 3 ideas for something we could do together or a small gift around that.`,`${p.name}: ${b.dataset.pl}`);});
      el.querySelector("#psPin").onchange=async e=>{try{await post(K,{pinned:e.target.checked});loadFriends();}catch(er){toast(er.message);e.target.checked=!e.target.checked;}};
      const iv=el.querySelector("#psInvite");if(iv)iv.onclick=()=>{close();setTimeout(()=>inviteSheet(p),280);};
      {const pr=el.querySelector("#psRemind");if(pr)pr.onclick=()=>actionSheet({title:"Remind me of birthdays",actions:[...Object.entries(BD_REMIND).map(([k,l])=>({label:l,fn:async()=>{
        try{await post("/api/people/remind",{days:+k});if(PPL)PPL.remind=+k;pr.querySelector(".val").textContent=l;loadFriends();}catch(e){toast(e.message);}}})),{label:"Cancel",style:"cancel"}]});}
      el.querySelector("#psBday").onclick=()=>bdaySheet(p.name,p.birthday,v=>post(K,{birthday:v}).then(()=>{close();loadFriends();if(v){p.birthday=v;setTimeout(()=>personSheet(p),400);}}).catch(e=>toast(e.message)));
      const n=el.querySelector("#psNote");n.onkeydown=async e=>{if(e.key!=="Enter"||!n.value.trim())return;e.preventDefault();
        try{await post(K,{note:n.value.trim()});toast("Noted",true);close();loadFriends();}catch(er){toast(er.message);}};
      el.querySelector("#psHide").onclick=async()=>{try{await post(K,{hidden:true});close();toast(`${p.name} is hidden`,true);loadFriends();}catch(e){toast(e.message);}};}});}
function ykFriends(el,d){   // friends who also use Yolkee: meet up, posts, interests (over signed iMessage)
  if(!d||!d.on){el.innerHTML=`<div class="section">${secH("Friends on Yolkee")}<div class="list"><button class="row tap" id="frOn"><span class="g-ic" style="background:#ff9f0a">${I(FR_I)}</span>
      <span class="txt"><b>Connect with friends' Yolkees</b></span>${CHEV}</button></div></div>`;
    $("#frOn").onclick=async()=>{try{await post("/api/switch",{name:"friends",on:true});loadFriends();}catch(e){toast(e.message);}};return;}
  const F=d.friends, common=F.filter(f=>f.common.length);
  const postRow=p=>{const [kl,kc,ki]=POST_K[p.kind]||POST_K.note;
    const meta=[p.mine?"You":p.name,kl,p.price,p.when?hDate(p.when.slice(0,10)):"",frAgo(p.ts)].filter(Boolean).join(" · ");
    const right=!p.open?`<span class="val">Done</span>`:p.mine?`<span class="val">${(p.replies||[]).length?`${p.replies.length} interested`:""}</span>`
      :p.replied?`<span class="val">Replied</span>`:`<span class="pill-btn" data-pint="${p.pid}">Interested</span>`;
    return edRow(`post|${p.pid}|${esc(p.title)}`,`<button class="row tap fr-post ${p.open?"":"closed"}" data-post="${p.pid}"><span class="fr-k" style="background:${kc}">${I(ki)}</span><span class="txt"><b>${esc(p.title)}</b><small>${esc(meta)}</small></span>${right}${CHEV}</button>`);};
  el.innerHTML=`<div class="section">${secH("Friends on Yolkee")}</div>
    <div class="fr-people">${F.map(f=>`<button class="fr-p" data-fr="${esc(f.handle)}">${frAv(f.name)}<span>${esc(f.name.split(" ")[0])}</span></button>`).join("")}
      <button class="fr-p" id="frAdd"><span class="fr-av add">${I('<path d="M12 5v14M5 12h14"/>')}</span><span>Add</span></button></div>
    <div class="nb-acts"><button class="nb-act" id="frMeet"><span class="nb-ai" style="background:#ff9f0a">${I(MEET_I)}</span><span><b>Meet Up</b><small>Find a time</small></span></button>
      <button class="nb-act" id="frPost"><span class="nb-ai" style="background:#34c759">${I(POST_I)}</span><span><b>Post</b><small>Give away, sell, ask, plan</small></span></button></div>
    <div class="section">${secH("From friends",d.board.length?"posts":"")}<div class="list ed-list" data-edl="posts">${d.board.map(postRow).join("")
      ||`<div class="row" style="cursor:default"><span class="txt"><small style="font-size:15px">${F.length?"No posts yet":"Add a friend to get started."}</small></span></div>`}</div></div>
    ${F.length?`<div class="section">${secH("In common")}<div class="list">
      ${common.map(f=>`<button class="row tap" data-fr="${esc(f.handle)}">${frAv(f.name,32)}<span class="txt"><b>${esc(f.name)}</b><small>${esc(f.common.join(", "))}</small></span><span class="pill-btn" data-plan="${esc(f.handle)}">Plan</span></button>`).join("")}
      <button class="row tap" id="frInt"><span class="txt"><b>Your Interests</b><small>${esc(d.my_interests.join(", ")||"Add a few, like climbing or sushi")}</small></span>${CHEV}</button></div>
      </div>`:""}
    <div class="section"></div><div style="height:24px"></div>`;
  const byH=h=>F.find(f=>f.handle===h);
  $("#frAdd").onclick=()=>sheet({title:"Add a Friend",right:"Send",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px"><input class="inp" id="frTo" placeholder="Name from Contacts, phone or email" autocomplete="off"></div>
      <p class="foot">They get a text to connect.</p></div>`,
    onOpen:sh=>setTimeout(()=>sh.querySelector("#frTo").focus(),150),
    onRight:async sh=>{const v=sh.querySelector("#frTo").value.trim();if(!v){toast("Who should we ask?");return false;}try{const j=await post("/api/friends/connect",{to:v});toast(j.message,true);}catch(e){toast(e.message);return false;}}});
  $("#frMeet").onclick=()=>{if(!F.length)return toast("Add a friend first");if(F.length===1)return planSheet(F[0]);
    actionSheet({title:"Meet up with",actions:[...F.map(f=>({label:f.name,fn:()=>planSheet(f)})),{label:"Cancel",style:"cancel"}]});};
  $("#frPost").onclick=()=>{if(!F.length)return toast("Add a friend first");postSheet(d);};
  const fi=$("#frInt");if(fi)fi.onclick=()=>interestsSheet(d.my_interests);
  el.querySelectorAll("[data-fr]").forEach(b=>b.onclick=()=>friendSheet(byH(b.dataset.fr),d.perms));
  el.querySelectorAll("[data-plan]").forEach(b=>b.onclick=e=>{e.stopPropagation();planSheet(byH(b.dataset.plan));});
  el.querySelectorAll("[data-pint]").forEach(b=>b.onclick=async e=>{e.stopPropagation();b.textContent="Sending…";
    try{await post(`/api/friends/post/${b.dataset.pint}/reply`,{text:"I'm interested!"});toast("Told them you're interested",true);loadFriends();}catch(er){toast(er.message);b.textContent="Interested";}});
  el.querySelectorAll("[data-post]").forEach(b=>b.onclick=()=>postDetail(d.board.find(p=>p.pid===b.dataset.post)));
}
function postSheet(d){
  let kind="offer";const n=d.friends.filter(f=>f.perms.board).length;
  const K=[["offer","Give Away"],["sell","Sell"],["want","Ask"],["plan","Plan"]];
  sheet({title:"New Post",right:"Post",body:`<div class="section" style="margin-top:12px"><div class="seg" style="margin:0 16px">${K.map(([k,l])=>`<button data-k="${k}" class="${k===kind?"on":""}">${l}</button>`).join("")}</div></div>
      <div class="section"><div class="list" style="padding:0 16px"><input class="inp" id="poT" placeholder="What is it? e.g. IKEA desk" maxlength="90" autocomplete="off">
        <input class="inp" id="poP" placeholder="Price, e.g. $40" maxlength="20" hidden><input class="inp" id="poW" type="date" hidden>
        <textarea class="inp" id="poN" rows="3" placeholder="Details (optional)" maxlength="280"></textarea></div>
      <p class="foot" id="poF">${n?`Sends a text to ${n} friend${n>1?"s":""} who can see your posts.`:`Turn on “See what you post” for a friend first.`}</p></div>`,
    onOpen:el=>{const upd=()=>{el.querySelector("#poP").hidden=kind!=="sell";el.querySelector("#poW").hidden=kind!=="plan";
        el.querySelector("#poT").placeholder={offer:"What is it? e.g. IKEA desk",sell:"What are you selling?",want:"What are you looking for?",plan:"What's the plan? e.g. Hike Saturday"}[kind];};
      el.querySelectorAll("[data-k]").forEach(b=>b.onclick=()=>{kind=b.dataset.k;el.querySelectorAll("[data-k]").forEach(x=>x.classList.toggle("on",x===b));upd();});
      setTimeout(()=>el.querySelector("#poT").focus(),150);},
    onRight:async el=>{const t=el.querySelector("#poT").value.trim();if(!t){toast("What's it about?");return false;}
      if(!n){toast("Choose who can see your posts first",false,{label:"Choose",fn:()=>friendSheet(d.friends[0],d.perms)});return false;}
      try{const j=await post("/api/friends/post",{kind,title:t,note:el.querySelector("#poN").value,price:kind==="sell"?el.querySelector("#poP").value:"",when:kind==="plan"?el.querySelector("#poW").value:""});
        toast(j.message,true);loadFriends();}catch(e){toast(e.message);return false;}}});
}
function postDetail(p){
  if(!p)return;const [kl,kc,ki]=POST_K[p.kind]||POST_K.note;
  const reps=(p.replies||[]);
  sheet({title:"",left:"Done",body:`<div class="pg"><div class="fr-hero"><span class="fr-k big" style="background:${kc}">${I(ki)}</span><div><div class="pg-eye" style="color:${kc}">${esc(kl)}${p.price?` · ${esc(p.price)}`:""}${p.when?` · ${esc(hDate(p.when.slice(0,10)))}`:""}</div>
      <h1 class="pg-title" style="margin:2px 0 0">${esc(p.title)}</h1><div style="color:var(--label2);font-size:14px;margin-top:2px">${esc(p.mine?"You":p.name)} · ${frAgo(p.ts)} ago${p.open?"":" · Done"}</div></div></div>
      ${p.note?`<div class="section"><div class="list"><div class="row" style="cursor:default"><span class="txt"><span style="font-size:16px;white-space:pre-wrap">${esc(p.note)}</span></span></div></div></div>`:""}
      ${p.mine?`<div class="section">${secH(reps.length?`Interested (${reps.length})`:"Interested")}<div class="list">${reps.map(r=>`<div class="row" style="cursor:default">${frAv(r.name,32)}<span class="txt"><b>${esc(r.name)}</b><small>${esc(r.text)}</small></span><a class="pill-btn" href="sms:${encodeURIComponent(r.handle)}">Message</a></div>`).join("")
          ||`<div class="row" style="cursor:default"><span class="txt"><small style="font-size:15px">No one yet.</small></span></div>`}</div></div>
        ${p.open?`<button class="hs-go" id="pdDone" style="margin:8px 16px 0;width:calc(100% - 32px)">Mark as Done</button>`:""}`
      :`${p.open&&!p.replied?`<div class="section"><div class="list" style="padding:0 16px"><input class="inp" id="pdR" placeholder="Say something (optional)" maxlength="200"></div></div><button class="hs-go" id="pdGo" style="margin:8px 16px 0;width:calc(100% - 32px)">I'm Interested</button>`
          :p.replied?`<p class="foot" style="text-align:center">You said: “${esc(p.replied)}”</p>`:""}
        <div class="section"><div class="list"><a class="row tap" href="sms:${encodeURIComponent(p.from)}"><span class="txt"><b style="color:var(--tint)">Message ${esc(p.name)}</b></span></a></div></div>`}</div>`,
    onOpen:(el,close)=>{const dn=el.querySelector("#pdDone");if(dn)dn.onclick=async()=>{try{await post(`/api/friends/post/${p.pid}/close`,{});toast("Marked as done. Friends see it too.",true);close();loadFriends();}catch(e){toast(e.message);}};
      const go=el.querySelector("#pdGo");if(go)go.onclick=async()=>{go.disabled=true;try{await post(`/api/friends/post/${p.pid}/reply`,{text:el.querySelector("#pdR").value.trim()||"I'm interested!"});toast(`Sent to ${p.name}`,true);close();loadFriends();}catch(e){toast(e.message);go.disabled=false;}};}});
}
function interestsSheet(cur){
  let tags=[...(cur||[])];const SUG=["Coffee","Hiking","Climbing","Running","Cooking","Sushi","Board games","Jazz","Concerts","Photography","Reading","Tennis","Yoga","Travel","Startups","AI"];
  sheet({title:"Your Interests",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="br-add" style="margin:0 16px"><input class="inp" id="inT" placeholder="Add one, e.g. pottery" maxlength="40"><button class="pill-btn" id="inAdd">Add</button></div>
      <div class="hs-chips fr-tags" id="inTags" style="margin:12px 16px 0"></div></div>
      <div class="section">${secH("Ideas")}<div class="hs-chips fr-tags" id="inSug" style="margin:0 16px"></div></div>`,
    onOpen:el=>{const draw=()=>{el.querySelector("#inTags").innerHTML=tags.map((t,i)=>`<button class="chip fill" data-tg="${i}">${esc(t)} ×</button>`).join("")||`<small style="color:var(--label2)">None yet</small>`;
        el.querySelector("#inSug").innerHTML=SUG.filter(x=>!tags.some(t=>t.toLowerCase()===x.toLowerCase())).map(x=>`<button class="chip" data-add="${esc(x)}">${esc(x)}</button>`).join("");
        el.querySelectorAll("#inTags [data-tg]").forEach(b=>b.onclick=e=>{e.stopPropagation();tags.splice(+b.dataset.tg,1);draw();});
        el.querySelectorAll("[data-add]").forEach(b=>b.onclick=()=>{tags.push(b.dataset.add);draw();});};
      const add=()=>{const i=el.querySelector("#inT"),v=i.value.trim();if(!v){i.focus();return toast("Type an interest first");}if(!tags.some(t=>t.toLowerCase()===v.toLowerCase()))tags.push(v);i.value="";draw();};
      el.querySelector("#inAdd").onclick=add;el.querySelector("#inT").onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();add();}};draw();},
    onRight:async()=>{try{await post("/api/friends/interests",{tags});toast("Saved",true);loadFriends();}catch(e){toast(e.message);return false;}}});
}
function planSheet(f){
  if(!f)return;let what="Coffee",when="this_week";
  sheet({title:`Meet Up with ${f.name.split(" ")[0]}`,right:"Ask",body:`<div class="section" style="margin-top:12px">${secH("What")}<div class="seg" style="margin:0 16px">${["Coffee","Lunch","Dinner","Plans"].map(x=>`<button data-w="${x}" class="${x===what?"on":""}">${x==="Plans"?"Other":x}</button>`).join("")}</div></div>
    <div class="section">${secH("When")}<div class="seg" style="margin:0 16px"><button data-n="this_week" class="on">This Week</button><button data-n="next_week">Next Week</button></div>
    </div>`,
    onOpen:el=>{el.querySelectorAll("[data-w]").forEach(b=>b.onclick=()=>{what=b.dataset.w;el.querySelectorAll("[data-w]").forEach(x=>x.classList.toggle("on",x===b));});
      el.querySelectorAll("[data-n]").forEach(b=>b.onclick=()=>{when=b.dataset.n;el.querySelectorAll("[data-n]").forEach(x=>x.classList.toggle("on",x===b));});},
    onRight:async()=>{try{const j=await post("/api/friends/plan",{handle:f.handle,what,when});toast(j.message,true);}catch(e){toast(e.message);return false;}}});
}
function friendSheet(f,perms){
  if(!f)return;
  sheet({title:"",left:"Done",body:`<div class="fr-top">${frAv(f.name,84)}<h1>${esc(f.name)}</h1><div class="fr-code"><small>Safety code</small><b>${esc(f.code)}</b><small>The same six digits show on ${esc(f.name.split(" ")[0])}'s phone.</small></div></div>
    <div class="nb-acts"><button class="nb-act" id="fsPlan"><span class="nb-ai" style="background:#ff9f0a">${I(MEET_I)}</span><span><b>Meet Up</b><small>Find a time</small></span></button>
      <a class="nb-act" href="sms:${encodeURIComponent(f.handle)}"><span class="nb-ai" style="background:#34c759">${I('<path d="M4 5h16v11H8l-4 4z"/>')}</span><span><b>Message</b><small>In Messages</small></span></a></div>
    ${f.interests.length?`<div class="section">${secH("Interests")}<div class="hs-chips fr-tags" style="margin:0 16px">${f.interests.map(t=>`<span class="chip ${f.common.includes(t)?"fill":""}">${esc(t)}</span>`).join("")}</div></div>`:""}
    <div class="section">${secH(`${f.name.split(" ")[0]} can`)}<div class="list">${Object.entries(perms).map(([k,l])=>`<div class="row"><span class="txt"><b style="font-weight:400">${esc(l)}</b></span><label class="switch"><input type="checkbox" data-perm="${k}" ${f.perms[k]?"checked":""}><span></span></label></div>`).join("")}
      <div class="row"><span class="txt"><b style="font-weight:400">Hide their posts</b></span><label class="switch"><input type="checkbox" id="fsMute" ${f.muted?"checked":""}><span></span></label></div></div>
      </div>
    <button class="rm-go" id="frRm" style="margin:8px 16px 0;width:calc(100% - 32px)">Disconnect</button>`,
    onOpen:(el,close)=>{el.querySelectorAll("[data-perm]").forEach(c=>c.onchange=async()=>{try{await post("/api/friends/perm",{handle:f.handle,perm:c.dataset.perm,on:c.checked});f.perms[c.dataset.perm]=c.checked;loadFriends();}catch(e){toast(e.message);c.checked=!c.checked;}});
      el.querySelector("#fsMute").onchange=async e=>{try{await post("/api/friends/mute",{handle:f.handle,on:e.target.checked});loadFriends();}catch(er){toast(er.message);}};
      el.querySelector("#fsPlan").onclick=()=>{close();setTimeout(()=>planSheet(f),300);};
      el.querySelector("#frRm").onclick=()=>actionSheet({title:`Disconnect ${f.name}?`,message:"Your Yolkees stop talking. You can connect again later.",actions:[{label:"Disconnect",style:"destructive",fn:async()=>{await post("/api/friends/remove",{handle:f.handle});close();loadFriends();toast("Disconnected");}},{label:"Cancel",style:"cancel"}]});}});
}
async function loadAbout(){
  const box=$("#aboutYou"); if(!box) return;
  if(!box.innerHTML)box.innerHTML=`<div class="section">${secH("About you")}<div class="list" style="min-height:176px"></div></div>`;   // hold its place: no jump
  let d; try{d=await apiFast("/api/profile",()=>loadAbout());}catch{return;}
  const vrow=(kind,label,val)=>`<button class="row tap" data-verify="${kind}"><span class="txt"><b>${label}</b></span><span class="val">${val?`${esc(kind==="phone"?fmtPhone(val):val)} <span class="ok">✓</span>`:`<span style="color:var(--tint)">Add</span>`}</span>${CHEV}</button>`;
  box.innerHTML=`<div class="section"><h3>About you</h3><div class="list">
      <button class="row tap" id="nmRow"><span class="txt"><b>Name</b></span><span class="val">${d.first||d.last?esc([d.first,d.last].filter(Boolean).join(" ")):`<span style="color:var(--tint)">Add</span>`}</span>${CHEV}</button>
      ${vrow("phone","Phone",d.phone)}${vrow("email","Email",d.email)}
      ${["Home","Work"].map(k=>d.address_fields?.[k]?`<button class="row tap" data-addr="${k}"><span class="txt"><b>${k}</b>${addrLines(d.address_fields[k])}</span>${CHEV}</button>`
        :`<button class="row tap" data-addr="${k}"><span class="txt"><b>${k}</b></span><span class="val"><span style="color:var(--tint)">Add</span></span>${CHEV}</button>`).join("")}
    </div></div>
    <div class="section"><div class="list"><button class="row tap" id="mirRow"><span class="g-ic" style="background:#34c759">${I('<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h7M9 16h7M9 8h2"/>')}</span>
      <span class="txt"><b>Your file on this Mac</b><small id="mirSub">Documents › ${esc(name())} › ${esc(name())}.xlsx</small></span>${CHEV}</button></div>
</div>
`;
  box.querySelectorAll("[data-verify]").forEach(b=>b.onclick=()=>verifySheet(b.dataset.verify,d[b.dataset.verify]));
  $("#nmRow").onclick=()=>nameSheet(d);
  api("/api/mirror").then(m=>{const x=$("#mirSub");if(x&&m.updated)x.textContent=`Documents › ${name()} · updated ${fmtWhen(m.updated)}`;}).catch(()=>{});
  $("#mirRow").onclick=()=>actionSheet({title:`${name()}.xlsx`,message:"In your Documents folder on the Mac. It updates by itself.",actions:[
    {label:"Update Now",fn:async()=>{try{const m=await post("/api/mirror/now",{});toast("Updated",true);const x=$("#mirSub");if(x)x.textContent=`Documents › ${name()} · updated ${fmtWhen(m.updated)}`;}catch(e){toast(e.message);}}},
    ...(IS_PHONE?[]:[{label:"Show in Finder",fn:()=>post("/api/mirror/reveal",{}).catch(e=>toast(e.message))}]),{label:"Cancel",style:"cancel"}]});
  const cu=$("#ctUpdate");if(cu)cu.onclick=()=>autoImport(true);
  box.querySelectorAll("[data-addr]").forEach(b=>b.onclick=()=>addressSheet(b.dataset.addr,d.address_fields?.[b.dataset.addr]||null));
  // First time: fill everything from your Apple card by itself; then pick which phone/email to verify.
  if(!d.phone&&!d.email&&!Object.values(d.addresses||{}).some(Boolean)&&!store.get("yolkee.ctauto")){store.set("yolkee.ctauto","1");autoImport(false);}
  apiFast("/api/identity/knowledge").then(k=>{knowCheer(k);const r=$("#knowRing"),b=$("#knowOpen");if(!r)return;
    requestAnimationFrame(()=>{const v=`${(465*Math.max(.02,Math.min(1,k.percent/100))).toFixed(1)} 465`;r.setAttribute("stroke-dasharray",v);b.querySelector(".rb-dash")?.setAttribute("stroke-dasharray",v);});
    b.onclick=()=>knowSheet(k);}).catch(()=>{const b=$("#knowOpen");if(b)b.onclick=()=>memorySheet();});
  box.querySelectorAll("[data-vkey]").forEach(b=>b.onclick=()=>{const v=d.vault.find(x=>x.key===b.dataset.vkey);
    actionSheet({title:v.label,actions:[{label:"Show",fn:async()=>{try{const j=await post(`/api/vault/${v.key}/reveal`,{});
        actionSheet({title:v.label,message:j.value,actions:[{label:"Copy",fn:async()=>{if(await copyText(j.value))toast("Copied",true);}},{label:"Done",style:"cancel"}]});}catch(e){toast(e.message);}}},
      {label:"Delete",style:"destructive",fn:async()=>{await del("/api/vault/"+v.key);loadAbout();}},{label:"Cancel",style:"cancel"}]});});
  if($("#vAdd"))$("#vAdd").onclick=()=>{const used=new Set(d.vault.map(v=>v.label));
    sheet({title:"Add Private Info",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
        <input class="inp" id="vl" list="vsug" placeholder="Name, e.g. Passport number" autocomplete="off"><datalist id="vsug">${d.suggested.filter(x=>!used.has(x)).map(x=>`<option value="${esc(x)}">`).join("")}</datalist>
        <div style="border-top:.5px solid var(--sep)"></div><input class="inp" id="vv" placeholder="Value" autocomplete="off" autocapitalize="off" spellcheck="false"></div>
</div>`,
      onOpen:sh=>setTimeout(()=>sh.querySelector("#vl").focus(),100),
      onRight:async sh=>{try{await post("/api/vault",{label:sh.querySelector("#vl").value,value:sh.querySelector("#vv").value});loadAbout();}catch(e){toast(e.message);return false;}}});};
}
const STATES=["AL","AK","AZ","AR","CA","CO","CT","DE","DC","FL","GA","HI","ID","IL","IN","IA","KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ","NM","NY","NC","ND","OH","OK","OR","PA","PR","RI","SC","SD","TN","TX","UT","VT","VA","WA","WV","WI","WY"];
function nameSheet(d,after){   // first and last name; the iPhone offers your own from your contact card
  d=d||{};sheet({title:"Your Name",left:"Cancel",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list addr-form" style="padding:0 16px">
      <label class="af"><span>First</span><input class="inp" id="nF" autocomplete="given-name" placeholder="First name" value="${esc(d.first||"")}"></label><div style="border-top:.5px solid var(--sep)"></div>
      <label class="af"><span>Last</span><input class="inp" id="nL" autocomplete="family-name" placeholder="Last name" value="${esc(d.last||"")}"></label></div></div>`,
    onOpen:el=>{if(!d.first)setTimeout(()=>el.querySelector("#nF").focus(),200);},
    onRight:async el=>{const f=el.querySelector("#nF").value.trim(),l=el.querySelector("#nL").value.trim();if(!f&&!l){toast("Add your name");return false;}
      try{await post("/api/profile/name",{first:f,last:l});S.youName=f||S.youName;memDrop("/api/profile");memDrop("/api/identity");toast("Saved",true);loadAbout();after?.();}catch(e){toast(e.message);return false;}}});}
// Routines and what you enjoy: tap what fits (no essay), or let Yolkee learn it from your messages and calendar
const KNOW_CHIPS={routine:{q:"What's your usual rhythm?",pre:"Routines",o:["Early riser","Night owl","Gym in the morning","Workout after work","Work from home","Commute by transit","Commute by car","Coffee every morning","Weekend brunch","Meal prep Sundays"]},
  likes:{q:"What do you enjoy?",pre:"Enjoys",o:["Hiking","Running","Yoga","Reading","Music","Concerts","Movies","Cooking","Travel","Gaming","Art","Photography","Tech","Sports","Gardening","Coffee shops"]},
  work:{q:"What do you do?",pre:"Work",o:["Student","PhD student","Researcher","Engineer","Designer","Founder","Manager","Doctor","Teacher","Freelancer"]},
  people:{q:"Who's in your life?",pre:"People",o:["Partner","Kids","Parents nearby","Roommates","Pet dog","Pet cat","Big family","Close friends nearby"]}};
function knowChipsSheet(key,after){const K=KNOW_CHIPS[key];const picked=new Set();
  sheet({title:"",left:"Cancel",right:"Save",body:`<div class="section" style="margin-top:14px"><div class="kn-ask">${yolkee(44,"happy")}<b>${esc(K.q)}</b></div>
      <div class="pf-chips" id="kc">${K.o.map(x=>`<button class="pf-chip" data-c="${esc(x)}">${esc(x)}</button>`).join("")}<button class="pf-chip pf-other" id="kcO">+ Other</button></div>
      <div class="list" id="kcIn" style="padding:0 16px" hidden><input class="inp" id="kcT" placeholder="Type and tap return" enterkeyhint="done"></div>
      <div class="list" style="margin-top:14px"><button class="row tap" id="kcLearn"><span class="g-ic" style="background:var(--tint)">${I('<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z"/>')}</span><span class="txt"><b>Let ${esc(name())} figure it out</b><small>From your messages, email and calendar</small></span>${CHEV}</button></div></div>`,
    onOpen:(el,close)=>{el.querySelectorAll("[data-c]").forEach(b=>b.onclick=()=>{const x=b.dataset.c;picked.has(x)?picked.delete(x):picked.add(x);b.classList.toggle("on");});
      el.querySelector("#kcO").onclick=()=>{el.querySelector("#kcIn").hidden=false;el.querySelector("#kcT").focus();};
      const t=el.querySelector("#kcT");t.onkeydown=e=>{if(e.key==="Enter"&&t.value.trim()){e.preventDefault();picked.add(t.value.trim());const b=document.createElement("button");b.className="pf-chip on";b.textContent=t.value.trim();el.querySelector("#kc").insertBefore(b,el.querySelector("#kcO"));t.value="";}};
      el.querySelector("#kcLearn").onclick=()=>{close();learnMe(key);};},
    onRight:async el=>{const t=el.querySelector("#kcT").value.trim();if(t)picked.add(t);if(!picked.size){toast("Tap what fits");return false;}
      try{await post("/api/memory",{text:`${K.pre}: ${[...picked].join(", ")}`});memDrop("/api/identity");toast("Got it",true);after?.();}catch(e){toast(e.message);return false;}}});}
function learnMe(key){   // Yolkee reads your own recent messages, email and calendar and remembers the lasting things
  const what={routine:"my routines (when I wake, work out, commute, regular plans)",likes:"what I enjoy (hobbies, music, places, things I do for fun)",
    work:"what I do for work or school",people:"the people who matter to me (family, partner, close friends)"}[key]||"me: my work, routines, people and what I enjoy";
  askChat(`Learn about ${what} from my recent messages, email and calendar (last few weeks). Only lasting facts about me, nothing private like codes or passwords. Remember each one with the memory tool, then tell me in a few short lines what you learned so I can correct you.`,"Learn about me");}
function addrLines(f){   // shown like an envelope: street / City, ST ZIP
  const us=!f.country||f.country==="United States";
  const l1=[f.street,f.line2].filter(Boolean).join(", "), l2=[f.city,[f.state,f.zip].filter(Boolean).join(" ")].filter(Boolean).join(", ")+(us?"":(f.country?", "+f.country:""));
  return `<small>${esc(l1)}</small>${l2?`<small>${esc(l2)}</small>`:""}`;
}
function addressSheet(k,f){   // proper fields, pre-filled; iPhone can AutoFill from your contact card
  f=f||{street:"",line2:"",city:"",state:"",zip:"",country:"United States"};
  const inp=(id,ac,ph,v,extra="",lab=ph)=>`<label class="af"><span>${lab}</span><input class="inp" id="${id}" autocomplete="${ac}" placeholder="${ph}" value="${esc(v||"")}" ${extra}></label>`;
  const sep='<div style="border-top:.5px solid var(--sep)"></div>';
  sheet({title:`${k} Address`,right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list addr-form" style="padding:0 16px">
      ${inp("a1","address-line1","Street",f.street)}${sep}${inp("a2","address-line2","Optional",f.line2,"","Apt")}${sep}
      ${inp("ac","address-level2","City",f.city)}${sep}
      <div class="addr-row">${inp("as","address-level1","State",f.state,'list="stlist" autocapitalize="characters"')}${inp("az","postal-code","ZIP",f.zip,'inputmode="numeric"')}</div>${sep}
      ${inp("an","country-name","Country",f.country||"United States")}
      <datalist id="stlist">${STATES.map(x=>`<option value="${x}">`).join("")}</datalist></div></div>
    ${f.street?`<div style="text-align:center;padding:4px 0 18px"><button class="rm-go" id="aDel">Remove Address</button></div>`:""}`,
    onOpen:(el,close)=>{if(!f.street)setTimeout(()=>el.querySelector("#a1").focus(),150);
      const d2=el.querySelector("#aDel"); if(d2) d2.onclick=async()=>{await post("/api/profile/address",{label:k,fields:{}});close();loadAbout();};},
    onRight:async el=>{const v=id=>el.querySelector(id).value.trim();
      const fields={street:v("#a1"),line2:v("#a2"),city:v("#ac"),state:v("#as"),zip:v("#az"),country:v("#an")};
      if(!fields.street||!fields.city){toast("Add the street and city.");return false;}
      try{await post("/api/profile/address",{label:k,fields});loadAbout();}catch(e){toast(e.message);return false;}}});
}
async function autoImport(overwrite){   // your Apple card → tidy addresses, then choose one phone and/or email to verify
  let r; try{r=await post("/api/contacts/auto",{overwrite});}
  catch(e){if(overwrite)actionSheet({title:"Couldn't read Contacts",message:e.message,actions:[{label:"OK",style:"cancel"}]});return;}
  loadAbout();
  const P=r.profile, phones=(r.phones||[]).filter(x=>x.value!==P.phone), emails=(r.emails||[]).filter(x=>x.value!==P.email);
  if((phones.length&&!P.phone)||(emails.length&&!P.email)) chooseContactSheet(P.phone?[]:phones,P.email?[]:emails);
  else if(overwrite) toast("Up to date",true);
}
function fmtPhone(v){const d=String(v||"").replace(/\D/g,"");
  if(/^1\d{10}$/.test(d))return `+1 (${d.slice(1,4)}) ${d.slice(4,7)}-${d.slice(7)}`;
  if(/^86\d{11}$/.test(d))return `+86 ${d.slice(2,5)} ${d.slice(5,9)} ${d.slice(9)}`;
  return v;}
function chooseContactSheet(phones,emails){
  let ph=phones[0]?.value||"", em=emails[0]?.value||"";
  const group=(title,list,cur,key)=>list.length?`<div class="section"><h3>${title}</h3><div class="list">${list.map(x=>`<button class="row tap" data-pick="${key}" data-v="${esc(x.value)}"><span class="txt"><b>${esc(key==="ph"?fmtPhone(x.value):x.value)}</b></span>${x.value===cur?'<span class="ok">✓</span>':""}</button>`).join("")}
      <button class="row tap" data-pick="${key}" data-v=""><span class="txt"><b style="color:var(--label2)">Not now</b></span>${cur===""?'<span class="ok">✓</span>':""}</button></div></div>`:"";
  const draw=()=>group("Phone",phones,ph,"ph")+group("Email",emails,em,"em")+`<div style="padding:4px 16px 20px"><button class="btn-wide" id="pickGo" ${!ph&&!em?"disabled":""}>Verify</button></div>`;
  sheet({title:"Your Phone & Email",left:"Cancel",body:`<div id="pickBody">${draw()}</div>`,
    onOpen:(el,close)=>{const bind=()=>{
      el.querySelectorAll("[data-pick]").forEach(b=>b.onclick=()=>{if(b.dataset.pick==="ph")ph=b.dataset.v;else em=b.dataset.v;el.querySelector("#pickBody").innerHTML=draw();bind();});
      el.querySelector("#pickGo").onclick=()=>{close();
        const next=()=>{if(em)verifySheet("email","",{prefill:em,autoSend:true});};
        if(ph)verifySheet("phone","",{prefill:ph,autoSend:true,onDone:next});else next();};};bind();}});
}
async function soulSheet(){
  let d; try{d=await api("/api/identity");}catch(e){return toast(e.message);}
  let text=d.soul||"", editing=false;
  const view=()=>{const lines=text.replace(/^#\s.*\n?/,"").split("\n"); let intro=[], secs=[], cur=null;
    for(const l of lines){const h=l.match(/^#{2,3}\s+(.*)/), b=l.match(/^\s*[-*]\s+(.*)/);
      if(h){cur={t:h[1],items:[],ps:[]};secs.push(cur);} else if(b){(cur||(cur={t:"",items:[],ps:[]},secs.push(cur),cur)).items.push(b[1]);}
      else if(l.trim()){cur?cur.ps.push(l.trim()):intro.push(l.trim());}}
    return `<div class="pg"><div class="pg-top"><div class="pg-eye">${I(HEART_I)}Soul</div><h1 class="pg-title">Who ${esc(name())} is</h1>
        ${intro.length?`<p class="pg-lede">${esc(intro.join(" "))}</p>`:""}</div>
      ${secs.map((x,i)=>`<div class="pg-sec"><span class="pg-n">${String(i+1).padStart(2,"0")}</span><div>${x.t?`<h4>${esc(x.t)}</h4>`:""}${x.ps.map(p=>`<p>${esc(p)}</p>`).join("")}${x.items.length?`<ul>${x.items.map(i=>`<li>${esc(i)}</li>`).join("")}</ul>`:""}</div></div>`).join("")}</div>`;};
  const edit=()=>`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 14px"><textarea class="inp doc-edit" id="soulTxt" spellcheck="false">${esc(text)}</textarea></div>
      <p class="foot"><button class="linkbtn" id="soulReset" style="padding:0;font-size:15px">Reset</button></p></div>`;
  const sh=sheet({title:"",left:"Done",right:"Edit",body:`<div id="soulBody">${view()}</div>`,onOpen:el=>el.classList.add("pg-sheet"),
    onRight:async el=>{const box=el.querySelector("#soulBody"), btn=el.querySelector(".navbtn.r");
      if(!editing){editing=true;box.innerHTML=edit();btn.textContent="Save";
        el.querySelector("#soulReset").onclick=()=>actionSheet({actions:[{label:"Reset Soul",style:"destructive",fn:async()=>{try{const j=await post("/api/identity/soul/reset",{});el.querySelector("#soulTxt").value=j.soul||"";}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});
        return false;}
      const t=el.querySelector("#soulTxt").value;
      try{await post("/api/identity/soul",{text:t});text=t;editing=false;box.innerHTML=view();btn.textContent="Edit";toast("Saved",true);}catch(e){toast(e.message);}
      return false;}});
  return sh;
}
async function memorySheet(){return memoryInto(null);}
// What Yolkee remembers: as a sheet (from Profile), or as the Memory page itself (host: the page to fill)
async function memoryInto(host){
  let items; try{items=(await api("/api/identity")).memory||[];}catch(e){if(host){host.innerHTML=failHTML(e);failBind(host,()=>memoryInto(host));return;}return toast(e.message);}
  const dt=d=>{const x=d?new Date(d+"T12:00"):null;return x&&!isNaN(x)?x:null;};
  const setup=el=>{paint(el);
      api("/api/privacy").then(j=>{el.__shared=j.always||[];if(el.__shared.length)paint(el);}).catch(()=>{});
      api("/api/experience").then(j=>{el.__learned=j.count||0;if(el.__learned)paint(el);}).catch(()=>{});
      api("/api/context").then(j=>{el.__filed=j;if(j.on&&j.count)paint(el);}).catch(()=>{});
      api("/api/about").then(j=>{el.__about=j;if((j.sections||[]).length)paint(el);}).catch(()=>{});};
  if(host){host.innerHTML=`<div id="memList"></div>`;setup(host);return host;}
  const s=sheet({title:"",left:"Done",right:"Add",body:`<div id="memList"></div>`,onOpen:el=>{el.classList.add("pg-sheet");setup(el);},
    onRight:el=>{el.__add();return false;}});
  function paint(el){const box=el.querySelector("#memList"), n=items.length;
    const order=items.map((m,i)=>({m,i,d:dt(m.date)})).sort((a,b)=>(b.d||0)-(a.d||0));
    let last="", k=0;
    const rows=order.map(({m,i,d})=>{const g=d?d.toLocaleDateString("en-US",{month:"long",year:d.getFullYear()===new Date().getFullYear()?undefined:"numeric"}):"Earlier";
      const head=g!==last?`<div class="mem-month">${esc(g)}</div>`:""; last=g;
      const tag=m.cat?`<em class="mem-tag">${I('<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>')}</em>`:m.basis==="pending"?`<em class="mem-tag">Check</em>`:m.basis==="inferred"&&!m.confirmed?`<em class="mem-tag">Guess</em>`:"";
      return head+`<button class="mem" data-mi="${i}" style="animation-delay:${Math.min(k++,14)*28}ms"><b>${esc(m.text)}</b>${tag}${d?`<small>${d.getDate()}</small>`:""}</button>`;}).join("");
    const learned=el.__learned?`<button class="mem mem-share" id="expRow"><b>${el.__learned} example${el.__learned>1?"s":""} learned from your approvals · used by the AI on this Mac</b><small>Clear</small></button>`:"";
    const shared=(el.__shared||[]).map(c=>`<button class="mem mem-share" data-share="${esc(c.id)}"><b>${esc((c.label||"").replace(/^./,x=>x.toUpperCase()))} shared with cloud AI</b><small>Stop</small></button>`).join("");
    const filed=el.__filed?.on&&el.__filed.count?`<button class="mem mem-share" id="ctxRow"><b>${el.__filed.count.toLocaleString()} things filed on this Mac from your mail, texts, calendar and notes · for faster, connected answers</b><small>Turn Off</small></button>`:"";
    // who you are, summed up (rewritten each night); the single notes it comes from fold away underneath
    const ab=el.__about||{}, secs=ab.sections||[];
    const about=secs.length?`<div class="ab">${secs.map(s=>`<div class="ab-sec"><h3>${esc(s.title)}</h3>${s.lines.map(l=>`<p>${esc(l)}</p>`).join("")}</div>`).join("")}
      <div class="ab-foot">${ab.updated?`Updated ${esc(ago(ab.updated))} ago · `:""}<button class="linkbtn" id="abRe">Update</button></div></div>`:"";
    box.innerHTML=`<div class="pg"><div class="pg-top"><div class="pg-eye">${I(BRAIN_I)}Memory</div><h1 class="pg-title">What ${esc(name())} knows</h1></div>
      ${about}${shared}${filed}${learned}${n?(secs.length?`<details class="mem-all"><summary>All notes · ${n}</summary>${rows}</details>`:rows):secs.length?"":`<p class="pg-empty">Nothing yet.</p>`}</div>`;
    const ar=box.querySelector("#abRe");if(ar)ar.onclick=async()=>{ar.disabled=true;ar.textContent="Updating…";
      try{const j=await post("/api/about/refresh",{});el.__about=j;paint(el);if(!j.ok)toast("Couldn't update right now");}catch(e){toast(e.message);ar.disabled=false;ar.textContent="Update";}};
    const cr=box.querySelector("#ctxRow");if(cr)cr.onclick=()=>actionSheet({title:"Stop filing things away on this Mac?",message:"What's filed is deleted. Answers may take a little longer.",actions:[{label:"Turn Off",style:"destructive",fn:async()=>{try{await del("/api/context");el.__filed=null;paint(el);toast("Turned off",true);}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});
    const er=box.querySelector("#expRow");if(er)er.onclick=()=>actionSheet({title:"Clear learned examples?",actions:[{label:"Clear",style:"destructive",fn:async()=>{try{await del("/api/experience");el.__learned=0;paint(el);toast("Cleared",true);}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});
    box.querySelectorAll("[data-share]").forEach(b=>b.onclick=async()=>{try{const j=await post("/api/privacy",{category:b.dataset.share,always:false});el.__shared=j.always||[];paint(el);toast("Stopped",true);}catch(e){toast(e.message);}});
    const edit=(i)=>{const cur=i==null?"":items[i].text;
      sheet({title:i==null?"Add":"Edit",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 14px"><textarea class="inp" id="mTxt" rows="4" style="min-height:110px">${esc(cur)}</textarea></div></div>`,
        onOpen:sh=>setTimeout(()=>sh.querySelector("#mTxt").focus(),100),
        onRight:async sh=>{const t=sh.querySelector("#mTxt").value.trim();if(!t)return false;
          try{const j=await post(i==null?"/api/memory":`/api/memory/${i}`,{text:t});items=j.memory||items;paint(el);}catch(e){toast(e.message);return false;}}});};
    el.__add=()=>edit(null);
    box.querySelectorAll("[data-mi]").forEach(b=>b.onclick=()=>{const i=+b.dataset.mi;
      const guess=items[i].basis==="inferred"&&!items[i].confirmed;
      actionSheet({title:items[i].text.slice(0,80),actions:[...(guess?[{label:"That's Right",fn:async()=>{try{const j=await post(`/api/memory/${i}/confirm`,{});items=j.memory||items;paint(el);}catch(e){toast(e.message);}}}]:[]),{label:"Edit",fn:()=>edit(i)},{label:"Forget",style:"destructive",fn:async()=>{try{const j=await del(`/api/memory/${i}`);items=j.memory||items.filter((_,k)=>k!==i);paint(el);}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});});}
  return s;
}
const KNOW={   // each topic: how to add to it, right from here
  name:{ask:"What should I call you?",ph:"My name is …",ex:["Call me by my first name","My name is …"]},
  work:{ask:"What do you do?",ph:"e.g. I'm a nurse in Chicago",ex:["I'm a student","I work as a …","I run my own company"]},
  people:{ask:"Who matters to you?",ph:"e.g. My partner is Sam; my mom lives in Boston",ex:["My partner is …","My best friend is …","My boss is …"]},
  food:{ask:"What do you like to eat and drink?",ph:"e.g. Cold brew, no meat, love spicy food",ex:["I'm vegetarian","Oat milk latte","Allergic to …","I love sushi"]},
  travel:{ask:"How do you like to travel?",ph:"e.g. Aisle seat, United MileagePlus, carry-on only",ex:["Aisle seat","Window seat","Carry-on only","I prefer trains"]},
  routine:{ask:"What does a usual day look like?",ph:"e.g. Gym at 7 on weekdays, deep work in the morning",ex:["I wake up at 7","Gym on weekdays","No meetings before 10"]},
  likes:{ask:"What do you enjoy?",ph:"e.g. Hiking, jazz, sci-fi books",ex:["Hiking","Live music","Reading","Cooking"]},
  contact:{go:"about",how:"Add"}, places:{go:"about",how:"Add"}, style:{go:"style",how:"Learn"},
  schedule:{go:"calendar",how:"Allow"}, money:{go:"#/money",how:"Connect"}, health:{go:"#/health",how:"Connect"}, reads:{go:"#/news",how:"Pick"}};
function knowFactSheet(t,after){
  const K=KNOW[t.key]||{ask:t.label,ph:"Tell me in a sentence",ex:[]};
  sheet({title:t.label,left:"Cancel",right:"Save",body:`<div class="section" style="margin-top:14px"><div class="kn-ask">${yolkee(44,"happy")}<b>${esc(K.ask)}</b></div>
      <div class="list" style="padding:0 14px"><textarea class="inp" id="knT" rows="3" placeholder="${esc(K.ph)}"></textarea></div>
      ${K.ex.length?`<div class="hs-chips fr-tags" style="margin:12px 16px 0">${K.ex.map(x=>`<button class="chip" data-kx="${esc(x)}">${esc(x)}</button>`).join("")}</div>`:""}</div>`,
    onOpen:el=>{const ta=el.querySelector("#knT");setTimeout(()=>ta.focus(),200);
      el.querySelectorAll("[data-kx]").forEach(b=>b.onclick=()=>{const x=b.dataset.kx;ta.value=x.endsWith("…")?x.slice(0,-1):(ta.value?ta.value+", ":"")+x;ta.focus();});},
    onRight:async el=>{const v=el.querySelector("#knT").value.trim();if(!v){toast("Write a few words first");return false;}
      try{await post("/api/memory",{text:v});memDrop("/api/identity/knowledge");toast("Got it",true);after?.();}catch(e){toast(e.message);return false;}}});
}
function knowFace(pct,ck=S.st?.agent?.color){   // the ring and face at the top of "How well … knows you"; the Color picker repaints it as you tap
  const dsh=`${(465*Math.max(.02,Math.min(1,pct/100))).toFixed(1)} 465`, col=(COLORS[ck]||look()).c[2];
  return (ck==="rainbow"?`<svg class="know-ring" viewBox="0 0 160 160">${rbRing(dsh)}</svg>`:`<svg class="know-ring" viewBox="0 0 160 160" style="--kc:${col}"><circle cx="80" cy="80" r="74" class="kr-t"/><circle cx="80" cy="80" r="74" class="kr-p" stroke-dasharray="${dsh}" transform="rotate(-90 80 80)"/></svg>`)+yolkee(80,"happy",ck);
}
// the circle closes: once, a little party
function knowCheer(k){if(!k)return;const pv=store.get("yolkee.knowPct"),was=pv==null||pv===""?-1:+pv;store.set("yolkee.knowPct",String(k.percent));
  if(k.percent<100||was<0||was>=100||store.get("yolkee.knowFull")==="1")return;store.set("yolkee.knowFull","1");   // only when it just closed
  setTimeout(()=>{try{confetti();navigator.vibrate?.([12,40,12]);SND.play("done");}catch{}toast(`${name()} knows you well now 🎉`,true);},400);}
function knowSheet(k){knowCheer(k);
  const nm=esc(name());
  const known=k.topics.filter(t=>t.known).length;
  const row=t=>{const K=KNOW[t.key]||{};return `<button class="row tap kn-row" data-kt="${t.key}"><span class="kn-dot ${t.known?"on":""}">${t.known?I('<path d="M5 12.5l4.5 4.5L19 7"/>'):""}</span><span class="txt"><b>${esc(t.label)}</b>${t.known&&t.count>1?`<small>${t.count} things</small>`:""}</span>${t.known?CHEV:`<span class="pill-btn">${K.how||"Add"}</span>`}</button>`;};
  const about=k.topics.filter(t=>!KNOW[t.key]?.go), linked=k.topics.filter(t=>KNOW[t.key]?.go);
  sheet({title:"",left:"Done",body:`<div class="pg"><div style="text-align:center;padding:4px 0 6px"><span class="know-halo kn-face" data-pct="${k.percent}" style="display:inline-grid;place-items:center;width:110px;height:110px;cursor:default">${knowFace(k.percent)}</span>
      <div style="font:600 17px var(--font,inherit);margin-top:10px">How well ${nm} knows you</div><div style="color:var(--label2);font-size:14px;margin-top:2px">${known} of ${k.topics.length} · tap one to add</div></div>
    <div class="section" style="margin:0">${secH(name())}<div class="pf-slot" id="kAsst"></div></div>
    <div class="section" style="margin:0">${secH("About you")}<div class="list">${about.map(row).join("")}</div></div>
    <div class="section" style="margin:0">${secH("From your apps")}<div class="list">${linked.map(row).join("")}</div></div>
    </div>`,
    onOpen:(el,close)=>{el.classList.add("pg-sheet");
      const ap=$("#pf-assistant"), slot=el.querySelector("#kAsst"); if(ap&&slot){slot.append(ap);
        const mo=new MutationObserver(()=>{if(!el.isConnected){mo.disconnect();const st=$("#pfStore");if(st)st.append(ap);}});mo.observe($("#layer"),{childList:true});}
      const reopen=async()=>{try{const k2=await api("/api/identity/knowledge");close();setTimeout(()=>knowSheet(k2),320);loadYolkee();}catch{}};
      el.querySelectorAll("[data-kt]").forEach(b=>b.onclick=()=>{const t=k.topics.find(x=>x.key===b.dataset.kt),K=KNOW[t.key]||{};
        if(t.key==="name"){return api("/api/profile").then(d=>nameSheet(d,reopen)).catch(()=>nameSheet({},reopen));}
        if(t.key==="contact"){close();return setTimeout(()=>actionSheet({title:"Phone and email",actions:[{label:"Phone",fn:()=>verifySheet("phone","")},{label:"Email",fn:()=>verifySheet("email","")},{label:"Cancel",style:"cancel"}]}),300);}
        if(t.key==="places"){return api("/api/profile").then(d=>actionSheet({title:"Add an address",actions:["Home","Work"].map(x=>({label:x,fn:()=>addressSheet(x,d.address_fields?.[x]||null)})).concat([{label:"Cancel",style:"cancel"}])}));}
        if(t.key==="food"){close();nav("#/food");return;}
        if(t.key==="travel"){close();nav("#/travel");return setTimeout(()=>[...document.querySelectorAll("#v-travel .section")].find(x=>/Your Preferences/.test(x.textContent))?.scrollIntoView({behavior:"smooth",block:"start"}),700);}
        if(KNOW_CHIPS[t.key])return knowChipsSheet(t.key,reopen);
        if(!K.go)return knowFactSheet(t,reopen);
        if(K.go==="style"){close();return setTimeout(styleSheet,300);}
        if(K.go==="calendar"){close();return setTimeout(allowAllSheet,300);}
        if(K.go==="about"){close();nav("#/yolkee");return setTimeout(()=>$("#aboutYou")?.scrollIntoView({behavior:"smooth",block:"center"}),400);}
        close();nav(K.go);});
}});
}
async function styleSheet(){
  let d={text:"",on:true};try{d=await api("/api/style");}catch{}
  sheet({title:"How You Write",left:"Cancel",right:"Save",body:`<div class="section" style="margin-top:12px">
      <div class="list"><div class="row"><span class="txt"><b>Write drafts like me</b></span><label class="switch"><input type="checkbox" id="stOn" ${d.on?"checked":""}><span></span></label></div></div></div>
    <div class="section"><div class="list" style="padding:0 14px"><textarea class="inp doc-edit" id="stTxt" placeholder="Not learned yet. Tap Learn Now.">${esc(d.text)}</textarea></div></div>
    <div class="section"><div class="list"><button class="row tap" id="stLearn"><span class="txt"><b style="color:var(--tint)">Learn Now</b></span></button></div></div>`,
    onOpen:el=>{el.querySelector("#stLearn").onclick=async e=>{const b=e.currentTarget;b.disabled=true;b.querySelector("b").textContent="Learning… about a minute";
      try{const j=await post("/api/style/refresh",{});el.querySelector("#stTxt").value=j.text;toast("Got it",true);}catch(err){toast(err.message);}
      b.disabled=false;b.querySelector("b").textContent="Learn Now";};},
    onRight:async el=>{try{await post("/api/style",{on:el.querySelector("#stOn").checked,text:el.querySelector("#stTxt").value});}catch(e){toast(e.message);return false;}}});
}
async function shareUserMd(){
  try{const r=await fetch("/api/profile/file",{credentials:"same-origin"});const text=await r.text();
    const file=new File([text],"USER.md",{type:"text/markdown"});
    if(navigator.canShare?.({files:[file]})) return await navigator.share({files:[file],title:"USER.md"});
    const a=document.createElement("a");a.href=URL.createObjectURL(file);a.download="USER.md";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  }catch(e){if(e.name!=="AbortError")toast(e.message);}
}
const COUNTRIES=[["US","+1","United States / Canada",10],["CN","+86","China",11],["HK","+852","Hong Kong",8],["TW","+886","Taiwan",9],
  ["SG","+65","Singapore",8],["JP","+81","Japan",10],["KR","+82","Korea",10],["GB","+44","United Kingdom",10],["DE","+49","Germany",11],
  ["FR","+33","France",9],["AU","+61","Australia",9],["IN","+91","India",10]];
function guessCountry(current){
  if(current){const m=COUNTRIES.slice().sort((a,b)=>b[1].length-a[1].length).find(c=>current.startsWith(c[1]));if(m)return m[0];}
  const r=(navigator.language||"en-US").split("-")[1]||"";const z=COUNTRIES.find(c=>c[0]===r.toUpperCase());
  return z?z[0]:(/^zh/.test(navigator.language)?"CN":"US");
}
function verifySheet(kind,current,opts={}){   // standard flow: enter it → get a code → type the code
  const phone=kind==="phone", label=phone?"Phone":"Email", start=current||opts.prefill||"";
  const cc=guessCountry(start), C=COUNTRIES.find(c=>c[0]===cc);
  const local=phone&&start?(start.startsWith(C[1])?start.slice(C[1].length):start.replace(/^\+/,"")):start;
  sheet({title:label,left:"Cancel",body:`<div class="verify">
      <div class="section" style="margin-top:14px"><div class="list">
        ${phone?`<div class="row vf-phone"><select id="vfCC">${COUNTRIES.map(c=>`<option value="${c[0]}" ${c[0]===cc?"selected":""}>${c[0]} ${c[1]}</option>`).join("")}</select>
          <input class="inp" id="vfVal" type="tel" inputmode="tel" autocomplete="tel-national" placeholder="${C[3]===11&&cc==="CN"?"138 0013 8000":"555 555 0100"}" value="${esc(local)}"></div>`
        :`<div class="row" style="padding:0 16px"><input class="inp" id="vfVal" type="email" autocomplete="email" placeholder="you@example.com" value="${esc(local)}"></div>`}
      </div></div>
      <div style="padding:0 16px"><button class="btn-wide" id="vfSend">Send Code</button></div>
      <div id="vfStep2" hidden><div class="section"><div class="list" style="padding:0 16px"><input class="inp" id="vfCode" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="••••••" style="letter-spacing:8px;text-align:center;font-size:24px"></div></div>
        <div style="padding:0 16px"><button class="btn-wide" id="vfCheck">Verify</button></div></div>
      <p class="foot" id="vfMsg">${phone?"We'll text you a 6-digit code.":"We'll email you a 6-digit code."}</p>
      ${current?`<div style="padding:8px 16px"><button class="linkbtn" id="vfRemove" style="color:var(--red)">Remove</button></div>`:""}</div>`,
    onOpen:(el,close)=>{
      const msg=el.querySelector("#vfMsg"), val=()=>{
        if(!phone) return el.querySelector("#vfVal").value.trim();
        const c=COUNTRIES.find(x=>x[0]===el.querySelector("#vfCC").value), d=el.querySelector("#vfVal").value.replace(/\D/g,"").replace(/^0+/,"");
        if(d.length<Math.min(c[3],8)-1||d.length>c[3]+1) throw new Error(`Check the number: ${c[2]} numbers have ${c[3]} digits after ${c[1]}.`);
        return c[1]+d;};
      el.querySelector("#vfSend").onclick=async e=>{e.target.disabled=true;
        try{const v=val();msg.textContent="Sending…";const j=await post("/api/verify/start",{kind,value:v});
          msg.textContent=`Code sent to ${j.value}. ${phone?"It arrives in Messages.":"Check your inbox."}`;e.target.textContent="Send Again";
          el.querySelector("#vfStep2").hidden=false;el.querySelector("#vfCode").focus();}
        catch(err){msg.textContent=err.message;}e.target.disabled=false;};
      const code=el.querySelector("#vfCode"), check=async()=>{try{await post("/api/verify/check",{kind,code:code.value});close();toast(`${label} verified`,true);loadAbout();opts.onDone&&setTimeout(opts.onDone,450);}catch(err){msg.textContent=err.message;}};
      if(opts.autoSend) setTimeout(()=>el.querySelector("#vfSend").click(),250);
      el.querySelector("#vfCheck").onclick=check;
      code.addEventListener("input",()=>{if(code.value.replace(/\D/g,"").length===6)check();});   // auto-fill from Messages completes it
      const rm=el.querySelector("#vfRemove"); if(rm) rm.onclick=async()=>{await del("/api/verify/"+kind);close();loadAbout();};
    }});
}
