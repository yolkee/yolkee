/* ---------- Routines: what Yolkee does again on its own (jobs.py), the morning letter, and pages it watches ---------- */
// Starters: one tap fills the form; nothing tied to one country's apps
const TASK_IDEAS=[
  {e:"🗓️",t:"Weekly review",every:"weekly",day:"fri",at:"16:00",act:"do",p:"Look back at my week from my calendar, email and notes: what I got done, what slipped, and what's coming next week. Draft it short; don't send it."},
  {e:"🏷️",t:"Price watch",every:"daily",at:"09:00",p:"Check the price of the item I name on its store page and tell me when it drops, with the link."},
  {e:"📦",t:"Package tracking",every:"hours",p:"Find shipping emails for my orders and tell me when a package's delivery date changes or it's out for delivery."},
  {e:"😴",t:"Sleep check",every:"daily",at:"08:00",p:"Look at last night's sleep and the past week's, and tell me in two lines how I'm doing and one thing to try tonight."},
  {e:"📥",t:"Inbox triage",every:"weekdays",at:"08:30",act:"do",p:"Go through my new email: tell me what needs me today, and draft replies I can send with one tap. Don't send anything."},
  {e:"📍",t:"Events near me",every:"weekdays",at:"08:00",p:"EVENTS"},   // filled in with your city when you pick it (eventsPrompt)
  {e:"✈️",t:"Flight deals",every:"hours",p:"Watch round-trip flights from my home airport to a city I name, over the next two months. Tell me when one is well under the usual price, with the dates, airline and link."},
  {e:"💸",t:"Spending recap",every:"weekly",day:"sun",at:"18:00",p:"Sum up what I spent this week by category, compared with a usual week, and flag anything unusual."}];
function myCity(){const p=(S.home?.weather?.place||"").split(",")[0].trim();return p;}
function eventsPrompt(){const c=myCity()||"my city";
  return `Find new events happening in ${c} in the next three weeks that fit me: check Luma (lu.ma/${c.toLowerCase().replace(/\s+/g,"")} and its city page), Eventbrite, Meetup and ${c}'s local event calendars, and anything I'm subscribed to by email. `+
    `List them by date, one line each: the name (linked), the day and date, the place, the price (or "free"), and a few words on what it is. Put a ⭐ on the two or three that fit me best (my work, what I care about, the people I'd like to meet) and say why in a few words. `+
    `Only events that are new since you last told me; leave out ones already past or sold out. End with one line offering to register me for any of them.`;}
const TK_DAY={mon:"Monday",tue:"Tuesday",wed:"Wednesday",thu:"Thursday",fri:"Friday",sat:"Saturday",sun:"Sunday"};
const RT_NOTIFY=[["always","Always"],["important","If Important"],["never","Never"]], RT_ACT=[["ask","Ask First"],["do","Just Do It"]];
const RT_EVERY=[["daily","Daily"],["weekdays","Weekdays"],["weekly","Weekly"],["hours","Hourly"],["meeting","Before Meetings"]];
const RT_IC='<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>';
const SUN_IC='<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>';
const tkTime=at=>{const [h,m]=(at||"09:00").split(":").map(Number);return new Date(2000,0,1,h,m).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}).replace(":00 "," ");};
// how a routine reads, as the start of a sentence: "Every weekday 8 AM", "Fridays 4 PM", "30 min before each meeting"
const tkEvery=o=>o.every==="hours"?"Every 6 hours":o.every==="meeting"?`${o.before||30} min before each meeting`:o.every==="weekly"?`${TK_DAY[o.day]||"Monday"}s ${tkTime(o.at)}`:
  o.every==="weekdays"?`Every weekday ${tkTime(o.at)}`:`Every day ${tkTime(o.at)}`;
function tkIn(ts){const s=ts-Date.now()/1000;if(s<60)return "now";if(s<3600)return `in ${Math.round(s/60)} min`;
  if(s<86400)return `in ${Math.round(s/3600)} h`;return new Date(ts*1000).toLocaleDateString("en-US",{weekday:"short"});}
