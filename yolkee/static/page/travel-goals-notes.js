/* ---------- Travel: trips with what's booked, travel already on your calendar, bookings found in your mail ---------- */
const TRIP_K={flight:["#0a84ff",'<path d="M10.5 13.5 4 11l1.5-1.5 7 1L17 6a1.8 1.8 0 0 1 2.5 2.5L15 13l1 7-1.5 1.5-2.5-6.5-3 3v2.5L7.5 21 6 18l-3-1.5L4.5 15H7z"/>'],
  stay:["#af52de",'<path d="M3 20V8M21 20v-6a3 3 0 0 0-3-3h-8v9M3 15h18"/><circle cx="6.5" cy="11" r="1.5"/>'],
  car:["#34c759",'<path d="M5 16V11l2-5h10l2 5v5M3 16h18M7 19.5h.01M17 19.5h.01"/>'],
  train:["#ff9f0a",'<rect x="6" y="3" width="12" height="14" rx="3"/><path d="M6 11h12M9 20l-2 1.5M15 20l2 1.5"/>'],
  food:["#ff3b30",'<path d="M7 3v8a2 2 0 0 0 2 2v8M11 3v8M15 3c-1.7 1.5-2 4-2 6s1 3 2 3v9"/>'],
  plan:["#5ac8fa",'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>']};
let TRV=null;
const tripIc=(k,sz=30)=>{const [c,ic]=TRIP_K[k]||TRIP_K.plan;return `<span class="src-ic tile" style="background:${c};width:${sz}px;height:${sz}px;border-radius:${Math.round(sz*.28)}px">${I(ic)}</span>`;};
const tripDates=t=>t.start?`${hDate(t.start)}${t.end&&t.end!==t.start?" – "+hDate(t.end):""}`:"Dates not set";
/* ---------- Travel: your preferences on top, the next trip, then where you went in the last 6 months (from booking emails).
   Planning and booking happen by asking Yolkee. ---------- */
async function loadTravel(){
  const el=$("#v-travel");
  try{TRV=await api("/api/travel");}catch(e){el.innerHTML=`<div class="large">Travel</div>${failHTML(e)}`;failBind(el,()=>loadTravel());return;}
  const T=TRV, L=T.life||{prefs:{},learned:{},suggest:{},bookings:[]}, up=T.upcoming||[], today=new Date(new Date().toDateString());
  const days=t=>t.start?Math.round((new Date(t.start+"T00:00")-today)/864e5):null;
  const when=t=>{const d=days(t);return d==null?"":d<0?"Now":d===0?"Today":d===1?"Tomorrow":`In ${d} days`;};
  const sum=t=>{const k={};(t.items||[]).forEach(i=>k[i.kind]=(k[i.kind]||0)+1);return [k.flight?`${k.flight} flight${k.flight>1?"s":""}`:"",k.stay?`${k.stay} stay${k.stay>1?"s":""}`:"",k.car?"car":"",k.train?"train":""].filter(Boolean).join(" · ");};
  const row=t=>`<button class="row tap" data-trip="${t.id}">${tripIc(((t.items||[]).find(i=>i.kind==="flight")||(t.items||[])[0]||{}).kind||"flight")}<span class="txt"><b>${esc(t.title||t.place)}</b><small>${esc([tripDates(t),sum(t)].filter(Boolean).join(" · "))}</small></span><span class="val">${esc(when(t))}</span>${CHEV}</button>`;
  const nx=up.find(t=>days(t)!=null&&days(t)<=60);
  el.innerHTML=`<div class="large">Travel${titleQuiz("trQuiz",!!L.prefs?.quiz_at,"How do you like to travel?")}</div>
    ${prefsCard("travel",L.prefs,L.learned,L.suggest)}
    ${nx?`<div class="tr-next"><small>${esc(when(nx))}</small><h2>${esc(nx.place||nx.title)}</h2><p>${esc([tripDates(nx),sum(nx)].filter(Boolean).join(" · "))}</p>
      <div class="tr-chips"><button data-tx="pack">🧳 Pack for me</button><button data-tx="weather">☀️ Weather</button><button data-tx="todo">📍 Things to do</button><button data-tx="eat">🍜 Where to eat</button><button data-tx="open">Details</button></div></div>`:""}
    ${up.length?`<div class="section">${secH("Coming Up")}<div class="list">${up.map(t=>edRow(`trip|${t.id}|${esc(t.title||t.place)}`,row(t))).join("")}</div></div>`:""}
    ${(T.apps||[]).length?`<div class="section" id="trApps">${secH("Book With")}<div class="list">${T.apps.map(a=>`<button class="row tap" data-trapp="${esc(a.id)}">${siteBadge(a.site,30,a.name)}
        <span class="txt"><b>${esc(a.name)}</b><small>${esc(a.what)}</small></span><span class="row-more" role="button" aria-label="More">···</span></button>`).join("")}</div></div>`:""}
    <div style="height:28px"></div>`;
  el.querySelectorAll("[data-trapp]").forEach(b=>b.onclick=e=>{const ap=(T.apps||[]).find(a=>a.id===b.dataset.trapp);
    if(e.target.closest(".row-more"))travelAppSheet(ap);else appChat(ap,"travel");});
  $("#trQuiz").onclick=()=>travelQuiz(L);
  bindPrefs(el,"travel",L.prefs,L.suggest,()=>loadTravel());
  el.querySelectorAll("[data-trip]").forEach(b=>b.onclick=()=>tripSheet(b.dataset.trip));
  el.querySelectorAll("[data-tx]").forEach(b=>b.onclick=()=>{const k=b.dataset.tx,pl=nx.place||nx.title,dt=tripDates(nx);
    if(k==="open")return tripSheet(nx.id);
    if(k==="pack")return packAI(nx.id,b);
    askChat({weather:`What will the weather be like in ${pl} for my trip (${dt})? What should I wear?`,
      todo:`What are the best things to do in ${pl} during my trip (${dt})? Fit them to my travel preferences and what's already booked; a short list, with where each one is.`,
      eat:`Where should I eat in ${pl} (${dt})? Fit my food preferences and allergies; a few places near where I'm staying, with what to order.`}[k],b.textContent.replace(/^\S+\s/,"")+" · "+pl);});
}
// a travel app your AI searches directly (preset.py): what it does, use it, or remove it (it won't come back by itself)
function travelAppSheet(a){if(!a)return;
  actionSheet({message:`${a.name} · ${a.about}`,actions:[
    {label:`Search ${a.name}`,fn:()=>{S.compOpen=true;compSync();input.value=`With ${a.name}, find `;setTimeout(()=>{input.focus();input.setSelectionRange(input.value.length,input.value.length);},30);}},
    {label:"Remove",style:"destructive",fn:async()=>{try{await post(`/api/connectors/${encodeURIComponent(a.id)}/disconnect`,{});memDrop("/api/connectors");loadTravel();}catch(e){toast(e.message);}}},
    {label:"Cancel",style:"cancel"}]});
}
async function packAI(id,btn){   // ✨ Yolkee writes the packing list; then the trip opens on it
  const was=btn?btn.textContent:"";if(btn){btn.disabled=true;btn.textContent="Packing…";}
  try{TRV={...TRV,...await post(`/api/travel/${id}/packai`,{})};toast("Packing list ready",true);tripSheet(id);}
  catch(e){toast(e.message);}finally{if(btn){btn.disabled=false;btn.textContent=was;}}
}
function tripSheet(id){
  const T=TRV||{upcoming:[],past:[]}, t=[...T.upcoming,...T.past].find(x=>x.id===id); if(!t)return;
  const byDay={};(t.items||[]).forEach(i=>{const d=(i.when||"").slice(0,10)||"Any time";(byDay[d]=byDay[d]||[]).push(i);});
  sheet({title:"",left:"Done",right:"Edit",onRight:()=>{setTimeout(()=>tripEdit(t),300);},
    body:`<div class="pg"><div class="pg-top"><div class="pg-eye">${esc(tripDates(t))}</div><h1 class="pg-title" style="margin:2px 0 0">${esc(t.title)}</h1></div>
      ${Object.entries(byDay).map(([d,L])=>`<div class="section" style="margin:0">${secH(d==="Any time"?d:new Date(d+"T12:00").toLocaleDateString("en-US",{weekday:"long",month:"short",day:"numeric"}))}<div class="list">${L.map(i=>`<div class="row">${tripIc(i.kind)}<span class="txt"><b>${esc(i.title)}</b><small>${esc([(i.when||"").length>10?new Date(i.when).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}):"",i.where,i.conf?"Conf. "+i.conf:""].filter(Boolean).join(" · "))}</small></span></div>`).join("")}</div></div>`).join("")||`<p class="mh-note">Nothing booked yet.</p>`}
      ${t.notes?`<div class="section" style="margin:0">${secH("Notes")}<p class="mh-note">${esc(t.notes)}</p></div>`:""}
      <div class="section" style="margin:0">${secH("Packing")}<div class="list"><button class="row tap" id="pkAI"><span class="g-ic" style="background:#5e5ce6">${I(AA_SPARK)}</span><span class="txt"><b style="color:var(--tint)">${(t.packing||[]).length?"Add what I'm missing":"Make my packing list"}</b></span></button>${(t.packing||[]).map((x,i)=>`<button class="row tap gstep ${x.done?"on":""}" data-pk="${i}"><span class="gchk">${x.done?I('<path d="M5 12.5l4.5 4.5L19 7"/>'):""}</span><span class="txt"><b>${esc(x.text)}</b></span></button>`).join("")}
        <div class="row"><input class="inp" id="pkNew" placeholder="Add something to pack" style="border:0;background:none;padding:0;width:100%;font-size:17px"></div></div></div>
      <button class="hs-go" id="tAsk" style="margin-top:22px">Ask ${esc(name())}</button>
      <button class="rm-go" id="tDel">Delete Trip</button></div>`,
    onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelectorAll("[data-pk]").forEach(b=>b.onclick=async()=>{try{TRV={...TRV,...await post(`/api/travel/${id}/pack`,{index:+b.dataset.pk})};b.classList.toggle("on");b.querySelector(".gchk").innerHTML=b.classList.contains("on")?I('<path d="M5 12.5l4.5 4.5L19 7"/>'):"";}catch(e){toast(e.message);}});
      el.querySelector("#pkAI").onclick=e=>{close();packAI(id,null);};
      const inp=el.querySelector("#pkNew");inp.onkeydown=async e=>{if(e.key!=="Enter"||!inp.value.trim())return;try{TRV={...TRV,...await post(`/api/travel/${id}/pack`,{add:inp.value.trim()})};close();setTimeout(()=>tripSheet(id),280);}catch(err){toast(err.message);}};
      el.querySelector("#tAsk").onclick=()=>{close();askChat(`About my trip to ${t.place||t.title} (${tripDates(t)}): the weather, what to pack, anything I should know or book. Use what's already booked: ${t.items.map(i=>i.title).join("; ")||"nothing yet"}.`,`Trip to ${t.place||t.title}`);};
      el.querySelector("#tDel").onclick=()=>askRemove("trip",id,t.title,()=>{close();loadTravel();});}});
}
function tripEdit(t){
  const o=t||{};
  sheet({title:t?"Edit Trip":"New Trip",left:"Cancel",right:t?"Save":"Add",body:`<div class="me-box">
      <div class="me-sec">Where</div><input class="me-in" id="trP" placeholder="e.g. Tokyo" value="${esc(o.place||o.title||"")}" autocomplete="off">
      <div class="me-sec">From</div><input class="me-in" id="trS" type="date" value="${esc(o.start||"")}">
      <div class="me-sec">To</div><input class="me-in" id="trE" type="date" value="${esc(o.end||"")}">
      <div class="me-sec">Notes (optional)</div><input class="me-in" id="trN" value="${esc(o.notes||"")}" autocomplete="off"></div>`,
    onOpen:el=>{if(!t)setTimeout(()=>el.querySelector("#trP").focus(),150);},
    onRight:async el=>{const pl=el.querySelector("#trP").value.trim();if(!pl){toast("Where to?");return false;}
      try{await post("/api/travel",{id:o.id,place:pl,title:pl,start:el.querySelector("#trS").value,end:el.querySelector("#trE").value,notes:el.querySelector("#trN").value.trim()});loadTravel();}catch(e){toast(e.message);return false;}}});
}

/* ---------- Goals: one simple list. Each has a score (how often you did it lately) and a circle for today.
   A reminder time makes Yolkee nudge you in chat (Doing it now / Not today); finishing gets a real cheer. ---------- */
const GOAL_AREA={life:["Life","#5e5ce6",'<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".8"/>']};
const GOAL_I='<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".8"/>';
let GOALS=null, GOALS_TAP=false, GOALS_OFF=false;
// Each goal gets a picture of what it is (and its own color), from the words in its name
const GOAL_ICONS=[
  [/sleep|bed\b|bedtime|lights? out|nap|\u7761/,"#5e5ce6",'<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/><path d="M16 4h3l-3 3.5h3"/>'],
  [/meditat|breath|mindful|calm|wind[- ]?down|relax|\u51a5\u60f3|\u547c\u5438/,"#30b0c7",'<path d="M12 20c-4 0-7-2-8-5 3 0 5.5 1 8 5zM12 20c4 0 7-2 8-5-3 0-5.5 1-8 5zM12 20c-2.5-3-2.5-8 0-12 2.5 4 2.5 9 0 12z"/>'],
  [/water|hydrat|glass|\u559d\u6c34/,"#0a84ff",'<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/><path d="M9 14.5a3 3 0 0 0 3 3"/>'],
  [/stair/,"#ff6b35",'<path d="M3 20h5v-4h4v-4h4V8h5"/><path d="M3 20h18"/>'],
  [/step|walk|\u8d70/,"#34c759",'<path d="M8 3c-2 0-3 2.5-3 5s1 4 3 4 3-1.5 3-4-1-5-3-5zM6 14h4l-.5 3.5a1.5 1.5 0 0 1-3 0z"/><path d="M16 7c-2 0-3 2.5-3 5s1 4 3 4 3-1.5 3-4-1-5-3-5zM14 18h4l-.5 2.5a1.5 1.5 0 0 1-3 0z"/>'],
  [/run|jog|\u8dd1/,"#ff9500",'<circle cx="14" cy="4.5" r="1.8"/><path d="M8 21l3-6 3 2v4M7 12l3-4 4 1 2 4 3 1"/>'],
  [/yoga|stretch|pilates|\u745c\u4f3d/,"#af52de",'<circle cx="12" cy="4.5" r="1.8"/><path d="M12 7v6M4 9l8 2 8-2M12 13l-4 7M12 13l4 7"/>'],
  [/swim|\u6e38\u6cf3/,"#00c7be",'<path d="M2 17c2 0 2-1.5 4-1.5s2 1.5 4 1.5 2-1.5 4-1.5 2 1.5 4 1.5 2-1.5 4-1.5M2 21c2 0 2-1.5 4-1.5s2 1.5 4 1.5 2-1.5 4-1.5 2 1.5 4 1.5 2-1.5 4-1.5"/><circle cx="16" cy="6" r="1.8"/><path d="M5 13l5-5 3 3 3-1"/>'],
  [/bike|cycl|\u9a91/,"#ff9f0a",'<circle cx="6" cy="16" r="3.5"/><circle cx="18" cy="16" r="3.5"/><path d="M6 16l4-7h5l3 7M10 9l2 7h-2M14 6h2"/>'],
  [/gym|workout|exercise|lift|strength|weights|\u5065\u8eab|\u8fd0\u52a8|\u953b\u70bc/,"#ff3b30",'<path d="M6.5 6.5v11M17.5 6.5v11M3.5 9v6M20.5 9v6M6.5 12h11"/>'],
  [/outdoor|outing|hike|nature|park|outside|sun|trail|\u6237\u5916|\u722c\u5c71/,"#2fb36b",'<path d="M3 20l6-10 4 6 3-4 5 8z"/><circle cx="17" cy="6" r="2"/>'],
  [/read|book|\u8bfb/,"#ff2d55",'<path d="M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z"/>'],
  [/journal|write|diary|\u5199/,"#bf8b30",'<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/>'],
  [/learn|study|course|language|class|\u5b66/,"#5856d6",'<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2 9 2 12 0v-5"/>'],
  [/veg|green|fruit|salad|eat|meal|cook|protein|diet|healthy|\u5403|\u996e\u98df/,"#34c759",'<path d="M5 19c0-8 5-13 14-14-1 9-6 14-14 14z"/><path d="M5 19l7-7"/>'],
  [/coffee|caffeine|sugar|alcohol|drink less|\u5496\u5561/,"#a2845e",'<path d="M4 9h12v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM16 10h2a2 2 0 0 1 0 4h-2M8 3v3M12 3v3"/>'],
  [/phone|screen|social media|scroll|\u624b\u673a/,"#8e8e93",'<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M4 4l16 16"/>'],
  [/save|money|spend|budget|invest|\u94b1|\u5b58/,"#34c759",'<circle cx="12" cy="12" r="8"/><path d="M14.5 9.5c-.5-1-1.5-1.5-2.5-1.5-1.4 0-2.5.8-2.5 2s1.1 1.6 2.5 2 2.5.8 2.5 2-1.1 2-2.5 2c-1 0-2-.5-2.5-1.5M12 6.5v11"/>'],
  [/call|friend|family|mom|dad|parent|\u670b\u53cb|\u5bb6\u4eba/,"#ff375f",'<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>'],
  [/vitamin|pill|medic|supplement|\u836f/,"#ff6482",'<rect x="3" y="8.5" width="18" height="7" rx="3.5" transform="rotate(-45 12 12)"/><path d="M9.5 9.5l5 5"/>'],
  [/clean|tidy|declutter|laundry|\u6253\u626b/,"#64d2ff",'<path d="M12 3l1.8 4.2L18 9l-4.2 1.8L12 15l-1.8-4.2L6 9l4.2-1.8zM19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z"/>'],
  [/focus|deep work|work|project|\u5de5\u4f5c/,"#007aff",'<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/>'],
  [/gratitude|thank|\u611f\u6069/,"#ffcc00",'<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.5 6.7 19.4l1.2-6L3.4 9.3l6-.7z"/>'],
];
const GOAL_ICON=t=>{t=String(t).toLowerCase();for(const [re,c,ic] of GOAL_ICONS)if(re.test(t))return [c,ic];return ['#5e5ce6',GOAL_I];};
const hm12=t=>t?new Date(`2000-01-01T${t}`).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}):"";
const CHEERS=["Amazing! 🎉","You did it! 🌟","So proud of you! 💪","Yes! Another one done ✨","Look at you go! 🔥"];
function ring(pct,sz=120,stroke=10){const r=(sz-stroke)/2,c=2*Math.PI*r;return `<svg class="g-ring" viewBox="0 0 ${sz} ${sz}" width="${sz}" height="${sz}"><circle cx="${sz/2}" cy="${sz/2}" r="${r}" stroke="var(--fill2)" stroke-width="${stroke}" fill="none"/>
  <circle cx="${sz/2}" cy="${sz/2}" r="${r}" stroke="var(--tint)" stroke-width="${stroke}" fill="none" stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c*(1-pct/100)}" transform="rotate(-90 ${sz/2} ${sz/2})"/></svg>`;}
