/* ---------- Tasks: everything Yolkee is doing for you, in one place (jobs.py, watch.py, the running tasks) ----------
   Needs You first (an OK it's waiting for), then what's working now (web tasks show their live page), what keeps going
   on a schedule (a tap on the switch pauses it), what it's watching, and what it finished today. Each opens its chat. */
const TASK_IDEAS=[
  {e:"✈️",t:"Flight deals",every:"hours",p:"Watch round-trip flights from my home airport to a city I name, over the next two months. Tell me when one is well under the usual price, with the dates, airline and link."},
  {e:"🏷️",t:"Price drop",every:"daily",at:"09:00",p:"Every day, check the price of the item I name on its store page and tell me when it drops."},
  {e:"📦",t:"Back in stock",every:"hours",p:"Check the product page I name and tell me as soon as it's back in stock, with the link."},
  {e:"🗓️",t:"Plan my week",every:"weekly",day:"mon",at:"08:00",p:"Look at my calendar and email and give me a short plan for the week: what's fixed, what's due, and where I have free time."},
  {e:"💸",t:"Spending recap",every:"weekly",day:"sun",at:"18:00",p:"Sum up what I spent this week by category, compared with a usual week, and flag anything unusual."},
  {e:"📝",t:"Weekly wins",every:"weekly",day:"fri",at:"16:00",p:"Draft a short recap of what I got done this week from my calendar, email and notes. Show me the draft; don't send it."},
  {e:"🏠",t:"New listings",every:"daily",at:"08:00",p:"Check new apartment listings that match what I describe and tell me only the new ones, with price, area and link."},
  {e:"📍",t:"Events near me",every:"daily",at:"08:00",p:"EVENTS"}];   // filled in with your city when you pick it (eventsPrompt)
function myCity(){const p=(S.home?.weather?.place||"").split(",")[0].trim();return p;}
function eventsPrompt(){const c=myCity()||"my city";
  return `Find new events happening in ${c} in the next three weeks that fit me: check Luma (lu.ma/${c.toLowerCase().replace(/\s+/g,"")} and its city page), Eventbrite, Meetup and ${c}'s local event calendars, and anything I'm subscribed to by email. `+
    `List them by date, one line each: the name (linked), the day and date, the place, the price (or "free"), and a few words on what it is. Put a ⭐ on the two or three that fit me best (my work, what I care about, the people I'd like to meet) and say why in a few words. `+
    `Only events that are new since you last told me; leave out ones already past or sold out. End with one line offering to register me for any of them.`;}
const TK_DAY={mon:"Monday",tue:"Tuesday",wed:"Wednesday",thu:"Thursday",fri:"Friday",sat:"Saturday",sun:"Sunday"};
const tkTime=at=>{const [h,m]=(at||"09:00").split(":").map(Number);return new Date(2000,0,1,h,m).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}).replace(":00 "," ");};
const tkEvery=o=>o.every==="hours"?"Every few hours":o.every==="weekly"?`${(TK_DAY[o.day]||"Monday").slice(0,3)}s at ${tkTime(o.at)}`:`Every day at ${tkTime(o.at)}`;
function tkIn(ts){const s=ts-Date.now()/1000;if(s<60)return "now";if(s<3600)return `in ${Math.round(s/60)} min`;
  if(s<86400)return `in ${Math.round(s/3600)} h`;return new Date(ts*1000).toLocaleDateString("en-US",{weekday:"short"});}