function rtNext(j){if(!j.on)return "Paused";if(j.every==="meeting")return "Before your next meeting";if(!j.next_at)return "";
  if(j.every==="hours")return "Next "+tkIn(j.next_at);
  const d=new Date(j.next_at*1000),t=new Date(),tm=new Date(t.getFullYear(),t.getMonth(),t.getDate()+1);
  const day=d.toDateString()===t.toDateString()?"today":d.toDateString()===tm.toDateString()?"tomorrow":d.toLocaleDateString("en-US",{weekday:"short"});
  return `Next ${day} ${d.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}).replace(":00 "," ")}`;}
const rtWords=(s,n)=>{const w=String(s||"").split(/\s+/).filter(Boolean);return w.slice(0,n).join(" ")+(w.length>n?"…":"");};
// the row's fact: next run, then the last result cut to fit nine words in all
function rtFact(j){const nx=rtNext(j);if(!j.on||!j.last)return nx;const n=Math.max(2,9-nx.split(/\s+/).filter(Boolean).length);
  return [nx,(j.ok===false?"⚠ ":"✓ ")+rtWords(j.last,n)].filter(Boolean).join(" · ");}
let TSK=null;
/* One list, each row a sentence ("Every weekday 8 AM · Events near me"), its next run and last result, and a switch.
   One-off requests and their progress live in Chat; asking in Chat ("every Friday, check…") offers a routine there. */
async function loadTasks(){
  const el=$("#v-tasks");
  try{TSK=await api("/api/jobs");}catch(e){el.innerHTML=`<div class="large">Routines</div>${failHTML(e)}`;failBind(el,()=>loadTasks());return;}
  const J=TSK.jobs||[], Wt=TSK.watches||[], L=TSK.letter;
  S.jobsAll=J;S.jobsAt=Date.now();
  const sw=(on,label)=>`<label class="switch" data-jsw><input type="checkbox" ${on?"checked":""} aria-label="${esc(label)} on"><span></span></label>`;
  const row=(o,key)=>`<div class="row tap tk-row rt-row ${o.on?"":"off"} ${o.on&&o.ok===false?"rt-fail":""}" ${key}>
      <span class="tk-ic">${I(o.ic||RT_IC)}${o.fresh?'<i class="tk-new"></i>':""}</span>
      <span class="txt"><b><span class="rt-when">${esc(o.when)} · </span>${esc(o.title)}</b><small>${esc(rtFact(o))}</small></span>${sw(o.on,o.title)}</div>`;
  const letter=L?row({title:"Morning letter",ic:SUN_IC,when:`Every day ${tkTime(L.at)}`,on:L.on,every:"daily",next_at:L.on?nextAt(L.at):0,last:L.last,ok:true},'data-letter="1"'):"";
  const rows=letter+J.map(j=>row({...j,when:j.every?tkEvery(j):j.when||""},`data-job="${esc(j.id)}"`)).join("")
    +Wt.map(w=>`<div class="row tk-row rt-row"><span class="tk-ic watch">${I('<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>')}</span>
      <span class="txt"><b><span class="rt-when">${w.kind==="below"?`Under $${esc(w.value)}`:w.kind==="text"?`When it says “${esc(w.value)}”`:"When it changes"} · </span>${esc(w.label)}</b><small>Watching the page</small></span>
      <button class="pill-btn" data-wstop="${esc(w.id)}">Stop</button></div>`).join("");
  el.innerHTML=`<div class="large">Routines</div>
    <div class="section"><div class="list">${rows}
      <button class="row tap add-row rt-add" id="tkNew"><span class="txt"><b>New Routine</b></span></button></div></div>`;
  el.querySelector("#tkNew").onclick=()=>appChat({id:"routine",name:"New Routine"},"routine");   // made by talking it through
  const flip=(r,path,label)=>{const s=r.querySelector("[data-jsw] input");s.onchange=async()=>{   // a tap is the answer: on or paused, right away
    r.classList.toggle("off",!s.checked);try{await post(path,{op:s.checked?"resume":"pause"});loadTasks();}
    catch(e){toast(e.message);s.checked=!s.checked;r.classList.toggle("off",!s.checked);}};};
  el.querySelectorAll("[data-job]").forEach(r=>{const j=J.find(x=>x.id===r.dataset.job);
    r.onclick=e=>{if(e.target.closest("[data-jsw]"))return;rtChat(j);};flip(r,"/api/jobs/"+j.id);});
  const lr=el.querySelector("[data-letter]");if(lr){lr.onclick=e=>{if(e.target.closest("[data-jsw]"))return;dailySheet();};flip(lr,"/api/jobs/letter");}
  el.querySelectorAll("[data-wstop]").forEach(b=>b.onclick=async()=>{b.disabled=true;try{await del("/api/watches/"+b.dataset.wstop);loadTasks();}catch(e){toast(e.message);b.disabled=false;}});
}
// A routine is a conversation: its runs land in its own chat, and what you tell it there goes into its Memory
async function rtChat(j){try{const r=await post("/api/jobs/"+j.id,{op:"chat"});const cid=r.job?.chat_id;if(!cid)return;
  S.jobsAll=(S.jobsAll||[]).map(x=>x.id===j.id?{...x,...r.job}:x);S.jobsAt=Date.now();setChat(cid);nav("#/chat/"+cid);}catch(e){toast(e.message);}}
