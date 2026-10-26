/* ---------- Tasks: what Yolkee is working on right now, and the things it keeps doing for you (jobs.py) ----------
   Working Now: each running task with its live page if it's on the web; tap one for its chat. Keeps Going: a cheap-
   fare watch, a post every week… each runs in its own chat and only tells you when there's something new. */
const TASK_IDEAS=[
  {t:"Cheap flights",every:"hours",p:"Watch flights from Boston to Shanghai in the next two months. Tell me when a round trip is under $700, with the dates, airline and link."},
  {t:"Xiaohongshu post",every:"weekly",at:"10:00",p:"Write a Xiaohongshu post about what I've been working on this week: a catchy title, a short warm body with emoji, and hashtags. Show me the draft; don't post it."},
  {t:"WeChat article",every:"weekly",at:"09:00",p:"Draft a WeChat Official Account article on a topic I care about this week: title, a hook, three short sections and a summary. Show me the draft; don't publish it."},
  {t:"Price drop",every:"daily",at:"09:00",p:"Check the price of the item I name on its store page every day and tell me when it drops."}];
let TSK=null;
async function loadTasks(){
  const el=$("#v-tasks");
  try{TSK=await api("/api/jobs");}catch(e){el.innerHTML=`<div class="large">Tasks</div>${failHTML(e)}`;failBind(el,()=>loadTasks());return;}
  const W=TSK.working||[], J=TSK.jobs||[], Wt=TSK.watches||[];
  const shot=t=>t.web?`<span class="tk-shot" data-tkshot="${t.id}"><img alt=""></span>`:`<span class="tk-dot ${t.status==="awaiting_approval"?"ask":""}"></span>`;
  el.innerHTML=`<div class="large">Tasks</div>
    ${W.length?`<div class="section">${secH("Working Now")}<div class="list">${W.map(t=>`<a class="row tap tk-row" href="#/chat/${t.chat_id}">${shot(t)}
      <span class="txt"><b>${esc(t.title)}</b><small>${esc(t.status==="awaiting_approval"?"Waiting for your OK":t.status==="queued"?"Waiting to start":t.step||"Working…")}</small></span>
      <svg class="chev" viewBox="0 0 8 14"><path d="M1 1l6 6-6 6" stroke="currentColor" stroke-width="2" fill="none"/></svg></a>`).join("")}</div></div>`:""}
    <div class="section">${secH("Keeps Going")}<div class="list">
      ${J.map(j=>`<button class="row tap tk-row" data-job="${esc(j.id)}"><span class="tk-dot ${j.on?"on":""}"></span>
        <span class="txt"><b>${esc(j.title)}</b><small>${esc(j.on?j.when:"Paused")}${j.last?" · "+esc(j.last.replace(/\s+/g," ").slice(0,70)):""}</small></span>
        <svg class="chev" viewBox="0 0 8 14"><path d="M1 1l6 6-6 6" stroke="currentColor" stroke-width="2" fill="none"/></svg></button>`).join("")}
      ${Wt.map(w=>`<div class="row tk-row"><span class="tk-dot on"></span><span class="txt"><b>${esc(w.label)}</b><small>${w.kind==="below"?`Under $${esc(w.value)}`:w.kind==="text"?`Says “${esc(w.value)}”`:"Any change"}</small></span>
        <button class="pill-btn" data-wstop="${esc(w.id)}">Stop</button></div>`).join("")}
      <button class="row tap" id="tkNew"><span class="txt"><b style="color:var(--tint)">New Task</b></span></button></div>
      ${J.length||Wt.length?"":`<div class="tk-ideas">${TASK_IDEAS.map((x,i)=>`<button class="chip" data-tkidea="${i}">${esc(x.t)}</button>`).join("")}</div>`}</div>`;
  el.querySelector("#tkNew").onclick=()=>taskNew();
  el.querySelectorAll("[data-tkidea]").forEach(b=>b.onclick=()=>taskNew(TASK_IDEAS[+b.dataset.tkidea]));
  el.querySelectorAll("[data-job]").forEach(b=>b.onclick=()=>taskMenu(J.find(j=>j.id===b.dataset.job)));
  el.querySelectorAll("[data-wstop]").forEach(b=>b.onclick=async()=>{b.disabled=true;try{await del("/api/watches/"+b.dataset.wstop);loadTasks();}catch(e){toast(e.message);b.disabled=false;}});
  tasksLive(el);
  clearTimeout(S.tkT);if(W.length)S.tkT=setTimeout(()=>{if(tab()==="tasks"&&!document.hidden)loadTasks();},8000);   // stays current while open
}
async function tasksLive(el){   // the live page of each web task, small, refreshed while you look
  if(S.tkLive)return;S.tkLive=true;
  try{while(tab()==="tasks"&&el.querySelector("[data-tkshot]")){
    for(const b of el.querySelectorAll("[data-tkshot]")){try{const r=await fetch(`/api/browser/taskshot?task=${b.dataset.tkshot}&t=${Date.now()}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
      if(r.ok){const bl=await r.blob();if(bl.size){const i=b.querySelector("img"),old=i.src;i.src=URL.createObjectURL(bl);if(old.startsWith("blob:"))setTimeout(()=>URL.revokeObjectURL(old),2000);}}}catch{}}
    await new Promise(r=>setTimeout(r,document.hidden?5000:2000));}}
  finally{S.tkLive=false;}}
function taskMenu(j){if(!j)return;
  actionSheet({title:j.title,message:j.on?j.when:"Paused",actions:[
    {label:"Run Now",fn:async()=>{try{await post("/api/jobs/"+j.id,{op:"run"});toast("Starting",true);nav("#/chat/"+j.chat_id);}catch(e){toast(e.message);}}},
    {label:"Open Chat",fn:()=>nav("#/chat/"+j.chat_id)},
    {label:j.on?"Pause":"Resume",fn:async()=>{try{await post("/api/jobs/"+j.id,{op:j.on?"pause":"resume"});loadTasks();}catch(e){toast(e.message);}}},
    {label:"Stop for Good",style:"destructive",fn:async()=>{try{await del("/api/jobs/"+j.id);loadTasks();}catch(e){toast(e.message);}}},
    {label:"Cancel",style:"cancel"}]});}
function taskNew(idea){const o=idea||{};let every=o.every||"daily";
  sheet({title:"New Task",right:"Start",body:`<div class="me-box">
      <div class="me-sec">What should ${esc(name())} do?</div><textarea class="me-in" id="tkP" style="min-height:110px;font-family:var(--font)" placeholder="e.g. Watch flights to Shanghai under $700">${esc(o.p||"")}</textarea>
      <div class="me-sec">Name</div><input class="me-in" id="tkT" placeholder="Cheap flights" value="${esc(o.t||"")}" autocomplete="off">
      <div class="me-sec">How often</div><div class="seg" id="tkE">${Object.entries(TSK?.every||{hours:"Every 6 hours",daily:"Every day",weekly:"Every week"}).map(([k,l])=>`<button type="button" data-ev="${k}" class="${k===every?"on":""}">${esc(l.replace("Every ",""))}</button>`).join("")}</div>
      <div id="tkAtW"><div class="me-sec">At</div><input class="me-in" id="tkAt" type="time" value="${esc(o.at||"09:00")}"></div></div>`,
    onOpen:el=>{const paint=()=>{el.querySelectorAll("[data-ev]").forEach(b=>b.classList.toggle("on",b.dataset.ev===every));el.querySelector("#tkAtW").hidden=every==="hours";};
      el.querySelectorAll("[data-ev]").forEach(b=>b.onclick=()=>{every=b.dataset.ev;paint();});paint();
      if(!idea)setTimeout(()=>el.querySelector("#tkP").focus(),150);},
    onRight:async el=>{const p=el.querySelector("#tkP").value.trim();if(!p){toast("Say what to do");return false;}
      const t=el.querySelector("#tkT").value.trim()||p.split(/[.,。，\n]/)[0].slice(0,40);
      try{const j=await post("/api/jobs",{title:t,prompt:p,every,at:el.querySelector("#tkAt").value,chat_id:null});setChat?.(j.chat_id);nav("#/chat/"+j.chat_id);}
      catch(e){toast(e.message);return false;}}});}
/* a task's own chat: a header that says it's a task (what, how often, next run) with Run Now and more; each run
   is a small line in the middle instead of a message from you */
S.jobsAll=null;S.jobsAt=0;
function jobOf(cid){if(!cid)return null;if(Date.now()-S.jobsAt>60000&&!S.jobsBusy){S.jobsBusy=true;
    api("/api/jobs").then(j=>{const had=JSON.stringify(S.jobsAll);S.jobsAll=j.jobs||[];S.jobsAt=Date.now();if(had!==JSON.stringify(S.jobsAll)&&tab()==="chat")renderChat();}).catch(()=>{}).finally(()=>{S.jobsBusy=false;});}
  return (S.jobsAll||[]).find(j=>+j.chat_id===+cid)||null;}
function taskHead(j){const nx=j.next_at?new Date(j.next_at*1000):null,today=nx&&nx.toDateString()===new Date().toDateString();
  const next=!j.on?"Paused":nx?`Next ${today?"":nx.toLocaleDateString("en-US",{weekday:"short"})+" "}${nx.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})}`:"";
  return `<div class="tk-head ${j.on?"":"off"}"><span class="tk-ic">${I('<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>')}</span>
    <div class="tk-hx"><small>Task</small><b>${esc(j.title)}</b><em>${esc(j.when)}${next?" · "+esc(next):""}</em></div>
    <button class="tk-hb" data-tkrun>Run Now</button><button class="tk-hm" data-tkmore aria-label="More">${I('<circle cx="5" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="19" cy="12" r="1.6" fill="currentColor"/>')}</button></div>`;}
function bindTaskHead(el,j){const r=el.querySelector("[data-tkrun]");if(r)r.onclick=async()=>{r.disabled=true;try{await post("/api/jobs/"+j.id,{op:"run"});toast("Starting",true);S.jobsAt=0;setTimeout(()=>loadChat(),1500);}catch(e){toast(e.message);}r.disabled=false;};
  const m=el.querySelector("[data-tkmore]");if(m)m.onclick=()=>actionSheet({title:j.title,actions:[
    {label:j.on?"Pause":"Resume",fn:async()=>{try{await post("/api/jobs/"+j.id,{op:j.on?"pause":"resume"});S.jobsAt=0;jobOf(j.chat_id);}catch(e){toast(e.message);}}},
    {label:"All Tasks",fn:()=>nav("#/tasks")},
    {label:"Stop for Good",style:"destructive",fn:async()=>{try{await del("/api/jobs/"+j.id);S.jobsAt=0;S.jobsAll=(S.jobsAll||[]).filter(x=>x.id!==j.id);renderChat();}catch(e){toast(e.message);}}},
    {label:"Cancel",style:"cancel"}]});}
