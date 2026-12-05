/* ---------- Developer mode: tell your AI what should change; it works on Yolkee's source on the Mac, runs the tests and
   commits. Need Me (it asked you) · Running (live) · Done, with Restart & Update on top (Face ID): the Mac installs it and
   restarts, and this phone reloads by itself. ---------- */
const DV={seg:null,timer:0,poll:0};
const ago2=s=>{s=Math.max(0,Math.round(s));return s<60?`${s}s`:s<3600?`${Math.floor(s/60)}:${String(s%60).padStart(2,"0")}`:`${Math.floor(s/3600)}h ${Math.floor(s%3600/60)}m`;};
const took=(a,b)=>{const m=Math.max(1,Math.round((b-a)/60));return m<60?`${m} min`:`${Math.floor(m/60)}h ${m%60}m`;};
// the Developer row stays put: the last answer is remembered, and only the Mac saying "off" hides it
function devShow(){const on=!!(S.devm?.on);try{devLock();}catch{}const r=$("#navDev");if(r)r.hidden=!on;if($("#drawer"))drawDrawer();
  const sm=document.querySelector("#devRow small");if(sm)sm.textContent=devSub();
  if(tab()==="dev")paint();}   // the field says where it goes
const devSub=()=>S.upd?.available&&!S.devm?.on?`Version ${S.upd.latest} is ready`:S.devm?.on?"On":"Off";
async function devFlag(){try{devNote(await api("/api/dev"));}catch{}devShow();return S.devm;}
// News from the developer (Done, or it needs you) is +1 until you open that request: sidebar, menu, Home, a banner
function devNews(){return S.devm?.on?(S.devm.items||[]).filter(i=>i.unread&&location.hash!=="#/dev/"+i.chat):[];}
const devWork=()=>S.devm?.on?(S.devm.items||[]).filter(i=>i.status==="running"):[];   // still working: on Home too, so you needn't go look
function devDismiss(cid){const it=(S.devm?.items||[]).find(i=>i.chat===cid);if(it)it.unread=false;   // off Home (and the +1); it stays in Developer
  post(`/api/chats/${cid}/seen`,{}).catch(()=>{});updateBadges();goPaint();}
["touchstart","contextmenu"].forEach(ev=>document.addEventListener(ev,e=>{const w=e.target.closest?.(".swipe[data-devsw]:not([data-swon])");if(!w)return;
  w.dataset.swon="1";swipeable(w,()=>devDismiss(+w.dataset.devsw),"Remove it from Home? It stays in Developer.");},{capture:true,passive:true}));
function devNote(d){S.devm=d;store.set("yolkee.devOn",d.on?"1":"0");const was=DV.news;
  DV.news=new Set((d.items||[]).filter(i=>i.unread).map(i=>i.chat));
  const fresh=was?devNews().filter(i=>!was.has(i.chat)):[];if(fresh.length)arrivalBanner(fresh,"dev");   // just now: a banner, wherever you are
  updateBadges();goPaint();}
function devCheck(){if(!S.devm?.on||S.devChkT)return;   // many updates while it works: one look every few seconds
  S.devChkT=setTimeout(async()=>{S.devChkT=0;try{devNote(await api("/api/dev"));}catch{}},S.devChk?3000:0);S.devChk=1;}