function nextAt(at){const [h,m]=(at||"08:00").split(":").map(Number),d=new Date();d.setHours(h,m,0,0);if(d<=new Date())d.setDate(d.getDate()+1);return d/1000;}
const rtSeg=(id,opts,cur,attr)=>`<div class="seg rt-seg"${id?` id="${id}"`:""}>${opts.map(([k,l])=>`<button type="button" data-${attr}="${k}" class="${k===cur?"on":""}">${esc(l)}</button>`).join("")}</div>`;
// A routine's details: when it runs, Run Now, Notify and Can act (a tap saves), what it does, and how its runs went
function taskMenu(j){if(!j)return;
  const day=ts=>new Date(ts*1000).toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"});
  const hist=(j.hist||[]).slice().reverse();
  sheet({title:j.title,left:"Done",right:"Edit",body:`<div class="rt-hero"><b>${esc(j.every?tkEvery(j):j.when||"")}</b><small>${esc(rtNext(j))}</small>
      <button class="pill-btn fill" id="rtRun">Run Now</button></div>
    <div class="section"><h3>Notify</h3>${rtSeg("rtN",RT_NOTIFY,j.notify||"important","rn")}</div>
    <div class="section"><h3>Can Act</h3>${rtSeg("rtA",RT_ACT,j.act||"ask","ra")}</div>
    <div class="section"><h3>What</h3><div class="list"><div class="row rt-what"><span class="txt">${esc(j.prompt||"")}</span></div></div></div>
    <div class="section"><h3>Memory</h3><div class="list" id="rtMem">${(j.memory||[]).length?(j.memory||[]).slice().reverse().map(m=>`<div class="row rt-m ${m.check?"rt-wait":""}"><span class="txt">${esc(m.text)}</span>${m.check?`<button class="pill-btn fill" data-mkeep="${esc(m.id)}">Keep</button>`:""}<button class="rt-mx" data-mdel="${esc(m.id)}" aria-label="Forget">${I('<path d="M6 6l12 12M18 6 6 18"/>')}</button></div>`).join(""):`<div class="row"><span class="txt"><small>Tell it in its chat how to do better</small></span></div>`}</div></div>
    ${hist.length?`<div class="section"><h3>History</h3><div class="list">${hist.map(h=>`<div class="row rt-h ${h.ok?"":"rt-fail"}"><span class="rt-hk">${h.ok?"✓":"⚠"}</span><span class="txt"><b>${esc(day(h.at))}</b><small>${esc(h.line)}</small></span></div>`).join("")}</div></div>`:""}
    <div class="section"><div class="list"><button class="row tap" id="rtDel"><span class="txt"><b style="color:var(--red)">Delete Routine</b></span></button></div></div>`,
    onOpen:(el,close)=>{
      const rb=el.querySelector("#rtRun");rb.onclick=async()=>{rb.disabled=true;
        try{await post("/api/jobs/"+j.id,{op:"run"});toast("Running",true);close();rtChat(j);}catch(e){toast(e.message);rb.disabled=false;}};
      const pick=(attr,key)=>el.querySelectorAll(`[data-${attr}]`).forEach(b=>b.onclick=async()=>{const was=j[key];
        el.querySelectorAll(`[data-${attr}]`).forEach(x=>x.classList.toggle("on",x===b));j[key]=b.dataset[attr];
        try{await post("/api/jobs/"+j.id,{op:"set",[key]:j[key]});loadTasks();}catch(e){toast(e.message);j[key]=was;}});
      pick("rn","notify");pick("ra","act");
      el.querySelectorAll("[data-mdel],[data-mkeep]").forEach(b=>b.onclick=async()=>{const keep=!!b.dataset.mkeep;b.disabled=true;
        try{const r=await post("/api/jobs/"+j.id,{op:keep?"keep":"forget",mid:b.dataset.mkeep||b.dataset.mdel});j.memory=r.job?.memory||[];
          const row=b.closest(".rt-m");if(keep){row.classList.remove("rt-wait");b.remove();}else row.remove();loadTasks();}catch(e){toast(e.message);b.disabled=false;}});
      el.querySelector("#rtDel").onclick=()=>actionSheet({title:`Delete “${j.title}”?`,actions:[   // can't come back: one confirm
        {label:"Delete",style:"destructive",fn:async()=>{try{await del("/api/jobs/"+j.id);close();loadTasks();}catch(e){toast(e.message);}}},
        {label:"Cancel",style:"cancel"}]});},
    onRight:()=>{setTimeout(()=>taskNew({...j,p:j.prompt,t:j.title},j),250);}});}