// An update, as it happens: one slim card at the top on every page and device, with what it's doing and how far.
const UPD={last:null};
function updShow(u){const V=$("#updView"),I0=$("#updIsland");
  if(CALL.on){UPD.last=u||null;V?.remove();I0?.remove();return;}   // on a call nothing covers the call screen; the update shows again after you hang up
  const gone=el=>{if(el){el.classList.add("out");setTimeout(()=>el.remove(),450);}};
  if(!u){if(!UPD.hold){gone(V);gone(I0);}UPD.last=null;UPD.mini=false;return;}
  if(!UPD.last)UPD.mini=false;                           // a new update: shown full, once
  UPD.last=u;const pct=Math.max(2,Math.min(100,u.pct||0)),back=u.kind==="undo",rs=!!u.restarting;
  const title=rs?`${name()} is waking up`:back?"Going back to the last version":`${name()} is taking a short break`,   // an update feels like a nap, not a machine
    step=rs?"Almost back":back?"Back in a minute":"Getting a little better for you. Back in a minute.";
  if(UPD.mini&&!rs){gone(V);let el=I0;if(!el){el=document.createElement("button");el.id="updIsland";el.onclick=()=>{UPD.mini=false;updShow(UPD.last);};document.body.append(el);}
    const c=2*Math.PI*8;el.classList.remove("out");
    el.innerHTML=`<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="8" stroke="rgba(255,255,255,.25)"/><circle cx="10" cy="10" r="8" stroke="#fff" stroke-dasharray="${c}" stroke-dashoffset="${c*(1-pct/100)}"/></svg><span>${pct}%</span>`;return;}
  gone(I0);let el=V;
  if(!el){el=document.createElement("div");el.id="updView";el.setAttribute("role","status");document.body.append(el);
    const c=2*Math.PI*78;
    el.innerHTML=`<div class="uv-ring"><svg class="r" viewBox="0 0 168 168"><circle class="bg" cx="84" cy="84" r="78"/><circle class="fg" cx="84" cy="84" r="78" stroke-dasharray="${c}" stroke-dashoffset="${c}"/></svg>${yolkee(104,"sleep")}</div>
      <div class="uv-t"></div><div class="uv-s"></div><div class="uv-p"></div><button class="uv-hide">Keep Using ${esc(name())}</button>`;
    el.querySelector(".uv-hide").onclick=()=>{UPD.mini=true;updShow(UPD.last);};}
  el.classList.remove("out");const c=2*Math.PI*78;
  el.querySelector(".fg").style.strokeDashoffset=rs?c*.75:c*(1-pct/100);el.querySelector(".uv-ring").classList.toggle("spin",rs);
  el.querySelector(".uv-t").textContent=title;el.querySelector(".uv-s").textContent=step;el.querySelector(".uv-p").textContent=rs?"":pct+"%";
  const h=el.querySelector(".uv-hide");h.hidden=rs;h.textContent=`Keep Using ${name()}`;}
// This phone's own settings (location, sounds, appearance, voice or keyboard…) are kept on the Mac too, so an
// update, a fresh sign-in or a cleared browser never means setting them up again.
const PREF_KEYS=["yolkee.loc","yolkee.sounds","yolkee.theme","yolkee.inmode","yolkee.photoAsked","yolkee.locask","yolkee.askHint",
  "yolkee.fold","yolkee.sidechats","yolkee.bpmode","yolkee.ctauto","yolkee.mealPhotos","yolkee.seen"];
const prefNow=()=>{const p={};for(const k of PREF_KEYS){let v=null;try{v=localStorage.getItem(k);}catch{}if(v!=null)p[k]=v;}return p;};
async function devicePrefs(){let back=0,j;
  try{j=await api("/api/device/prefs");for(const [k,v] of Object.entries(j.prefs||{}))
    try{if(PREF_KEYS.includes(k)&&localStorage.getItem(k)==null){localStorage.setItem(k,v);back++;}}catch{}}catch{return;}
  if(back){try{THEME.apply();}catch{}}
  const srv={};for(const k of PREF_KEYS)if((j.prefs||{})[k]!=null)srv[k]=String(j.prefs[k]);
  prefSync.last=JSON.stringify(srv);prefSync.ready=true;prefSync();}   // only what's new goes back
function prefSync(){if(!prefSync.ready)return;clearTimeout(prefSync.t);prefSync.t=setTimeout(async()=>{const p=prefNow(),c=PREF_KEYS.filter(k=>!(k in p));
  const sig=JSON.stringify(p);if(sig===prefSync.last)return;prefSync.last=sig;try{await post("/api/device/prefs",{prefs:p,cleared:c});}catch{}},1200);}
document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="hidden")prefSync();});
// After every update, once on each phone and Mac: confetti and what this version brought
function newCheck(){if(newCheck.done||!S.build||S.build==="dev")return;newCheck.done=1;
  const seen=store.get("yolkee.seen"), live=store.get("yolkee.updated")==="1";store.set("yolkee.seen",S.build);store.set("yolkee.updated",null);
  if(seen===S.build&&!live)return;setTimeout(()=>whatsNew(!seen&&!live),900);}
async function whatsNew(onlyIfRecent){let d;try{d=await api("/api/whatsnew");}catch{return;}
  if(onlyIfRecent&&!(d.at&&Date.now()/1000-d.at<86400))return;     // first look on this device: only for a fresh update
  try{confetti();}catch{}
  const when=d.at?new Date(d.at*1000).toLocaleString(undefined,{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}):"";
  const items=(d.items||[]).length?d.items:["Small fixes and polish"], lockOn=!d.here&&!d.auto;
  const body=`<div class="wn"><div class="wn-hero">${yolkee(64,"happy")}<h2>You're up to date</h2>${when?`<small>Updated ${esc(when)}</small>`:""}</div>
    <div class="list">${items.map(t=>`<div class="row"><span class="wn-ic">✓</span><span class="txt"><b style="font-weight:400">${esc(t)}</b></span></div>`).join("")}</div>
    ${d.dev?`<div class="list"><div class="row"><span class="txt"><b style="font-weight:400">Update Automatically</b></span><label class="switch"><input type="checkbox" id="wnAuto" ${d.auto?"checked":""} ${lockOn?"disabled":""}><span></span></label></div></div>
    <p class="foot">${d.auto?"New versions install by themselves.":lockOn?"Turn this on at the Mac.":"New versions wait for your tap."}</p>`:""}</div>`;
  sheet({title:"What's New",left:"Done",body,onOpen:sh=>{const a=sh.querySelector("#wnAuto");if(a)a.onchange=async e=>{const on=e.target.checked;
    try{await post("/api/dev",{auto:on});toast(on?"✓ Updates install by themselves":"Updates wait for you",true);}catch(er){toast(er.message);e.target.checked=!on;}};}});}
function confetti(){const box=document.createElement("div");box.className="confetti";const C=["#ff9f0a","#ff375f","#30d158","#0a84ff","#bf5af2","#ffd60a"];
  box.innerHTML=Array.from({length:36},(_,i)=>`<i style="left:${Math.random()*100}%;background:${C[i%C.length]};animation-delay:${Math.random()*.3}s;transform:rotate(${Math.random()*360}deg)"></i>`).join("");
  document.body.appendChild(box);setTimeout(()=>box.remove(),2200);}
function cheer(g,r,big){confetti();try{SND.play("sent");navigator.vibrate?.([12,40,12]);}catch{}
  const line=big?`You achieved “${g.title}”! 🏆`:`${CHEERS[Math.floor(Math.random()*CHEERS.length)]} ${r.streak>1?`${r.streak} days in a row.`:"Day one, done."}`;
  const el=document.createElement("div");el.className="cheer";el.innerHTML=`${yolkee(64,"happy")}<b>${esc(line)}</b>${big?"":`<small>Score ${r.score}%</small>`}`;
  document.body.appendChild(el);requestAnimationFrame(()=>el.classList.add("on"));setTimeout(()=>{el.classList.remove("on");setTimeout(()=>el.remove(),300);},2400);}
/* ---------- Goals as a race: a little runner moves one step for each goal you check off today, and reaches the flag
   when they're all done: a gold medal. Everyday routines race for the daily gold; weekend-only goals have their own
   weekend gold. Every medal is kept in the Medal Room, with the day you won it. ---------- */
function medalSVG(kind,sz=44){const rib=kind==="weekend"?["#bf5af2","#8944ab"]:["#0a84ff","#0060c7"];
  return `<svg class="medal" width="${sz}" height="${sz}" viewBox="0 0 44 44" aria-hidden="true"><path d="M13 2h7l4 12h-7z" fill="${rib[0]}"/><path d="M31 2h-7l-4 12h7z" fill="${rib[1]}"/>
    <circle cx="22" cy="27" r="14" fill="#f7c948"/><circle cx="22" cy="27" r="10.5" fill="#ffdd66" stroke="#e0a800" stroke-width="1.5"/>
    <path d="M22 20.5l1.9 3.9 4.3.6-3.1 3 .7 4.3-3.8-2-3.8 2 .7-4.3-3.1-3 4.3-.6z" fill="#e0a800"/></svg>`;}
function raceHTML(run,count){if(!run||!run.total)return "";const n=run.total,k=run.done,gold=run.gold,pct=gold?100:Math.round(k/n*100);
  return `<div class="race ${gold?"won":""}" data-race="today"><div class="race-h"><b>Today</b><small>${gold?"Gold! 🎉":`${k} of ${n} done`}</small>
      <button class="race-mr" id="gMedals" aria-label="Medal Room">${medalSVG("daily",22)}<b>${count||0}</b>${CHEV}</button></div>
    <div class="race-track"><div class="race-lane"></div>${[...Array(n+1)].map((_,i)=>`<i class="race-mark ${i<=k?"on":""}" style="left:${i/n*100}%"></i>`).join("")}
      <span class="race-run" style="left:${pct}%"><span>🏃</span></span><span class="race-end">${gold?medalSVG("daily",34):"🏁"}</span></div></div>`;}