if(store.get("yolkee.devOn")==="1")S.devm={on:true};
async function loadDev(){
  {const m=location.hash.match(/^#\/dev\/(\d+)/);if(m)return devDetail(+m[1]);}
  const el=$("#v-dev");let d;try{d=await api("/api/dev");devNote(d);devShow();}catch(e){
    if(DV.waitBuild){el.innerHTML=`<div class="large">Developer</div><div class="section"><div class="empty">${yolkee(56,"typing")}<br>Restarting Yolkee on your Mac…</div></div>`;
      clearTimeout(DV.poll);DV.poll=setTimeout(()=>{ping();if(tab()==="dev")loadDev();},2000);return;}   // ping reloads this phone when the new version is up
    el.innerHTML=`<div class="large">Developer</div>${failHTML(e)}`;failBind(el,()=>loadDev());return;}
  if(tab()!=="dev")return;
  if(!d.on){el.innerHTML=`<div class="large">Developer</div><div class="section"><div class="empty">Developer mode is off${d.here?"":". Turn it on from your Mac"}</div>
      ${d.here?`<div style="padding:0 16px"><button class="btn-wide" id="dvOn">Turn On</button></div>`:""}</div>`;
    const b=$("#dvOn");if(b)b.onclick=()=>devSheet();return;}
  const by=k=>d.items.filter(i=>i.status===k);
  const need=by("need_me"),run=by("running"),done=by("done");
  if(!DV.seg)DV.seg=run.length?"running":need.length?"need_me":"done";
  const segs=[["running","Running",run.length],["need_me","Need Me",need.length],["done","Done",done.length]];
  const card=i=>{const live=i.status==="running";
    return `<div class="swipe ${i.unread?"unread":""}" data-dvsw="${i.chat}"><div class="front"><button class="row tap dv-item" data-dvchat="${i.chat}"><span class="txt"><b>${esc(i.title)}</b>
      <small>${live?`<span class="dv-live" data-since="${i.started}">Working · ${ago2(Date.now()/1000-i.started)}</span>`:
        i.status==="done"?`Finished ${esc(new Date(i.finished*1000).toLocaleString("en-US",{weekday:"short",hour:"numeric",minute:"2-digit"}))} · took ${took(i.started,i.finished)}${i.installed?" · Installed ✓":""}`:
        `Asked ${esc(when(i.updated))}`}</small>
      ${i.summary&&!live?`<small class="dv-sum">${esc(i.summary)}</small>`:""}</span>${i.status==="need_me"?`<span class="dv-two"><span class="pill-btn fill" data-dvgo="${i.chat}">Go On</span><span class="pill-btn">Reply</span></span>`:CHEV}</button></div><button class="del">Delete</button></div>`;};
  const list=d.items.filter(i=>i.status===DV.seg);
  const job=d.job&&!d.job.done?d.job:null, failed=d.job&&d.job.done&&d.job.error?d.job:null;
  el.innerHTML=`<div class="large">Developer</div>
    <div class="section"><div class="seg" style="margin:0 16px">${segs.map(([k,l,n])=>`<button data-dvseg="${k}" class="${DV.seg===k?"on":""}">${l}${n?` · ${n}`:""}</button>`).join("")}</div></div>
    <div class="section"><div class="list">${list.length?list.map(card).join(""):`<div class="empty">${DV.seg==="need_me"?"No questions from your AI.":DV.seg==="running"?"Nothing is being worked on.":"Changes your AI finished show up here."}</div>`}
      ${DV.seg!=="running"&&need.length+done.length?`<button class="row tap" id="dvClear"><span class="txt"><b style="color:var(--red);font-weight:400">Clear All</b></span></button>`:""}</div></div>
    <div class="section">${secH("Your Tabs")}<div class="list">${CT.list.map(c=>`<a class="row tap" href="#/t/${c.id}">${ctIcon(c)}<span class="txt"><b style="font-weight:400">${esc(c.title)}</b>${c.permissions.length?`<small>Reads ${esc(c.permissions.join(", ").toLowerCase())}</small>`:""}</span>${CHEV}</a>`).join("")}
      <button class="row tap" id="ctNewBtn"><span class="txt"><b style="color:var(--tint);font-weight:400">New Tab…</b></span>${CHEV}</button></div></div>
    <div class="section"><div class="list"><button class="row tap" id="dvSet"><span class="txt"><b style="font-weight:400">Source Folder</b></span><span class="val">${esc((d.repo||"Not chosen").split("/").pop())}</span>${CHEV}</button>
      <button class="row tap" id="dvVer"><span class="txt"><b style="font-weight:400">Version</b>${job?`<small style="color:var(--tint)">${esc(job.step||"Starting")} · ${Math.max(1,job.pct||0)}%</small>`:failed?`<small style="color:var(--red)">Last update didn't install</small>`:""}</span>
        <span class="val">${d.ready&&!job?`<span class="dv-ready">${d.ready} new</span>`:esc(dvWhen((d.history||[])[0]?.at||d.last?.at))}</span>${CHEV}</button></div></div>`;
  el.querySelectorAll("[data-dvseg]").forEach(b=>b.onclick=()=>{DV.seg=b.dataset.dvseg;loadDev();});
  el.querySelectorAll("[data-dvchat]").forEach(b=>b.onclick=e=>{const go=e.target.closest("[data-dvgo]");
    if(!go)return nav("#/dev/"+b.dataset.dvchat);
    post("/api/tasks",{prompt:"Go ahead: run the tests with yolkee-dev test, fix anything that fails, then save with yolkee-dev save.",chat_id:+go.dataset.dvgo})
      .then(()=>{DV.seg="running";toast("Going on.",true);loadDev();}).catch(er=>toast(er.message));});
  el.querySelectorAll("[data-dvsw]").forEach(w=>swipeable(w,async()=>{try{await del("/api/dev/"+w.dataset.dvsw);toast("Deleted",true);loadDev();}catch(er){toast(er.message);}},
    "Delete this request? What it already saved stays in the source folder."));   // swipe left (or press and hold) to delete
  const cl=$("#dvClear");if(cl)cl.onclick=()=>actionSheet({title:"Clear all requests?",message:"Ones still working stay. What they saved stays in the source folder.",
    actions:[{label:"Clear All",style:"destructive",fn:async()=>{try{const j=await post("/api/dev/clear");toast(j.deleted?"Cleared":"Nothing to clear",true);loadDev();}catch(er){toast(er.message);}}},{label:"Cancel",style:"cancel"}]});
  $("#dvSet").onclick=()=>devSheet();
  $("#dvVer").onclick=()=>devVersions(d);
  $("#ctNewBtn").onclick=()=>ctNew(null);
  if(!DV.ctLoaded){DV.ctLoaded=true;ctLoad().then(()=>{if(tab()==="dev"&&!location.hash.startsWith("#/dev/"))loadDev();});}
  clearInterval(DV.timer);DV.timer=setInterval(()=>{if(tab()!=="dev"){clearInterval(DV.timer);return;}
    document.querySelectorAll(".dv-live").forEach(x=>x.textContent="Working · "+ago2(Date.now()/1000-(+x.dataset.since)));
    document.querySelectorAll(".dv-cd").forEach(x=>{const n=+x.dataset.end-Date.now()/1000;x.textContent=n>0?ago2(n):"a moment";});},1000);
  const cd=d.auto&&d.ready&&d.auto_in!=null;   // the countdown is running: look again right when it ends
  clearTimeout(DV.poll);if(run.length||job||DV.waitBuild||cd)DV.poll=setTimeout(()=>{if(tab()==="dev")loadDev();},job||DV.waitBuild?2000:cd?Math.min(5000,Math.max(1500,d.auto_in*1000+800)):5000);
}
/* ---------- Your own tabs (Developer → New Tab): say what you want, Yolkee fills in the template (blocks: ask,
   checklist, counter, notes, read-only data). Never code: checked on the Mac, reads only what it says. ---------- */
const CT_EMOJI={star:"⭐",heart:"❤️",book:"📚",leaf:"🌿",dumbbell:"🏋️",moon:"🌙",drop:"💧",cup:"☕",music:"🎵",plane:"✈️",home:"🏠",paw:"🐾",baby:"🍼",brain:"🧠",money:"💰",briefcase:"💼",camera:"📷",chart:"📈",check:"✅",pencil:"✏️"};
const ctColor=t=>CT.colors[t.color]||"#0a84ff";
const ctIcon=(t,sz=29)=>`<span class="icon" style="background:${ctColor(t)};width:${sz}px;height:${sz}px">${I(CT.icons[t.icon]||CT.icons.star||"")}</span>`;
async function ctLoad(){try{const j=await api("/api/ctabs");CT.list=j.tabs||[];CT.icons=j.icons||{};CT.colors=j.colors||{};}catch{}ctNav();homePinsPaint();return CT.list;}
function ctNav(){   // your tabs in the Mac's sidebar (and the iPhone drawer reads CT.list)
  const box=$("#navCustom");if(!box)return;
  box.innerHTML=`<div class="nav-gap"></div>`+CT.list.map(t=>`<a class="navrow ${location.hash==="#/t/"+t.id?"on":""}" href="#/t/${t.id}" data-nav="t-${t.id}">${I(CT.icons[t.icon]||"")}<span>${esc(t.title)}</span></a>`).join("")
    +`<a class="navrow" href="#" id="navSpace">${I('<path d="M12 5v14M5 12h14"/>')}<span>Create space</span></a>`;   // your spaces, then the way to make one
  const ns=box.querySelector("#navSpace");if(ns)ns.onclick=e=>{e.preventDefault();ctNew(null);};
  if($("#drawer"))drawDrawer();}
function ctBlockHTML(t,b,i,v,preview){const ttl=b.title?`<div class="ahs"><h2>${esc(b.title)}</h2></div>`:"";
  if(b.type==="ask"){const ask=q=>askChat(`About my "${t.title}" tab${t.about?` (${t.about})`:""}: ${q}`,q);   // the app's own ask bar
    return aiAsk({id:`ctA${preview?"p":""}${i}`,ph:b.placeholder||`Ask ${name()}`,chips:(b.ideas||[]).map(x=>({label:x,fn:()=>preview||ask(x)})),go:q=>preview||ask(q)});}
  if(b.type==="checklist"){const done=new Set(v.done||[]);return `${ttl}<div class="list">${b.items.map((x,k)=>`<button class="row tap ct-chk ${done.has(k)?"on":""}" data-ctchk="${i}|${k}"><span class="g-chk ${done.has(k)?"on":""}">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}</span><span class="txt"><b style="font-weight:400">${esc(x)}</b></span></button>`).join("")}</div>`;}
  if(b.type==="counter"){const n=v.today||0,g=b.goal;return `${ttl}<div class="ct-count"><div><b>${n}</b><small>${esc(b.unit||"")}${g?` of ${g}`:""} today</small>${g?`<div class="cal-bar"><i style="width:${Math.min(100,n/g*100)}%;background:${ctColor(t)}"></i></div>`:""}</div>
      <span class="ct-cbtn"><button class="pill-btn" data-ctcnt="${i}|-1" aria-label="One less">−</button><button class="pill-btn fill" data-ctcnt="${i}|1" aria-label="One more" style="background:${ctColor(t)}">+</button></span></div>`;}
  if(b.type==="notes")return `${ttl}<div class="list" style="padding:10px 14px"><textarea class="ct-notes" data-ctnote="${i}" rows="4" placeholder="Write here…" ${preview?"disabled":""}>${esc(v.text||"")}</textarea></div>`;
  if(b.type==="data"){if(preview)return `${ttl}<div class="list"><div class="empty">${esc((CT_SRC[b.source]||"")+" will show here")}</div></div>`;
    if(v.kind==="chart"){const P=v.points||[];if(!P.length)return `${ttl}<div class="list"><div class="empty">${esc(v.empty||"Nothing yet")}</div></div>`;
      const mx=Math.max(...P.map(p=>p.value||0))||1,W=340,H=110,bw=W/P.length;
      return `${ttl}<div class="cal-box"><div class="cal-avg"><b>${(+(v.latest??P[P.length-1].value)).toLocaleString()}</b> ${esc(v.unit||"")}${v.avg7!=null?` · 7-day average ${(+v.avg7).toLocaleString()}`:""}</div>
        <svg class="cal-ch" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="height:110px">${P.map((p,k)=>`<rect x="${(k*bw+bw*.15).toFixed(1)}" y="${(H-(p.value||0)/mx*H).toFixed(1)}" width="${(bw*.7).toFixed(1)}" height="${((p.value||0)/mx*H).toFixed(1)}" rx="2" fill="${ctColor(t)}"/>`).join("")}</svg></div>`;}
    const R=v.rows||[];return `${ttl}<div class="list">${R.length?R.map(r=>`<${r.url?`a class="row tap" href="${esc(r.url)}" target="_blank" rel="noopener"`:'div class="row"'}><span class="txt"><b style="font-weight:400">${esc(r.title)}</b>${r.sub?`<small>${esc(r.sub)}</small>`:""}</span></${r.url?"a":"div"}>`).join(""):`<div class="empty">${esc(v.empty||"Nothing right now")}</div>`}</div>`;}
  return "";}
const CT_WHEN={always:"Always",weekdays:"Weekdays",weekend:"Weekends",mornings:"Mornings",evenings:"Evenings"};
const CT_SRC={steps:"Your steps",sleep:"Your sleep",exercise:"Your exercise",resting:"Your resting heart rate",weight:"Your weight",energy:"Your active energy",calendar_today:"Today's events",calendar_week:"This week's events",meals_today:"Today's meals",kcal_week:"Your calories",goals_today:"Today's goals",mail_important:"Emails that matter",news_today:"Today's news"};
function ctPageHTML(t,vals,preview){const B=t.blocks.map((b,i)=>[b,i]),first=B[0]&&B[0][0].type==="ask"?B.shift():null;   // an ask block first sits under the title, like every tab
  return `<div class="large">${esc(t.title)}</div>${first?ctBlockHTML(t,first[0],first[1],{},preview):""}
  ${B.map(([b,i])=>`<div class="section">${ctBlockHTML(t,b,i,(vals||[])[i]||{},preview)}</div>`).join("")}`;}
async function loadCTab(){
  const el=$("#v-ct"),id=(location.hash.match(/^#\/t\/(t[0-9a-f]{8})/)||[])[1];let t;
  try{t=await api("/api/ctabs/"+id);}catch(e){el.innerHTML=`<div class="large">Tab</div>${failHTML(e)}`;failBind(el,()=>loadCTab());return;}
  if(location.hash!=="#/t/"+id)return;CT.cur=t;
  el.innerHTML=ctPageHTML(t,t.values)+`<div class="section"><div class="list"><button class="row tap" id="ctWhen"><span class="txt"><b style="font-weight:400">On Home</b></span><span class="val">${CT_WHEN[t.when]||"Off"}</span>${CHEV}</button><button class="row tap" id="ctEdit"><span class="txt"><b style="color:var(--tint);font-weight:400">Change This Tab…</b></span>${CHEV}</button></div>
    ${t.permissions.length?`<p class="foot">Reads: ${esc(t.permissions.join(", "))}. Nothing else, and nothing leaves your Mac.</p>`:""}</div><div style="height:28px"></div>`;
  ctBind(el,t);paint();ctNav();
}
function ctBind(el,t){
  const st=async(block,kind,value)=>{try{const v=await post(`/api/ctabs/${t.id}/state`,{block,kind,value});return v;}catch(e){toast(e.message);}};
  el.querySelectorAll("[data-ctchk]").forEach(b=>b.onclick=async()=>{const [i,k]=b.dataset.ctchk.split("|").map(Number);const on=!b.classList.contains("on");
    b.classList.toggle("on",on);b.querySelector(".g-chk").classList.toggle("on",on);try{navigator.vibrate?.(8);}catch{}
    const v=await st(i,"check",k);if(v&&(v.values[i].done||[]).length===t.blocks[i].items.length&&on)confetti();});
  el.querySelectorAll("[data-ctcnt]").forEach(b=>b.onclick=async()=>{const [i,d]=b.dataset.ctcnt.split("|").map(Number);const v=await st(i,"count",d);if(v){const g=t.blocks[i].goal;
    const box=b.closest(".section");box.innerHTML=ctBlockHTML(t,t.blocks[i],i,v.values[i]);ctBind(box,t);if(g&&v.values[i].today===g&&d>0)confetti();}});
  el.querySelectorAll("[data-ctnote]").forEach(x=>{let tm=0;x.oninput=()=>{clearTimeout(tm);tm=setTimeout(()=>st(+x.dataset.ctnote,"notes",x.value),600);};});
  const wh=el.querySelector("#ctWhen");if(wh)wh.onclick=()=>actionSheet({title:"On Home",message:"It shows up on Home by itself at these times.",   // a weekday planner gives way to weekend plans on Saturday
    actions:[...Object.entries({...CT_WHEN,"":"Off"}).map(([k,l])=>({label:(t.when||"")===k?l+" ✓":l,fn:async()=>{try{await post("/api/ctabs",{tab:{...t,when:k},id:t.id});await ctLoad();loadCTab();}catch(e){toast(e.message);}}})),{label:"Cancel",style:"cancel"}]});
  const ed=el.querySelector("#ctEdit");if(ed)ed.onclick=()=>actionSheet({title:t.title,actions:[{label:"Change It…",fn:()=>ctNew(t)},
    {label:"Remove Tab",style:"destructive",fn:()=>actionSheet({title:`Remove "${t.title}"?`,message:"What you put in it goes too.",actions:[{label:"Remove",style:"destructive",fn:async()=>{try{await del("/api/ctabs/"+t.id);await ctLoad();nav("#/dev");}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]})},
    {label:"Cancel",style:"cancel"}]});
}
function ctNew(base){   // say it → see it → add it (with what it reads, in plain words)
  let draft=null,busy=false,err="";
  const body=()=>`<div class="ct-new">
      ${draft?`<div class="ct-prev">${ctPageHTML(draft,[],true)}</div>
        <p class="ct-perm">${draft.reads.length?`This tab reads <b>${esc(draft.reads.map(r=>({health:"your health numbers",calendar:"your calendar",food:"your meals",goals:"your goals",mail:"your important emails",news:"your news briefing"})[r]).join(", "))}</b>. Nothing else, and nothing leaves your Mac.`:"This tab reads none of your data."}${draft.when?` On Home: ${CT_WHEN[draft.when]}.`:""}</p>`
        :`<p class="ct-hint">${base?`What should change in “${esc(base.title)}”?`:"Describe the space you want. For example: <i>a plant care space with a daily watering checklist and notes</i>, or <i>track glasses of water and show my steps</i>. You can change it into a small app later."}</p>`}
      <textarea id="ctText" rows="3" placeholder="${draft?"Change something…":"What should the space do?"}" ${busy?"disabled":""}></textarea>
      ${err?`<p class="ct-err">${esc(err)}</p>`:""}
      <div class="cal-add" style="margin:10px 0 0">${busy?`<button class="pill-btn" disabled><i class="hr-spin"></i> Making it…</button>`
        :`<button class="pill-btn ${draft?"":"fill"}" id="ctMake">${draft?"Change It":"Make It"}</button>${draft?`<button class="pill-btn fill" id="ctAdd">${base?"Save":"Add Tab"}</button>`:""}`}</div></div>`;
  sheet({title:base?"Change Space":"New Space",left:"Cancel",body:body(),onOpen:(sh,close)=>{
    const draw=()=>{sh.querySelector(".sheet-body").innerHTML=body();bind();};
    const bind=()=>{const m=sh.querySelector("#ctMake");if(m)m.onclick=async()=>{const text=sh.querySelector("#ctText").value.trim();if(!text){sh.querySelector("#ctText").focus();return;}
        busy=true;err="";draw();try{const j=await post("/api/ctabs/draft",{text,base:draft||base||undefined});draft=j.tab;}catch(e){err=e.message;}busy=false;draw();};
      const a=sh.querySelector("#ctAdd");if(a)a.onclick=async()=>{a.disabled=true;try{const j=await post("/api/ctabs",{tab:draft,id:base?.id||""});close();confetti();await ctLoad();nav("#/t/"+j.tab.id);toast(base?"Saved":`“${j.tab.title}” is in your sidebar`,true);}catch(e){toast(e.message);a.disabled=false;}};
      const ta=sh.querySelector("#ctText");if(ta&&!busy)setTimeout(()=>ta.focus(),80);};bind();}});
}
// Version: what's installed, the update that's ready (and its countdown), every version before, and Undo. Kept calm:
// one line each, tap one to see what it carried.
const dvWhen=t=>t?new Date(t*1000).toLocaleString("en-US",{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}):"";
function devVersions(d){const H=d.history||[],job=d.job&&!d.job.done?d.job:null,failed=d.job&&d.job.done&&d.job.error?d.job:null;let open=-1;
  const body=()=>`<div class="section" style="margin-top:12px"><div class="list">
      ${job?`<div class="row" style="display:block"><div style="display:flex;justify-content:space-between;margin-bottom:8px"><b>${esc(job.kind==="undo"?"Going back":"Updating")} · ${esc(job.step||"Starting")}</b><span style="color:var(--tint);font-weight:600">${Math.max(1,job.pct||0)}%</span></div><div class="upd-bar"><i style="width:${Math.max(2,job.pct||0)}%"></i></div></div>`
       :d.ready?`<button class="row tap" id="dvUpd"><span class="txt"><b style="color:var(--tint)">Restart &amp; Update</b><small>${d.ready} new change${d.ready>1?"s":""}${d.auto?(d.auto_wait==="tap"?" · needs your tap":d.auto_wait?` · installs by itself once ${esc(d.auto_wait)}`:d.auto_in!=null?` · installs by itself in <span class="dv-cd" data-end="${Date.now()/1000+d.auto_in}">${ago2(d.auto_in)}</span>`:" · installs by itself"):""}</small></span><span class="pill-btn fill">Install</span></button>`
       :`<div class="row"><span class="txt"><b style="font-weight:400">Up to date ✓</b></span></div>`}
      ${failed?`<div class="row"><span class="txt"><b style="color:var(--red);font-weight:400">Last update didn't install</b><small>${esc(failed.error)}</small></span></div>`:""}</div></div>
    ${H.length?`<div class="section">${secH("Installed")}<div class="list">${H.slice(0,20).map((h,i)=>`<button class="row tap dv-v" data-dvv="${i}"><span class="txt"><b style="font-weight:400">${esc(new Date(h.at*1000).toLocaleString("en-US",{weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit",second:"2-digit"}))}${i===0?' <em class="dv-now-tag">Now</em>':""}</b>
        ${open===i?`<small class="dv-sum">${h.by==="undo"?"Went back to the version before":esc((h.changes||[]).join("\n")||h.head||"")}</small><small>${h.by==="auto"?"Installed by itself":h.by==="undo"?"Undo":"Installed by you"}${h.head?" · "+esc(h.head):""}</small>`:""}</span><span class="g-fold ${open===i?"on":""}">${CHEV}</span></button>`).join("")}</div></div>`:""}
    ${d.last&&d.last.backup&&!job?`<div class="section"><div class="list"><button class="row tap" id="dvUndo"><span class="txt"><b style="color:var(--red);font-weight:400">Undo Last Update</b></span></button></div></div>`:""}`;
  sheet({title:"Version",left:"Done",body:body(),onOpen:(sh,close)=>{const bind=()=>{
      sh.querySelectorAll("[data-dvv]").forEach(b=>b.onclick=()=>{const i=+b.dataset.dvv;open=open===i?-1:i;sh.querySelector(".sheet-body").innerHTML=body();bind();});
      const u=sh.querySelector("#dvUpd");if(u)u.onclick=()=>actionSheet({title:"Restart & Update?",message:`The tests run first. Then ${d.ready} change${d.ready>1?"s go":" goes"} into Yolkee on your Mac, the current version is kept, and Yolkee restarts. This phone reloads by itself.`,
        actions:[{label:"Restart & Update",fn:async()=>{try{const j=await withFace(f=>post("/api/dev/update",f));if(j&&j.queued){close();toast("Installs when the developer finishes",true);return;}DV.waitBuild=d.build;close();loadDev();}catch(er){toast(er.message);}}},{label:"Cancel",style:"cancel"}]});
      const un=sh.querySelector("#dvUndo");if(un)un.onclick=()=>actionSheet({title:"Undo the last update?",message:"Yolkee goes back to the version before it and restarts.",
        actions:[{label:"Undo Update",style:"destructive",fn:async()=>{try{await withFace(f=>post("/api/dev/undo",f));DV.waitBuild=d.build;close();loadDev();}catch(er){toast(er.message);}}},{label:"Cancel",style:"cancel"}]});};bind();}});}
// One developer request, all inside the Developer tab: its status (live while it runs), every step, what it said,
// and Reply / Go On / Delete. It never shows up in Chats.
async function devDetail(cid){
  const el=$("#v-dev");let c,d;
  try{[c,d]=await Promise.all([api("/api/chats/"+cid),api("/api/dev")]);}catch(e){el.innerHTML=`<div class="large">Developer</div>${failHTML(e)}`;failBind(el,()=>loadDev());return;}
  if(tab()!=="dev"||location.hash!=="#/dev/"+cid)return;
  const it=(d.items||[]).find(i=>i.chat===+cid)||{title:c.chat?.title||"Change",status:"done",started:0};
  const msgs=c.messages||[], live=msgs.some(m=>["queued","running"].includes(m.status));
  devNote(d);if(it.unread&&!live){it.unread=false;post(`/api/chats/${cid}/seen`).catch(()=>{});updateBadges();}   // you've seen its news: the +1 goes, on every device
  const badge=live?`<span class="dv-live" data-since="${it.started}">Working · ${ago2(Date.now()/1000-it.started)}</span>`
    :it.status==="need_me"?`<span style="color:var(--orange)">Needs you</span>`:it.installed?"Installed ✓":`<span style="color:var(--green)">Done ✓</span>`;
  const turn=(m,i)=>{const asked=i===0?it.title:m.prompt;const steps=(m.steps||[]).filter(s=>s.kind==="tool"&&s.text);
    const said=["queued","running"].includes(m.status)?"":parseCards(m.result||m.error_text||"").text;
    const pics=(m.attachments||[]).filter(a=>/\.(png|jpe?g|gif|webp|heic|heif)$/i.test(a.name||""));
    return `<div class="dv-turn">${pics.length?`<div class="dv-pics">${pics.map(a=>`<a href="${esc(a.url)}" target="_blank" rel="noopener"><img src="${esc(a.url)}" alt="${esc(a.name)}" loading="lazy"></a>`).join("")}</div>`:""}<div class="dv-q">${esc(asked)}</div>
      ${steps.length?`<details class="dv-steps" ${["queued","running"].includes(m.status)?"open":""}><summary>${steps.length} step${steps.length>1?"s":""}</summary>${steps.map(s=>`<div>${esc(s.text)}</div>`).join("")}</details>`:""}
      ${["queued","running"].includes(m.status)?`<div class="dv-now"><i class="hr-spin"></i><span style="flex:1">${esc(steps.length?steps[steps.length-1].text:m.status==="queued"&&i>0?"Up next":"Starting…")}</span><button class="pill-btn" data-dvstop="${m.id}">Stop</button></div>`:""}
      ${said?`<div class="dv-a">${linkify(said)}</div>`:""}</div>`;};
  el.innerHTML=`<div class="dv-head"><button class="navbtn" id="dvBack">‹ Developer</button></div>
    <div class="section"><div class="list"><div class="row"><span class="txt"><b>${esc(it.title)}</b><small>${badge}</small></span></div></div></div>
    <div class="section">${msgs.map(turn).join("")}</div>
    ${it.status==="need_me"&&!live?`<div class="section"><div class="list"><button class="row tap" id="dvGoOn"><span class="txt"><b style="color:var(--tint)">Go On</b></span></button></div></div>`:""}
    <div class="section"><div class="list"><button class="row tap" id="dvDel"><span class="txt"><b style="color:var(--red)">Delete This Request</b><small>What it already saved stays in the source folder</small></span></button></div></div>`;
  $("#dvBack").onclick=()=>nav("#/dev");
  el.querySelectorAll("[data-dvstop]").forEach(b=>b.onclick=async()=>{b.disabled=true;try{await post(`/api/tasks/${b.dataset.dvstop}/stop`);toast("Stopped",true);setTimeout(()=>devDetail(cid),800);}catch(er){toast(er.message);b.disabled=false;}});
  const say=t=>post("/api/tasks",{prompt:t,chat_id:+cid}).then(()=>devDetail(cid)).catch(er=>toast(er.message));
  DV.live=live;   // the field at the bottom answers this request (see submit)
  const g=$("#dvGoOn");if(g)g.onclick=()=>say("Go ahead: run the tests with yolkee-dev test, fix anything that fails, then save with yolkee-dev save.");
  $("#dvDel").onclick=()=>actionSheet({title:"Delete this request?",message:live?"It's still working; it stops first.":"",actions:[{label:"Delete",style:"destructive",fn:async()=>{
    try{await del("/api/dev/"+cid);toast("Deleted",true);nav("#/dev");}catch(er){toast(er.message);}}},{label:"Cancel",style:"cancel"}]});
  clearInterval(DV.timer);DV.timer=setInterval(()=>{if(tab()!=="dev"){clearInterval(DV.timer);return;}
    document.querySelectorAll(".dv-live").forEach(x=>x.textContent="Working · "+ago2(Date.now()/1000-(+x.dataset.since)));},1000);
  clearTimeout(DV.poll);if(live)DV.poll=setTimeout(()=>{if(location.hash==="#/dev/"+cid)devDetail(cid);},2500);
}
async function devSheet(){let d;try{d=await api("/api/dev?check=1");}catch(e){toast(e.message);return;}
  const body=()=>`<div class="section" style="margin-top:12px"><div class="list">
      <div class="row"><span class="txt"><b>Developer Mode</b><small>${d.here?"":"Turn it on or off at your Mac"}</small></span>
        <label class="switch"><input type="checkbox" id="dvSw" ${d.on?"checked":""} ${!d.here&&!d.on?"disabled":""}><span></span></label></div>
      ${d.on?`<button class="row tap" id="dvPick" ${d.here?"":"disabled"}><span class="txt"><b>Source Folder</b><small>${esc(d.repo||"Choose your git checkout of Yolkee")}</small></span>${d.here?CHEV:""}</button>
        ${(d.sources||[]).map(s=>`<button class="row tap" data-dvsrc="${esc(s)}"><span class="txt"><b style="font-weight:400">${esc(s.split("/").pop())}</b><small>${esc(s)}</small></span><span class="pill-btn">Use</span></button>`).join("")}
        <div class="row"><span class="txt"><b>Install Updates Automatically</b><small></small></span>
          <label class="switch"><input type="checkbox" id="dvAuto" ${d.auto?"checked":""} ${!d.here&&!d.auto?"disabled":""}><span></span></label></div>
        <div class="row"><span class="txt"><b>Can Use the Web</b><small>${d.here||d.web?"Search and read pages while it works":"Turn it on at your Mac"}</small></span>
          <label class="switch"><input type="checkbox" id="dvWeb" ${d.web?"checked":""} ${!d.here&&!d.web?"disabled":""}><span></span></label></div>
        <button class="row tap" id="dvOpen"><span class="txt"><b style="color:var(--tint)">Open Developer</b></span>${CHEV}</button>`:""}
    </div>
    ${d.on&&d.checks?`<div class="list" style="margin-top:12px" id="dvChecks">${d.checks.map(c=>`<div class="row"><span class="g-ic" style="background:${c.ok?"#34c759":"#ff9f0a"}">${c.ok?"✓":"!"}</span><span class="txt"><b style="font-weight:400">${esc(c.label)}</b>${c.note?`<small>${esc(c.note)}</small>`:""}</span>${c.action==="install_git"&&d.here?`<button class="pill-btn fill" id="dvGit">Install</button>`:""}</div>`).join("")}</div>
      ${d.checks.every(c=>c.ok)?`<p class="foot" style="color:var(--green)">✓ Ready. Send your first change from the Developer tab.</p>`:""}`:""}
    <p class="foot">Your AI sees only that folder: not your chats, mail or health. Nothing changes until you tap Restart &amp; Update (tests first), and Undo puts the last version back.</p>
    <div class="list" style="margin-top:12px">
      <button class="row tap" id="updRow">${ico("upd")}<span class="txt"><b>${d.on?"Version":"Updates"}</b><small id="updSub">${S.upd?.available&&!d.on?`Version ${esc(S.upd.latest)} is ready`:d.on?"Your own build, from Developer":"Up to date"}</small></span>
        ${S.upd?.available&&!d.on?`<span class="pill-btn fill">Update</span>`:CHEV}</button>
      <button class="row tap" id="bugRow">${ico("bug")}<span class="txt"><b>Report a Problem</b><small>Tell ${esc(name())}, it writes it up</small></span>${CHEV}</button>
    </div></div>`;
  sheet({title:"Developer",left:"Done",body:body(),onOpen:(sh,close)=>{const bind=()=>{
      const again=async()=>{try{d=await api("/api/dev?check=1");}catch{}sh.querySelector(".sheet-body").innerHTML=body();bind();};
      sh.querySelector("#dvSw").onchange=async e=>{const on=e.target.checked;try{d=await post("/api/dev",{on});await devFlag();
          toast(on?"✓ Developer mode is on":"Developer mode is off",on);await again();
          if(on&&d.checks&&d.checks.some(c=>!c.ok&&/Setting this up/.test(c.note||"")))setTimeout(()=>{if(sh.isConnected)again();},20000);}
        catch(er){toast(er.message);e.target.checked=!e.target.checked;}};
      const p=sh.querySelector("#dvPick");if(p&&d.here)p.onclick=async()=>{try{await post("/api/dev",{pick:true});await again();}catch(er){toast(er.message);}};
      sh.querySelectorAll("[data-dvsrc]").forEach(b=>b.onclick=async()=>{try{await post("/api/dev",{repo:b.dataset.dvsrc});toast("✓ Source folder set",true);await again();}catch(er){toast(er.message);}});
      const o=sh.querySelector("#dvOpen");if(o)o.onclick=()=>{close();nav("#/dev");};
      sh.querySelector("#updRow").onclick=()=>d.on?devVersions(d):updateFlow();
      sh.querySelector("#bugRow").onclick=()=>{close();problemSheet();};
      const au=sh.querySelector("#dvAuto");if(au)au.onchange=async e=>{const on=e.target.checked;try{d=await post("/api/dev",{auto:on});
          toast(on?"✓ Updates install by themselves":"Updates wait for you",true);await again();}catch(er){toast(er.message);e.target.checked=!on;}};
      const wb=sh.querySelector("#dvWeb");if(wb)wb.onchange=async e=>{const on=e.target.checked;try{d=await post("/api/dev",{web:on});
          toast(on?"✓ It can read the web now":"It stays off the web",true);await again();}catch(er){toast(er.message);e.target.checked=!on;}};
      const gi=sh.querySelector("#dvGit");if(gi)gi.onclick=async()=>{try{await post("/api/dev",{install_git:true});toast("Apple's installer is open on your Mac. Click Install, then come back.",true);
        const wait=async(n)=>{if(!sh.isConnected||n>40)return;await again();if(!(d.checks||[]).find(c=>c.label==="Git"&&!c.ok))return;setTimeout(()=>wait(n+1),15000);};setTimeout(()=>wait(0),15000);}catch(er){toast(er.message);}};};bind();}});}
// When a photo was taken (its EXIF date, else the file's date if it isn't "just now"); null if unknown
async function photoTakenAt(f){
  try{const b=new DataView(await f.slice(0,262144).arrayBuffer());if(b.getUint16(0)!==0xFFD8)throw 0;
    let o=2;while(o<b.byteLength-4){const mk=b.getUint16(o),len=b.getUint16(o+2);
      if(mk===0xFFE1&&b.getUint32(o+4)===0x45786966){const t=o+10,le=b.getUint16(t)===0x4949,u16=x=>b.getUint16(x,le),u32=x=>b.getUint32(x,le);
        const ifd=(start,want)=>{const n=u16(start);for(let i=0;i<n;i++){const e=start+2+i*12;if(u16(e)===want)return e;}return 0;};
        const ex=ifd(t+u32(t+4),0x8769);if(!ex)break;const dt=ifd(t+u32(ex+8),0x9003)||ifd(t+u32(ex+8),0x9004);if(!dt)break;
        let str="";const at=t+u32(dt+8);for(let i=0;i<19;i++)str+=String.fromCharCode(b.getUint8(at+i));
        const m=str.match(/^(\d{4}):(\d\d):(\d\d) (\d\d):(\d\d)/);if(m)return new Date(+m[1],m[2]-1,+m[3],+m[4],+m[5]);break;}
      if((mk&0xFF00)!==0xFF00)break;o+=2+len;}}catch{}
  return f.lastModified&&Date.now()-f.lastModified>120000?new Date(f.lastModified):null;
}
const mealOf=h=>h>=4&&h<11?"Breakfast":h<15?"Lunch":h<17?"Snack":h<22?"Dinner":"Snack";
const isoLocal=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}T${String(d.getHours()).padStart(2,"0")}:${String(d.getMinutes()).padStart(2,"0")}`;
// A photo you chose (not one you just took): which meal, which day, so yesterday's dinner isn't today's 2nd breakfast
function mealWhenSheet(taken){return new Promise(done=>{
  const now=new Date(), t=taken||now, day0=new Date(now.getFullYear(),now.getMonth(),now.getDate()), dt=new Date(t.getFullYear(),t.getMonth(),t.getDate());
  const ago=Math.round((day0-dt)/864e5), days=[["0","Today"],["1","Yesterday"],...(ago>1?[[String(ago),dt.toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"})]]:[])];
  let kind=mealOf(t.getHours()), back=String(Math.max(0,ago)), finished=false;
  const chips=(list,cur,attr)=>list.map(([v,l])=>`<button class="choice ${v===cur?"on":""}" data-${attr}="${esc(v)}">${esc(l)}</button>`).join("");
  sheet({title:"Which Meal?",right:"Log",body:`<div class="section" style="margin-top:12px">${taken?`<p class="foot" style="margin:0 20px 10px">Photo taken ${esc(t.toLocaleString("en-US",{weekday:"short",hour:"numeric",minute:"2-digit"}))}</p>`:""}
      <div class="choices" style="padding:0 16px" id="mwK">${chips([["Breakfast","Breakfast"],["Lunch","Lunch"],["Dinner","Dinner"],["Snack","Snack"]],kind,"mk")}</div>
      <div class="choices" style="padding:12px 16px 0" id="mwD">${chips(days,back,"md")}</div></div>`,
    onOpen:(sh,close)=>{const bind=()=>{sh.querySelectorAll("[data-mk]").forEach(b=>b.onclick=()=>{kind=b.dataset.mk;sh.querySelector("#mwK").innerHTML=chips([["Breakfast","Breakfast"],["Lunch","Lunch"],["Dinner","Dinner"],["Snack","Snack"]],kind,"mk");bind();});
        sh.querySelectorAll("[data-md]").forEach(b=>b.onclick=()=>{back=b.dataset.md;sh.querySelector("#mwD").innerHTML=chips(days,back,"md");bind();});};bind();
      sh.querySelector(".navbtn.l").onclick=()=>{close();if(!finished){finished=true;done(null);}};},
    onRight:()=>{finished=true;const d=new Date(day0);d.setDate(d.getDate()-(+back));
      const hh={Breakfast:8,Lunch:12,Snack:15,Dinner:19}[kind];   // that day: the photo's own time if it fits, else a usual time for the meal
      const at=taken&&String(Math.max(0,ago))===back&&mealOf(t.getHours())===kind?t:new Date(d.getFullYear(),d.getMonth(),d.getDate(),back==="0"&&kind===mealOf(now.getHours())?now.getHours():hh,back==="0"&&kind===mealOf(now.getHours())?now.getMinutes():0);
      done({kind,when:isoLocal(at>now?now:at)});}});});}
function quickMealPick(camera){
  document.getElementById("mealPick")?.remove();
  const inp=document.createElement("input");inp.type="file";inp.accept="image/*";if(camera)inp.setAttribute("capture","environment");
  inp.id="mealPick";inp.hidden=true;document.body.appendChild(inp);   // in the page: iOS reliably hands the photo back
  inp.onchange=async()=>{const f=inp.files[0];inp.remove();if(!f)return;let kind=mealOf(new Date().getHours()), when="";
    if(!camera){const taken=await photoTakenAt(f);   // just taken (the camera in that menu): log it; from earlier: which meal, which day
      if(!(taken&&Math.abs(Date.now()-taken)<20*60e3)){const pick=await mealWhenSheet(taken);if(!pick)return;kind=pick.kind;when=pick.when;}}
    // straight into a new chat: your photo and "Log lunch" show at once, Yolkee starts on it
    setChat(null);history.replaceState(null,"","#/chat");route();
    const url=URL.createObjectURL(f), tempId=-Date.now();S.localPics=S.localPics||{};S.localPics[tempId]={url,file:f};
    const temp={id:tempId,prompt:"Log "+kind.toLowerCase(),label:"Log "+kind.toLowerCase(),status:"running",steps:[],approvals:[],files:[],
      attachments:[],created_at:Date.now()/1000};
    S.msgs=[temp];renderChat();paint();
    // the photo is only read, never kept on the Mac: send a small copy; you can keep the original on your iPhone
    const keep=store.get("yolkee.mealPhotos")==="1", small=keep?f:(await shrinkPhoto(f).catch(()=>null)||f);   // into Photos: the full photo
    try{const r=await fetch("/api/health/meals",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","X-Kind":kind,"X-When":when,"X-Filename":encodeURIComponent("meal.jpg"),"Content-Type":small.type||"image/jpeg"},body:small});
      const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||"Couldn't log it");
      if(j.task)S.localPics[j.task]={...S.localPics[tempId],saved:keep};
      if(j.chat){setChat(j.chat);history.replaceState(null,"","#/chat/"+j.chat);await loadChat();loadSideChats();}}
    catch(e){temp.status="done";temp.result=`I couldn't get your photo to your Mac just now${/reach|network|load failed/i.test(e.message)?" (it looks offline)":""}. Tap Try Again, or tell me what you ate and I'll log it.\n\n\`\`\`cards\n[{"type":"choices","options":["Try Again"]}]\n\`\`\``;
      temp.retryMeal=true;renderChat();}};   // you stay in the chat; Yolkee says what happened
  inp.click();
}
function mealSheet(){
  const kinds=["Breakfast","Lunch","Dinner","Snack"], h=new Date().getHours(), pick=h>=4&&h<11?"Breakfast":h<15?"Lunch":h<17?"Snack":h<22?"Dinner":"Snack";
  let file=null;
  sheet({title:"Log a Meal",left:"Cancel",right:"Log",body:`<div class="me-box">
      <div class="seg" style="margin:12px 0 0">${kinds.map(k=>`<button data-mk="${k}" class="${k===pick?"on":""}">${k}</button>`).join("")}</div>
      <div class="me-sec">What did you eat?</div><textarea class="me-in" id="mlT" rows="3" placeholder="e.g. chicken salad and a latte"></textarea>
      <label class="ml-pick"><input type="file" id="mlF" accept="image/*" hidden><span>${I('<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>')}</span><b id="mlFN">Add a Photo</b></label></div>`,
    onOpen:el=>{el.querySelectorAll("[data-mk]").forEach(b=>b.onclick=()=>el.querySelectorAll("[data-mk]").forEach(x=>x.classList.toggle("on",x===b)));
      el.querySelector("#mlF").onchange=e=>{file=e.target.files[0]||null;el.querySelector("#mlFN").textContent=file?"Photo added ✓":"Add a Photo";};
      setTimeout(()=>el.querySelector("#mlT").focus(),150);},
    onRight:async el=>{const text=el.querySelector("#mlT").value.trim(), kind=el.querySelector("[data-mk].on")?.dataset.mk||pick;
      if(!text&&!file){toast("Say what you ate or add a photo");return false;}
      try{if(file){const r=await fetch("/api/health/meals",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","X-Text":encodeURIComponent(text),"X-Kind":kind,"X-Filename":encodeURIComponent(file.name||"meal.jpg"),"Content-Type":file.type||"image/jpeg"},body:file});
          const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||"Couldn't log it");}
        else await post("/api/health/meals",{text,kind});
        toast("Logged",true);loadHealth();}catch(e){toast(e.message);return false;}}});
}
function healthAllowed(then,otherwise){   // ask once before any AI reads medical records
  if(HR.allowed)return then();
  const ai=aiShort(S.st?.default_ai&&S.st.default_ai!=="auto"?S.st.default_ai:(S.st?.ais||[])[0])||"your AI";
  sheet({title:"",left:"Not Now",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelector(".navbtn.l").onclick=()=>{close();otherwise&&otherwise();};
      el.querySelector("#haGo").onclick=async()=>{try{await post("/api/health/allow",{on:true});HR.allowed=true;close();then();}catch(e){toast(e.message);}};},
    body:guide({title:"Read your records?",sub:`Sent to ${esc(ai)} only when reading it for you.`,
      tile:["#fff",'<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',"#30b566"],
      steps:[["Explains, never diagnoses","Plain words and questions for your doctor"],["Accounts stay read-only","Never sends, books or pays"],["Turn it off anytime","Health → Records"]],
      go:["haGo","Allow"]})});
}
function hxSeries(pts){   // [{t, a, b?}] oldest first; b is the second number (blood pressure 128/84)
  return pts.map(p=>{const m=String(p.value).match(/(-?\d+(?:\.\d+)?)(?:\s*\/\s*(\d+(?:\.\d+)?))?/);
    return m?{t:new Date(p.date+"T12:00").getTime(),a:+m[1],b:m[2]!=null?+m[2]:null,flag:p.flag,date:p.date,value:p.value,unit:p.unit,sources:p.sources||[]}:null;}).filter(Boolean).sort((x,y)=>x.t-y.t);}
function hxRange(r){   // "<100", ">40", "90-120", "90-120/60-80" → bands to shade
  const s=String(r||"").replace(/\s/g,""); if(!s)return [];
  return s.split("/").map(x=>{let m;if((m=x.match(/^<=?(\d+(?:\.\d+)?)/)))return [null,+m[1]];if((m=x.match(/^>=?(\d+(?:\.\d+)?)/)))return [+m[1],null];
    if((m=x.match(/^(\d+(?:\.\d+)?)[-–](\d+(?:\.\d+)?)/)))return [+m[1],+m[2]];return null;}).filter(Boolean);}
function hxSpark(pts){const S=hxSeries(pts);if(S.length<2)return "";const W=64,H=24,v=S.map(x=>x.a),lo=Math.min(...v),hi=Math.max(...v),sp=hi-lo||1,t0=S[0].t,ts=(S[S.length-1].t-t0)||1;
  return `<svg class="hx-spark" viewBox="0 0 ${W} ${H}"><polyline points="${S.map(x=>`${(2+(x.t-t0)/ts*(W-4)).toFixed(1)},${(H-3-(x.a-lo)/sp*(H-6)).toFixed(1)}`).join(" ")}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/></svg>`;}
// One Apple Health number over time, like the Health app: Week · Month · 6 Months · Year · All
const HM_R=[["W","W"],["M","M"],["6M","6M"],["Y","Y"],["All","All Years"]];
function hmFmt(k,v,unit){if(v==null||isNaN(v))return "—";if(k==="sleep"){const h=Math.floor(v),m=Math.round((v-h)*60);return `${h}h ${m}m`;}
  return (+v).toLocaleString("en-US",{maximumFractionDigits:k==="steps"?0:1})+(unit?`<small>${esc(unit)}</small>`:"");}
function hmBuckets(pts,r){   // -> [{t0,t1,label,v,n}]; averages per day, week or month
  const day=s=>new Date(s+"T12:00"), today=new Date(Date.now()-864e5);today.setHours(12,0,0,0);   // whole days only
  const P=pts.map(p=>({t:day(p.day),v:+p.value})).filter(p=>!isNaN(p.v));
  const mk=(t0,t1,label)=>{const xs=P.filter(p=>p.t>=t0&&p.t<t1).map(p=>p.v);return {t0,t1,label,v:xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:null,n:xs.length};};
  const add=(d,n)=>{const x=new Date(d);x.setDate(x.getDate()+n);return x;}, mon=(d,n)=>new Date(d.getFullYear(),d.getMonth()+n,1,12);
  const out=[];
  if(r==="W"||r==="M"){const n=r==="W"?7:30;for(let i=n-1;i>=0;i--){const t=add(today,-i);t.setHours(0,0,0,0);
      out.push(mk(t,add(t,1),r==="W"?t.toLocaleDateString("en-US",{weekday:"narrow"}):String(t.getDate())));}}
  else if(r==="6M"){let t=add(today,-7*25-today.getDay());t.setHours(0,0,0,0);for(let i=0;i<26;i++){out.push(mk(t,add(t,7),t.getDate()<=7?t.toLocaleDateString("en-US",{month:"short"}):""));t=add(t,7);}}
  else if(r==="All"){if(!P.length)return out;for(let y=P[0].t.getFullYear();y<=today.getFullYear();y++){const t0=new Date(y,0,1,0),t1=new Date(y+1,0,1,0);out.push(mk(t0,t1,String(y)));}}   // one bar per year
  else{const first=r==="Y"?mon(today,-11):(P.length?new Date(P[0].t.getFullYear(),P[0].t.getMonth(),1,0):mon(today,-11));let t=new Date(first);t.setHours(0,0,0,0);
    const end=mon(today,1);end.setHours(0,0,0,0);while(t<end){const nx=mon(t,1);nx.setHours(0,0,0,0);out.push(mk(t,nx,r==="Y"?t.toLocaleDateString("en-US",{month:"narrow"}):(t.getMonth()===0?String(t.getFullYear()):"")));t=nx;}}
  return out;}
function hmChart(B,kind,col){
  const W=340,H=210,L=6,R=40,T=10,Bt=24, vals=B.map(b=>b.v).filter(v=>v!=null);
  if(!vals.length)return `<div class="empty" style="padding:60px 0">No data in this range</div>`;
  let hi=Math.max(...vals),lo=kind==="bar"?0:Math.min(...vals);const pad=(hi-lo||hi||1)*.15;hi+=pad;if(kind!=="bar")lo=Math.max(0,lo-pad);
  const n=B.length, bw=(W-L-R)/n, X=i=>L+bw*(i+.5), Y=v=>T+(1-(v-lo)/(hi-lo||1))*(H-T-Bt);
  const nice=v=>v>=1000?Math.round(v/100)*100:v>=10?Math.round(v):Math.round(v*10)/10, ticks=[lo,(lo+hi)/2,hi].map(nice);
  const avg=vals.reduce((a,b)=>a+b,0)/vals.length, every=Math.ceil(n/8);
  const marks=kind==="bar"?B.map((b,i)=>b.v==null?"":`<rect x="${(X(i)-Math.max(1.5,bw*.32)).toFixed(1)}" y="${Y(b.v).toFixed(1)}" width="${Math.max(3,bw*.64).toFixed(1)}" height="${Math.max(1,Y(lo)-Y(b.v)).toFixed(1)}" rx="${Math.min(4,bw*.32).toFixed(1)}" fill="${col}" opacity="${i===B.length-1?1:.78}"/>`).join("")
    :(()=>{const pts=B.map((b,i)=>b.v==null?null:[X(i),Y(b.v)]).filter(Boolean);
      const d=vzSmooth(pts), gid="hmg"+(++VZN);
      return `<defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".25"/><stop offset="1" stop-color="${col}" stop-opacity="0"/></linearGradient></defs>
        <path d="${d}L${pts[pts.length-1][0].toFixed(1)},${(H-Bt).toFixed(1)}L${pts[0][0].toFixed(1)},${(H-Bt).toFixed(1)}Z" fill="url(#${gid})"/>
        <path d="${d}" fill="none" stroke="${col}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`+pts.map((p,i)=>`<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${i===pts.length-1?4:n>40?1.6:2.8}" fill="${i===pts.length-1?col:"var(--cell)"}" stroke="${col}" stroke-width="${n>40&&i!==pts.length-1?0:2}"/>`).join("");})();
  return `<svg class="hm-chart" viewBox="0 0 ${W} ${H}">
    ${ticks.map(v=>`<line class="g" x1="${L}" x2="${W-R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/><text class="yt" x="${W-R+6}" y="${(Y(v)+3.5).toFixed(1)}">${v.toLocaleString()}</text>`).join("")}
    ${B.map((b,i)=>b.label&&(n<=12||i%every===0||/\d{4}/.test(b.label))?`<text class="xt" x="${X(i).toFixed(1)}" y="${H-7}">${esc(b.label)}</text>`:"").join("")}
    <line class="avg" x1="${L}" x2="${W-R}" y1="${Y(avg).toFixed(1)}" y2="${Y(avg).toFixed(1)}" stroke="${col}"/>
    ${marks}<line class="sel" id="hmSel" x1="0" x2="0" y1="${T}" y2="${H-Bt}" visibility="hidden"/>
    <rect id="hmHit" x="${L}" y="0" width="${W-L-R}" height="${H}" fill="transparent"/></svg>`;}
async function metricSheet(k){
  let D;try{D=await api("/api/health/metric/"+k);}catch(e){return toast(e.message);}
  const col=HCOL[k]||"#ff2d55", unit=k==="sleep"?"":D.unit, today=ymd(new Date());
  const has=D.points.length, span=has?(Date.now()-new Date(D.points[0].day+"T12:00"))/864e5:0;
  S.hmR=S.hmR&&(S.hmR!=="All"||span>365)?S.hmR:(span>730?"All":span>200?"6M":span>31?"M":"W");   // long history: start with the years
  const rng=(a,b)=>{const f=d=>d.toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"});const e=new Date(Math.min(b-864e5,Date.now()-864e5));return a&&b?(f(a)===f(e)?f(a):`${f(a)} – ${f(e)}`):"";};
  sheet({title:"",left:"Done",share:el=>{const tx=q=>(el.querySelector(q)?.textContent||"").trim(), adv=metricAdvice(k,D), mm=adv.match(/(up|down) (\d+)% from/);
      shareReport({eyebrow:D.label,color:/^#[0-9a-f]{6}$/i.test(col)?col:"#ff7a45",svg:el.querySelector("#hmBox svg"),
        headline:[mm?`${mm[1]==="up"?"Up":"Down"} ${mm[2]}% from usual.`:`Your ${D.label.toLowerCase()}.`,/right way/.test(adv)?"Moving the right way.":/wrong way/.test(adv)?"Worth a small change.":/steady|same/.test(adv)?"Nice and steady.":""].filter(Boolean),
        hero:{value:tx("#hmBig").replace(/\s+/g," "),caption:[tx("#hmEye"),tx("#hmWhen")].filter(Boolean).join(" · ")},
        stats:[...el.querySelectorAll("#hmStats>div")].map(d=>[d.querySelector("small").textContent,d.querySelector("b").textContent.trim()]).filter(x=>x[0]!=="Latest"),advice:adv});},
    onOpen:el=>{el.classList.add("pg-sheet");
      const draw=()=>{const B=hmBuckets(D.points,S.hmR), vs=B.filter(b=>b.v!=null), avg=vs.length?vs.reduce((a,b)=>a+b.v,0)/vs.length:null;
        const head=(eye,v,when)=>{el.querySelector("#hmEye").textContent=eye;el.querySelector("#hmBig").innerHTML=hmFmt(k,v,unit);el.querySelector("#hmWhen").textContent=when;};
        const per=S.hmR==="W"||S.hmR==="M"?"":" per day", avgEye=D.kind==="bar"?"Daily average":"Average";
        const reset=()=>head(avgEye,avg,rng(B[0]?.t0,B[B.length-1]?.t1));
        el.querySelector("#hmBox").innerHTML=hmChart(B,D.kind,col);reset();
        const all=D.points.map(p=>+p.value), last=D.points[D.points.length-1];
        el.querySelector("#hmStats").innerHTML=has?`<div><small>Latest</small><b>${hmFmt(k,last.value,"")}</b></div><div><small>Lowest</small><b>${hmFmt(k,vs.length?Math.min(...vs.map(b=>b.v)):null,"")}</b></div><div><small>Highest</small><b>${hmFmt(k,vs.length?Math.max(...vs.map(b=>b.v)):null,"")}</b></div>`:"";
        el.querySelectorAll("[data-hmr]").forEach(b=>b.classList.toggle("on",b.dataset.hmr===S.hmR));
        const hit=el.querySelector("#hmHit"), sel=el.querySelector("#hmSel"); if(!hit)return;
        const pick=ev=>{const svg=hit.ownerSVGElement, r=svg.getBoundingClientRect(), x=(ev.clientX-r.left)/r.width*340, bw=(340-46)/B.length, i=Math.max(0,Math.min(B.length-1,Math.floor((x-6)/bw))), b=B[i];
          if(!b||b.v==null)return; sel.setAttribute("x1",6+bw*(i+.5));sel.setAttribute("x2",6+bw*(i+.5));sel.setAttribute("visibility","visible");
          head(S.hmR==="W"||S.hmR==="M"?(D.kind==="bar"?"Total":"Average"):avgEye+per.replace(" per day",""),b.v,rng(b.t0,b.t1));};
        hit.onpointermove=pick;hit.onpointerdown=pick;hit.onpointerleave=()=>{sel.setAttribute("visibility","hidden");reset();};};
      el.querySelectorAll("[data-hmr]").forEach(b=>b.onclick=()=>{S.hmR=b.dataset.hmr;draw();});
      el.querySelector("#hmAsk").onclick=()=>{[...document.querySelectorAll(".sheet")].pop()?.querySelector(".navbtn.l")?.click();
        const B=hmBuckets(D.points,"M").filter(b=>b.v!=null);
        healthAllowed(()=>askChat(`Look at my ${D.label.toLowerCase()} from Apple Health (${D.points.slice(-60).map(p=>p.day+": "+p.value).join("; ")}). What's the trend, is it healthy, and one thing I could do?`));};
      draw();},
    body:`<div class="pg"><div class="pg-top"><h1 class="pg-title" style="color:${col}">${esc(D.label)}</h1></div>
      <div class="seg hm-seg">${HM_R.map(([r,l])=>`<button data-hmr="${r}">${l}</button>`).join("")}</div>
      <div class="hm-eye" id="hmEye"></div><div class="hm-big" id="hmBig"></div><div class="hm-when" id="hmWhen"></div>
      <div id="hmBox"></div><div class="hm-stats" id="hmStats"></div>
      <button class="hs-go" id="hmAsk" style="margin-top:22px">Ask ${esc(name())}</button></div>`});
}
function hxChart(pts,range){   // a lab value over time: soft normal band, smooth line, out-of-range points in red, tap a point
  const S=hxSeries(pts); if(S.length<2)return "";
  const W=340,H=210,L=10,R=44,T=26,B=28, two=S.some(x=>x.b!=null), bands=hxRange(range), id="hx"+(++VZN);
  let vals=S.flatMap(x=>[x.a,x.b]).filter(v=>v!=null); bands.slice(0,two?2:1).forEach(([a,b])=>{if(a!=null)vals.push(a);if(b!=null)vals.push(b);});
  let lo=Math.min(...vals),hi=Math.max(...vals);
  const step=(()=>{const raw=(hi-lo||Math.abs(hi)||1)/3,p=Math.pow(10,Math.floor(Math.log10(raw))),m=raw/p;return (m<=1?1:m<=2?2:m<=2.5?2.5:m<=5?5:10)*p;})();
  lo=Math.max(vals.every(v=>v>=0)?0:-Infinity,Math.floor((lo-step*.4)/step)*step);hi=Math.ceil((hi+step*.4)/step)*step;
  const t0=S[0].t,t1=S[S.length-1].t,ts=(t1-t0)||1, X=t=>L+12+(t-t0)/ts*(W-L-R-24), Y=v=>T+(1-(v-lo)/(hi-lo))*(H-T-B);
  const nice=v=>Math.abs(v)>=100?Math.round(v):Math.abs(v)>=10?Math.round(v*10)/10:Math.round(v*100)/100;
  const ticks=[];for(let v=lo;v<=hi+step/1e6;v+=step)ticks.push(v);
  const fmt=t=>new Date(t).toLocaleDateString("en-US",{month:"short",year:"numeric"});
  const xt=S.length>2?[S[0],S[S.length-1]]:S;
  const band=bands.slice(0,1).map(([a,b])=>{const y1=Y(b!=null?Math.min(b,hi):hi),y2=Y(a!=null?Math.max(a,lo):lo);
    return `<rect x="${L}" y="${y1.toFixed(1)}" width="${W-L-R}" height="${Math.max(0,y2-y1).toFixed(1)}" rx="6" class="hx-band"/>`;}).join("");
  const path=k=>{const P=S.filter(x=>x[k]!=null).map(x=>[X(x.t),Y(x[k])]);return {P,d:vzSmooth(P)};};
  const col=k=>k==="a"?"var(--tint)":"#5e5ce6";
  const series=k=>{const {P,d}=path(k);if(!P.length)return "";
    return `${k==="a"&&!two?`<path d="${d}L${P[P.length-1][0].toFixed(1)},${H-B}L${P[0][0].toFixed(1)},${H-B}Z" fill="url(#${id})"/>`:""}
      <path d="${d}" fill="none" stroke="${col(k)}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>`;};
  const dots=k=>S.map((x,i)=>x[k]==null?"":`<g class="hx-pt" data-pt="${i}"><circle cx="${X(x.t).toFixed(1)}" cy="${Y(x[k]).toFixed(1)}" r="16" class="hx-hit"/>
      <circle cx="${X(x.t).toFixed(1)}" cy="${Y(x[k]).toFixed(1)}" r="${i===S.length-1?5.5:4.5}" class="hx-dot ${["high","low","abnormal"].includes(x.flag)?"bad":""}" style="--c:${col(k)}"/>
      ${S.length<=6&&!two?`<text x="${X(x.t).toFixed(1)}" y="${(Y(x[k])-12).toFixed(1)}" class="hx-lab">${nice(x[k])}</text>`:""}</g>`).join("");
  return `<svg class="hx-chart" viewBox="0 0 ${W} ${H}"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--tint)" stop-opacity=".18"/><stop offset="1" stop-color="var(--tint)" stop-opacity="0"/></linearGradient></defs>
    ${ticks.map(v=>`<line x1="${L}" x2="${W-R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" class="hx-grid"/><text x="${W-R+8}" y="${(Y(v)+3.5).toFixed(1)}" class="hx-yt">${nice(v)}</text>`).join("")}
    ${band}${bands.length?`<text x="${L+8}" y="${(Y(bands[0][1]!=null?Math.min(bands[0][1],hi):hi)+14).toFixed(1)}" class="hx-bandl">Normal</text>`:""}
    ${series("a")}${two?series("b"):""}${dots("a")}${two?dots("b"):""}
    ${xt.map((x,i)=>`<text x="${X(x.t).toFixed(1)}" y="${H-8}" class="hx-xt" style="text-anchor:${xt.length>1?(i===0?"start":"end"):"middle"}">${fmt(x.t)}</text>`).join("")}</svg>
    ${two?`<div class="hx-key"><span><i style="background:var(--tint)"></i>Top number</span><span><i style="background:#5e5ce6"></i>Bottom number</span></div>`:""}`;
}
// Every test, one line each (all labs together); tap one for its trend
async function allResultsSheet(){
  let miss=0; try{miss=(await api("/api/health/results")).missing_ranges||0;}catch{}
  const G=(HR.summary&&HR.summary.groups)||[]; let only=false;
  const bad=r=>["high","low","abnormal"].includes(r.latest.flag);
  sheet({title:"All Results",left:"Done",onOpen:(el,close)=>{
      const draw=()=>{el.querySelector("#arBody").innerHTML=G.map(g=>{const rows=g.rows.filter(r=>!only||bad(r));if(!rows.length)return "";
          return `<div class="ar-day"><b>${esc(g.group)}</b></div><div class="alist">${rows.map(r=>`<button class="arow" data-ar="${esc(r.key)}"><span class="ar-t"><b>${esc(r.name)}</b>${r.range?`<small>Normal ${esc(r.range)}</small>`:""}</span>
            <span class="hx-v ${r.latest.flag}">${esc(r.latest.value)}<small>${esc(r.latest.unit||r.unit||"")}</small></span>${CHEV}</button>`).join("")}</div>`;}).join("")||`<div class="empty">Nothing out of range.</div>`;
        el.querySelectorAll("[data-only]").forEach(b=>b.classList.toggle("on",(b.dataset.only==="1")===only));
        el.querySelectorAll("[data-ar]").forEach(b=>b.onclick=()=>{const r=G.flatMap(g=>g.rows).find(x=>x.key===b.dataset.ar);if(r){close();setTimeout(()=>historySheet(r,hDate),320);}});};
      el.querySelectorAll("[data-only]").forEach(b=>b.onclick=()=>{only=b.dataset.only==="1";draw();});
      const t=el.querySelector("#arTidy");if(t)t.onclick=()=>healthAllowed(async()=>{try{const j=await post("/api/health/records/tidy",{});nav("#/chat/"+j.chat);}catch(e){toast(e.message);}});
      draw();},
    body:`<div class="seg" style="margin:12px 16px 0"><button data-only="0">All</button><button data-only="1">Out of Range</button></div>
      ${miss?`<button class="hme-ask" id="arTidy"><span>${I('<path d="M4 7h16M7 12h10M10 17h4"/>')}</span><b>Tidy my records</b><small>${miss} without a range</small>${CHEV}</button>`:""}
      <div id="arBody" style="padding-bottom:20px"></div>`});
}