// The form: the fallback to asking in Chat. An idea or the routine being changed fills it in.
function taskNew(idea,editing){const o=idea||{};let every=o.every||"daily",day=o.day||"mon",notify=o.notify||"important",act=o.act||"ask";
  sheet({title:editing?"Edit Routine":"New Routine",right:editing?"Save":"Create",body:`<div class="me-box">
      <div class="me-sec">What should ${esc(name())} do?</div><textarea class="me-in" id="tkP" style="min-height:96px;font-family:var(--font)" placeholder="e.g. Tell me when flights to Tokyo drop under $800">${esc(o.p||"")}</textarea>
      <div class="me-sec">When</div>${rtSeg("tkE",RT_EVERY,every,"ev")}
      <div id="tkDayW"><div class="me-sec">On</div>${rtSeg("tkD",Object.keys(TK_DAY).map(k=>[k,TK_DAY[k].slice(0,1)]),day,"day")}</div>
      <div id="tkAtW"><div class="me-sec">At</div><input class="me-in" id="tkAt" type="time" value="${esc(o.at||"09:00")}"></div>
      <div id="tkBfW"><div class="me-sec">Minutes Before</div>${rtSeg("tkB",[["10","10"],["15","15"],["30","30"],["60","60"]],String(o.before||30),"bf")}</div>
      <div class="me-sec">Notify</div>${rtSeg("tkN",RT_NOTIFY,notify,"nt")}
      <div class="me-sec">Can Act</div>${rtSeg("tkA",RT_ACT,act,"ac")}
      <div class="me-sec">Name</div><input class="me-in" id="tkT" placeholder="Flight deals" value="${esc(o.t||"")}" autocomplete="off"></div>`,
    onOpen:el=>{let before=String(o.before||30);
      const paint=()=>{[["ev",every],["day",day],["nt",notify],["ac",act],["bf",before]].forEach(([a,v])=>el.querySelectorAll(`[data-${a}]`).forEach(b=>b.classList.toggle("on",b.dataset[a]===v)));
        el.querySelector("#tkAtW").hidden=every==="hours"||every==="meeting";el.querySelector("#tkDayW").hidden=every!=="weekly";el.querySelector("#tkBfW").hidden=every!=="meeting";
        el.dataset.before=before;};
      const on=(a,f)=>el.querySelectorAll(`[data-${a}]`).forEach(b=>b.onclick=()=>{f(b.dataset[a]);paint();});
      on("ev",v=>every=v);on("day",v=>day=v);on("nt",v=>notify=v);on("ac",v=>act=v);on("bf",v=>before=v);paint();
      if(!idea)setTimeout(()=>el.querySelector("#tkP").focus(),150);},
    onRight:async el=>{const p=el.querySelector("#tkP").value.trim();if(!p){toast("Say what to do");return false;}
      const t=el.querySelector("#tkT").value.trim()||p.split(/[.,。，\n]/)[0].slice(0,40),at=el.querySelector("#tkAt").value,before=+el.dataset.before||30;
      const b={title:t,prompt:p,every,day,at,before,notify,act};
      if(editing){await post("/api/jobs/"+editing.id,{op:"edit",...b});toast("Saved",true);loadTasks();return;}
      await post("/api/jobs",{...b,now:false});toast("Created",true);loadTasks();}});}