function GOAL_DAYS(d){const N=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"],x=[...d].sort();return x.join()==="5,6"?"Sat & Sun":x.join()==="0,1,2,3,4"?"Weekdays":x.map(i=>N[i]).join(", ");}
function medalPop(kind){document.querySelectorAll(".cheer").forEach(x=>x.remove());confetti();try{SND.play("sent");navigator.vibrate?.([20,60,20,60,40]);}catch{}
  const el=document.createElement("div");el.className="cheer medal-pop";
  el.innerHTML=`${medalSVG("daily",88)}<b>Gold!</b><small>Every goal for today, done.</small>`;
  document.body.appendChild(el);requestAnimationFrame(()=>el.classList.add("on"));setTimeout(()=>{el.classList.remove("on");setTimeout(()=>el.remove(),300);},3200);}
function medalRoom(M){const won=M.won||[];
  const by={};won.forEach(m=>{const k=new Date(m.day+"T12:00").toLocaleDateString("en-US",{month:"long",year:"numeric"});(by[k]=by[k]||[]).push(m);});
  sheet({title:"Medal Room",left:"Done",body:`<div class="mr"><div class="mr-top"><div>${medalSVG("daily",54)}<b>${M.count||0}</b><small>gold medal${M.count===1?"":"s"}</small></div></div>
    ${won.length?Object.entries(by).map(([mo,L])=>`<div class="mr-mo">${esc(mo)}</div><div class="mr-grid">${L.map(m=>`<div class="mr-m">${medalSVG("daily",40)}<small>${esc(new Date(m.day+"T12:00").toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"}))}</small></div>`).join("")}</div>`).join("")
      :`<p class="foot" style="text-align:center">Finish every goal for one day to win your first gold.</p>`}</div>`});}
async function loadGoals(){
  const el=$("#v-goals");
  const was=GOALS&&GOALS.medals;
  try{GOALS=await api("/api/goals");}catch(e){el.innerHTML=`<div class="large">Goals</div>${failHTML(e)}`;failBind(el,()=>loadGoals());return;}
  const M=GOALS.medals||{}, justChecked=GOALS_TAP; GOALS_TAP=false;
  if(justChecked&&was&&M.today?.gold&&!was.today?.gold)setTimeout(()=>medalPop(),250);
  const G=GOALS, L=G.goals||[], doneToday=L.filter(g=>g.today==="done").length, planned=L.filter(g=>g.planned_today).length;
  const row=g=>{const [col,ic]=GOAL_ICON(g.title);return edRow(`goal|${g.id}|${esc(g.title)}`,`<div class="row g-row ${g.planned_today===false?"g-off":""}" data-goal="${g.id}"><span class="g-ic" style="background:${col}">${I(ic)}</span>
    <span class="txt"><b>${esc(g.title)}</b><small>${[(g.times||[]).length?(g.times.length>2?`${g.times.length}× a day`:g.times.map(hm12).join(", ")):"",g.streak?`🔥 ${g.streak}`:"",(g.steps||[]).length?`${g.steps.filter(x=>x.done).length}/${g.steps.length} steps`:"",].filter(Boolean).join(" · ")||(g.days&&g.days.length<7?GOAL_DAYS(g.days):"Every day")}</small></span>
    <button class="g-chk ${g.today==="done"?"on":""}" data-gchk="${g.id}" aria-label="${g.today==="done"?"Done today":"Mark done today"}">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}</button></div>`);};
  el.innerHTML=`<div class="large">Goals</div>
    <div class="section"><div class="list">${L.filter(g=>g.planned_today!==false).map(row).join("")}
      ${(()=>{const off=L.filter(g=>g.planned_today===false);return off.length?`<button class="row tap" id="gOff"><span class="txt"><b style="font-weight:400;color:var(--label2)">Not Today</b></span><span class="val">${off.length}</span><span class="g-fold ${GOALS_OFF?"on":""}">${CHEV}</span></button>${GOALS_OFF?off.map(row).join(""):""}`:"";})()}
</div><div class="g-adds"><button class="pill-btn fill" id="gAI">✨ Find Goals for Me</button><button class="pill-btn" id="gAdd">New Goal</button></div></div>
    ${raceHTML(M.today,M.count)}
    ${G.done?.length?`<div class="section">${secH("Achieved")}<div class="list">${G.done.slice(0,6).map(g=>`<div class="row"><span class="g-ic" style="background:#ffd60a">${I('<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4"/>')}</span><span class="txt"><b>${esc(g.title)}</b></span></div>`).join("")}</div></div>`:""}
    <div style="height:28px"></div>`;
  el.querySelectorAll("[data-gchk]").forEach(b=>b.onclick=async e=>{e.stopPropagation();const g=L.find(x=>x.id===b.dataset.gchk),on=!b.classList.contains("on");
    b.classList.toggle("on",on);try{const r=await post(`/api/goals/${g.id}/check`,{status:on?"done":""});if(on&&!r.queued)cheer(g,r);GOALS_TAP=on;memDrop("/api/goals");setTimeout(loadGoals,on?900:0);}catch(err){b.classList.toggle("on",!on);toast(err.message);}});
  el.querySelectorAll("[data-goal]").forEach(b=>b.onclick=()=>goalEdit(L.find(x=>x.id===b.dataset.goal)));
  $("#gAdd").onclick=()=>goalEdit(null);
  const mr=$("#gMedals");if(mr)mr.onclick=()=>medalRoom(M);
  const go=$("#gOff");if(go)go.onclick=()=>{GOALS_OFF=!GOALS_OFF;loadGoals();};   // goals for other days stay folded away
  $("#gAI").onclick=()=>goalSuggest();
}
function goalSuggest(){   // Yolkee proposes; you keep what fits and set the times
  let list=[];const pick=new Set();
  const draw=el=>{const b=el.querySelector(".gs-body");
    if(!list.length){b.innerHTML=`<div class="gs-wait">${yolkee(80,"typing")}<b>Looking at what I know about you…</b><small>Sleep, activity, food, routines</small></div>`;return;}
    b.innerHTML=list.map((g,i)=>`<div class="gs-card ${pick.has(i)?"on":""}" data-i="${i}"><button class="gs-top" data-pick="${i}"><span class="gs-em">${esc(g.emoji||"🎯")}</span>
        <span class="gs-t"><b>${esc(g.title)}</b><small>${esc(g.why||"")}</small></span><span class="g-chk ${pick.has(i)?"on":""}">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}</span></button>
      <div class="gs-times">${g.times.map((t,k)=>`<label class="ge-pill on">${hm12(t)}<input type="time" value="${t}" data-t="${i}|${k}"></label>`).join("")}<label class="ge-pill ge-add">＋ Time<input type="time" data-add="${i}"></label></div></div>`).join("")
      +`<button class="ge-save" id="gsSave" ${pick.size?"":"disabled"}>${pick.size?`Add ${pick.size} Goal${pick.size>1?"s":""}`:"Pick the ones you want"}</button>`;
    b.querySelectorAll("[data-pick]").forEach(x=>x.onclick=()=>{const i=+x.dataset.pick;pick.has(i)?pick.delete(i):pick.add(i);draw(el);});
    b.querySelectorAll("[data-t]").forEach(x=>x.onchange=()=>{const [i,k]=x.dataset.t.split("|").map(Number);if(x.value)list[i].times[k]=x.value;else list[i].times.splice(k,1);draw(el);});
    b.querySelectorAll("[data-add]").forEach(x=>x.onchange=()=>{const i=+x.dataset.add;if(x.value&&!list[i].times.includes(x.value))list[i].times.push(x.value);list[i].times.sort();pick.add(i);draw(el);});
    const sv=b.querySelector("#gsSave");if(sv)sv.onclick=async()=>{sv.disabled=true;
      try{for(const i of pick){const g=list[i];await post("/api/goals",{title:g.title,why:g.why,times:g.times,days:g.days});}
        el.querySelector(".navbtn.l").click();confetti();toast(`${pick.size} new goal${pick.size>1?"s":""}. I'll nudge you 💛`,true);memDrop("/api/goals");loadGoals();}
      catch(e){toast(e.message);sv.disabled=false;}};};
  sheet({title:"Goals for You",left:"Close",body:`<div class="gs"><div class="gs-body"></div></div>`,onOpen:async(el,close)=>{draw(el);
    try{const j=await post("/api/goals/suggest",{});list=j.goals||[];if(!list.length){el.querySelector(".gs-body").innerHTML=`<div class="gs-wait">${yolkee(72,"happy")}<b>You're on top of it</b><small>Nothing new to suggest right now.</small></div>`;return;}
      list.forEach((_,i)=>pick.add(i));draw(el);}
    catch(e){el.querySelector(".gs-body").innerHTML=`<div class="gs-wait">${yolkee(72,"sleep")}<b>${esc(human(e.message))}</b></div>`;}}});
}
function goalById(id){const G=GOALS||{goals:[],done:[]};return [...(G.goals||[]),...(G.done||[])].find(g=>g.id===id);}
function goalSheet(id){const g=goalById(id);if(g)goalEdit(g);}
function goalEdit(g){   // a clean, calm card: name it (or tap an idea), choose when Yolkee nudges you, done
  const o=g||{}, IDEAS=[["😴","Sleep by 11","22:30"],["🏃","Run 3k","07:00"],["💧","Drink water","10:00,15:00"],["📖","Read 20 pages","21:00"],["🧘","Meditate 10 min","08:00"],["🥗","Eat more greens","12:00"]];
  const SLOTS=[["08:00","Morning","☀️"],["12:00","Midday","🌤️"],["18:00","Evening","🌅"],["22:00","Night","🌙"]];
  const D=["S","M","T","W","T","F","S"], wk=i=>(i+6)%7;   /* Sunday first on screen; Monday = 0 on the Mac */
  let times=new Set(o.times||(o.remind?[o.remind]:[])), days=new Set(o.days&&o.days.length?o.days:[0,1,2,3,4,5,6]), on=times.size>0;
  const mode=()=>days.size===7?"all":(days.size===5&&[0,1,2,3,4].every(d=>days.has(d)))?"wd":"custom";
  let dmode=mode();
  const sum=()=>{if(!on||!times.size)return "No reminders";const t=[...times].sort().map(hm12);
    const dd=dmode==="all"?"every day":dmode==="wd"?"on weekdays":[0,1,2,3,4,5,6].filter(d=>days.has(d)).map(d=>["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][d]).join(", ");
    return `${esc(name())} will nudge you at ${t.length>1?t.slice(0,-1).join(", ")+" and "+t.at(-1):t[0]}, ${dd}.`;};
  const draw=el=>{const t=el.querySelector("#geT").value, [col,ic]=GOAL_ICON(t||"goal");
    el.querySelector("#geIc").style.background=col;el.querySelector("#geIc").innerHTML=I(ic);
    el.querySelector("#geOn").checked=on;el.querySelector("#geWhen").classList.toggle("open",on);
    el.querySelector("#geSlots").innerHTML=SLOTS.map(([v,l,e])=>`<button class="ge-slot ${times.has(v)?"on":""}" data-t="${v}"><span>${e}</span><b>${l}</b><small>${hm12(v)}</small></button>`).join("")
      ;el.querySelector("#geCustom").innerHTML=[...times].filter(v=>!SLOTS.some(x=>x[0]===v)).sort().map(v=>`<button class="ge-pill on" data-t="${v}">${hm12(v)}<i>×</i></button>`).join("")
      +`<label class="ge-pill ge-add">＋ Other time<input type="time" id="geAddT" aria-label="Pick a time"></label>`;
    el.querySelectorAll("[data-dm]").forEach(b=>b.classList.toggle("on",b.dataset.dm===dmode));
    el.querySelector("#geDays").hidden=dmode!=="custom";
    el.querySelectorAll("[data-wd]").forEach(b=>b.classList.toggle("on",days.has(+b.dataset.wd)));
    el.querySelector("#geSum").textContent=sum();
    el.querySelector("#geSave").disabled=!t.trim();
    el.querySelectorAll("[data-t]").forEach(b=>b.onclick=()=>{const v=b.dataset.t;times.has(v)?times.delete(v):times.add(v);if(!times.size)on=false;try{navigator.vibrate?.(6);}catch{}draw(el);});
    const add=el.querySelector("#geAddT");add.onchange=()=>{if(add.value){times.add(add.value);on=true;draw(el);}};};
  const save=async(el,close)=>{const t=el.querySelector("#geT").value.trim();if(!t)return el.querySelector("#geT").focus();
    const body={title:t,times:on?[...times].sort():[],days:[...days]};el.querySelector("#geSave").disabled=true;
    try{await post(g?`/api/goals/${g.id}`:"/api/goals",body);memDrop("/api/goals");close();loadGoals();
      toast(body.times.length?`I'll nudge you at ${body.times.map(hm12).join(", ")} 💛`:g?"Saved":"Goal added",true);}catch(e){toast(e.message);el.querySelector("#geSave").disabled=false;}};
  sheet({title:g?"Edit Goal":"New Goal",left:"Cancel",body:`<div class="ge">
      <div class="ge-name"><span class="ge-ic" id="geIc"></span><input id="geT" placeholder="Name your goal" value="${esc(o.title||"")}" autocomplete="off" maxlength="60" enterkeyhint="done"></div>
      ${g?"":`<div class="ge-ideas">${IDEAS.map(([e,n,t])=>`<button class="ge-idea" data-idea="${esc(n)}" data-it="${t}"><span>${e}</span>${esc(n)}</button>`).join("")}</div>`}
      <div class="ge-card"><label class="ge-row"><span><b>Remind me</b><small>${esc(name())} checks in, like a friend</small></span><span class="switch"><input type="checkbox" id="geOn"><span></span></span></label>
        <div class="ge-when" id="geWhen"><div class="ge-slots" id="geSlots"></div><div class="ge-custom" id="geCustom"></div>
          <div class="ge-seg"><button data-dm="all">Every day</button><button data-dm="wd">Weekdays</button><button data-dm="custom">Pick days</button></div>
          <div class="ge-days" id="geDays">${[0,1,2,3,4,5,6].map(i=>`<button class="ge-day" data-wd="${wk(i)}">${D[i]}</button>`).join("")}</div></div></div>
      <p class="ge-sum" id="geSum"></p>
      ${g?`<div class="ge-plan" id="gePlan">${(g.steps||[]).length?`<h4>Plan</h4>${g.steps.map((x,i)=>`<button class="ge-step ${x.done?"on":""}" data-gs="${i}"><i>${x.done?"✓":""}</i><span>${esc(x.text)}</span></button>`).join("")}
        <button class="ge-planbtn" id="gePlanGo" style="font-weight:500;font-size:15px">${I(AA_SPARK)}Make a new plan</button>`
        :`<button class="ge-planbtn" id="gePlanGo">${I(AA_SPARK)}<span>Make a plan</span></button>`}</div>`:""}
      <button class="ge-save" id="geSave">${g?"Save":"Add Goal"}</button>
      ${g?`<div class="ge-more"><button id="geWin">🏆 I Achieved It</button><button id="geDel" class="bad">Delete Goal</button></div>`:""}</div>`,
    onOpen:(el,close)=>{draw(el);const T=el.querySelector("#geT");if(!g)setTimeout(()=>T.focus(),250);
      T.oninput=()=>draw(el);T.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();T.blur();}};
      el.querySelectorAll("[data-idea]").forEach(b=>b.onclick=()=>{T.value=b.dataset.idea;times=new Set(b.dataset.it.split(","));on=true;
        el.querySelectorAll("[data-idea]").forEach(x=>x.classList.toggle("on",x===b));draw(el);});
      el.querySelector("#geOn").onchange=e=>{on=e.target.checked;if(on&&!times.size)times.add(/sleep|bed|\u7761/i.test(T.value)?"22:00":"08:00");draw(el);};
      el.querySelectorAll("[data-dm]").forEach(b=>b.onclick=()=>{dmode=b.dataset.dm;if(dmode==="all")days=new Set([0,1,2,3,4,5,6]);if(dmode==="wd")days=new Set([0,1,2,3,4]);draw(el);});
      el.querySelectorAll("[data-wd]").forEach(b=>b.onclick=()=>{const d=+b.dataset.wd;if(days.has(d)&&days.size>1)days.delete(d);else days.add(d);draw(el);});
      el.querySelector("#geSave").onclick=()=>save(el,close);
      el.querySelectorAll("[data-gs]").forEach(b=>b.onclick=async()=>{const on=!b.classList.contains("on");b.classList.toggle("on",on);b.querySelector("i").textContent=on?"✓":"";
        try{await post(`/api/goals/${g.id}`,{step:+b.dataset.gs});g.steps[+b.dataset.gs].done=on;memDrop("/api/goals");if(on&&g.steps.every(x=>x.done))confetti();}catch(e){b.classList.toggle("on",!on);toast(e.message);}});
      const pg=el.querySelector("#gePlanGo");if(pg)pg.onclick=async()=>{try{const j=await post(`/api/goals/${g.id}/plan`);close();askChat(j.prompt,`Plan: ${g.title}`);}catch(e){toast(e.message);}};
      const w=el.querySelector("#geWin");if(w)w.onclick=async()=>{try{await post(`/api/goals/${g.id}/done`,{done:true});close();cheer(g,{},true);memDrop("/api/goals");loadGoals();}catch(e){toast(e.message);}};
      const x=el.querySelector("#geDel");if(x)x.onclick=()=>askRemove("goal",g.id,g.title,()=>{close();memDrop("/api/goals");loadGoals();});}});
}
function liveHTML(){   // today's count, live: how many came in, how many are for you, how many were filtered
  const w=S.watchStats; if(!w) return "";
  const ago=w.checked?Math.max(0,Math.round(Date.now()/1000-w.checked)):null;
  const when=ago==null?"":ago<60?"checked just now":ago<3600?`checked ${Math.round(ago/60)} min ago`:`checked ${new Date(w.checked*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})}`;
  const live=ago!=null&&ago<600;
  const by=w.by||{}, n3=w.groups||{mail:Object.entries(by).filter(([k])=>!["messages","calls"].includes(k)).reduce((t,[,v])=>t+v,0),messages:by.messages||0,calls:by.calls||0};
  const any=true;   // always show where things come from, even at zero
  return `<div class="ib-live"><div class="ib-top"><button class="ib-num" data-ibgo="all"><b id="ibSeen">${w.seen||0}</b><span>today</span></button>
      ${any?`<div class="ib-src">${[["mail","Email"],["messages","Messages"],["calls","Calls"]].map(([k,l])=>`<span class="ib-s" title="${l}">${srcIcon(k,34)}<b>${n3[k]}</b></span>`).join("")}</div>`:""}</div>
    <div class="ib-split"><button class="ib-k" data-ibgo="kept"><i></i>${w.kept||0} for you</button><button class="ib-w" data-ibgo="worth"><i></i>${w.worth||0} worth a look</button><button data-ibgo="filtered">${w.filtered||0} filtered</button>${w.sorting?`<span class="ib-sort">${w.sorting} sorting…</span>`:""}</div>
    <div class="ib-beat ${live&&w.mail_open!==false?"on":""}"><i></i>${w.mail_open===false?`Mail is closed on your Mac <button class="linkbtn" onclick="flip('keep_mail',true)">Open It</button>`:live?"Live":"Waiting for your Mac"}${when?" · "+esc(when):""}</div></div>`;}
setInterval(()=>{const b=$("#inboxLive");if(b&&tab()==="inbox"&&S.watchStats)b.innerHTML=liveHTML();},30000);
async function loadSendFrom(){   // which address your emails and texts go out from, and the choice when there's more than one
  const box=$("#sendFrom");if(!box)return;let d;try{d=await apiFast("/api/send-from");}catch{return;}
  const M=d.mail||[],T=d.texts||[];if(!M.length&&!T.length){box.innerHTML="";return;}
  const tl=t=>t?(t.kind==="SMS"?"SMS · via your iPhone":t.kind+(t.label?` · ${t.label}`:"")):"";
  const curT=T.find(t=>t.id===d.text_from);
  box.innerHTML=`<div class="section">${secH("Send From")}<div class="list">
    ${M.length?`<button class="row ${M.length>1?"tap":""}" id="sfMail"><span class="txt"><b>Email</b></span><span class="val">${esc(d.mail_from||M[0].email)}</span>${M.length>1?CHEV:""}</button>`:""}
    ${T.length?`<button class="row ${T.length>1?"tap":""}" id="sfText"><span class="txt"><b>Texts</b></span><span class="val">${esc(tl(curT)||"iMessage")}</span>${T.length>1?CHEV:""}</button>`:""}</div>
    <p class="foot" style="padding:6px 20px 0">Replies go from the address they wrote to.</p></div>`;
  const set=async b=>{try{await post("/api/send-from",b);memDrop("/api/send-from");toast("Saved",true);loadSendFrom();}catch(e){toast(e.message);}};
  const sm=$("#sfMail");if(sm&&M.length>1)sm.onclick=()=>actionSheet({title:"Send new emails from",actions:[...M.map(m=>({label:(m.email===d.mail_from?"✓ ":"")+m.email,fn:()=>set({mail_from:m.email})})),{label:"Cancel",style:"cancel"}]});
  const st=$("#sfText");if(st&&T.length>1)st.onclick=()=>actionSheet({title:"Send texts with",actions:[...T.map(t=>({label:(t.id===d.text_from?"✓ ":"")+tl(t),fn:()=>set({text_from:t.id})})),{label:"Cancel",style:"cancel"}]});
}
async function loadMailRec(){   // what was filtered stays folded away: one row, tap to look
  loadSendFrom();
  const box=$("#mailRec"); if(!box) return;
  let d; try{d=await api("/api/mail-log");}catch{return;}
  S.mailRec=d; const n=(d.items||[]).filter(e=>e.state==="filtered").length;
  box.innerHTML=n?`<div class="section"><div class="list"><button class="row tap" id="mrOpen"><span class="txt"><b style="font-weight:400">Filtered today</b></span><span class="val">${n}</span>${CHEV}</button></div></div>`:"";
  const o=$("#mrOpen"); if(o) o.onclick=()=>filteredSheet();
}
// Worth a Look: from real people, matters, asks nothing. Under For you, five rows, then Show All
const WL_MAX=5;
function worthHTML(){const L=S.worth||[];if(!L.length)return "";
  const row=m=>{const src=m.src||"email",who=esc(who0(m.from)||(src==="call"?"Missed call":"Message"));
    const op=src==="email"?`button class="txt ny-open" data-mid="${esc(m.id)}"`:src==="text"?`button class="txt ny-open" data-th="${esc(m.handle||"")}" data-tw="${esc(m.from||"")}" data-tm="${msgIdOf(m.id)}"`:'span class="txt"';
    return `<div class="row ny-row wl-row" data-wl="${esc(m.id)}"><${op}><b>${who}${m.ts?`<em class="ny-t">${nyWhen(m.ts)}</em>`:""}</b><small>${esc(m.why||m.subject||"")}</small></${op.split(" ")[0]}>
      <span class="ny-acts">${src==="email"?iconBtn(`data-wlalways="${esc(m.id)}"`,"Always Tell Me",NUDGE_I):""}<button class="ny-done" data-wldone="${esc(m.id)}" aria-label="Done">✓</button></span></div>`;};
  return `<div class="section ny wl"><div class="ny-h wl-h">Worth a Look<span class="ny-n">${L.length}</span></div>
    <div class="list">${L.slice(0,WL_MAX).map(row).join("")}${L.length>WL_MAX?`<div class="wl-more" hidden>${L.slice(WL_MAX).map(row).join("")}</div>`:""}</div>
    ${L.length>WL_MAX?`<button class="linkbtn wl-all" data-wlall>Show All</button>`:""}</div>`;}
function paintWorth(){const box=$("#worthLook");if(!box)return;box.innerHTML=worthHTML();
  box.querySelectorAll("[data-mid]").forEach(b=>{b.onclick=()=>openInMail(b.dataset.mid);mailLink(b.dataset.mid);});
  box.querySelectorAll("[data-th]").forEach(b=>b.onclick=()=>textSheet(b.dataset.tw,b.dataset.th,null,b.dataset.tm));
  const all=box.querySelector("[data-wlall]");if(all)all.onclick=()=>{box.querySelector(".wl-more").hidden=false;all.remove();};
  const drop=id=>{S.worth=(S.worth||[]).filter(x=>x.id!==id);[...box.querySelectorAll("[data-wl]")].find(r=>r.dataset.wl===id)?.remove();if(!S.worth.length)box.innerHTML="";};
  box.querySelectorAll("[data-wldone]").forEach(b=>b.onclick=()=>{const id=b.dataset.wldone;drop(id);post(`/api/mail-important/${encodeURIComponent(id)}/done`,{}).catch(()=>{});});
  box.querySelectorAll("[data-wlalways]").forEach(b=>b.onclick=async()=>{const id=b.dataset.wlalways,m=(S.worth||[]).find(x=>x.id===id);
    try{const j=await post(`/api/mail-important/${encodeURIComponent(id)}/always`,{});if(!j.ok)throw new Error("Couldn't find that email any more.");}catch(x){toast(x.message);return;}
    toast(`You'll always hear about mail from ${who0(m?.from)||"them"}`,true);drop(id);loadImportant();});}
// the counts at the top are doors: today → everything screened today, filtered → what was set aside, for you / worth a look → that list
document.addEventListener("click",async e=>{const b=e.target.closest("[data-ibgo]");if(!b)return;const k=b.dataset.ibgo;
  if(k==="kept"){document.querySelector("#needsYou")?.scrollIntoView({behavior:"smooth",block:"start"});return;}
  if(k==="worth"&&(S.worth||[]).length){document.querySelector("#worthLook")?.scrollIntoView({behavior:"smooth",block:"start"});return;}
  if(!S.mailRec)try{S.mailRec=await api("/api/mail-log");}catch{}
  filteredSheet(k==="all"?"all":k==="worth"?"worth":"");});
const TIER={kept:"For you",worth:"Worth a look",filtered:"Filtered",sorting:"Sorting…"};
function filteredSheet(all){const wl=all==="worth";all=all===true||all==="all";   // all: everything today; "worth": today's Worth a Look
  const d=S.mailRec||{items:[]}, L=d.items.filter(e=>all||e.state===(wl?"worth":"filtered"));
  const t=x=>new Date(x*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
  const ic={email:I('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>'),text:I('<path d="M21 12a8.5 8.5 0 0 1-12.6 7.4L3 21l1.6-5.2A8.5 8.5 0 1 1 21 12z"/>'),call:I('<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z"/>')};
  const who=e=>esc(e.from||(e.src==="call"?"Missed call":"Message"));
  if(!L.length){toast(all?"Nothing came in today yet":wl?"Nothing worth a look today":"Nothing filtered today");return;}
  const tag=e=>all&&TIER[e.state]?`<span class="wl-tag t-${esc(e.state)}">${TIER[e.state]}</span>`:"";
  sheet({title:all?"Today":wl?"Worth a Look Today":"Filtered Today",left:"Done",body:`<div class="section" style="margin-top:12px"><div class="list">${L.map((e,i)=>`<div class="row ny-row ny-${esc(e.src||"email")}">
      <${e.src==="email"?`button class="txt ny-open" data-mid="${esc(e.id)}"`:e.src==="text"?`button class="txt ny-open" data-th="${esc(e.handle||"")}" data-tw="${esc(e.from||"")}" data-tm="${msgIdOf(e.id)}"`:'span class="txt"'}><b style="font-weight:400"><span class="ny-ic">${ic[e.src]||ic.email}</span>${who(e)}<em class="ny-t">${t(e.ts)}</em></b><small>${tag(e)}${esc([e.subject,e.why].filter(Boolean).join(" · "))}</small></${e.src==="email"||e.src==="text"?"button":"span"}>
      <span class="ny-acts">${e.src==="email"&&(e.state==="filtered"||e.state==="worth")?iconBtn(`data-falways="${i}"`,"Always Tell Me",NUDGE_I):""}${e.src==="call"?(e.handle?iconBtn(`href="${esc(telOf(e.handle))}"`,"Call",CALL_I,"a"):""):iconBtn(`data-freply="${i}"`,"Reply",REPLY_I)}</span></div>`).join("")}</div></div>
    <p class="foot" style="padding:6px 20px 0">Tap the bell on an email to always hear about mail from that sender.</p>`,
    onOpen:sh=>{sh.querySelectorAll("[data-mid]").forEach(b=>{b.onclick=()=>openInMail(b.dataset.mid);mailLink(b.dataset.mid);});
      sh.querySelectorAll("[data-falways]").forEach(b=>b.onclick=async()=>{const e=L[+b.dataset.falways];if(!e)return;
        try{const j=await post(`/api/mail-important/${encodeURIComponent(e.id)}/always`,{});if(!j.ok)throw new Error("Couldn't find that email any more.");}catch(x){toast(x.message);return;}
        toast(`You'll always hear about mail from ${String(e.from||"them").replace(/"/g,"")}`,true);e.state="kept";b.closest(".ny-row")?.remove();loadImportant();loadMailRec();});
      sh.querySelectorAll("[data-th]").forEach(b=>b.onclick=()=>textSheet(b.dataset.tw,b.dataset.th,null,b.dataset.tm));
      sh.querySelectorAll("[data-freply]").forEach(b=>b.onclick=()=>{const e=L[+b.dataset.freply];if(!e)return;sh.querySelector(".navbtn.l")?.click();
        if(e.src==="email")return mailReply(e.id,e.from,e.subject);submit(replyAsk(e.from,e.handle),false,`Reply to ${String(e.from||"").replace(/\s*<.*$/,"").replace(/\s*\(in [^)]*\)$/,"").replace(/"/g,"")}`);});}});
}
/* ---------- Notes: what you wrote, and meetings you recorded (summary, to-dos, transcript, recording) ---------- */
async function loadNotes(){
  const el=$("#v-notes");
  let d; try{d=await apiFast("/api/notebook",()=>{if(tab()==="notes")loadNotes();});}catch(e){el.innerHTML=`<div class="large">Notes</div>${failHTML(e)}`;failBind(el,()=>loadNotes());return;}
  const day=ts=>{const x=new Date(ts*1000),n=new Date();if(x.toDateString()===n.toDateString())return "Today";const y=new Date(n-864e5);if(x.toDateString()===y.toDateString())return "Yesterday";return x.toLocaleDateString("en-US",{weekday:"long",month:"short",day:"numeric"});};
  const groups={};for(const it of d.items)(groups[day(it.ts)]=groups[day(it.ts)]||[]).push(it);
  const mic=I('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>'), pen=I('<path d="M4 20h4L19 9l-4-4L4 16z"/>');
  el.innerHTML=`<div class="large">Notes</div>
    <div class="nb-acts"><button class="nb-act" id="nbRec2"><span class="nb-ai" style="background:#ff3b30">${I('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>')}</span><span><b>Record</b><small>A meeting, into notes</small></span></button>
      <button class="nb-act" id="nbWrite2"><span class="nb-ai" style="background:#ff9f0a">${I('<path d="M4 20h4L19 9l-4-4L4 16z"/>')}</span><span><b>Write</b><small>A quick note</small></span></button></div>
    ${d.items.length?Object.entries(groups).map(([g,list],gi)=>`<div class="section">${secH(g,gi===0?"notes":"")}<div class="list ed-list" data-edl="notes">${list.map(it=>edRow(`note|${esc(it.id)}|${esc(it.title)}`,`<button class="row tap" data-nb="${esc(it.id)}">
      <span class="nb-ic">${it.kind==="meeting"?mic:pen}</span><span class="txt"><b>${esc(it.title)}</b><small>${esc(it.preview||"")}</small></span>
      <span class="val">${it.kind==="meeting"?`${it.minutes} min`:new Date(it.ts*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})}</span></button>`)).join("")}</div></div>`).join("")
    :`<div class="nb-empty"><b>No notes yet</b><span>Record a meeting to get notes</span></div>`}
    <div class="section">${secH("Recordings")}<div class="list"><div class="row"><span class="txt"><b>Keep Recordings</b></span><label class="switch"><input type="checkbox" id="nbKeep" ${d.keep_audio?"checked":""}><span></span></label></div></div></div>
    <div style="height:24px"></div>`;
  $("#nbKeep").onchange=async e=>{try{await post("/api/switch",{name:"keep_audio",on:e.target.checked});memDrop("/api/notebook");loadNotes();}catch(err){toast(err.message);}};
  $("#nbRec2").onclick=()=>recordNow(); $("#nbWrite2").onclick=()=>writeNote();
  clearTimeout(S.nbPoll); if(d.items.some(x=>x.status==="writing"||x.status==="recording")) S.nbPoll=setTimeout(()=>{if(tab()==="notes"){memDrop("/api/notebook");loadNotes();}},5000);
  el.querySelectorAll("[data-nb]").forEach(b=>b.onclick=()=>noteDetail(b.dataset.nb));
}
async function noteDetail(id){
  let n; try{n=await api("/api/notebook/"+encodeURIComponent(id));}catch(e){toast(e.message);return;}
  const when=fmtWhen(n.ts);
  const askDelete=()=>actionSheet({message:n.kind==="meeting"?"Delete this meeting? Apple Notes keeps a copy.":"Delete this note? (Apple Notes keeps its copy.)",
      actions:[{label:"Delete",style:"destructive",fn:async()=>{try{await del("/api/notebook/"+encodeURIComponent(id));memDrop("/api/notebook");loadNotes();toast("Deleted");}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]});
  if(n.kind==="note"){sheet({title:"",left:"Done",right:"Delete",body:`<div class="nb-doc"><small>${esc(when)}</small><h2>${esc(n.title)}</h2><div class="nb-text">${esc(n.text).replace(/\n/g,"<br>")}</div></div>`,onRight:()=>{askDelete();}});return;}
  const N=n.notes||{}, done=new Set(n.done||[]), t=x=>`<button class="mt-t" data-at="${x}">${mclock(x)}</button>`;
  const writing=n.status==="writing"||n.status==="recording";
  const acts=(N.actions||[]).map((a,i)=>`<label class="mt-todo ${done.has(i)?"done":""}"><input type="checkbox" data-act="${i}" ${done.has(i)?"checked":""}><span><b>${esc(a.what)}</b><small>${a.who&&a.who.toLowerCase()!=="me"?esc(a.who):"You"}${a.due?` · by ${esc(new Date(a.due+"T12:00").toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"}))}`:""}</small></span></label>`).join("");
  const topics=(N.topics||[]).length?N.topics.map(x=>`<div class="mt-topic"><h4>${esc(x.title)}${x.at!=null?t(x.at):""}</h4><ul>${x.points.map(p=>`<li>${esc(p)}</li>`).join("")}</ul></div>`).join("")
    :(N.summary||[]).length?`<ul class="nb-ul">${N.summary.map(p=>`<li>${esc(p)}</li>`).join("")}</ul>`:"";
  const list=(h,a)=>a&&a.length?`<h3 class="mt-h">${h}</h3><ul class="nb-ul">${a.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`:"";
  const segs=(n.segments||[]).map(x=>`<button class="mt-seg" data-at="${x.at}"><em>${mclock(x.at)}</em><span>${esc(x.text)}</span></button>`).join("");
  const total=Math.max(n.minutes*60,((n.audio||[]).at(-1)?.at||0)+(n.chunk_sec||30));
  sheet({title:"",left:"Done",right:"Delete",body:`<div class="nb-doc mt">
      <small>${esc(when)} · ${n.minutes} min${n.attendees?.length?` · ${esc(n.attendees.map(a=>a.replace(/\s*<.*$/,"")).slice(0,4).join(", "))}`:""}</small>
      <h2>${esc(writing?"Writing your notes…":n.title)}</h2>
      ${N.tldr?`<div class="mt-tldr">${esc(N.tldr)}</div>`:""}
      ${(n.audio||[]).length?`<div class="mt-player"><button id="mtPlay" aria-label="Play">${I('<path d="M7 5l12 7-12 7z"/>')}</button><div class="mt-bar"><i id="mtFill"></i></div><span id="mtNow">0:00</span><span class="mt-tot">${mclock(total)}</span></div><audio id="mtAudio" preload="none"></audio>`:""}
      ${acts?`<h3 class="mt-h">To do</h3><div class="mt-todos">${acts}</div>`:""}
      ${topics?`<h3 class="mt-h">Notes</h3>${topics}`:""}
      ${list("Decisions",N.decisions)}${list("Open questions",N.open_questions)}
      ${(n.marks||[]).length?`<h3 class="mt-h">Marked moments</h3><div class="mt-marks">${n.marks.map(k=>`<button data-at="${k.at}">★ ${mclock(k.at)}${k.label?` · ${esc(k.label)}`:""}</button>`).join("")}</div>`:""}
      ${n.jots?`<details class="nb-tr"><summary>My notes</summary><div>${esc(n.jots).replace(/\n/g,"<br>")}</div></details>`:""}
      ${segs?`<details class="nb-tr" ${topics?"":"open"}><summary>Transcript</summary><div class="mt-segs">${segs}</div></details>`:""}
    </div>`,
    onRight:()=>{askDelete();},
    onOpen:sh=>{
      sh.querySelectorAll("[data-act]").forEach(c=>c.onchange=async()=>{c.closest(".mt-todo").classList.toggle("done",c.checked);
        try{await post(`/api/notebook/${encodeURIComponent(id)}/action`,{i:+c.dataset.act,done:c.checked});}catch{}});
      const au=sh.querySelector("#mtAudio"), pb=sh.querySelector("#mtPlay"); if(!au) return;
      let k=0,playing=false;
      const icon=()=>{pb.innerHTML=playing?I('<path d="M7 5h4v14H7zM13 5h4v14h-4z"/>'):I('<path d="M7 5l12 7-12 7z"/>');};
      const load=(i,off=0)=>{k=i;au.src=`/api/notebook/${encodeURIComponent(id)}/audio/${encodeURIComponent(n.audio[i].name)}`;
        au.onloadedmetadata=()=>{try{au.currentTime=off;}catch{}};au.play().then(()=>{playing=true;icon();}).catch(()=>{});};
      const playAt=sec=>{let i=0;n.audio.forEach((a,j)=>{if(a.at<=sec)i=j;});load(i,Math.max(0,sec-n.audio[i].at));};
      au.onended=()=>{if(k+1<(n.audio||[]).length)load(k+1);else{playing=false;icon();}};
      au.ontimeupdate=()=>{const now=n.audio[k].at+au.currentTime;sh.querySelector("#mtNow").textContent=mclock(now);sh.querySelector("#mtFill").style.width=Math.min(100,now/total*100)+"%";
        sh.querySelectorAll(".mt-seg").forEach(b=>{const a=+b.dataset.at;b.classList.toggle("now",a<=now&&now<a+(n.chunk_sec||30));});};
      pb.onclick=()=>{if(playing){au.pause();playing=false;icon();}else if(au.src){au.play();playing=true;icon();}else load(0);};
      sh.querySelector(".mt-bar").onclick=e=>{const r=e.currentTarget.getBoundingClientRect();playAt((e.clientX-r.left)/r.width*total);};
      sh.querySelectorAll("[data-at]").forEach(b=>b.onclick=e=>{e.preventDefault();const d=b.closest("details");if(d&&!d.open)d.open=true;playAt(+b.dataset.at);});
    }});
}
async function loadImportant(){const prev=S.watchStats?.seen;try{const j=await api("/api/mail-important");S.important=j.items||[];S.worth=j.worth||[];S.watchStats=j.stats||null;}catch{return;}
  paintWorth();
  arrivals(); updateBadges(); goPaint(); bindForYou(); loadCharges();
  const lv=$("#inboxLive"); if(lv){lv.innerHTML=liveHTML();if(prev!=null&&S.watchStats&&S.watchStats.seen>prev){const n=$("#ibSeen");n&&n.classList.add("bump");}}
  const box=$("#needsYou");if(box){box.innerHTML=needsYouHTML();bindNeedsYou(box);}}
// Waiting on someone: follow up where you asked: the same email thread, or the same text conversation
function followAsk(p){const who=p.who||"them";
  if(p.channel==="email"&&p.mid)return `I emailed ${who}${p.about?` about "${p.about}"`:""} and haven't heard back. Read my sent email (mail id ${p.mid}), then draft a short, friendly follow-up as a reply in that same thread (reply_to ${p.mid}) for me to approve.`;
  if(p.channel==="text"&&p.contact)return `${who} hasn't replied to my text${p.about?` (${p.about})`:""}. Read our conversation (messages_read who="${p.contact}"; this exact person, don't ask which one) and draft a short, friendly follow-up text to ${p.contact} for me to approve.`;
  return `${who} hasn't replied (${p.text}). Draft a short, friendly follow-up ${p.channel==="text"?"text":"email"} to ${p.contact||who} for me to approve.`;}
function followOpen(p){const fu={label:"Follow Up",ask:followAsk(p),short:`Follow up with ${p.who}`};
  if(p.channel==="email"&&p.mid)return mailSheet(p.mid,fu);
  if(p.channel==="text"&&(p.contact||msgIdOf(p.id)))return textSheet(p.who,p.contact,fu,msgIdOf(p.id));
  submit(fu.ask,false,fu.short);}
// From the Inbox you already know exactly who it is: hand Yolkee their number/email so it never has to ask "which Sam?"
function replyAsk(who,handle,mid){who=String(who||"").replace(/\s*\(in [^)]*\)$/,"");
  if(!handle&&mid)return `Read my recent texts in "${who}" (messages_read who="msg:${mid}"; this exact conversation, don't ask which one) and draft a short reply in my style for me to approve.`;
  return handle?`Read my recent texts with ${who} (messages_read who="${handle}"; this is the exact ${who} who texted me, don't ask which one) and draft a short reply in my style for me to approve, sent to ${handle}. In your answer just tell me in a line what they said; don't repeat the draft.`
    :`Read my recent texts with ${who} and draft a short reply in my style for me to approve.`;}
function bindNeedsYou(box){
  if(!box._seen){box._seen=1;box.addEventListener("click",e=>{const r=e.target.closest?.("[data-ny]");if(r)seenOne(r.dataset.ny);},true);}   // open it or act on it: no longer new
  box.querySelectorAll("[data-hask]").forEach(b=>b.onclick=()=>submit(b.dataset.hask,false,b.textContent.trim().slice(0,60)));
  box.querySelectorAll("[data-nycall]").forEach(a=>a.addEventListener("click",()=>{const id=a.dataset.nycall;
    S.important=S.important.filter(x=>x.id!==id);post(`/api/mail-important/${encodeURIComponent(id)}/done`,{}).catch(()=>{});
    setTimeout(()=>{a.closest(".ny-row")?.remove();},400);}));
  box.querySelectorAll("[data-mrec]").forEach(b=>b.onclick=()=>meetingSheet());
  box.querySelectorAll("[data-pin]").forEach(b=>b.onclick=async()=>{const id=b.dataset.pin,p=(S.home?.people||[]).find(x=>x.id===id);if(!p)return;
    const on=!p.pkg?.pinned;p.pkg={...(p.pkg||{}),pinned:on};b.classList.toggle("on",on);b.closest(".pk-row")?.classList.toggle("pinned",on);
    toast(on?"Kept on your home screen until you tap ✓":"Unpinned",on);post(`/api/packages/${encodeURIComponent(id)}/pin`,{on}).catch(()=>{});});
  box.querySelectorAll("[data-report]").forEach(b=>b.onclick=()=>reportSheet(b.dataset.report));
  box.querySelectorAll("[data-fold]").forEach(b=>b.onclick=()=>{const k=b.dataset.fold, body=b.nextElementSibling||b.parentElement.querySelector(".ny-pins");
    const target=k==="pins"?b.parentElement.querySelector(".ny-pins"):b.nextElementSibling; const close=!target.hidden;
    target.hidden=close;FOLD.set(k,close);b.querySelector(".ny-chev")?.classList.toggle("open",!close);});
  box.querySelectorAll("[data-mlog]").forEach(b=>b.onclick=mailLogSheet);
  box.querySelectorAll("[data-wchat]").forEach(b=>b.onclick=()=>{const id=+b.dataset.wchat;if(id){setChat(id);nav("#/chat/"+id);}else nav("#/chats");});
  box.querySelectorAll("[data-refresh]").forEach(b=>b.onclick=()=>homeRefresh());
  box.querySelectorAll("[data-npin]").forEach(b=>b.onclick=()=>{const id=b.dataset.nid, kind=b.dataset.npin;if(kind==="mail")seenOne(id);
    const it=kind==="mail"?(S.important||[]).find(x=>x.id===id):(homeNow().items||[]).find(x=>x.id===id); const on=!(it&&it.pinned);
    if(it)it.pinned=on; b.classList.toggle("on",on); b.closest(".ny-row")?.classList.toggle("pinned",on);
    toast(on?"Pinned. It stays here until you tap ✓":"Unpinned",on);
    post(kind==="mail"?`/api/mail-important/${encodeURIComponent(id)}/pin`:`/api/home/${encodeURIComponent(id)}/pin`,{on}).catch(()=>{});});
  box.querySelectorAll("[data-copy]").forEach(b=>b.onclick=async()=>{try{await navigator.clipboard.writeText(b.dataset.copy);toast("Code copied",true);}catch{}});
  box.querySelectorAll("[data-nudge]").forEach(b=>b.onclick=()=>{const p=(homeNow().people||[]).find(x=>x.id===b.dataset.nudge);if(!p)return;
    submit(followAsk(p),false,`Follow up with ${p.who}`);});
  box.querySelectorAll("[data-fuopen]").forEach(b=>b.onclick=()=>{const p=(homeNow().people||[]).find(x=>x.id===b.dataset.fuopen);if(p)followOpen(p);});
  box.querySelectorAll("[data-preply]").forEach(b=>b.onclick=()=>submit(replyAsk(b.dataset.preply,b.dataset.ph),false,`Reply to ${String(b.dataset.preply||"").replace(/\s*<.*$/,"").replace(/\s*\(in [^)]*\)$/,"").replace(/"/g,"")}`));
  box.querySelectorAll("[data-pdone]").forEach(a=>a.addEventListener("click",()=>{const id=a.dataset.pdone;
    if(S.home)S.home.people=(S.home.people||[]).filter(x=>x.id!==id);post(`/api/home/${encodeURIComponent(id)}/done`,{}).catch(()=>{});
    setTimeout(()=>{a.closest(".ny-row")?.remove();if(!box.querySelector(".ny-row"))box.innerHTML="";},400);}));
  box.querySelectorAll("[data-hdone]").forEach(b=>b.onclick=()=>{const id=b.dataset.hdone;
    if(S.home){S.home.items=(S.home.items||[]).filter(x=>x.id!==id);S.home.people=(S.home.people||[]).filter(x=>x.id!==id);}b.closest(".ny-row").remove();
    if(!box.querySelector(".ny-row"))box.innerHTML="";post(`/api/home/${encodeURIComponent(id)}/done`,{}).catch(()=>{});});
  box.querySelectorAll("[data-mid]").forEach(b=>{b.onclick=()=>openInMail(b.dataset.mid);mailLink(b.dataset.mid);});
  box.querySelectorAll("[data-th]").forEach(b=>b.onclick=()=>textSheet(b.dataset.tw,b.dataset.th,null,b.dataset.tm));
  box.querySelectorAll("[data-nydone]").forEach(b=>b.onclick=async()=>{const id=b.dataset.nydone;S.important=S.important.filter(x=>x.id!==id);b.closest(".ny-row").remove();
    if(!box.querySelector(".ny-row"))box.innerHTML="";post(`/api/mail-important/${encodeURIComponent(id)}/done`,{}).catch(()=>{});});
  box.querySelectorAll("[data-nyreply]").forEach(b=>b.onclick=()=>{const m=S.important.find(x=>x.id===b.dataset.nyreply);if(!m)return;
    mailReply(m.id,m.from,m.subject);});
}
/* ---- Going On: everything live in one place on Home, what needs you first: chats waiting for your OK, chats
   working, new answers, and Developer requests (working, done, or needing you). Nothing going on: the section isn't there ---- */
const GO_MAX=5;
const goToday=ts=>ts*1000>=new Date().setHours(0,0,0,0);   // only today's news: what waits on you or is working stays however old
const goMail=()=>(S.important||[]).filter(m=>(m.src||"email")==="email"&&(m.pinned||goToday(m.ts||0)));   // today's emails that need you (and ones you pinned)
// Going On is what Yolkee found for you (mail that needs you, a new charge, Developer news). What's waiting in
// Chat isn't repeated here: the Chat tab's badge and the line under Yolkee's name say it, where you answer it
function goingOn(){
  const D=[...devWork(),...devNews()], dev=i=>({dev:i,rank:i.status==="need_me"?0:i.status==="running"?1:2,ts:i.updated||0});
  return D.map(dev).filter(x=>x.rank<2||goToday(x.ts)).sort((a,b)=>a.rank-b.rank||b.ts-a.ts);}
function goRow(x){
  if(x.mail){const m=x.mail,who=who0(m.from)||"Email",rc=REPLIES.open(String(m.id));   // tap: the whole email, with Reply
    if(rc){const c=(S.chats||[]).find(y=>y.id===rc)||{};   // a reply is on its way: tap goes to it
      return `<a class="row tap go-row" href="#/chat/${rc}" data-go="${rc}"><span class="fy-i">${I('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>')}</span><span class="txt"><b>${esc(who)}</b><small class="${c.pending?"go-you":"go-work"}">${c.pending?"Reply ready for your OK":c.active!==0?"Writing your reply…":"Reply in Chat"}</small></span>${CHEV}</a>`;}
    return `<div class="swipe" data-mailsw="${esc(m.id)}"><a class="row tap front go-row go-mail" href="javascript:void 0" data-gomail="${esc(m.id)}"><span class="fy-i">${I('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>')}</span><span class="txt"><b>${esc(who)}</b><small class="go-you">${esc(m.why||m.subject||"Needs you")}</small></span>${CHEV}</a><button class="del">Done</button></div>`;}
  if(x.tx){const t=x.tx;   // tap: this charge and the month so far
    return `<div class="swipe" data-txsw="${esc(t.id)}"><a class="row tap front go-row go-tx" href="javascript:void 0" data-gotx="${esc(t.id)}"><span class="fy-i" style="--fc:var(--green)">${I('<rect x="2.5" y="5" width="19" height="14" rx="2.5"/><path d="M2.5 10h19M6 15h4"/>')}</span><span class="txt"><b>${esc(t.name)}</b><small>${usd(t.amount)}${t.category?" · "+esc(t.category):""}</small></span>${CHEV}</a><button class="del">Done</button></div>`;}
  if(x.dev){const i=x.dev,row=`<a class="row tap front go-row" href="javascript:void 0" data-godev="${i.chat}"><span class="fy-i">${I('<path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/>')}</span><span class="txt"><b>${esc(i.short||i.title)}</b><small class="${x.rank===0?"go-you":x.rank===1?"go-work":""}">${["Needs you","Working","Done"][x.rank]}</small></span>${CHEV}</a>`;
    return x.rank===1?row:`<div class="swipe" data-devsw="${i.chat}">${row}<button class="del">Remove</button></div>`;}   // still working: nothing to remove yet
  const c=x.c, fact=c.pending?"Needs your OK":c.active?"Working":"New answer";
  return `<a class="row tap go-row" href="#/chat/${c.id}" data-go="${c.id}"><span class="hc-av">${yolkee(30,c.active?"typing":c.pending?"waiting":"happy")}</span><span class="txt"><b>${esc(c.title||"Chat")}</b><small class="${c.pending?"go-you":c.active?"go-work":""}">${fact}</small></span>${CHEV}</a>`;}
function goingOnHTML(){const M=[...goMail().map(mail=>({mail})),...(S.charges||[]).map(tx=>({tx}))],L=goingOn();if(!M.length&&!L.length)return "";
  return `<div class="section go-sec">${secH("Going On","",L.length>GO_MAX?`<a class="ed-btn" href="#/chats">See All</a>`:"")}<div class="list">${[...M,...L.slice(0,GO_MAX)].map(goRow).join("")}</div></div>`;}
// Every charge that posts shows here too: tap it for the details and the month so far, swipe it Done
async function loadCharges(){try{S.charges=(await api("/api/money/new")).items||[];}catch{return;}goPaint();}
function chargeDone(id){S.charges=(S.charges||[]).filter(x=>x.id!==id);post(`/api/money/new/${encodeURIComponent(id)}/done`,{}).catch(()=>{});goPaint();}
function chargeSheet(t){
  const longDate=new Date(t.date+"T12:00").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"});
  sheet({title:"Charge",left:"Close",body:`<div style="padding:18px 20px 6px;text-align:center">
      <div style="font-size:34px;font-weight:700">${usd(t.amount)}</div>
      <div style="font-size:19px;font-weight:600;margin-top:4px">${esc(t.name)}</div>
      <div style="color:var(--label2);margin-top:4px;font-size:15px">${longDate}${t.account?` · ${esc(t.account)}${t.mask?" ••"+esc(t.mask):""}`:""}</div></div>
    <div class="section"><h3>This Month</h3><div class="spend card-ish" id="chMonth"><div class="empty">${yolkee(36,"typing")}</div></div></div>
    <div class="section"><button class="btn-wide" id="chMoney">See It in Finance</button></div>`,
    onOpen:async(el,close)=>{
      el.querySelector("#chMoney").onclick=()=>{close();nav("#/money");};
      let r;try{r=await api("/api/money/month?m="+t.date.slice(0,7));}catch{el.querySelector("#chMonth").innerHTML=`<div class="empty">Couldn't load this month.</div>`;return;}
      const c=r.categories||[],p=r.prev_total;
      el.querySelector("#chMonth").innerHTML=`<div class="sp-sum"><b>${usd(r.total)}</b>${p==null?"":`<small>vs ${usd(p)} last month</small>`}</div>
        ${c.length?`<div class="sp-donut">${donut(c,r.total)}<div class="sp-legend">${c.slice(0,9).map((x,i)=>`<div><i style="background:${PAL[i]}"></i><span>${esc(x.category)}</span><em>${usd(x.total).replace(/\.\d\d$/,"")}</em></div>`).join("")}</div></div>`:""}`;}});}
// a developer row opens its conversation right away (even if you're already on that page)
document.addEventListener("click",e=>{const a=e.target.closest?.("[data-godev]");if(!a)return;e.preventDefault();const h="#/dev/"+a.dataset.godev;if(location.hash===h)route();else nav(h);});
document.addEventListener("click",e=>{const a=e.target.closest?.("[data-gotx]");if(!a)return;e.preventDefault();const t=(S.charges||[]).find(x=>x.id===a.dataset.gotx);if(t)chargeSheet(t);});
["touchstart","contextmenu"].forEach(ev=>document.addEventListener(ev,e=>{const w=e.target.closest?.(".swipe[data-txsw]:not([data-swon])");if(!w)return;
  w.dataset.swon="1";swipeable(w,()=>chargeDone(w.dataset.txsw),"Done with it? It leaves Home.");},{capture:true,passive:true}));
function mailDone(id){S.important=(S.important||[]).filter(x=>x.id!==id);post(`/api/mail-important/${encodeURIComponent(id)}/done`,{}).catch(()=>{});updateBadges();goPaint();}
document.addEventListener("click",e=>{const a=e.target.closest?.("[data-gomail]");if(!a)return;e.preventDefault();seenOne(a.dataset.gomail);openInMail(a.dataset.gomail);});
["touchstart","contextmenu"].forEach(ev=>document.addEventListener(ev,e=>{const w=e.target.closest?.(".swipe[data-mailsw]:not([data-swon])");if(!w)return;
  w.dataset.swon="1";swipeable(w,()=>mailDone(w.dataset.mailsw),"Done with it? It leaves Home.");},{capture:true,passive:true}));
function goPaint(){const box=$("#goingOn");if(!box)return;const h=goingOnHTML();if(box.dataset.h!==h)box.innerHTML=box.dataset.h=h;}   // the same list: leave it be
// While Yolkee barely knows you, it says so like a person would and offers to ask; "Not now" waits until tomorrow
const KNOW_ASK="Get to know me, like a new friend would. Ask me one short, warm question at a time, with tap-to-pick choices when they help: what I do, my usual day, the people in my life, what I enjoy, how I like to eat. Remember each answer with the memory tool. After five or so, tell me in a few short lines what you've learned so I can correct you, and that it stays on my Mac.";
function knowInvite(){if(store.get("yolkee.knowLater")===ymd(new Date()))return;   // "let me get to know you": one Right Now row, not a bubble of its own
  apiFast("/api/identity/knowledge").then(k=>{if(!k)return;const on=!(k.percent>=40);store.set("yolkee.fyKnow",on?"1":"0");
    if(on&&!$("#forYou")?.childElementCount)return;   // Right Now isn't on Home yet: the row waits for Home's next drawing instead of pushing everything down now
    if(on!==FY_KNOW){FY_KNOW=on;bindForYou();}}).catch(()=>{});}
function bindHello(el){
  if(el.querySelector("#helloH")) loadHome();
  try{bindLetter();}catch{}
  loadBriefs();devCheck();loadImportant();
  loadChats().then(()=>paint()).catch(()=>{});
  const me=el.querySelector("#helloMe"); if(me){let n=0;me.onclick=()=>{const H=homeNow(),L=CHIRPS[H.slot];
    me.classList.remove("hop");void me.offsetWidth;me.classList.add("hop");
    const p=$("#helloP"); if(p){p.textContent=n%(L.length+1)===L.length?H.line:L[n%(L.length+1)];} n++;};}
  const rn=el.querySelector("#obRename"); if(rn) rn.onclick=renameSheet;
  knowInvite();
  if(el.querySelector("#forYou")){bindForYou();loadForYou();}
  if(el.querySelector("#homeNews"))loadHomeNews();

  el.querySelectorAll("[data-p]:not(.ask-t)").forEach(b=>b.onclick=()=>{const p=b.dataset.p;
    if(p==="Take a note: ")return noteChooser();
    if(p==="__meal__")return quickMeal();
    if(p.endsWith(" ")){setMode("text");input.value=p;grow();input.focus();input.setSelectionRange(p.length,p.length);}
    else submit(p);});
  const lg=$("#lhGo"); if(lg) lg.onclick=()=>localAiSheet([]);
  const ln=$("#lhNo"); if(ln) ln.onclick=()=>{store.set("yolkee.lhNo","1");$("#lhCard")?.remove();};
  const go=$("#obGo"); if(go) go.onclick=async()=>{const you=$("#obYou").value.trim();try{await post("/api/identity/onboard",{user_name:you});S.youName=you;await loadState();renderChat();}catch(e){toast(e.message);}};
  const inp=$("#obYou"); if(inp) inp.onkeydown=e=>{if(e.key==="Enter")$("#obGo").click();};
}

const FT_IC={zoom:`<svg class="ft-ic" viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="6" fill="#0b5cff"/><rect x="4.5" y="8" width="10" height="8" rx="2" fill="#fff"/><path d="M15.5 11 19.5 8.5v7L15.5 13z" fill="#fff"/></svg>`,
  meet:`<svg class="ft-ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="6" width="13" height="12" rx="2.5" fill="#00832d"/><path d="M2.5 8.5A2.5 2.5 0 0 1 5 6h5.5v6h-8z" fill="#0066da"/><path d="M2.5 12h8v6H5a2.5 2.5 0 0 1-2.5-2.5z" fill="#2684fc"/><path d="M10.5 6H13a2.5 2.5 0 0 1 2.5 2.5V12h-5z" fill="#ffba00"/><path d="M15.5 10.5 21.5 6.5v11l-6-4z" fill="#00ac47"/></svg>`,
  teams:`<svg class="ft-ic" viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="6" fill="#5b5fc7"/><path d="M6.5 7.5h11v2.6h-4.1V17h-2.8v-6.9H6.5z" fill="#fff"/></svg>`};
async function freeTimesSheet(){   // a link others open to pick a time; they see only when you're busy, never what
  let info={email:"",emails:[]}; try{info=await api("/api/booking");}catch{}
  const st={minutes:30,days:365,from:9,to:18,weekends:false,group:0,place:["zoom","meet","teams","in_person"].includes(info.place)?info.place:"in_person"};
  const LINKS=info.links||{}, PL=[["in_person","In Person"],["zoom",FT_IC.zoom,"Zoom"],["meet",FT_IC.meet,"Google Meet"],["teams",FT_IC.teams,"Microsoft Teams"]];   // a year: Yolkee checks the time is still free when someone books
  const seg=(k,opts)=>`<div class="seg" data-seg="${k}" style="margin:0 16px 4px">${opts.map(([v,l])=>`<button data-v="${v}" class="${st[k]==v?"on":""}">${l}</button>`).join("")}</div>`;
  const hr=h=>new Date(2026,0,1,h).toLocaleTimeString("en-US",{hour:"numeric"});
  const sel=(id,v,r)=>`<select class="ft-sel" id="${id}">${r.map(h=>`<option value="${h}" ${h===v?"selected":""}>${hr(h)}</option>`).join("")}</select>`;
  sheet({title:"Share My Free Times",left:"Cancel",body:`<div id="ftBox">
      <div class="section" style="margin-top:12px"><h3>With</h3>${seg("group",[[0,"One Person"],[1,"A Group"]])}
        <div id="ftTW" hidden><div class="list" style="margin-top:8px"><label class="row ft-row"><span class="txt"><b style="font-weight:400">For</b></span>
          <input class="ft-sel" id="ftTitle" placeholder="Book club" maxlength="60" autocomplete="off" style="text-align:right"></label></div></div></div>
      <div class="section"><h3>Where</h3><div class="seg" data-pl style="margin:0 16px 4px;flex-wrap:wrap">${PL.map(([v,l,a])=>`<button data-v="${v}" class="${st.place===v?"on":""}${a?" ft-app":""}"${a?` aria-label="${a}" title="${a}"`:""}>${l}</button>`).join("")}</div>
        <div class="list" id="ftWhere" style="margin-top:8px" hidden><label class="row ft-row"><span class="txt"><b style="font-weight:400" id="ftWhereL">Your link</b></span>
          <input class="ft-sel" id="ftWhereV" autocomplete="off" style="text-align:right;min-width:0;flex:1"></label></div>
        <p class="foot" id="ftWhereF" style="margin:6px 16px 0" hidden></p></div>
      <div class="section"><h3>Meeting length</h3>${seg("minutes",[[15,"15 min"],[30,"30 min"],[45,"45 min"],[60,"1 hour"]])}</div>
      <div class="section"><h3>Show</h3><div id="ftDays">${seg("days",[[7,"1 Week"],[30,"1 Month"],[90,"3 Months"],[365,"A Year"]])}</div></div>
      <div class="section"><div class="list">
        <label class="row ft-row"><span class="txt"><b style="font-weight:400">From</b></span>${sel("ftFrom",9,[...Array(16)].map((_,i)=>i+6))}</label>
        <label class="row ft-row"><span class="txt"><b style="font-weight:400">Until</b></span>${sel("ftTo",18,[...Array(16)].map((_,i)=>i+9))}</label>
        <div class="row"><span class="txt"><b style="font-weight:400">Weekends</b></span>${SW("ftWk",false)}</div>
        <label class="row ft-row"><span class="txt"><b style="font-weight:400">Requests go to</b></span>${(info.emails||[]).length?`<select class="ft-sel" id="ftEmail">${info.emails.map(e=>`<option ${e===info.email?"selected":""}>${esc(e)}</option>`).join("")}</select>`
          :`<input class="ft-sel" id="ftEmail" type="email" value="${esc(info.email||"")}" placeholder="you@example.com">`}</label>
      </div></div>
      <p class="foot" id="ftErr" style="color:var(--red);text-align:center" hidden></p>
      <div style="padding:4px 16px 20px"><button class="btn-wide" id="ftGo">Create Link</button></div></div>`,
    onOpen:sh=>{
      const whereUI=()=>{const w=sh.querySelector("#ftWhere"),v=sh.querySelector("#ftWhereV"),f=sh.querySelector("#ftWhereF"),vid=["zoom","meet","teams"].includes(st.place);
        w.hidden=!(vid||st.place==="in_person");f.hidden=true;
        if(vid){sh.querySelector("#ftWhereL").textContent="Your link";v.type="url";v.placeholder={zoom:"Paste your Zoom link",meet:"Paste your Meet link",teams:"Paste your Teams link"}[st.place];
          v.value=LINKS[st.place]||"";if(LINKS[st.place]&&(info.found||[]).includes(st.place)){f.textContent="Found in your calendar.";f.hidden=false;}}
        else if(st.place==="in_person"){sh.querySelector("#ftWhereL").textContent="Place";v.type="text";v.placeholder="Room or address";v.value="";}};
      sh.querySelectorAll("[data-pl] button").forEach(b=>b.onclick=()=>{st.place=b.dataset.v;sh.querySelectorAll("[data-pl] button").forEach(x=>x.classList.toggle("on",x===b));whereUI();});
      whereUI();
      sh.querySelectorAll("[data-seg]").forEach(g=>g.querySelectorAll("button").forEach(b=>b.onclick=()=>{st[g.dataset.seg]=+b.dataset.v;g.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b));
        if(g.dataset.seg==="group"){sh.querySelector("#ftTW").hidden=!st.group;   // a group: everyone marks what works, up to a month
          st.days=st.group?14:365;sh.querySelector("#ftDays").innerHTML=st.group?seg("days",[[7,"1 Week"],[14,"2 Weeks"],[30,"1 Month"]]):seg("days",[[7,"1 Week"],[30,"1 Month"],[90,"3 Months"],[365,"A Year"]]);
          const dg=sh.querySelector('#ftDays [data-seg="days"]');dg.querySelectorAll("button").forEach(b2=>b2.onclick=()=>{st.days=+b2.dataset.v;dg.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b2));});}}));
      sh.querySelector("#ftGo").onclick=async e=>{const b=e.currentTarget,err=sh.querySelector("#ftErr");err.hidden=true;
        if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(sh.querySelector("#ftEmail").value.trim())){err.textContent="Add the email address requests should go to.";err.hidden=false;sh.querySelector("#ftEmail").focus();return;}
        if(+sh.querySelector("#ftFrom").value>=+sh.querySelector("#ftTo").value){err.textContent="Pick an end time after the start.";err.hidden=false;return;}
        b.disabled=true;b.textContent="Making your link…";
        try{const j=await post("/api/booking/link",{minutes:st.minutes,days:st.days,from:+sh.querySelector("#ftFrom").value,to:+sh.querySelector("#ftTo").value,
            weekends:sh.querySelector('[data-sw="ftWk"]')?.checked||false,email:sh.querySelector("#ftEmail").value.trim(),tz:Intl.DateTimeFormat().resolvedOptions().timeZone,
            group:!!st.group,title:sh.querySelector("#ftTitle").value.trim(),place:st.place,
            ...(st.place==="in_person"?{location:sh.querySelector("#ftWhereV").value.trim()}:["zoom","meet","teams"].includes(st.place)?{meet_url:sh.querySelector("#ftWhereV").value.trim()}:{})});
          const what=sh.querySelector("#ftTitle").value.trim();
          const msg=j.url?(st.group?`${what?what+": w":"W"}hich times work for you? Tap them here and I'll find the one that suits everyone: ${j.url}`
            :`Here's when I'm free. Pick a time that works for you: ${j.url}`):`Here's when I'm free:\n\n${j.text}\n\nLet me know what works for you.`;
          sh.querySelector("#ftBox").innerHTML=`<div style="display:flex;justify-content:center;padding:18px 0 4px">${yolkee(70,"happy")}</div>
            <p style="text-align:center;font-size:20px;font-weight:600;margin:4px 0 2px">${j.url?"Your link is ready":"Your free times"}</p>
            ${j.url?"":`<div class="section"><div class="list"><div class="row" style="padding:12px 16px"><span class="txt" style="white-space:pre-line;font-size:15px">${esc(j.text||"No free times in this range.")}</span></div></div></div>`}
            <p class="foot" style="text-align:center;margin-top:0">Works until ${esc(new Date(j.until).toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"}))}</p>
            <div class="section"><div class="list">
              <a class="row tap" href="${esc("sms:&body="+encodeURIComponent(msg))}"><span class="txt"><b><span class="ny-ic">${I('<path d="M12 4c5 0 9 3.2 9 7.2s-4 7.2-9 7.2c-1 0-2-.1-2.9-.4L4.5 20l1.3-3.5C4.1 15.2 3 13.3 3 11.2 3 7.2 7 4 12 4z"/>')}</span>Messages</b></span>${CHEV}</a>
              <a class="row tap" href="${esc("mailto:?subject="+encodeURIComponent("Finding a time to meet")+"&body="+encodeURIComponent(msg))}"><span class="txt"><b><span class="ny-ic">${I('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>')}</span>Mail</b></span>${CHEV}</a>
              <button class="row tap" id="ftCopy"><span class="txt"><b><span class="ny-ic">${I('<rect x="8" y="8" width="12" height="12" rx="2.5"/><path d="M16 8V5.5A1.5 1.5 0 0 0 14.5 4h-9A1.5 1.5 0 0 0 4 5.5v9A1.5 1.5 0 0 0 5.5 16H8"/>')}</span>${j.url?"Copy Link":"Copy"}</b></span></button>
              ${navigator.share?`<button class="row tap" id="ftShare"><span class="txt"><b><span class="ny-ic">${I('<path d="M12 15V3M7.5 7.5L12 3l4.5 4.5"/><path d="M6 11H5a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-8a1 1 0 0 0-1-1h-1"/>')}</span>More…</b></span></button>`:""}
            </div></div>`;
          sh.querySelector("#ftCopy").onclick=async()=>{try{await navigator.clipboard.writeText(j.url||msg);toast("Copied",true);}catch{toast("Couldn't copy");}};
          const sb=sh.querySelector("#ftShare"); if(sb) sb.onclick=()=>navigator.share({text:msg}).catch(()=>{});
        }catch(x){const er=sh.querySelector("#ftErr");if(er){er.textContent=x.message;er.hidden=false;}else toast(x.message);b.disabled=false;b.textContent="Create Link";}};
    }});
}
/* Connections: other apps linked through MCP. Tap an app to connect it. Reading runs right away; changing anything waits for your OK. */
const APP_COLORS={};
function appBadge(id,name,sz=30,color){const c=color||APP_COLORS[id]||"#8e8e93";const words=String(name||id||"?").replace(/[^A-Za-z0-9 &]/g,"").split(/[ &]+/).filter(Boolean);
  const ini=(words.length>1?words[0][0]+words[1][0]:(words[0]||"?").slice(0,1)).toUpperCase();
  return badgeHTML(sz,ini,c,id&&!String(id).startsWith("_")?`/api/connectors/${encodeURIComponent(id)}/icon`:"");}
/* the real icon if the Mac has it (no flash: a quiet tile until it's there); the letter only if there's none */
function badgeHTML(sz,ini,color,src){
  const fs=Math.round(sz*(ini.length>1?.36:.46));
  if(!src) return `<span class="app-badge" style="width:${sz}px;height:${sz}px;font-size:${fs}px;background:${color}"><i class="ab-l">${esc(ini)}</i></span>`;
  return `<span class="app-badge" style="width:${sz}px;height:${sz}px;font-size:${fs}px;background:${color}" data-bg="${color}"><i class="ab-l">${esc(ini)}</i><img alt="" src="${src}" onerror="const b=this.parentElement;const n=+(this.dataset.retry||0);if(n<3){this.dataset.retry=n+1;const s=this.src.split('?')[0];setTimeout(()=>{this.src=s+'?r='+(n+1);},[2000,5000,12000][n]);return;}b.style.background=b.dataset.bg;b.classList.remove('pending');this.remove()" onload="const b=this.parentElement;b.classList.add('has-img');b.classList.remove('pending');if(this.naturalWidth<96)this.classList.add('small')"></span>`;}   // the app's own icon when its website offers one; its letter until then
// One connected app, plainly: how it's connected, as whom, and exactly what your AI can now do with it
async function appAbout(a,{load,redraw}){
  let d={name:a.name,what:a.what,reads:[],changes:[]};try{d=await api(`/api/connectors/${encodeURIComponent(a.id)}/about`);}catch{}
  const li=(xs,n=8)=>xs.length?`${xs.slice(0,n).map(t=>`<div class="row"><span class="txt"><b style="font-weight:400">${esc(t.label)}</b>${t.desc?`<small>${esc(t.desc)}</small>`:""}</span></div>`).join("")}
    ${xs.length>n?`<button class="row tap ab-more"><span class="txt"><small style="color:var(--tint)">${xs.length-n} more</small></span></button>`:""}`:`<div class="row"><span class="txt"><small>None</small></span></div>`;
  const sh=sheet({title:d.name,left:"Done",body:`<div style="display:flex;justify-content:center;padding:16px 0 4px">${appBadge(a.id,a.name,64,a.color)}</div>
    <p style="text-align:center;margin:8px 22px 0;line-height:1.45">${esc(d.about||d.what||"")}</p>${d.account?`<p class="foot" style="text-align:center;margin:4px 20px 0">${esc(d.account)}</p>`:""}
    <div class="section"><h3>How it's connected</h3><div class="list">
      <div class="row"><span class="txt"><b style="font-weight:400">MCP, ${esc(d.name)}'s own server</b><small>${esc([d.host,d.how].filter(Boolean).join(" · "))}</small></span></div>
      <div class="row"><span class="txt"><b style="font-weight:400">The key stays in your Mac's Keychain</b><small>Disconnect any time; it's removed</small></span></div></div></div>
    <div class="section"><h3>What changes</h3><p class="foot" style="margin:0 16px 8px">Ask about ${esc(d.name)} in Chat and your AI uses it. Nothing happens in the background.</p></div>
    <div class="section"><h3>Reads on its own · ${d.reads.length}</h3><div class="list" data-l="r">${li(d.reads)}</div></div>
    <div class="section"><h3>Asks you first · ${d.changes.length}</h3><div class="list" data-l="c">${li(d.changes)}</div>
      <p class="foot">Each of these shows you a card with exactly what it will do; nothing is sent, changed or paid until you tap OK.</p></div>
    <div class="section"><div class="list">
      <button class="row tap" id="abRef"><span class="txt"><b style="color:var(--tint);font-weight:400">Check Again</b><small>See what ${esc(d.name)} offers now</small></span></button>
      <button class="row tap" id="abOff"><span class="txt"><b style="color:var(--red);font-weight:400">Disconnect</b></span></button></div></div><div style="height:20px"></div>`,
    onOpen:(el,close)=>{
      el.querySelectorAll(".ab-more").forEach(b=>b.onclick=()=>{const k=b.closest("[data-l]").dataset.l;b.closest("[data-l]").innerHTML=li(k==="r"?d.reads:d.changes,999);});
      el.querySelector("#abRef").onclick=async()=>{try{await post(`/api/connectors/${a.id}/refresh`,{});await load();redraw();close();appAbout(a,{load,redraw});toast("Up to date",true);}catch(e){toast(e.message);}};
      el.querySelector("#abOff").onclick=async()=>{if(!confirm(`Disconnect ${d.name}? Your AI won't be able to use it, and its key is removed from this Mac.`))return;
        try{await post(`/api/connectors/${a.id}/disconnect`,{});await load();redraw();close();toast(`${d.name} disconnected`,true);}catch(e){toast(e.message);}};}});
  return sh;
}
// Before connecting: what this app's MCP does for you, in one short paragraph
const MCP_LINE=n=>"Connected through MCP, the standard Claude and ChatGPT use. Changes always wait for your OK.";
function connectIntro(a,go){
  sheet({title:a.name,left:"Cancel",body:`<div style="display:flex;justify-content:center;padding:16px 0 4px">${appBadge(a.id,a.name,64,a.color)}</div>
    <p style="margin:12px 22px 0;font-size:var(--t-body);line-height:1.45">${esc(a.about||`Lets your AI work with ${a.what||a.name} when you ask.`)} <span style="color:var(--label2)">${esc(MCP_LINE(a.name))}</span></p>
    <div style="padding:20px 16px 20px"><button class="btn-wide" id="ciGo">Connect ${esc(a.name)}</button></div>`,
    onOpen:(el,close)=>{el.querySelector("#ciGo").onclick=()=>{close();go();};}});
}
// Other: the well-known companies whose own MCP server you can connect, text only (kept current from the official
// MCP Registry), then any server by its link
async function otherApps({load,redraw,connect,apps}){
  let d={items:[]};try{d=await api("/api/connectors/directory");}catch{}
  const rows=(d.items||[]).filter(x=>!x.tile);
  const when=d.at?new Date(d.at*1000).toLocaleDateString("en-US",{month:"short",day:"numeric"}):"";
  const add=async(url,name,what,about)=>{try{const j=await post("/api/connectors/add",{url,name,what,about});await load();redraw();const a=apps().find(x=>x.id===j.id);if(a)connectIntro(a,()=>connect(a));}catch(e){toast(e.message);}};
  sheet({title:"Other Apps",left:"Done",body:`<p class="foot" style="margin:12px 20px 0;font-size:var(--t-footnote);color:var(--label2)">Official MCP servers · updated weekly${when?` · ${esc(when)}`:""}</p>
    <div class="section"><div class="list">${rows.map((x,i)=>`<button class="row tap" data-oa="${i}">${siteBadge(x.site||x.host,30,x.name)}<span class="txt"><b style="font-weight:500">${esc(x.name)}</b><small>${esc(x.what)}</small></span>${x.connected?'<span class="val">Connected</span>':CHEV}</button>`).join("")||`<div class="row"><span class="txt"><small>Looking these up…</small></span></div>`}</div></div>
    <div class="section"><h3>Any other app</h3><div class="list" style="padding:0 16px;display:flex;gap:8px;align-items:center">
      <input class="inp" id="caUrl" type="url" placeholder="Its MCP link: https://example.com/mcp" autocapitalize="off" autocorrect="off" style="flex:1;border:0;padding:12px 0">
      <button class="pill-btn fill" id="caAdd">Add</button></div></div><div style="height:20px"></div>`,
    onOpen:(el,close)=>{
      el.querySelectorAll("[data-oa]").forEach(b=>b.onclick=()=>{const x=rows[+b.dataset.oa];if(x.connected)return;close();add(x.url,x.name,x.what,x.about);});
      el.querySelector("#caAdd").onclick=()=>{const u=el.querySelector("#caUrl").value.trim();if(!u)return el.querySelector("#caUrl").focus();close();add(u,"","");};}});
}
async function connectionsSheet(){
  let apps=[], sh=null;
  const mine=L=>(L||[]).filter(a=>a.kind!=="store");   // stores live in Shopping → Stores
  const load=async(fast)=>{try{const j=fast?await apiFast("/api/connectors",n=>{apps=mine(n.apps);redraw();}):await api("/api/connectors");
      if(!fast)MEM["/api/connectors"]={v:j,js:JSON.stringify(j),t:Date.now()};apps=mine(j.apps);apps.forEach(a=>APP_COLORS[a.id]=a.color);}catch(e){toast(e.message);}};
  await load(true);
  const tile=a=>`<button class="app-tile" data-conn="${esc(a.id)}">${appBadge(a.id,a.name,58,a.color)}${a.connected&&!a.needs_sign_in?'<i class="app-on">✓</i>':a.needs_sign_in?'<i class="app-on warn">!</i>':""}<b>${esc(a.name)}</b></button>`;
  const body=()=>{const here=apps.filter(a=>a.auth==="local"), on=apps.filter(a=>a.auth!=="local"&&(a.connected||a.needs_sign_in)), off=apps.filter(a=>a.auth!=="local"&&!a.connected&&!a.needs_sign_in);
    return `<p class="foot" style="margin:12px 20px 0;line-height:1.4">Apps connect through <b>MCP</b> (Model Context Protocol), the open standard Claude and ChatGPT use. Each app runs its own server: you sign in on the app's own page, and the key stays in your Mac's Keychain. Your AI then reads what you allow on its own; anything that sends, changes or pays waits for your OK.</p>
      ${on.length?`<div class="section" style="margin-top:12px"><h3>Connected</h3><div class="app-grid">${on.map(tile).join("")}</div></div>`:""}
      ${here.length?`<div class="section" style="margin-top:12px"><h3>On This Mac</h3><div class="app-grid">${here.map(tile).join("")}</div></div>`:""}
      <div class="section" style="margin-top:12px">${on.length?"<h3>More apps</h3>":""}<div class="app-grid">${off.map(tile).join("")}
        <button class="app-tile" id="connAdd"><span class="app-badge plus-badge" style="width:58px;height:58px">+</span><b>Other</b></button></div></div>`;};
  sh=sheet({title:"Connections",left:"Done",body:`<div id="connBox">${body()}</div>`,onOpen:el=>bind(el)});
  function redraw(){const b=sh?.el.querySelector("#connBox");if(b){b.innerHTML=body();bind(sh.el);}}
  function bind(el){
    el.querySelectorAll("[data-conn]").forEach(b=>b.onclick=()=>{const a=apps.find(x=>x.id===b.dataset.conn);if(!a)return;
      if(a.auth==="local") return actionSheet({title:a.name,message:"~/Yolkee/mcp.json",actions:[
        {label:"Refresh",fn:async()=>{try{await post(`/api/connectors/${a.id}/refresh`,{});await load();redraw();toast("Updated",true);}catch(e){toast(e.message);}}},
        {label:"Cancel",style:"cancel"}]});
      if(a.connected&&!a.needs_sign_in) return appAbout(a,{load,redraw});
      connectIntro(a,()=>connect(a));});
    const add=el.querySelector("#connAdd"); if(add) add.onclick=()=>otherApps({load,redraw,connect,apps:()=>apps});
  }
  async function connect(a){
    if(a.auth==="token"||a.auth==="link"){const tok=a.auth==="token", page=tok?a.token_page:a.help_page;
      return sheet({title:a.name,right:"Save",body:`<div style="display:flex;justify-content:center;padding:16px 0 4px">${appBadge(a.id,a.name,64,a.color)}</div>
        <div class="section"><div class="list">
          <a class="row tap" href="${esc(page)}" target="_blank" rel="noopener"><span class="txt"><b style="color:var(--tint);font-weight:400">1. ${tok?`Make a token on ${esc(a.name)}`:`Get your link from ${esc(a.name)}`}</b></span>${CHEV}</a>
          <div class="row" style="padding:8px 16px"><input class="inp" id="ctTok" placeholder="2. Paste it here" autocapitalize="off" autocorrect="off" spellcheck="false" style="border:0;padding:6px 0"></div></div></div>`,
        onRight:async s2=>{const t=s2.querySelector("#ctTok").value.trim();if(!t)return false;
          try{await post(`/api/connectors/${a.id}/${tok?"token":"link"}`,tok?{token:t}:{url:t});toast(`${a.name} connected`,true);await load();redraw();}catch(e){toast(e.message);return false;}}});}
    if(a.auth==="none"){try{await post(`/api/connectors/${a.id}/open`,{});toast(`${a.name} connected`,true);await load();redraw();}catch(e){toast(e.message);}return;}
    try{const j=await post(`/api/connectors/${a.id}/start`,{});location.href=j.url;}catch(e){toast(e.message);}
  }
}
async function goalsSheet(){
  let g={goals:[]}; try{g=await apiFast("/api/goals");}catch{}
  const draw=()=>`<div style="display:flex;justify-content:center;padding:14px 0 2px">${yolkee(64,"happy")}</div>
    ${g.goals.length?`<div class="section"><div class="list">${g.goals.map(x=>`<div class="row"><button class="ny-done" data-gdone="${esc(x.id)}" aria-label="Done">✓</button>
        <span class="txt" style="margin-left:10px"><b style="font-weight:400">${esc(x.title)}</b>${x.why?`<small>${esc(x.why)}</small>`:""}</span>
        <button class="pk-pin" data-gdel="${esc(x.id)}" aria-label="Remove">${I('<path d="M6 6l12 12M18 6L6 18"/>')}</button></div>`).join("")}</div></div>`:""}
    <div class="section"><div class="list">
      <div class="row" style="padding:6px 16px"><input class="inp" id="gNew" placeholder="Add a goal" style="border:0;padding:6px 0" maxlength="120"></div>
      <button class="row tap" id="gAsk"><span class="txt"><b style="color:var(--tint);font-weight:400">${g.goals.length?`Help me with my goals`:`Suggest goals for me`}</b></span>${CHEV}</button></div></div>`;
  const sh=sheet({title:"Goals",left:"Done",body:`<div id="gBox">${draw()}</div>`,onOpen:el=>bind(el)});
  async function reload(){memDrop("/api/goals");try{g=await api("/api/goals");}catch{}const b=sh.el.querySelector("#gBox");if(b){b.innerHTML=draw();bind(sh.el);}}
  function bind(el){
    const inp=el.querySelector("#gNew"); inp.onkeydown=async e=>{if(e.key!=="Enter"||!inp.value.trim())return;e.preventDefault();
      try{await post("/api/goals",{title:inp.value.trim()});SND.play?.("done");reload();}catch(err){toast(err.message);}};
    el.querySelectorAll("[data-gdone]").forEach(b=>b.onclick=async()=>{try{await post(`/api/goals/${b.dataset.gdone}/done`,{});toast("Nice work!",true);reload();}catch(e){toast(e.message);}});
    el.querySelectorAll("[data-gdel]").forEach(b=>b.onclick=async()=>{try{await del("/api/goals/"+b.dataset.gdel);reload();}catch(e){toast(e.message);}});
    el.querySelector("#gAsk").onclick=()=>{sh.close();
      submit(g.goals.length?"Let's look at my goals: how am I doing, and what's one small next step for each?"
        :"Help me set a few goals. Suggest two or three that fit me, based on what you know about me, and ask which ones I want.");};}
}
/* Report a problem, the AI way: a chat. Yolkee asks what went wrong, writes the report from your words (plus
   technical details scrubbed of anything private), and you send it to GitHub yourself, or copy it. Yolkee sends nothing. */
const REPORT_SEND="Send to GitHub", REPORT_COPY="Copy Report";
async function problemSheet(){
  let d={}; try{d=await api("/api/report/details");}catch{}
  S.report={repo:d.repo||"https://github.com/yolkee/yolkee",det:[`Yolkee ${d.version||"?"} · macOS ${d.macos||"?"} · ${d.chip||""} · AI: ${d.ai||"?"}`,...(d.errors||[]).map(e=>"  "+e)].join("\n"),ask:true};
  setChat(null);history.replaceState(null,"","#/chat");route();
  setTimeout(()=>{S.msgs=[{id:-Date.now(),prompt:"",source:"yolkee",status:"done",result:"Sorry something went wrong. 😕 What happened? Tell me in your own words, and add a screenshot if it helps. I'll write it up for you.",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000,local:true}];
    renderChat();input.focus();},300);
}
function reportPrompt(words){const R=S.report||{};
  return `I'm reporting a problem with the Yolkee app. In my words: "${words}". Technical details (already scrubbed of anything private):\n${R.det||""}\n`+
    `Write a short bug report for the Yolkee developers: the first line exactly "Title: " plus a one-line title, then "What happened", "What I expected" and "Steps" (if you can tell) as short lines. `+
    `If something essential is missing, ask me one quick question instead. Don't send anything anywhere. End with:\n\n\`\`\`cards\n${JSON.stringify([{type:"choices",options:[REPORT_SEND,REPORT_COPY]}])}\n\`\`\``;}
function reportText(){   // the report Yolkee wrote last, ready for GitHub
  const m=[...(S.msgs||[])].reverse().find(x=>x.status==="done"&&/Title:/i.test(x.result||""));if(!m)return null;
  const t=parseCards(m.result).text.trim(), title=((t.match(/Title:\s*(.+)/i)||[])[1]||"Problem report").slice(0,90);
  return {title, body:t.replace(/^.*Title:.*\n?/i,"").trim()+`\n\n### Details\n\`\`\`\n${(S.report||{}).det||""}\n\`\`\`\n`};}
const REPORT_Q={
  [REPORT_SEND]:async()=>{const r=reportText();if(!r)return toast("Tell me what happened first");
    try{const [t,b]=await Promise.all([post("/api/report/scrub",{text:r.title}),post("/api/report/scrub",{text:r.body})]);r.title=t.text;r.body=b.text;}   // cleaned on the Mac first
    catch{return toast("Couldn't check the report for private details. Try again.");}
    const u=`${(S.report||{}).repo||"https://github.com/yolkee/yolkee"}/issues/new?labels=bug&title=${encodeURIComponent(r.title)}&body=${encodeURIComponent(r.body.slice(0,6000))}`;
    try{window.open(u,"_blank","noopener");}catch{location.href=u;}yolkeeSays("Thanks! GitHub is open with the report filled in. Tap Submit there to send it. 💛");},
  [REPORT_COPY]:async()=>{const r=reportText();if(!r)return;try{const b=await post("/api/report/scrub",{text:r.title+"\n\n"+r.body});r.title="";r.body=b.text;}catch{return toast("Couldn't check the report for private details. Try again.");}try{await navigator.clipboard.writeText(r.title+"\n\n"+r.body);toast("Copied",true);}catch{toast("Couldn't copy");}}};
function themeSheet(done){
  const opts=[["auto","Automatic","Follows your phone"],["light","Light",""],["dark","Dark",""]];
  sheet({title:"Appearance",left:"Done",body:`<div class="section" style="margin-top:12px"><div class="list">${opts.map(([k,l,sub])=>`<button class="row tap theme-row ${THEME.get()===k?"on":""}" data-theme-pick="${k}"><span class="txt"><b style="font-weight:400">${l}</b>${sub?`<small>${sub}</small>`:""}</span><span class="ok">✓</span></button>`).join("")}</div></div>`,
    onOpen:sh=>sh.querySelectorAll("[data-theme-pick]").forEach(b=>b.onclick=()=>{THEME.set(b.dataset.themePick);
      sh.querySelectorAll("[data-theme-pick]").forEach(x=>x.classList.toggle("on",x===b));done?.();})});
}
function nbBar(show){   // Record and Write sit at the bottom, outside the page, so they never move when the page slides in
  let b=$("#nbBar");
  if(!b&&show){b=document.createElement("div");b.id="nbBar";b.className="nb-top";
    b.innerHTML=`<button class="rec" id="nbRec">${I('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>')}Record</button><button id="nbWrite">${I('<path d="M4 20h4L19 9l-4-4L4 16z"/>')}Write</button>`;
    document.body.appendChild(b);b.querySelector("#nbRec").onclick=()=>recordNow();b.querySelector("#nbWrite").onclick=()=>writeNote();}
  if(b)b.hidden=!show;
}
function writeNote(){   // right here in Notes: Yolkee tidies it into an English note and files it
  sheet({title:"New Note",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px"><textarea class="inp" id="nbTxt" style="min-height:200px;font-family:var(--font);font-size:17px" placeholder="Note"></textarea></div></div>`,
    onOpen:sh=>setTimeout(()=>sh.querySelector("#nbTxt").focus(),100),
    onRight:async sh=>{const text=sh.querySelector("#nbTxt").value.trim();if(!text)return false;
      try{await post("/api/tasks",{prompt:"Take a note: "+text,new_chat:true});}catch(e){toast(e.message);return false;}
      SND.play("sent");toast("Saving…",true);clearTimeout(S.nbPoll);
      [8000,20000,40000].forEach(ms=>setTimeout(()=>{if(tab()==="notes"){memDrop("/api/notebook");loadNotes();}},ms));}});
}
/* ---------- Take a note: write one, or record a meeting and get notes ---------- */
function noteChooser(){
  actionSheet({title:"Take a Note",actions:[
    {label:"Record a Meeting",fn:()=>recordNow()},
    {label:"Write a Note",fn:()=>{const p="Take a note: ";setMode("text");input.value=p;grow();input.focus();input.setSelectionRange(p.length,p.length);}},
    {label:"Cancel",style:"cancel"}]});
}
const MREC={id:"",on:false,paused:false,stream:null,rec:null,seq:0,t0:0,acc:0,timer:null,cut:null,lock:null,poll:null,tail:"",title:"",chunk:30,segs:[],marks:[],jots:"",pane:"tr",an:null};
async function recordNow(){   // one tap: no name to type; the AI names it from what was said
  if(MREC.on) return meetingSheet();
  if(await mrecStart("",[])) meetingSheet();
}
function mrecTime(){const s=Math.floor((MREC.acc+(MREC.on&&!MREC.paused?Date.now()-MREC.t0:0))/1000);return `${Math.floor(s/60)}:${String(s%60).padStart(2,"0")}`;}
function mrecPill(){let p=$("#mrecPill");
  if(!MREC.on){p?.remove();return;}
  if(!p){p=document.createElement("button");p.id="mrecPill";p.className="mrec-pill";p.onclick=()=>meetingSheet();document.body.appendChild(p);}
  p.innerHTML=`<i></i>${MREC.paused?"Paused":"Recording"} ${mrecTime()}`;}
function mrecPiece(){   // one complete, playable piece of audio per minute
  if(!MREC.stream||MREC.paused)return;
  const type=["audio/mp4","audio/webm;codecs=opus","audio/webm"].find(t=>MediaRecorder.isTypeSupported?.(t))||"";
  const rec=new MediaRecorder(MREC.stream,type?{mimeType:type}:undefined), parts=[], seq=MREC.seq++;
  rec.ondataavailable=e=>{if(e.data.size)parts.push(e.data);};
  rec.onstop=()=>{const blob=new Blob(parts,{type:rec.mimeType||type||"audio/mp4"});if(blob.size>2000)mrecUpload(seq,blob);};
  rec.start();MREC.rec=rec;
  clearTimeout(MREC.cut);MREC.cut=setTimeout(()=>{if(MREC.rec===rec&&rec.state==="recording"){rec.stop();mrecPiece();}},(MREC.chunk||30)*1000);
}
async function mrecUpload(seq,blob,tries=0,id=MREC.id){
  if(!tries)MREC.pending=(MREC.pending||0)+1;
  try{const r=await fetch(`/api/meetings/${id}/chunk?seq=${seq}`,{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":blob.type},body:await audioBytes(blob)});
    if(!r.ok&&r.status>=500)throw new Error();MREC.pending--;}
  catch{if(tries<4)setTimeout(()=>mrecUpload(seq,blob,tries+1,id),3000*(tries+1));else MREC.pending--;}
}
async function mrecStart(title,attendees){
  try{MREC.stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}});}
  catch{toast("Allow the microphone for Yolkee to record.");return false;}
  try{const j=await post("/api/meetings/start",{title,attendees});Object.assign(MREC,{id:j.id,title:j.title,chunk:j.chunk_sec||30,on:true,paused:false,seq:0,acc:0,t0:Date.now(),tail:"",segs:[],marks:[],jots:"",pane:"tr",an:null});}
  catch(e){MREC.stream.getTracks().forEach(t=>t.stop());MREC.stream=null;toast(e.message);return false;}
  try{MREC.lock=await navigator.wakeLock?.request("screen");}catch{}
  mrecPiece();
  MREC.timer=setInterval(()=>{mrecPill();const t=$("#mrecTime");if(t)t.textContent=mrecTime();},1000);
  MREC.poll=setInterval(async()=>{try{const j=await api(`/api/meetings/${MREC.id}`);MREC.tail=j.tail||"";
    if((j.segments||[]).length!==MREC.segs.length){MREC.segs=j.segments||[];MREC.redraw&&MREC.redraw();}}catch{}},5000);
  return true;
}
function mrecPause(){if(!MREC.on)return;
  if(!MREC.paused){MREC.acc+=Date.now()-MREC.t0;MREC.paused=true;clearTimeout(MREC.cut);if(MREC.rec?.state==="recording")MREC.rec.stop();}
  else{MREC.paused=false;MREC.t0=Date.now();mrecPiece();}
  mrecPill();}