function tkFor(ts){const m=Math.max(0,Math.round((Date.now()/1000-ts)/60));return m<1?"just now":m<60?`${m} min`:`${Math.floor(m/60)} h ${m%60} min`;}
let TSK=null;
async function loadTasks(){
  const el=$("#v-tasks");
  try{TSK=await api("/api/jobs");}catch(e){el.innerHTML=`<div class="large">Tasks</div>${failHTML(e)}`;failBind(el,()=>loadTasks());return;}
  const W=TSK.working||[], ask=W.filter(t=>t.status==="awaiting_approval"), run=W.filter(t=>t.status!=="awaiting_approval");
  const J=TSK.jobs||[], Wt=TSK.watches||[], D=TSK.done||[];
  const sec=(title,inner,cls="")=>inner?`<div class="section ${cls}">${secH(title)}<div class="list">${inner}</div></div>`:"";
  const runRow=t=>t.web?`<a class="tk-live" href="#/chat/${t.chat_id}"><span class="tk-shot" data-tkshot="${t.id}"><img alt=""></span>
      <span class="tk-lx"><b>${esc(t.title)}</b><small>${esc(t.status==="queued"?"Waiting to start":(t.step||"Working").slice(0,60))}</small></span>
      <span class="tk-time">${t.since?esc(tkFor(t.since)):""}</span></a>`
    :`<a class="row tap tk-row" href="#/chat/${t.chat_id}"><span class="tk-spin" aria-hidden="true"></span>
      <span class="txt"><b>${esc(t.title)}</b><small>${esc(t.status==="queued"?"Waiting to start":(t.step||"Working").slice(0,60))}</small></span>${t.since?`<span class="val">${esc(tkFor(t.since))}</span>`:""}</a>`;
  el.innerHTML=`<div class="large">Tasks</div>
    <div class="section"><button class="tk-add" id="tkNew"><span class="tk-ic">${I('<path d="M12 5v14M5 12h14"/>')}</span><b>New Task</b></button></div>
    ${sec("Needs You",ask.map(t=>`<a class="row tap tk-row" href="#/chat/${t.chat_id}"><span class="tk-dot ask"></span>
      <span class="txt"><b>${esc(t.title)}</b><small>Waiting for your OK</small></span>${CHEV}</a>`).join(""),"tk-ask")}
    ${run.length?`<div class="section">${secH("Working Now")}<div class="tk-runs">${run.map(t=>t.web?runRow(t):"").join("")}</div>
      ${run.some(t=>!t.web)?`<div class="list">${run.filter(t=>!t.web).map(runRow).join("")}</div>`:""}</div>`:""}
    ${sec("Keeps Going",J.map(j=>`<div class="row tap tk-row ${j.on?"":"off"}" data-job="${esc(j.id)}">
      <span class="tk-ic">${I('<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>')}${j.fresh?'<i class="tk-new"></i>':""}</span>
      <span class="txt"><b>${esc(j.title)}</b><small>${esc(j.on?`${j.when} · next ${tkIn(j.next_at||0)}`:"Paused")}</small></span>
      <label class="switch" data-jsw><input type="checkbox" ${j.on?"checked":""} aria-label="${esc(j.title)} on"><span></span></label></div>`).join("")+
      Wt.map(w=>`<div class="row tk-row"><span class="tk-ic watch">${I('<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>')}</span>
      <span class="txt"><b>${esc(w.label)}</b><small>${w.kind==="below"?`Under $${esc(w.value)}`:w.kind==="text"?`When it says “${esc(w.value)}”`:"Any change"}</small></span>
      <button class="pill-btn" data-wstop="${esc(w.id)}">Stop</button></div>`).join(""))}
    ${sec("Done Today",D.map(t=>`<a class="row tap tk-row" href="#/chat/${t.chat_id}"><span class="tk-dot done"></span>
      <span class="txt"><b>${esc(t.title)}</b><small>${esc(t.result||"Done")}</small></span>${CHEV}</a>`).join(""))}
    ${J.length||Wt.length?"":`<div class="section">${secH("Ideas")}<div class="tk-ideas">${TASK_IDEAS.map((x,i)=>`<button class="tk-idea" data-tkidea="${i}">
      <span class="tk-ie" aria-hidden="true">${x.e}</span><b>${esc(x.t)}</b><small>${esc(tkEvery(x))}</small></button>`).join("")}</div></div>`}`;
  el.querySelector("#tkNew").onclick=()=>taskNew();
  el.querySelectorAll("[data-tkidea]").forEach(b=>b.onclick=()=>{const x=TASK_IDEAS[+b.dataset.tkidea];taskNew(x.p==="EVENTS"?{...x,p:eventsPrompt()}:x);});
  el.querySelectorAll("[data-job]").forEach(r=>{const j=J.find(x=>x.id===r.dataset.job);
    r.onclick=e=>{if(e.target.closest("[data-jsw]"))return;taskMenu(j);};
    const sw=r.querySelector("[data-jsw] input");sw.onchange=async()=>{   // a tap is the answer: on or paused, right away
      r.classList.toggle("off",!sw.checked);try{await post("/api/jobs/"+j.id,{op:sw.checked?"resume":"pause"});loadTasks();}
      catch(e){toast(e.message);sw.checked=!sw.checked;r.classList.toggle("off",!sw.checked);}};});
  el.querySelectorAll("[data-wstop]").forEach(b=>b.onclick=async()=>{b.disabled=true;try{await del("/api/watches/"+b.dataset.wstop);loadTasks();}catch(e){toast(e.message);b.disabled=false;}});
  tasksLive(el);
  clearTimeout(S.tkT);if(W.length)S.tkT=setTimeout(()=>{if(tab()==="tasks"&&!document.hidden)loadTasks();},8000);   // stays current while open
}
async function tasksLive(el){   // the live page of each web task, refreshed while you look
  if(S.tkLive)return;S.tkLive=true;
  try{while(tab()==="tasks"&&el.querySelector("[data-tkshot]")){
    for(const b of el.querySelectorAll("[data-tkshot]")){try{const r=await fetch(`/api/browser/taskshot?task=${b.dataset.tkshot}&t=${Date.now()}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
      if(r.ok){const bl=await r.blob();if(bl.size){const i=b.querySelector("img"),old=i.src;i.src=URL.createObjectURL(bl);if(old.startsWith("blob:"))setTimeout(()=>URL.revokeObjectURL(old),2000);}}}catch{}}
    await new Promise(r=>setTimeout(r,document.hidden?5000:2000));}}
  finally{S.tkLive=false;}}
function taskMenu(j){if(!j)return;
  actionSheet({title:j.title,message:j.on?j.when:"Paused",actions:[
    {label:"Open",fn:()=>nav("#/chat/"+j.chat_id)},
    {label:"Run Now",fn:async()=>{await post("/api/jobs/"+j.id,{op:"run"});toast("Starting",true);nav("#/chat/"+j.chat_id);}},
    {label:"Change",fn:()=>taskNew({...j,p:j.prompt,t:j.title},j)},
    {label:"Stop for Good",style:"destructive",fn:async()=>{await del("/api/jobs/"+j.id);loadTasks();}},
    {label:"Cancel",style:"cancel"}]});}
function taskNew(idea,editing){const o=idea||{};let every=o.every||"daily",day=o.day||"mon";
  const seg=(id,opts,cur,attr)=>`<div class="seg" id="${id}">${opts.map(([k,l])=>`<button type="button" data-${attr}="${k}" class="${k===cur?"on":""}">${esc(l)}</button>`).join("")}</div>`;
  sheet({title:editing?"Change Task":"New Task",right:editing?"Save":"Start",body:`<div class="me-box">
      <div class="me-sec">What should ${esc(name())} do?</div><textarea class="me-in" id="tkP" style="min-height:110px;font-family:var(--font)" placeholder="e.g. Tell me when flights to Tokyo drop under $800">${esc(o.p||"")}</textarea>
      <div class="me-sec">How often</div>${seg("tkE",[["hours","Few Hours"],["daily","Daily"],["weekly","Weekly"]],every,"ev")}
      <div id="tkDayW"><div class="me-sec">On</div>${seg("tkD",Object.keys(TK_DAY).map(k=>[k,TK_DAY[k].slice(0,1)]),day,"day")}</div>
      <div id="tkAtW"><div class="me-sec">At</div><input class="me-in" id="tkAt" type="time" value="${esc(o.at||"09:00")}"></div>
      <div class="me-sec">Name</div><input class="me-in" id="tkT" placeholder="Flight deals" value="${esc(o.t||"")}" autocomplete="off"></div>`,
    onOpen:el=>{const paint=()=>{el.querySelectorAll("[data-ev]").forEach(b=>b.classList.toggle("on",b.dataset.ev===every));
        el.querySelectorAll("[data-day]").forEach(b=>b.classList.toggle("on",b.dataset.day===day));
        el.querySelector("#tkAtW").hidden=every==="hours";el.querySelector("#tkDayW").hidden=every!=="weekly";};
      el.querySelectorAll("[data-ev]").forEach(b=>b.onclick=()=>{every=b.dataset.ev;paint();});
      el.querySelectorAll("[data-day]").forEach(b=>b.onclick=()=>{day=b.dataset.day;paint();});paint();
      if(!idea)setTimeout(()=>el.querySelector("#tkP").focus(),150);},
    onRight:async el=>{const p=el.querySelector("#tkP").value.trim();if(!p){toast("Say what to do");return false;}
      const t=el.querySelector("#tkT").value.trim()||p.split(/[.,。，\n]/)[0].slice(0,40),at=el.querySelector("#tkAt").value;
      if(editing){await post("/api/jobs/"+editing.id,{op:"edit",title:t,prompt:p,every,day,at});toast("Saved",true);loadTasks();return;}
      const j=await post("/api/jobs",{title:t,prompt:p,every,day,at,chat_id:null});
      setChat?.(j.chat_id);nav("#/chat/"+j.chat_id);}});}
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