/* The confirm card in Chat: Yolkee offers a routine (keep_doing), the person sets Notify and Can act and taps Create.
   Nothing runs until then. Drawn by cardsHTML in chat.js; its taps are caught here. */
function rtCardHTML(c,tid){   // an offer further up stays open: tap Create whenever
  const made=(S.rtMade||{})[tid+":"+c.title]||(S.jobsAll||[]).some(j=>j.title===c.title&&j.prompt===c.prompt);
  const n=RT_NOTIFY.some(x=>x[0]===c.notify)?c.notify:"important",a=c.act==="do"?"do":"ask";
  const card={title:String(c.title||""),prompt:String(c.prompt||""),every:String(c.every||"daily"),at:String(c.at||""),day:String(c.day||""),before:+c.before||30};
  return `<div class="rc rt-card ${made?"made":""}" data-rtc="${esc(tid)}" data-rt="${esc(JSON.stringify(card))}">
    <div class="rt-eye">${I(RT_IC)}New Routine</div><div class="rt-ttl">${esc(card.title)}</div>
    <div class="rt-f"><span>When</span><b>${esc(tkEvery(card))}</b></div>
    <div class="rt-f"><span>What</span><b class="rt-p">${esc(card.prompt)}</b></div>
    ${c.check&&!made?`<div class="rt-check">${I('<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>')}This chat read your private info. Check What before you create it.</div>`:""}
    ${(c.uses||[]).length?`<div class="rt-f"><span>Uses</span><b>${(c.uses||[]).map(esc).join(" · ")}</b></div>`:""}
    <div class="rt-f"><span>Notify</span>${rtSeg("",RT_NOTIFY,n,"rcn")}</div>
    <div class="rt-f"><span>Can Act</span>${rtSeg("",RT_ACT,a,"rca")}</div>
    ${made?`<button class="fm-go rt-done" data-rtopen>${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}Created</button>`:`<button class="fm-go" data-rtgo>Create</button>`}</div>`;}