async function mrecStop(){if(!MREC.on)return;
  clearTimeout(MREC.cut);clearInterval(MREC.timer);clearInterval(MREC.poll);
  if(MREC.rec?.state==="recording")MREC.rec.stop();
  await new Promise(r=>setTimeout(r,800));
  for(let i=0;i<40&&(MREC.pending||0)>0;i++)await new Promise(r=>setTimeout(r,500));   // let the last pieces upload
  MREC.stream?.getTracks().forEach(t=>t.stop());MREC.stream=null;try{MREC.lock?.release();}catch{}
  const id=MREC.id,pieces=MREC.seq;MREC.on=false;mrecPill();
  try{MREC.actx?.close();}catch{} MREC.an=null;
  try{await post(`/api/meetings/${id}/stop`,{pieces});SND.play("done");toast("Got it. Writing your notes…",true);memDrop("/api/notebook");nav("#/notes");}catch(e){toast(e.message);}
}
async function meetingSheet(){
  if(!MREC.on) return recordNow();
  const segHTML=()=>MREC.segs.length?MREC.segs.map(x=>`<div class="rc-seg"><em>${mclock(x.at)}</em><span>${esc(x.text)}</span></div>`).join("")
    :`<div class="rc-wait">${yolkee(44,"typing")}<span>Listening…</span></div>`;
  sheet({title:"",left:"Hide",body:`<div class="rc-rec">
      <div class="rc-top"><span class="rc-dot ${MREC.paused?"":"live"}"></span><b id="mrecTime">${mrecTime()}</b><span class="rc-st" id="rcSt">${MREC.paused?"Paused":"Recording"}</span></div>
      <canvas class="rc-wave" id="rcWave" height="56"></canvas>
      <div class="seg rc-tabs"><button data-pane="tr" class="${MREC.pane==="tr"?"on":""}">Transcript</button><button data-pane="my" class="${MREC.pane==="my"?"on":""}">My notes</button></div>
      <div class="rc-pane" id="rcTr" ${MREC.pane==="tr"?"":"hidden"}>${segHTML()}</div>
      <div class="rc-pane" id="rcMy" ${MREC.pane==="my"?"":"hidden"}><textarea id="rcJots" placeholder="Names, numbers, key points">${esc(MREC.jots)}</textarea></div>
      <div class="rc-bar"><button class="rc-b" id="mrPause" aria-label="${MREC.paused?"Resume":"Pause"}">${MREC.paused?I('<path d="M7 5l12 7-12 7z"/>'):I('<path d="M7 5h4v14H7zM13 5h4v14h-4z"/>')}<small>${MREC.paused?"Resume":"Pause"}</small></button>
        <button class="rc-stop" id="mrStop" aria-label="Stop"><i></i></button>
        <button class="rc-b" id="mrMark" aria-label="Mark this moment">${I('<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>')}<small>Mark${MREC.marks.length?` · ${MREC.marks.length}`:""}</small></button></div>
    </div>`,
    onOpen:(el,close)=>{
      const tr=el.querySelector("#rcTr");tr.scrollTop=tr.scrollHeight;
      el.querySelectorAll("[data-pane]").forEach(b=>b.onclick=()=>{MREC.pane=b.dataset.pane;el.querySelectorAll("[data-pane]").forEach(x=>x.classList.toggle("on",x===b));
        tr.hidden=MREC.pane!=="tr";el.querySelector("#rcMy").hidden=MREC.pane!=="my";if(MREC.pane==="my")el.querySelector("#rcJots").focus();});
      let jt;el.querySelector("#rcJots").oninput=e=>{MREC.jots=e.target.value;clearTimeout(jt);jt=setTimeout(()=>post(`/api/meetings/${MREC.id}/jots`,{text:MREC.jots}).catch(()=>{}),800);};
      el.querySelector("#mrPause").onclick=()=>{mrecPause();close();meetingSheet();};
      el.querySelector("#mrMark").onclick=async e=>{const sec=Math.floor((MREC.acc+(MREC.paused?0:Date.now()-MREC.t0))/1000);
        MREC.marks.push({at:sec});e.currentTarget.querySelector("small").textContent=`Mark · ${MREC.marks.length}`;SND.play("sent");toast(`Marked ${mclock(sec)}`,true);
        post(`/api/meetings/${MREC.id}/mark`,{at:sec}).catch(()=>{});};
      el.querySelector("#mrStop").onclick=async()=>{await post(`/api/meetings/${MREC.id}/jots`,{text:MREC.jots}).catch(()=>{});close();await mrecStop();};
      MREC.redraw=()=>{if(!tr.isConnected)return;const atEnd=tr.scrollHeight-tr.scrollTop-tr.clientHeight<40;tr.innerHTML=segHTML();if(atEnd)tr.scrollTop=tr.scrollHeight;};
      rcWave(el.querySelector("#rcWave"));
    }});
}
function mclock(sec){sec=Math.max(0,Math.floor(sec));const h=Math.floor(sec/3600),m=Math.floor(sec%3600/60),x=String(sec%60).padStart(2,"0");return h?`${h}:${String(m).padStart(2,"0")}:${x}`:`${m}:${x}`;}
function rcWave(cv){   // a live level meter from the microphone
  if(!cv||!MREC.stream) return;
  try{if(!MREC.an){const c=new (window.AudioContext||window.webkitAudioContext)();const src=c.createMediaStreamSource(MREC.stream);const an=c.createAnalyser();an.fftSize=256;src.connect(an);MREC.an=an;MREC.actx=c;}}catch{return;}
  const an=MREC.an,buf=new Uint8Array(an.frequencyBinCount),g=cv.getContext("2d"),dpr=devicePixelRatio||1,hist=[];
  cv.width=cv.clientWidth*dpr;cv.height=56*dpr;
  const tint=getComputedStyle(document.documentElement).getPropertyValue("--tint")||"#1f74ff";
  (function frame(){if(!cv.isConnected||!MREC.on)return;
    an.getByteTimeDomainData(buf);let sum=0;for(const v of buf)sum+=(v-128)*(v-128);const lvl=MREC.paused?0:Math.min(1,Math.sqrt(sum/buf.length)/40);
    hist.push(lvl);const n=Math.floor(cv.width/(5*dpr));while(hist.length>n)hist.shift();
    g.clearRect(0,0,cv.width,cv.height);g.fillStyle=MREC.paused?"#c7c7cc":tint;
    hist.forEach((v,i)=>{const h=Math.max(2*dpr,v*cv.height*.9),x=cv.width-(hist.length-i)*5*dpr;g.beginPath();g.roundRect?g.roundRect(x,(cv.height-h)/2,3*dpr,h,1.5*dpr):g.rect(x,(cv.height-h)/2,3*dpr,h);g.fill();});
    requestAnimationFrame(frame);})();
}
document.addEventListener("visibilitychange",()=>{   // iOS may pause the mic in the background: pick up again
  if(!document.hidden&&MREC.on&&!MREC.paused&&MREC.rec?.state!=="recording")mrecPiece();});