document.addEventListener("click",async e=>{const c=e.target.closest?.("[data-rtc]");if(!c)return;
  const seg=e.target.closest("[data-rcn],[data-rca]");
  if(seg&&!c.classList.contains("made")){seg.parentNode.querySelectorAll("button").forEach(b=>b.classList.toggle("on",b===seg));return;}
  if(e.target.closest("[data-rtopen]")){nav("#/tasks");return;}
  const go=e.target.closest("[data-rtgo]");if(!go)return;
  let card;try{card=JSON.parse(c.dataset.rt);}catch{return;}
  const notify=c.querySelector("[data-rcn].on")?.dataset.rcn||"important",act=c.querySelector("[data-rca].on")?.dataset.rca||"ask";
  go.disabled=true;
  try{const r=await post("/api/jobs",{...card,notify,act,now:false,from_task:c.dataset.rtc});(S.rtMade=S.rtMade||{})[c.dataset.rtc+":"+card.title]=1;
    S.jobsAll=[...(S.jobsAll||[]),r.job||{title:card.title,prompt:card.prompt}];
    c.classList.add("made");c.querySelector(".rt-check")?.remove();go.outerHTML=`<button class="fm-go rt-done" data-rtopen>${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}Created</button>`;toast("Created",true);}
  catch(err){toast(err.message);go.disabled=false;}});
/* a routine's own chat: a header that says it's a routine, with Run Now and its Memory (⋯); each run is a small line
   in the middle instead of a message from you. The one Chat never gets this header. */
S.jobsAll=null;S.jobsAt=0;
function jobOf(cid){if(!cid)return null;if(Date.now()-S.jobsAt>60000&&!S.jobsBusy){S.jobsBusy=true;
    api("/api/jobs").then(j=>{const had=JSON.stringify(S.jobsAll);S.jobsAll=j.jobs||[];S.jobsAt=Date.now();if(had!==JSON.stringify(S.jobsAll)&&tab()==="chat")renderChat();}).catch(()=>{}).finally(()=>{S.jobsBusy=false;});}
  if(S.mainChat&&+cid===+S.mainChat)return null;
  return (S.jobsAll||[]).find(j=>+j.chat_id===+cid)||null;}
function taskHead(j){const nx=j.next_at?new Date(j.next_at*1000):null,today=nx&&nx.toDateString()===new Date().toDateString();
  const next=!j.on?"Paused":nx?`Next ${today?"":nx.toLocaleDateString("en-US",{weekday:"short"})+" "}${nx.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})}`:"";
  return `<div class="tk-head ${j.on?"":"off"}"><span class="tk-ic">${I(RT_IC)}</span>
    <div class="tk-hx"><small>Routine</small><b>${esc(j.title)}</b><em>${esc(j.when)}${next?" · "+esc(next):""}</em></div>
    <button class="tk-hb" data-tkrun>Run Now</button><button class="tk-hm" data-tkmore aria-label="More">${I('<circle cx="5" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="19" cy="12" r="1.6" fill="currentColor"/>')}</button></div>`;}
function bindTaskHead(el,j){const r=el.querySelector("[data-tkrun]");if(r)r.onclick=async()=>{r.disabled=true;try{await post("/api/jobs/"+j.id,{op:"run"});toast("Starting",true);S.jobsAt=0;setTimeout(()=>loadChat(),1500);}catch(e){toast(e.message);}r.disabled=false;};
  const m=el.querySelector("[data-tkmore]");if(m)m.onclick=()=>actionSheet({title:j.title,actions:[
    {label:j.on?"Pause":"Resume",fn:async()=>{try{await post("/api/jobs/"+j.id,{op:j.on?"pause":"resume"});S.jobsAt=0;jobOf(j.chat_id);}catch(e){toast(e.message);}}},
    {label:"Details & Memory",fn:()=>taskMenu((S.jobsAll||[]).find(x=>x.id===j.id)||j)},
    {label:"All Routines",fn:()=>nav("#/tasks")},
    {label:"Stop for Good",style:"destructive",fn:async()=>{try{await del("/api/jobs/"+j.id);S.jobsAt=0;S.jobsAll=(S.jobsAll||[]).filter(x=>x.id!==j.id);renderChat();}catch(e){toast(e.message);}}},
    {label:"Cancel",style:"cancel"}]});}