/* ---------- When the Mac is off: what this phone saved, a queue, and the iPhone's own AI ---------- */
function offSnap(){try{return JSON.parse(localStorage.getItem("yolkee.snap")||"null");}catch{return null;}}
const OFF={
  snap(){return offSnap();},
  async save(){if(!S.online||!S.authed||store.get("yolkee.snapoff")==="1")return;
    try{const j=await api("/api/snapshot");store.set("yolkee.snap",JSON.stringify(j));}catch{}},
  q(){try{return JSON.parse(store.get("yolkee.queue")||"[]");}catch{return [];}},
  setq(q){store.set("yolkee.queue",JSON.stringify(q));},
  queue(prompt){const q=OFF.q(),id=Date.now();q.push({id,prompt,ts:id,chat:S.chatId||0});OFF.setq(q);   // it stays in the chat as your message
    if(tab()!=="chat")return;
    if(S.chatId||!S.offView){S.msgs=[...(S.msgs||[]),OFF.bubble(q[q.length-1])];renderChat();}else offlineView("chat");},
  bubble(it){return {id:-it.id,offq:it.id,prompt:it.prompt,status:it.ans?"done":"waiting",result:it.ans||"",phone:!!it.ans,steps:[],approvals:[],files:[],attachments:[],created_at:it.ts/1000,local:true};},
  mine(cid){return OFF.q().filter(x=>(x.chat||0)===(cid||0)).map(OFF.bubble);},
  async flush(){const q=OFF.q();if(!q.length||OFF.flushing)return;OFF.flushing=true;let sent=0;
    try{for(const it of q){
      if(it.ans){OFF.setq(OFF.q().filter(x=>x.id!==it.id));continue;}   // iPhone already answered it
      try{await post("/api/tasks",it.chat?{prompt:it.prompt,chat_id:it.chat}:{prompt:it.prompt,new_chat:true});sent++;OFF.setq(OFF.q().filter(x=>x.id!==it.id));}
      catch(e){if(e.data&&!e.data.locked){OFF.setq(OFF.q().filter(x=>x.id!==it.id));toast(`Couldn't send “${it.prompt.slice(0,40)}”: ${e.message}`);}else break;}}}
    finally{OFF.flushing=false;}
    if(sent){loadSideChats();if(tab()==="chat")loadChat();}},
  ago(ts){const m=Math.max(1,Math.round((Date.now()/1000-ts)/60));return m<60?`${m} min ago`:m<1440?`${Math.round(m/60)} h ago`:`${Math.round(m/1440)} d ago`;},
  async context(){const sn=OFF.snap()||{};const ev=(sn.events||[]).filter(e=>new Date(e.end||e.start)>new Date()).slice(0,8).map(e=>`${e.all_day?"all day":new Date(e.start).toLocaleString("en-US",{weekday:"short",hour:"numeric",minute:"2-digit"})} ${e.title}`).join("; ");
    const v=async p=>(await DEV.get(p))?.v||null, flat=o=>Object.entries(o||{}).filter(([k,x])=>k!=="quiz_at"&&x&&(!Array.isArray(x)||x.length)).map(([k,x])=>`${k.replace(/_/g," ")}: ${Array.isArray(x)?x.join(", "):x}`).join("; ");
    const [g,f,sh,tr]=await Promise.all(["/api/goals","/api/food","/api/shopping","/api/travel/trips"].map(v));
    const goals=(g?.goals||[]).map(x=>x.title).slice(0,8).join("; "), trips=(tr?.upcoming||[]).slice(0,3).map(t=>`${t.title||t.place} ${t.start||""}`).join("; ");
    return [`You are ${sn.name||name()}, a warm personal assistant for ${sn.you||"me"}. Now: ${new Date().toLocaleString()}.`,
      `My next events: ${ev||"none saved"}.`,goals&&`My goals: ${goals}.`,flat(f?.prefs)&&`Food I like: ${flat(f.prefs)}.`,
      flat(sh?.prefs)&&`Shopping: ${flat(sh.prefs)}.`,trips&&`Upcoming trips: ${trips}.`,"Answer briefly, in the language of my question."].filter(Boolean).join(" ");},
  async askPhone(q,qid){const text=`${await OFF.context()}\n\nMy question: ${q}`;
    if(window.YOLKEE_NATIVE?.ai)return OFF.askNative(q,qid,text);   // iPhone app: Apple's on-device AI, right here
    OFF.asking={q,qid,ts:Date.now()};
    location.href="shortcuts://run-shortcut?name="+encodeURIComponent("Yolkee Offline")+"&input=text&text="+encodeURIComponent(text);},
  ans(){try{return JSON.parse(store.get("yolkee.offans")||"[]");}catch{return [];}},
  keepAns(q,a,qid){const L=OFF.ans();L.unshift({q,a:String(a).slice(0,4000),ts:Date.now()});store.set("yolkee.offans",JSON.stringify(L.slice(0,20)));
    if(qid){const Q=OFF.q(),it=Q.find(x=>String(x.id)===String(qid));if(it){it.ans=String(a).slice(0,4000);OFF.setq(Q);}}
    if(tab()==="chat"){if(S.offView&&!S.chatId)offlineView("chat");else{S.msgs=(S.msgs||[]).map(m=>m.offq&&String(m.offq)===String(qid)?OFF.bubble(OFF.q().find(x=>String(x.id)===String(qid))||{id:m.offq,prompt:m.prompt,ts:Date.now(),ans:a}):m);renderChat();}}},
  askNative(q,qid,text){
    sheet({title:"",left:"Close",body:`<div class="section" style="margin-top:14px"><div class="kn-ask">${yolkee(44,"typing")}<b>${esc(q)}</b></div>
      <div class="list" style="padding:12px 16px" id="oaBox"><small style="color:var(--label2)">Thinking on this iPhone…</small></div></div>`,
      onOpen:async el=>{const box=el.querySelector("#oaBox");
        try{const a=await window.YOLKEE_NATIVE.ask(text);box.innerHTML=`<div style="white-space:pre-wrap;line-height:1.45">${linkify(a)}</div>`;
          el.querySelector(".kn-ask").innerHTML=`${yolkee(44,"happy")}<b>${esc(q)}</b>`;OFF.keepAns(q,a,qid);}
        catch(e){box.innerHTML=`<small style="color:var(--label2)">${esc(e.message)}</small>`;}}});},
  answerSheet(){const A=OFF.asking;if(!A)return;OFF.asking=null;
    sheet({title:"",left:"Close",body:`<div class="section" style="margin-top:14px"><div class="kn-ask">${yolkee(44,"happy")}<b>${esc(A.q)}</b></div>
      <div class="list" style="padding:12px 16px" id="oaBox"><button class="btn-wide" id="oaPaste">Paste iPhone's answer</button></div></div>`,
      onOpen:(el,close)=>{el.querySelector("#oaPaste").onclick=async()=>{let t="";try{t=(await navigator.clipboard.readText()).trim();}catch{}
        if(!t){toast("Nothing copied yet. Add “Copy to Clipboard” to your Yolkee Offline Shortcut.");return;}
        el.querySelector("#oaBox").innerHTML=`<div style="white-space:pre-wrap;line-height:1.45">${linkify(t)}</div>`;
        OFF.keepAns(A.q,t,A.qid);};}});},     // answered: no need to ask the Mac again
};
setInterval(()=>{if(S.online&&S.authed&&!document.hidden)OFF.save();},10*60*1000);
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&S.online&&S.authed)OFF.save();});
setTimeout(()=>OFF.save(),20000);   // after the page and Home have loaded, not competing with them
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&OFF.asking&&Date.now()-OFF.asking.ts<10*60*1000)setTimeout(()=>OFF.answerSheet(),350);});
function offlineView(t){
  const sn=OFF.snap(), el=t==="chat"?$("#msgs"):$("#v-"+t); if(!el||!sn) return;
  if(t==="chat"){$("#composer").hidden=false;}   // typing still works: it waits for the Mac
  const when=x=>fmtWhen(x);
  const banner=`<div class="off-banner">${yolkee(34,"sleep")}<div><b>Saved ${OFF.ago(sn.ts)}</b><small>Anything you ask goes through when your Mac is on</small></div><button class="pill-btn" onclick="this.textContent='Checking…';loadState().then(()=>route()).catch(()=>{this.textContent='Check Again'})">Check Again</button></div>`;
  const q=OFF.q();
  if(t==="chat"){
    const h=sn.home||{}, ppl=h.people||[], imp=sn.important||[];
    const evs=(sn.events||[]).filter(e=>new Date(e.end||e.start)>new Date()).slice(0,6);
    el.innerHTML=`${banner}
      ${OFF.ans().length?`<div class="section"><h3>Answered on iPhone</h3><div class="list">${OFF.ans().slice(0,5).map(x=>`<div class="row"><span class="txt"><b>${esc(x.q)}</b><small style="white-space:pre-wrap">${esc(x.a.slice(0,400))}</small></span></div>`).join("")}</div></div>`:""}
      ${q.length?`<div class="section"><h3>Waiting for your Mac</h3><div class="list">${q.map(x=>`<div class="row"><span class="txt"><b style="font-weight:400">${esc(x.prompt)}</b><small>Sends when your Mac is back</small></span>
        <span class="ny-acts"><button class="pill-btn" data-askp="${x.id}">Ask iPhone</button><button class="ny-done" data-unq="${x.id}" aria-label="Remove">✕</button></span></div>`).join("")}</div></div>`:""}
      ${ppl.length||imp.length?`<div class="section ny"><h3>For you</h3><div class="list">${ppl.map(p=>p.kind==="package"?pkgRow(p):p.kind==="prep"?prepRow(p):`<div class="row"><span class="txt"><b>${esc(p.who)}</b><small>${esc(p.text)}</small></span></div>`).join("")}
        ${imp.slice(0,6).map(m=>`<div class="row"><span class="txt"><b>${esc((m.from||"").replace(/\s*<.*$/,""))}</b><small>${esc(m.why||m.subject||"")}</small></span></div>`).join("")}</div></div>`:""}
      ${evs.length?`<div class="section"><h3>Coming up</h3><div class="list">${evs.map(e=>`<div class="row"><span class="cal-ev"><span class="bar" style="background:${e.color||"var(--tint)"}"></span><span class="txt"><b>${esc(e.title)}</b><small>${e.all_day?"All day":esc(when(e.start))}${e.location?" · "+esc(e.location.split(",")[0]):""}</small></span></span></div>`).join("")}</div></div>`:""}
      ${(sn.reminders||[]).length?`<div class="section"><h3>Reminders</h3><div class="list">${sn.reminders.slice(0,8).map(r=>`<div class="row"><span class="txt"><b>${esc(r.title)}</b><small>${r.due?esc(fmtWhen(r.due)):""}</small></span></div>`).join("")}</div></div>`:""}
      <div class="section"><div class="list"><button class="row tap" id="offAsk"><span class="txt"><b style="color:var(--tint)">Ask iPhone's AI</b><small>Apple Intelligence on this phone, while your Mac is off</small></span>${CHEV}</button></div></div>
      <p class="foot" style="text-align:center;padding:0 24px 20px">Runs when your Mac is back.</p>`;
    el.querySelectorAll("[data-copy]").forEach(b=>b.onclick=async()=>{try{await navigator.clipboard.writeText(b.dataset.copy);toast("Code copied",true);}catch{}});
    el.querySelectorAll("[data-pin],[data-hdone],[data-mrec]").forEach(b=>{b.disabled=true;b.style.opacity=.4;});
    el.querySelectorAll("[data-unq]").forEach(b=>b.onclick=()=>{OFF.setq(OFF.q().filter(x=>String(x.id)!==b.dataset.unq));offlineView("chat");});
    el.querySelectorAll("[data-askp]").forEach(b=>b.onclick=()=>{const it=OFF.q().find(x=>String(x.id)===b.dataset.askp);if(it)OFF.askPhone(it.prompt,it.id);});
    $("#offAsk").onclick=()=>sheet({title:"Ask iPhone's AI",right:"Ask",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px"><input class="inp" id="offQ" placeholder="Your question"></div>
        <p class="foot">Uses your “Yolkee Offline” Shortcut.</p></div>`,
      onOpen:sh=>setTimeout(()=>sh.querySelector("#offQ").focus(),150),onRight:sh=>{const v=sh.querySelector("#offQ").value.trim();if(v)OFF.askPhone(v);}});
    return;}
  if(t==="calendar"){
    const days={};(sn.events||[]).forEach(e=>{const k=new Date(e.start).toDateString();(days[k]=days[k]||[]).push(e);});
    el.innerHTML=`<div class="large">Calendar</div>${banner}${Object.entries(days).map(([d,evs])=>`<div class="section"><h3>${esc(new Date(d).toLocaleDateString("en-US",{weekday:"long",month:"short",day:"numeric"}))}</h3><div class="list">
      ${evs.map(e=>`<div class="row"><span class="cal-ev"><span class="bar" style="background:${e.color||"var(--tint)"}"></span><span class="txt"><b>${esc(e.title)}</b><small>${e.all_day?"All day":`${esc(new Date(e.start).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}))}${e.end?` – ${esc(new Date(e.end).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}))}`:""}`}${e.location?" · "+esc(e.location):""}</small></span></span></div>`).join("")}</div></div>`).join("")||'<div class="empty">Nothing saved for the next two days.</div>'}`;
    return;}
  if(t==="feed"){
    const b=sn.briefing||{items:[]};
    el.innerHTML=`<div class="large">Feed</div>${banner}<div class="br-list">${b.items.map(it=>`<div class="br-card"><div class="br-top"><span class="br-topic">${esc(it.topic)}</span></div>
      <a class="br-t" href="${esc(safeUrl(it.url))}" target="_blank" rel="noopener">${esc(it.title)}</a><div class="br-s">${esc(it.summary)}</div>${it.why?`<div class="br-why">${esc(it.why)}</div>`:""}<div class="br-src">${esc(it.source||"")}</div></div>`).join("")||'<div class="empty">No briefing saved yet.</div>'}</div>`;
    return;}
  if(t==="inbox"){const h=sn.home||{}, ppl=h.people||[], imp=sn.important||[];
    el.innerHTML=`${banner}${ppl.length||imp.length?`<div class="section ny"><h3>For you</h3><div class="list">${ppl.map(p=>p.kind==="package"?pkgRow(p):p.kind==="prep"?prepRow(p):`<div class="row"><span class="txt"><b>${esc(p.who)}</b><small>${esc(p.text)}</small></span></div>`).join("")}
      ${imp.slice(0,10).map(m=>`<div class="row"><span class="txt"><b>${esc((m.from||"").replace(/\s*<.*$/,""))}</b><small>${esc(m.why||m.subject||"")}</small></span></div>`).join("")}</div></div>`:`<div class="ny-empty"><span>Nothing saved from your inbox yet</span></div>`}`;
    el.querySelectorAll("[data-pin],[data-hdone],[data-mrec]").forEach(b=>{b.disabled=true;b.style.opacity=.4;});return;}
  if(t==="mac"){const st=MST.last;
    el.innerHTML=`${banner}<div class="mstat" style="padding-top:12px">${macChips(st&&st.data,false)}</div>`;
    return;}
  if(t==="money"){
    el.innerHTML=`<div class="large">Finance</div>${banner}${sn.month_total!=null?`<div class="section"><div class="list"><div class="row"><span class="txt"><b>Spent this month</b></span><span class="val" style="color:var(--label)">${usd(sn.month_total)}</span></div></div></div>`:""}
      ${(sn.bills||[]).length?`<div class="section"><h3>Bills</h3><div class="list">${sn.bills.map(b=>`<div class="row"><span class="txt"><b>${esc(b.account)}${b.mask?" ••"+esc(b.mask):""}</b><small>${b.due?`Due ${esc(new Date(b.due+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"}))}`:""}</small></span><span class="val" style="color:var(--label)">${usd(b.minimum)}</span></div>`).join("")}</div></div>`:'<div class="empty">No bills saved.</div>'}`;
    return;}
  el.innerHTML=`${banner}<div class="empty" style="padding:30px 20px">This needs your Mac. ${(sn.meetings||[]).length&&t==="yolkee"?"":""}</div>
    ${t==="yolkee"&&(sn.meetings||[]).length?`<div class="section"><h3>Recent meeting notes</h3><div class="list">${sn.meetings.map(m=>`<div class="row" style="display:block"><b>${esc(m.title)}</b><ul class="prep-lines">${(m.summary||[]).map(x=>`<li>${esc(x)}</li>`).join("")}${(m.actions||[]).map(a=>`<li>☐ ${esc(a.who)}: ${esc(a.what)}</li>`).join("")}</ul></div>`).join("")}</div></div>`:""}`;
}

