/* ---------- Calendar: every calendar on the Mac (iCloud, Google, Exchange, school…) in one view ---------- */
const CAL={month:null,sel:null,cache:{}};
const ymd=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
const tm=d=>d.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
function loadCalendar(){$("#v-calendar").innerHTML=`<div class="large">Calendar</div><div id="calSug"></div><div id="calBox"></div><div id="calDoneBox"></div>`;renderCal();calSuggest();}
async function calSuggest(){   // events Yolkee found in your mail, duplicates to tidy: approve right here
  const box=$("#calSug");if(!box)return;let ap;try{ap=await api("/api/approvals");}catch{return;}
  const L=(ap.approvals||[]).filter(a=>["add_event","calendar_tidy","calendar_change"].includes(a.kind));
  // Yolkee keeps the calendar itself: confirmed bookings go on, duplicates come off, join links get added. You only
  // see what needs your call, and a quiet line of what was done (each with Undo).
  let dn={items:[]};try{dn=await api("/api/calendar/done");}catch{}
  const D=dn.items||[], what=x=>x.kind==="added"?"Added":"Removed a duplicate of";
  box.innerHTML=(L.length?`<div class="section">${secH(`From ${esc(name())}`)}${L.map(a=>`<div class="ap-wrap">${card({...a,status:"pending"},a.mail_from)}</div>`).join("")}</div>`:"");
  const db=$("#calDoneBox")||box;   // what was done for you: at the bottom, below your calendar
  db.innerHTML=(D.length?`<div class="section"><div class="list"><button class="row tap" id="calDone"><span class="g-ic" style="background:#34c759">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}</span><span class="txt"><b style="font-weight:400">Done for You</b></span><span class="val">${D.length}</span><span class="g-fold ${S.calDoneOpen?"on":""}">${CHEV}</span></button>
      ${S.calDoneOpen?D.slice(0,5).map(x=>`<div class="row"><span class="g-ic" style="background:#34c759">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}</span>
      <span class="txt"><b style="font-weight:400">${esc(what(x))} ${esc(x.title)}</b><small>${esc(new Date(x.start).toLocaleString("en-US",{weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}))}</small></span>
      <button class="pill-btn" data-cundo="${x.i}">Undo</button></div>`).join(""):""}</div></div>`:"");
  const cd=db.querySelector("#calDone");if(cd)cd.onclick=()=>{S.calDoneOpen=!S.calDoneOpen;calSuggest();};   // folded: tap to see what was done
  bindCards(box,()=>{memDrop("/api/calendar");CAL.cache={};renderCal();calSuggest();});
  db.querySelectorAll("[data-cundo]").forEach(b=>b.onclick=async()=>{b.disabled=true;
    try{const j=await post("/api/calendar/undo",{i:+b.dataset.cundo});toast(j.message,true);memDrop("/api/calendar");CAL.cache={};renderCal();}catch(e){toast(e.message);}calSuggest();});
}
async function calendarPrefs(box){   // lives in Settings → Every Day: where new events go, and keeping things tidy (automatic)
  let d; try{d=await api("/api/calendar/calendars");}catch{return;}
  if(!d.calendars?.length){box.innerHTML="";return;}
  const main=d.calendars.find(c=>c.id===d.main);
  box.innerHTML=`<div class="section"><h3>Calendar</h3><div class="list">
      <button class="row tap" id="calMain"><span class="txt"><b>New events go to</b></span><span class="val">${esc(main?main.title:"Automatic")}</span>${CHEV}</button>
      <div class="row"><span class="txt"><b>Keep it tidy</b></span><label class="switch"><input type="checkbox" id="calTidyOn" ${d.tidy?"checked":""}><span></span></label></div>
    </div></div>`;
  box.querySelector("#calMain").onclick=()=>sheet({title:"New events go to",left:"Done",body:`<div class="section" style="margin-top:12px"><div class="list">${d.calendars.filter(c=>c.writable&&c.type!==3&&c.type!==4).map(c=>`<button class="row tap" data-cid="${esc(c.id)}"><span class="txt"><b>${esc(c.title)}</b><small>${esc(c.account)}</small></span>${c.id===d.main?'<span class="ok">✓</span>':""}</button>`).join("")}</div></div>`,
    onOpen:(el,close)=>el.querySelectorAll("[data-cid]").forEach(b=>b.onclick=async()=>{try{await post("/api/calendar/main",{id:b.dataset.cid});close();calendarPrefs(box);}catch(e){toast(e.message);}})});
  box.querySelector("#calTidyOn").onchange=async e=>{try{await post("/api/switch",{name:"cal_tidy",on:e.target.checked});}catch(err){toast(err.message);}};
}
async function renderCal(){
  const box=$("#calBox"); if(!box) return;
  const now=new Date(); CAL.month=CAL.month||new Date(now.getFullYear(),now.getMonth(),1); CAL.sel=CAL.sel||ymd(now);
  const m=CAL.month, first=new Date(m.getFullYear(),m.getMonth(),1-m.getDay()), last=new Date(first.getFullYear(),first.getMonth(),first.getDate()+42);   // by date: a 25-hour day (clocks back) is still one day
  const key=ymd(m);
  let d=CAL.cache[key];
  const draw=()=>{
    const byDay={};(d?.events||[]).forEach(e=>{const s=new Date(e.start),en=new Date(e.end);
      for(let x=new Date(s.getFullYear(),s.getMonth(),s.getDate());x<=en&&x<last;x=new Date(x.getFullYear(),x.getMonth(),x.getDate()+1)){
        if(e.all_day&&x.getTime()===en.getTime()&&en>s)break;(byDay[ymd(x)]=byDay[ymd(x)]||[]).push(e);if(!e.all_day&&ymd(s)===ymd(new Date(en-1)))break;}});
    const cells=[...Array(42)].map((_,i)=>{const x=new Date(first.getFullYear(),first.getMonth(),first.getDate()+i),k=ymd(x),evs=byDay[k]||[];
      return `<button data-day="${k}" class="${x.getMonth()!==m.getMonth()?"c-out":""} ${k===ymd(now)?"c-today":""} ${k===CAL.sel?"c-sel":""}"><i>${x.getDate()}</i><span class="cal-dots">${[...new Set(evs.map(e=>e.color||"var(--tint)"))].slice(0,3).map(c=>`<u style="background:${c}"></u>`).join("")}</span></button>`;}).join("");
    const day=(byDay[CAL.sel]||[]).sort((a,b)=>(b.all_day-a.all_day)||a.start.localeCompare(b.start));
    const sd=new Date(CAL.sel+"T12:00");
    box.innerHTML=`<div class="cal-head"><b>${m.toLocaleDateString("en-US",{month:"long",year:"numeric"})}</b>
        <button id="calPrev" aria-label="Previous month">‹</button><button id="calToday">Today</button><button id="calNext" aria-label="Next month">›</button></div>
      <div class="cal-wd">${[...Array(7)].map((_,i)=>`<span>${new Date(2026,1,1+i).toLocaleDateString("en-US",{weekday:"narrow"})}</span>`).join("")}</div>
      <div class="cal-grid">${cells}</div>
      <div class="cal-day"><span>${sd.toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"})}</span><button id="calAdd" aria-label="New event">+</button></div>
      ${d&&d.allowed===false?`<div class="section"><div class="list"><button class="row tap" id="calAllow"><span class="txt"><b style="color:var(--tint)">Allow Calendar</b></span>${CHEV}</button></div></div>`:
        `<div class="section" style="margin-top:4px"><div class="list">${!d?'<div class="empty">Loading…</div>':day.length?day.map((e,i)=>{const r=`<button class="row tap" data-ev="${i}"><span class="cal-ev"><span class="bar" style="background:${e.color||"var(--tint)"}"></span><span class="txt"><b>${esc(e.title||"Event")}</b><small>${e.all_day?"All day":`${tm(new Date(e.start))} – ${tm(new Date(e.end))}`}${e.join?" · "+esc(e.join.app):e.location?" · "+esc(e.location.split(",")[0]):""}</small></span></span>${e.join&&e.end>localISO()?`<span class="join-pill" role="link" data-join="${esc(e.join.url)}"${e.join.register?" data-reg":""}>${I(VIDEO_I)}${e.join.register?"Register":"Join"}</span>`:""}</button>`;
          return e.id&&e.editable!==false?`<div class="swipe" data-evsw="${i}"><div class="front">${r}</div><button class="del">${e.invited?"Decline":"Delete"}</button></div>`:r;}).join(""):'<div class="empty">No events</div>'}</div></div>`}`;
    if(!(d&&d.allowed===false)) box.insertAdjacentHTML("beforeend",`<div class="section"><div class="list"><button class="row tap" id="calShare"><span class="txt"><b><span class="ny-ic">${I('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')}</span>Share My Free Times</b></span>${CHEV}</button></div></div>`);
    box.querySelectorAll("[data-day]").forEach(b=>b.onclick=()=>{CAL.sel=b.dataset.day;const x=new Date(CAL.sel+"T12:00");
      if(x.getMonth()!==m.getMonth()){CAL.month=new Date(x.getFullYear(),x.getMonth(),1);renderCal();}else draw();});
    box.querySelectorAll("[data-ev]").forEach(b=>b.onclick=()=>eventSheet(day[+b.dataset.ev]));
    // swipe an event left to delete it; one that repeats (or an invitation) still asks which ones
    box.querySelectorAll("[data-evsw]").forEach(w=>{const e=day[+w.dataset.evsw],pick=e.repeats;
      swipeable(w,()=>pick?deleteEventSheet(e):calChange({action:"delete",id:e.id,start:e.start,series:false,copies:e.copies||[]}),
        pick?false:e.invited?"The organizer may be told you won't come.":"It's removed from Apple Calendar on all your devices.");});
    $("#calPrev").onclick=()=>{CAL.month=new Date(m.getFullYear(),m.getMonth()-1,1);renderCal();};
    $("#calNext").onclick=()=>{CAL.month=new Date(m.getFullYear(),m.getMonth()+1,1);renderCal();};
    $("#calToday").onclick=()=>{CAL.month=null;CAL.sel=null;renderCal();};
    $("#calAdd").onclick=()=>newEventSheet(CAL.sel||ymd(new Date()));       // add to the day you're looking at
    const sh=$("#calShare"); if(sh) sh.onclick=()=>freeTimesSheet();
    findTimeRows(box);
    const al=$("#calAllow"); if(al) al.onclick=()=>allowAllSheet();
  };
  draw();
  if(!d){try{d=await api(`/api/calendar?start=${ymd(first)}T00:00&end=${ymd(last)}T00:00`);}catch(e){d={events:[],allowed:true};}
    if(d.allowed!==false)CAL.cache[key]=d; if(ymd(CAL.month)===key)draw();}
}
/* group links: who replied and the time that suits the most people; Book asks Yolkee to put it on the calendar
   and email the invite (that still waits for your OK, like any email) */
const gWhen=iso=>{const d=new Date(iso);return d.toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"})+", "+tm(d);};
async function findTimeRows(box){let G=[];try{G=(await api("/api/booking/groups")).groups||[];}catch{return;}
  G=G.filter(g=>g.people.length);if(!G.length||!box.isConnected)return;box.querySelector("#calGroups")?.remove();
  box.insertAdjacentHTML("beforeend",`<div class="section" id="calGroups">${secH("Finding a Time")}<div class="list">${G.map((g,i)=>`<button class="row tap" data-grp="${i}">
    <span class="txt"><b>${esc(g.title)}</b><small>${g.people.length} replied${g.best[0]?` · ${esc(gWhen(g.best[0].start))} works for ${g.best[0].n}`:""}</small></span>${CHEV}</button>`).join("")}</div></div>`);
  box.querySelectorAll("[data-grp]").forEach(b=>b.onclick=()=>findTimeSheet(G[+b.dataset.grp]));}
function findTimeSheet(g){const all=g.people.length;
  sheet({title:g.title,left:"Done",body:`<div class="section" style="margin-top:12px">${secH("Best Times")}<div class="list">${g.best.map((b,i)=>`<div class="row">
      <span class="txt"><b>${esc(gWhen(b.start))}</b><small>${b.n} of ${all}: ${esc(b.who.join(", "))}</small></span>
      <button class="pill-btn ${i?"":"fill"}" data-book="${i}">Book &amp; Invite</button></div>`).join("")}</div></div>
    <div class="section">${secH("Replied")}<div class="list">${g.people.map(p=>`<div class="row"><span class="txt"><b>${esc(p.who)}</b>${p.email?`<small>${esc(p.email)}</small>`:""}</span></div>`).join("")}</div></div>`,
    onOpen:(el,close)=>el.querySelectorAll("[data-book]").forEach(b=>b.onclick=()=>{const t=g.best[+b.dataset.book];
      b.disabled=true;post(`/api/booking/groups/${encodeURIComponent(g.k)}/book`,{start:t.start}).then(r=>{close();
        toast(r.invite?"On your calendar. The invite to everyone is waiting for your OK in Chat.":"On your calendar.",true);}).catch(e=>{b.disabled=false;toast(e.message);});})});}
const localISO=()=>{const d=new Date(),p=x=>String(x).padStart(2,"0");return `${ymd(d)}T${p(d.getHours())}:${p(d.getMinutes())}`;};   // your clock, like the events
const VIDEO_I='<rect x="2.5" y="6" width="13" height="12" rx="2.5"/><path d="M15.5 10.5 21 7.5v9l-5.5-3"/>';
document.addEventListener("click",e=>{const j=e.target.closest?.("[data-join]");if(!j)return;   // Join opens the meeting (Zoom, Meet…), not the event
  e.preventDefault();e.stopPropagation();window.open(j.dataset.join,"_blank","noopener");},true);
function eventSheet(e){
  const s=new Date(e.start),en=new Date(e.end);
  const when=e.all_day?s.toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"}):
    `${s.toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"})}<br>${tm(s)} – ${tm(en)}`;
  sheet({title:"Event",left:"Done",body:`<div style="padding:18px 20px 8px"><div style="font-size:24px;font-weight:700;line-height:1.2">${esc(e.title||"Event")}</div>
      <div style="color:var(--label2);margin-top:8px;line-height:1.4">${when}</div></div>
    <div class="section"><div class="list">
      ${e.join?`<a class="row tap join-row" href="${esc(e.join.url)}" target="_blank" rel="noopener"><span class="join-ic">${I(VIDEO_I)}</span><span class="txt"><b>${esc(e.join.label)}</b>${e.join.meeting_id?`<small>Meeting ID ${esc(e.join.meeting_id)}${e.join.passcode?" · passcode "+esc(e.join.passcode):""}</small>`:""}</span>${CHEV}</a>`:""}
      ${e.location&&!/^https?:/i.test(e.location)?`<a class="row tap" href="https://maps.apple.com/?q=${encodeURIComponent(e.location)}" target="_blank" rel="noopener"><span class="txt"><b>${esc(e.location)}</b></span>${CHEV}</a>`:""}
      <div class="row"><span class="txt"><b>Calendar</b></span><span class="val"><i class="pdot" style="background:${e.color||"var(--tint)"}"></i>${esc(e.calendar)}${e.account&&e.account!==e.calendar?` · ${esc(e.account)}`:""}</span></div>
      ${(e.also||[]).length?`<div class="row"><span class="txt"><b>Also in</b></span><span class="val">${esc(e.also.join(", "))}</span></div>`:""}
    </div></div>
    ${e.id&&e.editable!==false?`<div class="section"><div class="list">
      ${e.invited?"":`<button class="row tap" id="evEdit"><span class="txt"><b style="color:var(--tint)">Edit Event</b></span></button>`}
      <button class="row tap" id="evDel"><span class="txt"><b style="color:var(--red,#ff3b30)">${e.invited?"Decline Invitation":"Delete Event"}</b></span></button>
    </div></div>`:""}`,
    onOpen:(el,close)=>{
      const ed=el.querySelector("#evEdit"); if(ed) ed.onclick=()=>{close();setTimeout(()=>eventForm(e.start.slice(0,10),e),300);};
      const dl=el.querySelector("#evDel"); if(dl) dl.onclick=()=>{close();setTimeout(()=>deleteEventSheet(e),300);};}});
}
async function calChange(body,done){
  try{const r=await post("/api/calendar/change",body);CAL.cache={};renderCal();toast(r.message||"Done",true);}
  catch(err){toast(err.message);return false;}
}
function deleteEventSheet(e){
  const verb=e.invited?"Decline":"Delete";
  const opts=e.repeats?[[`${verb} This Event Only`,false],[`${verb} All Future Events`,true]]:[[e.invited?"Decline Invitation":"Delete Event",false]];
  sheet({title:e.invited?"Decline":"Delete",left:"Cancel",body:`<div style="padding:18px 20px 6px;text-align:center"><b style="font-size:17px">${esc(e.title||"Event")}</b>
      <div style="color:var(--label2);margin-top:6px;font-size:15px">${e.invited?"The organizer may be told you won't come.":"It's removed from Apple Calendar on all your devices."}</div></div>
    <div class="section"><div class="list">${opts.map(([t,series],i)=>`<button class="row tap" data-del="${i}"><span class="txt" style="text-align:center"><b style="color:var(--red,#ff3b30)">${t}</b></span></button>`).join("")}</div></div>`,
    onOpen:(el,close)=>el.querySelectorAll("[data-del]").forEach(b=>b.onclick=async()=>{const series=opts[+b.dataset.del][1];b.disabled=true;
      const ok=await calChange({action:"delete",id:e.id,start:e.start,series,copies:e.copies||[]});if(ok!==false)close();else b.disabled=false;})});
}
function newEventSheet(day){eventForm(day,null);}
function eventForm(day,e){
  const t=x=>x?x.slice(11,16):"", st=e?t(e.start):"09:00", en=e?t(e.end):"10:00", d0=e?e.start.slice(0,10):day;
  sheet({title:e?"Edit Event":"New Event",left:"Cancel",right:e?"Save":"Add",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="neT" placeholder="Title" value="${esc(e?.title_full||e?.title||"")}"><div style="border-top:.5px solid var(--sep)"></div>
      <input class="inp" id="neL" placeholder="Location" value="${esc(e?.location||"")}"></div></div>
    <div class="section"><div class="list" style="padding:0 16px">
      <label class="af"><span>Date</span><input class="inp" id="neD" type="date" value="${d0}"></label><div style="border-top:.5px solid var(--sep)"></div>
      <label class="af"><span>Starts</span><input class="inp" id="neS" type="time" value="${st}"></label><div style="border-top:.5px solid var(--sep)"></div>
      <label class="af"><span>Ends</span><input class="inp" id="neE" type="time" value="${en}"></label></div></div>
    ${e?.repeats?`<div class="section"><div class="list"><div class="row"><span class="txt"><b>Change All Future Events</b></span><label class="switch"><input type="checkbox" id="neAll"><span></span></label></div></div></div>`:""}`,
    onOpen:sh=>{if(!e)setTimeout(()=>sh.querySelector("#neT").focus(),150);},
    onRight:async sh=>{const v=id=>sh.querySelector(id).value.trim();
      if(!v("#neT")){toast("Add a title.");return false;}
      const start=`${v("#neD")}T${v("#neS")}`, end=`${v("#neD")}T${v("#neE")}`;
      if(end<=start){toast("The end should be after the start.");return false;}
      if(e){const n={};if(v("#neT")!==(e.title_full||e.title||""))n.title=v("#neT");if(v("#neL")!==(e.location||""))n.location=v("#neL");
        if(start!==e.start.slice(0,16))n.start=start;if(end!==e.end.slice(0,16))n.end=end;
        if(!Object.keys(n).length)return;
        return calChange({action:"edit",id:e.id,start:e.start,series:!!sh.querySelector("#neAll")?.checked,new:n});}
      try{await post("/api/calendar",{title:v("#neT"),location:v("#neL"),start,end});
        CAL.cache={};renderCal();toast("Added",true);}catch(err){toast(err.message);return false;}}});
}

/* ---------- About you (USER.md) + Private (Keychain) ---------- */
async function withFace(fn){   // try; if this device has Face ID Lock, confirm with Face ID and try again
  try{return await fn({});}catch(e){if(!e.data?.face||e.message!=="Confirm with Face ID.")throw e;}
  return await fn({face:await FACE.assertion()});
}

/* ---------- Yolkee tab (identity, memory, soul) ---------- */

/* ---------- share: a picture (for Moments, Instagram, Facebook…) or a few lines of text, through the phone's own share menu ---------- */
const SHARE_URL="";   // set when there's a public download page
function shareText(){   // about Yolkee itself (the website's words), not about one person's helper
  const link=SHARE_URL||S.st?.repo_url||"";
  return `Yolkee: the AI agent that runs on your Mac. It works in your own Chrome with your own logins, sorts your email, keeps your calendar and money in view, and nothing is sent, bought or deleted until you approve it. Your data stays on your Mac. Free and open source.${link?"\n"+link:""}`;}
/* one picture to share: Yolkee and its friends, what it is in a line */
const CARDS=[
  {bg:["#fde7d9","#fff8f3"],ink:"#9a4a28",title:()=>"Meet Yolkee",say:()=>"The AI agent that runs on your Mac. Your data stays home. Free and open source.",crew:["purple","pink","orange","blue","green"]}];
const MASCOT={};
function mascotImg(color){
  if(MASCOT[color])return MASCOT[color];
  const svg=yolkee(480,"idle",color).replace("<svg ",'<svg xmlns="http://www.w3.org/2000/svg" ')
    .replace(/<path class="(squint|shut)"[^>]*\/>/g,"").replace(/<ellipse class="shadow"[^>]*\/>/,"").replace(/ class="[^"]*"/g,"");
  return MASCOT[color]=new Promise(r=>{const im=new Image();im.onload=()=>r(im);im.onerror=()=>r(null);im.src="data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg);});
}
function rrect(g,x,y,w,h,r){g.beginPath();g.moveTo(x+r,y);g.arcTo(x+w,y,x+w,y+h,r);g.arcTo(x+w,y+h,x,y+h,r);g.arcTo(x,y+h,x,y,r);g.arcTo(x,y,x+w,y,r);g.closePath();}
function heart(g,x,y,sz,c){g.save();g.translate(x,y);g.scale(sz/30,sz/30);g.fillStyle=c;g.beginPath();g.moveTo(0,10);g.bezierCurveTo(-26,-8,-10,-26,0,-12);g.bezierCurveTo(10,-26,26,-8,0,10);g.fill();g.restore();}
function sparkle(g,x,y,r,c){g.fillStyle=c;g.beginPath();g.moveTo(x,y-r);g.quadraticCurveTo(x,y,x+r,y);g.quadraticCurveTo(x,y,x,y+r);g.quadraticCurveTo(x,y,x-r,y);g.quadraticCurveTo(x,y,x,y-r);g.fill();}
async function shareCard(f,i=0,story=false){   // 1080×1350 for posts and Moments; 1080×1920 for stories
  const W=1080,H=story?1920:1350,dy=story?285:0,c=document.createElement("canvas");c.width=W;c.height=H;const g=c.getContext("2d");
  const K=CARDS[i%CARDS.length], agent=f.name||"Yolkee", you=S.youName||"", col=f.color||"yellow", body=(COLORS[col]||look()).c;
  const font=(w,sz)=>`${w} ${sz}px ui-rounded, "SF Pro Rounded", -apple-system, "Helvetica Neue", Arial, sans-serif`;
  let bg=g.createLinearGradient(0,0,0,H);bg.addColorStop(0,K.bg[0]);bg.addColorStop(1,K.bg[1]);g.fillStyle=bg;g.fillRect(0,0,W,H);
  g.translate(0,dy);
  // a soft light behind the mascot, and its shadow on the ground
  const glow=g.createRadialGradient(540,470,40,540,470,460);glow.addColorStop(0,"rgba(255,255,255,.95)");glow.addColorStop(1,"rgba(255,255,255,0)");
  g.fillStyle=glow;g.fillRect(0,0,W,940);
  // a little crowd of Yolkees, each its own colour: the middle one bigger, the others a step back
  const crew=K.crew, n=crew.length, mid=Math.floor(n/2);
  const spots=crew.map((c,k)=>{const d=k-mid,M=d===0?420:n>3&&Math.abs(d)>1?230:300;return {c,M,x:540+d*(n>3?190:260)-M/2,y:(d===0?210:330)+(Math.abs(d)>1?70:0)};})
    .sort((p,q)=>p.M-q.M);   // the big one in front
  for(const p of spots){g.fillStyle="rgba(0,0,0,.06)";g.beginPath();g.ellipse(p.x+p.M/2,p.y+p.M*.95,p.M*.34,p.M*.05,0,0,7);g.fill();
    const im=await mascotImg(p.c);if(im)g.drawImage(im,p.x,p.y,p.M,p.M);
    const S_=p.M/120,X=v=>p.x+v*S_,Y=v=>p.y+v*S_;
    g.fillStyle="rgba(255,120,120,.38)";for(const cx of [37,83]){g.beginPath();g.ellipse(X(cx),Y(73),S_*6.5,S_*4,0,0,7);g.fill();}
    g.strokeStyle="#0e1424";g.lineWidth=S_*2.6;g.lineCap="round";g.beginPath();g.moveTo(X(55.5),Y(73));g.quadraticCurveTo(X(60),Y(77.5),X(64.5),Y(73));g.stroke();}
  sparkle(g,170,260,26,(COLORS[crew[0]]||look()).c[2]);sparkle(g,900,230,20,(COLORS[crew[n-1]]||look()).c[2]);sparkle(g,820,170,12,body[2]);
  // one big line, then a short sentence, both centred
  g.textAlign="center";g.textBaseline="alphabetic";g.fillStyle=K.ink;
  g.font=font(800,76);g.fillText(K.title(agent,you),540,890);
  g.font=font(500,44);const lines=[];   // each sentence starts its own line
  for(const sent of K.say(agent,you).split(/(?<=\.)\s+/)){let ln="";
    for(const w of sent.split(" ")){const t=ln?ln+" "+w:w;if(g.measureText(t).width>800&&ln){lines.push(ln);ln=w;}else ln=t;}lines.push(ln);}
  g.globalAlpha=.72;lines.forEach((t,k)=>g.fillText(t,540,975+k*60));
  // a quiet signature
  g.globalAlpha=.5;g.font=font(800,34);g.fillText("Yolkee",540,1270);g.globalAlpha=1;
  return new Promise(r=>c.toBlob(b=>r(b),"image/png"));
}
const SHARE_TO=[   // each place in its own colors, like its app icon, so it's found at a glance; the phone's share menu sends
  {k:"share",label:"Share Image"},
  {k:"save",label:"Save Image",bg:"#8e8e93",ic:'<path d="M12 3v12M7.5 10.5L12 15l4.5-4.5"/><path d="M4 17v3h16v-3"/>'},
  {k:"copy",label:"Copy Text",bg:"#8e8e93",ic:'<rect x="8" y="8" width="12" height="12" rx="2.5"/><path d="M16 8V5.5A1.5 1.5 0 0 0 14.5 4h-9A1.5 1.5 0 0 0 4 5.5v9A1.5 1.5 0 0 0 5.5 16H8"/>'},
  {k:"messages",label:"Messages",bg:"linear-gradient(#5bf675,#0cbd2a)",fill:1,ic:'<path d="M12 4c5 0 9 3.2 9 7.2s-4 7.2-9 7.2c-1 0-2-.1-2.9-.4L4.5 20l1.3-3.5C4.1 15.2 3 13.3 3 11.2 3 7.2 7 4 12 4z"/>'},
  {k:"whatsapp",label:"WhatsApp",bg:"#25d366",ic:'<path d="M20.5 11.6a8.5 8.5 0 0 1-12.4 7.5L3.5 20.5l1.4-4.4A8.5 8.5 0 1 1 20.5 11.6z"/><path d="M9 9.5c.5 2.4 2.4 4.4 5 5"/>'},
  {k:"igstory",label:"Instagram Story",bg:"radial-gradient(circle at 30% 110%,#fdf497 0,#fd5949 45%,#d6249f 60%,#285aeb 90%)",ic:'<circle cx="12" cy="12" r="8.5" stroke-dasharray="3.2 2.4"/><path d="M12 8v8M8 12h8"/>',story:1},
  {k:"ig",label:"Instagram",bg:"radial-gradient(circle at 30% 110%,#fdf497 0,#fd5949 45%,#d6249f 60%,#285aeb 90%)",ic:'<rect x="4" y="4" width="16" height="16" rx="4.5"/><circle cx="12" cy="12" r="3.6"/><circle cx="16.6" cy="7.4" r=".6"/>'},
  {k:"fbstory",label:"Facebook Story",bg:"#1877f2",ic:'<path d="M14.5 21v-7h2.4l.4-2.9h-2.8V9.3c0-.8.3-1.4 1.4-1.4h1.5V5.3a19 19 0 0 0-2.2-.1c-2.2 0-3.7 1.3-3.7 3.8v2.1H9V14h2.5v7"/>',story:1},
  {k:"messenger",label:"Messenger",bg:"linear-gradient(135deg,#00b2ff,#006aff 50%,#a033ff)",ic:'<path d="M12 3C7 3 3 6.7 3 11.3c0 2.6 1.3 4.9 3.3 6.4V21l3-1.6c.8.2 1.7.4 2.7.4 5 0 9-3.7 9-8.4S17 3 12 3z"/><path d="M7.5 13.5 10.5 10l2 2 4-2.5-3 3.5-2-2z"/>'},
  {k:"x",label:"X",bg:"#000",ic:'<path d="M5 4l14 16M19 4L5 20"/>'},
  {k:"threads",label:"Threads",bg:"#000",ic:'<path d="M16.5 11.2c-.3-2.4-1.9-3.7-4.4-3.7-2.8 0-4.6 1.9-4.6 4.6s1.8 4.6 4.6 4.6c1.7 0 3-.7 3.7-1.9.5-.9.5-2-.1-2.7-.9-1.1-3.2-1.2-4.4-.4-.9.6-.8 1.9.3 2.2 2.2.5 4.8-.6 5-3.4"/>'},
  {k:"wechat",label:"WeChat",bg:"#07c160",ic:'<path d="M9.5 4C5.4 4 2 6.7 2 10c0 1.9 1.1 3.6 2.9 4.7L4.3 17l2.7-1.4c.8.2 1.6.3 2.5.3"/><path d="M15.5 9c3.6 0 6.5 2.3 6.5 5.2 0 1.6-.9 3-2.3 4l.5 1.8-2.2-1.1c-.8.2-1.6.4-2.5.4-3.6 0-6.5-2.3-6.5-5.1S11.9 9 15.5 9z"/>',cn:1},
  {k:"moments",label:"Moments",bg:"#07c160",ic:'<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5l3 8.5M20.5 12l-8.5 3M12 20.5l-3-8.5M3.5 12l8.5-3"/>',cn:1},
  {k:"rednote",label:"RedNote",bg:"#ff2442",ic:'<rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.5 8.5h7M8.5 12h7M8.5 15.5h4"/>',cn:1}];
// Chinese apps lead only for someone in China or writing Chinese; everyone else sees Messages, WhatsApp… first
const SHARE_CN=(()=>{try{return /^zh/i.test(navigator.language)||/Shanghai|Chongqing|Urumqi|Hong_Kong|Taipei/.test(Intl.DateTimeFormat().resolvedOptions().timeZone);}catch{return false;}})();
const shareOrder=()=>{const L=SHARE_TO.filter(t=>t.ic);return SHARE_CN?[...L.filter(t=>!t.bg||t.bg==="#8e8e93"),...L.filter(t=>t.cn),...L.filter(t=>t.bg&&t.bg!=="#8e8e93"&&!t.cn)]:L;};
function shareButtons(){   // one clear Share Image button, then a calm row of places to send it
  return `<div class="sh-go"><button class="hs-go" data-to="share">Share Image</button></div>
    <div class="sh-apps">${shareOrder().map(t=>`<button data-to="${t.k}"><span class="sh-ic sh-tile" style="background:${t.bg}"><svg viewBox="0 0 24 24" fill="${t.fill?"#fff":"none"}" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${t.ic}</svg></span><em>${esc(t.label)}</em></button>`).join("")}</div>`;}
async function shareSheet(f){
  const agent=f.name||"Yolkee", text=shareText();
  const blobs=await Promise.all(CARDS.map((_,i)=>shareCard(f,i))), urls=blobs.map(b=>URL.createObjectURL(b));
  let cur=0;
  sheet({title:"Share Yolkee",left:"Done",body:`
      <div class="sh-car" id="shCar">${urls.map(u=>`<div class="sh-slide"><img src="${u}" alt=""></div>`).join("")}</div>
      <div class="sh-dots" id="shDots" ${urls.length<2?"hidden":""}>${urls.map((_,i)=>`<i class="${i?"":"on"}"></i>`).join("")}</div>
      ${shareButtons()}`,
    onOpen:sh=>{
      const car=sh.querySelector("#shCar"), dots=[...sh.querySelectorAll("#shDots i")];
      car.addEventListener("scroll",()=>{const i=Math.round(car.scrollLeft/(car.firstElementChild?.offsetWidth||1));if(i!==cur&&dots[i]){dots[cur].classList.remove("on");dots[i].classList.add("on");cur=i;}},{passive:true});
      const copy=async()=>{try{await navigator.clipboard.writeText(text);return true;}catch{return false;}};
      const fileOf=async story=>{const b=story?await shareCard(f,cur,true):blobs[cur];return new File([b],`${agent}.png`,{type:"image/png"});};
      const save=async file=>{const a=document.createElement("a");a.href=URL.createObjectURL(file);a.download=file.name;document.body.appendChild(a);a.click();a.remove();};
      const sendImage=async(t)=>{const file=await fileOf(t.story);const ok=navigator.canShare&&navigator.canShare({files:[file]});
        if(t.k!=="share")await copy();
        if(ok){if(!["share","save"].includes(t.k))toast(`Pick ${t.label.replace(" Story","")} below · caption copied`,true);
          try{await navigator.share(t.k==="share"?{files:[file],text}:{files:[file]});}catch(e){if(e.name!=="AbortError")toast("Couldn't open sharing.");}return;}
        // no share menu with pictures (a Mac browser): save it, and open the app's own page where there is one
        await save(file);const web={x:`https://x.com/intent/post?text=${encodeURIComponent(text)}`,threads:`https://www.threads.net/intent/post?text=${encodeURIComponent(text)}`,
          whatsapp:`https://wa.me/?text=${encodeURIComponent(text)}`}[t.k];
        if(web)window.open(web,"_blank","noopener");toast("Image saved · caption copied",true);};
      sh.querySelectorAll("[data-to]").forEach(b=>b.onclick=async()=>{const t=SHARE_TO.find(x=>x.k===b.dataset.to);SND.play?.("sent");
        if(t.k==="copy"){await copy();toast("Copied",true);return;}
        if(t.k==="save"){const file=await fileOf(false);if(navigator.canShare&&navigator.canShare({files:[file]})){try{await navigator.share({files:[file]});}catch{}}else{await save(file);toast("Saved",true);}return;}
        sendImage(t);});
    }});
}
const PF_BTNS=[   // [key, label, icon]: everything that isn't on the Profile page itself
  ["routines","Routines",'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>']];;
function permsLine(){const P=S.perms;if(!P)return "";const n=PERM_ITEMS.filter(([k])=>P[k]).length;return n===PERM_ITEMS.length?"Everything allowed":`${PERM_ITEMS.length-n} to allow`;}
function hostSheet({title,top="",bottom="",panels=[],onOpen}){   // a sheet that shows panels from the page; they go back when it closes
  sheet({title,left:"Done",body:`<div class="pf-host">${top}<div class="pf-slot"></div>${bottom}</div>`,onOpen:(el,close)=>{
    const slot=el.querySelector(".pf-slot"), moved=panels.map(id=>$("#"+id)).filter(Boolean); moved.forEach(p=>slot.append(p));
    const mo=new MutationObserver(()=>{if(!el.isConnected){mo.disconnect();const st=$("#pfStore");if(st)moved.forEach(p=>st.append(p));}});
    mo.observe($("#layer"),{childList:true}); onOpen?.(el,close);}});
}
function signOutGroup(g,after){
  actionSheet({title:g.kind,message:g.current?"Sign out on this device?":`Sign out your ${g.kind}?`,
    actions:[{label:"Sign Out",style:"destructive",fn:async()=>{for(const d of g.sessions)if(!d.current)await withFace(f=>api("/api/devices/"+d.id,{method:"DELETE",body:JSON.stringify(f)}));
      if(g.current){store.set("yolkee.snap",null);store.set("yolkee.queue",null);await DEV.clear();await post("/api/logout");location.replace("/");return;}toast(`${g.kind} signed out`);after?.();S.setup=null;loadSettings();}},{label:"Cancel",style:"cancel"}]});
}
function deviceSheet(g){   // a device's own page: its permissions (when it's this one), then Sign Out at the bottom
  const here=g.current&&!(S.dev||{}).here;
  hostSheet({title:g.kind,panels:here?["pf-thisdev"]:[],
    top:`<div class="section" style="margin-top:14px"><div class="list"><div class="row"><span class="txt"><b>${g.current?"This device":"Last used"}</b></span><span class="val">${g.current?'<span class="ok">✓</span>':esc(when(g.last_seen))}</span></div></div></div>
      ${here?"":``}`,
    bottom:`<button class="rm-go" id="devOut" style="margin:22px 16px 0;width:calc(100% - 32px)">${g.current?"Sign Out of This Device":"Sign Out "+esc(g.kind)}</button>`,
    onOpen:(el,close)=>{el.querySelector("#devOut").onclick=()=>signOutGroup(g,close);}});
}
function pfDistribute(){   // Settings' sections go into the panels the buttons open
  document.querySelectorAll("#setBox [data-pf]").forEach(sec=>{const t=$("#pf-"+sec.dataset.pf);if(t){t.innerHTML="";t.append(sec);}});
  const st=$("#pfStatus"),D=S.dev||{},ai=(S.st?.ais||[])[0];
  if(st)st.innerHTML=`<i class="set-dot ${S.online?"on":""}"></i>${S.online?"Running on":"Can't reach"} ${esc(D.mac||"your Mac")}`;
}
function pfOpen(key,title){hostSheet({title,panels:["pf-"+key]});}
async function loadYolkee(){
  const el=$("#v-yolkee");
  try{const d=await apiFast("/api/identity",()=>{if(tab()==="yolkee")loadYolkee();}), f=d.fields, P=PERSONAS[f.persona]||PERSONAS.calm;
    el.innerHTML=`<div class="large">Profile</div><div class="big-yolkee"><button class="by-halo know-halo" id="knowOpen" aria-label="What ${esc(f.name)} knows about you"><svg class="know-ring" viewBox="0 0 160 160" style="--kc:${(COLORS[f.color]||look()).c[2]}">${f.color==="rainbow"?rbRing("0 465"):""}<circle cx="80" cy="80" r="74" class="kr-t"${f.color==="rainbow"?" hidden":""}/><circle cx="80" cy="80" r="74" class="kr-p" id="knowRing" stroke-dasharray="0 465" transform="rotate(-90 80 80)"${f.color==="rainbow"?" hidden":""}/></svg>${yolkee(120,"happy")}</button><h2>${esc(f.name)}</h2><p class="pf-status" id="pfStatus"></p>
        </div></div>
      ${S.online===false?`<p class="foot pf-saved">Your Mac is away${S.saved&&isFinite(S.saved)?` · Saved ${esc(OFF.ago(S.saved/1000))}`:""}</p>`:""}
      <div class="section"><div class="pf-row"><button class="by-act" id="soulTop"><i>${I(HEART_I)}</i><span>Soul</span></button><button class="by-act" id="memTop"><i>${I(BRAIN_I)}</i><span>Memory</span></button>${S.here?"":`<button class="by-act" id="pfMac" aria-label="Where ${esc(f.name)} lives"><i>${I('<rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M8 20h8M12 16.5V20"/>')}</i><span>Your Mac</span></button>`}${PF_BTNS.map(([k,l,ic])=>`<button class="by-act" data-pf-open="${k}"><i>${I(ic)}</i><span>${l}</span></button>`).join("")}<button class="by-act" id="shareMe"><i>${I('<path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="m16 6-4-4-4 4"/><path d="M12 2v13"/>')}</i><span>Share</span></button></div></div>
      <div id="pf-ai"><div class="empty" style="padding:24px 0">Checking your Mac…</div></div>
      <div id="pfStore" hidden>
        <div id="pf-assistant">      <div class="section">${secH("Your assistant")}<div class="list">
        <button class="row tap" id="editName"><span class="txt"><b>Name</b></span><span class="val">${esc(f.name)}</span>${CHEV}</button>
        <button class="row tap" id="editColor"><span class="txt"><b>Color</b></span><span class="val"><i class="pdot" style="background:${(COLORS[f.color]||look()).c[2]}"></i>${esc((COLORS[f.color]||look()).name)}</span>${CHEV}</button>
        <button class="row tap" id="editPersona"><span class="txt"><b>Personality</b></span><span class="val">${esc(P.name)}</span>${CHEV}</button>
        <button class="row tap" id="editVoice"><span class="txt"><b>Voice & Sounds</b></span><span class="val" id="voiceVal">${esc(SND.set==="off"?"Sounds off":SND.sets[SND.set]||"")}</span>${CHEV}</button>
      </div></div>
</div>
        <div id="pf-routines"></div><div id="pf-macset"></div><div id="pf-thisdev"></div>
      </div>
      <div id="pf-devices"></div>
      <div id="pf-about"><div id="aboutYou"></div></div>
      <div id="pf-help"><div id="pf-help-upd"></div></div>
      <div id="setBox" hidden></div>
      <div style="height:28px"></div>`;
    document.querySelectorAll("#pfStore>[id]").forEach(p=>{const was=[...document.querySelectorAll("#"+p.id)].find(x=>x!==p);if(was){was.replaceChildren(...p.childNodes);p.remove();}});   // a panel open in a sheet gets the fresh rows (the new color, name…) in place
    loadAbout(); loadSettings();
    el.querySelectorAll("[data-pf-open]").forEach(b=>b.onclick=()=>{const k=b.dataset.pfOpen;if(k==="accounts"){nav("#/accounts");return;}pfOpen(k,PF_BTNS.find(x=>x[0]===k)[1]);});
    {const pm=$("#pfMac");if(pm)pm.onclick=()=>{nav("#/mac");};}
    $("#shareMe").onclick=()=>shareSheet(f);
    $("#soulTop").onclick=()=>soulSheet();
    $("#memTop").onclick=()=>memorySheet();
    $("#editName").onclick=renameSheet;
    $("#editPersona").onclick=()=>personaSheet(f.persona||"calm");
    $("#editColor").onclick=()=>colorSheet(f.color||"yellow");
    api("/api/voice/settings").then(v=>{S.voiceCfg=v;const e=$("#voiceVal");if(e)e.textContent=SND.set==="off"?"Sounds off":SND.sets[SND.set];}).catch(()=>{});
    $("#editVoice").onclick=()=>voiceSheet();
  }catch(e){el.innerHTML=`${failHTML(e)}`;failBind(el,()=>loadYolkee());}
}
const SAMPLE={calm:"Hi, I'm here. What can I do for you?",sunny:"Hi! I'm so ready to help, what's up?",playful:"Hey there. Got a puzzle for me?",
  caring:"Hi, how are you doing today? I'm here for you.",direct:"Hi. What do you need?",thoughtful:"Hello. Tell me what you're working on, and we'll think it through."};
async function voiceSheet(){
  let v=S.voiceCfg||{}; try{v=await api("/api/voice/settings");S.voiceCfg=v;}catch{}
  let lm=null; try{lm=await api("/api/voice/models");}catch{}   // what hears you: the models, their sizes, and which are here
  const lmSize=m=>m.size_mb>=1000?(m.size_mb/1000).toFixed(1)+" GB":m.size_mb+" MB";
  const lmBtn=(act,id,txt,red)=>`<button data-lm="${act}|${esc(id)}" style="background:none;border:0;font:inherit;padding:8px 6px;color:var(${red?"--red":"--tint"})">${txt}</button>`;
  const lmRow=m=>`<div class="row"><span class="txt"><b style="font-weight:400">${esc(m.label)}${m.recommended?` <small style="color:var(--tint)">Recommended</small>`:""}</b>
    <small${m.error?' style="color:var(--red)"':""}>${m.state==="downloading"?`${lmSize(m)} · ${m.pct||1}%`:m.error?esc(m.error):`${lmSize(m)} · ${esc(m.note)}`}</small></span>
    ${m.in_use?'<span class="ok">✓ In use</span>':m.state==="ready"?lmBtn("use",m.id,"Use")+lmBtn("delete",m.id,"Delete",1):m.state==="downloading"?'<span style="color:var(--sub)">Downloading…</span>':lmBtn("download",m.id,"Download")}</div>`;
  const cur=v.voice||"", tick=on=>on?'<span class="ok">✓</span>':"";
  const mac=(v.voices||[]).filter(x=>x.kind==="mac"), nat=v.natural_voices||[];
  const PLAY='<path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/>', zhCur=v.voice_zh||"nat:zf_xiaoxiao", ZH="你好，我是你的助手。今天下午三点有个会，记得早点出门。";
  const vrow=x=>`<div class="row vc-row"><button class="txt vc-pick" data-voice="${esc(x.id)}"><b style="font-weight:400">${esc(x.name)}</b></button>
    <button class="vc-try" data-try="${esc(x.id)}" aria-label="Preview ${esc(x.name)}">${I(PLAY)}</button>${tick(cur===x.id)}</div>`;
  const zrow=x=>`<div class="row vc-row"><button class="txt vc-pick" data-vzh="${esc(x.id)}"><b style="font-weight:400">${esc(x.name)}</b></button>
    <button class="vc-try" data-tryzh="${esc(x.id)}" aria-label="Preview ${esc(x.name)}">${I(PLAY)}</button>${tick(zhCur===x.id)}</div>`;
  sheet({title:"Voice & Sounds",left:"Done",body:`
    <div class="section" style="margin-top:12px"><h3>Sounds</h3><div class="seg" style="margin:0 16px 8px">${Object.entries(SND.sets).map(([k,l])=>`<button data-snd="${k}" class="${SND.set===k?"on":""}">${l}</button>`).join("")}</div></div>
    <div class="section"><h3>Voice</h3><div class="list">
      <button class="row tap" data-voice=""><span class="txt"><b style="font-weight:400">Matches the personality</b>${v.natural?"<small>Natural voice</small>":""}</span>${tick(!cur)}</button>
      ${nat.map(vrow).join("")}${nat.length?`<div class="row"><span class="txt"><small>Mac voices</small></span></div>`:""}${mac.map(vrow).join("")}</div></div>
    ${(v.chinese_voices||[]).length?`<div class="section"><h3>Chinese Voice</h3><div class="list">${v.chinese_voices.map(zrow).join("")}</div></div>`:""}
    ${lm&&lm.installed?`<div class="section"><h3>Listening</h3><div class="list" id="lmList">${lm.models.map(lmRow).join("")}</div>
      <div class="hint" style="padding:6px 16px">What hears you on calls and when you talk to type. Runs on your Mac; nothing is sent anywhere. A bigger one hears more; a smaller one answers sooner.</div></div>`:""}
    ${v.natural?"":`<div class="section"><div class="list"><button class="row tap" id="getNatural"><span class="txt"><b style="color:var(--tint)">Add Natural Voices</b><small>Free, on your Mac. Sounds like a person</small></span>${CHEV}</button></div><div class="out" id="out-natvoice"></div></div>`}
    ${v.mac_quality<2?`<div class="section"><div class="list"><button class="row tap" id="getVoice"><span class="txt"><b style="color:var(--tint)">Get a Better Mac Voice</b><small>${v.here?"Download a Premium voice, like Ava":"Opens the voices on your Mac"}</small></span>${CHEV}</button></div></div>`:""}
    <div style="padding:6px 16px 20px"><button class="btn-wide" id="vPrev">Play a Sample</button></div>`,
    onOpen:(el,close)=>{
      el.querySelectorAll("[data-snd]").forEach(b=>b.onclick=()=>{SND.set=b.dataset.snd;el.querySelectorAll("[data-snd]").forEach(x=>x.classList.toggle("on",x===b));SND.play("done",b.dataset.snd==="off"?"off":b.dataset.snd);const e=$("#voiceVal");if(e)e.textContent=SND.set==="off"?"Sounds off":SND.sets[SND.set];});
      el.querySelectorAll("[data-try]").forEach(b=>b.onclick=e=>{e.stopPropagation();speakTry(SAMPLE[S.st?.agent?.persona||"calm"],b.dataset.try);});
      el.querySelectorAll("[data-tryzh]").forEach(b=>b.onclick=e=>{e.stopPropagation();speakTry(ZH,b.dataset.tryzh);});
      el.querySelectorAll("[data-vzh]").forEach(b=>b.onclick=async()=>{try{S.voiceCfg=await post("/api/voice/settings",{voice_zh:b.dataset.vzh});close();voiceSheet();speakTry(ZH,b.dataset.vzh);}catch(e){toast(e.message);}});
      el.querySelectorAll("[data-voice]").forEach(b=>b.onclick=async()=>{try{S.voiceCfg=await post("/api/voice/settings",{voice:b.dataset.voice});close();voiceSheet();unlockSpeech();speak(SAMPLE[S.st?.agent?.persona||"calm"]);}catch(e){toast(e.message);}});
      const lmPaint=()=>{const box=el.querySelector("#lmList");if(!box||!lm||!lm.models)return;box.innerHTML=lm.models.map(lmRow).join("");
        box.querySelectorAll("[data-lm]").forEach(b=>b.onclick=async()=>{const [act,id]=b.dataset.lm.split("|");
          if(act==="delete"&&!confirm("Delete this model from your Mac? You can download it again later."))return;
          try{lm=await post("/api/voice/models",{action:act,id});lmPaint();lmWatch();}catch(e){toast(e.message);}});};
      const lmWatch=()=>{if(!lm||!lm.models||!lm.models.some(m=>m.state==="downloading"))return;
        setTimeout(async()=>{if(!el.isConnected)return;try{lm=await api("/api/voice/models");}catch{}lmPaint();lmWatch();},1500);};
      lmPaint();lmWatch();
      const g=el.querySelector("#getVoice"); if(g) g.onclick=()=>betterVoices();
      const gn=el.querySelector("#getNatural"); if(gn) gn.onclick=()=>{close();runAction("install_natural","","natvoice");};
      el.querySelector("#vPrev").onclick=()=>{unlockSpeech();speak(SAMPLE[S.st?.agent?.persona||"calm"]);};
    }});
}
function colorSheet(cur){
  let pick=cur, saved=false;
  const face=ck=>document.querySelectorAll(".kn-face").forEach(x=>x.innerHTML=knowFace(+x.dataset.pct,ck));   // the avatar above shows your pick right away
  const grid=()=>Object.entries(COLORS).map(([id,c])=>`<button class="pcell ${id===pick?"on":""} ${id==="rainbow"?"rb":""}" data-cid="${id}">${yolkee(56,id===pick?"happy":"idle",id)}<b>${c.name}</b></button>`).join("");
  sheet({title:"Color",right:"Done",body:`<div class="pgrid" style="grid-template-columns:repeat(4,1fr)" id="cgrid">${grid()}</div>`,
    onOpen:sh=>{const bind=()=>sh.querySelectorAll("[data-cid]").forEach(b=>b.onclick=()=>{pick=b.dataset.cid;sh.querySelector("#cgrid").innerHTML=grid();bind();face(pick);});bind();
      const mo=new MutationObserver(()=>{if(!sh.isConnected){mo.disconnect();if(!saved)face(cur);}});mo.observe($("#layer"),{childList:true});},
    onRight:async()=>{if(pick!==cur){await post("/api/identity",{color:pick});await loadState();paint();loadYolkee();loadSideChats();if(S.msgs?.length)renderChat();}saved=true;face(pick);}});
}
function personaSheet(cur){
  let pick=cur;
  const grid=()=>Object.entries(PERSONAS).map(([id,p])=>`<button class="pcell ${id===pick?"on":""}" data-pid="${id}">${yolkee(64,id===pick?"happy":"idle",id)}<b>${p.name}</b></button>`).join("");
  sheet({title:"Personality",right:"Done",body:`<div class="pgrid" id="pgrid">${grid()}</div>`,
    onOpen:sh=>{const bind=()=>sh.querySelectorAll("[data-pid]").forEach(b=>b.onclick=()=>{pick=b.dataset.pid;sh.querySelector("#pgrid").innerHTML=grid();bind();
        unlockSpeech();S.speakAs=pick;speak(SAMPLE[pick]);});bind();},
    onRight:async()=>{stopVoice();if(pick!==cur){await post("/api/identity",{persona:pick});await loadState();paint();loadYolkee();}}});
}
/* ---------- Google through the Mac (memory works quietly and is never shown) ---------- */
function loadAccountsTab(){if(!$("#acctBox"))$("#v-accounts").innerHTML=`<div class="large">Accounts</div><div id="acctBox"></div>`;loadAccounts();}
/* your own Chrome: Yolkee works in a Yolkee tab group there, already signed in wherever you are */
async function chromeRow(){const j=await api("/api/chrome").catch(()=>null);const v=$("#aChromeV"),sm=$("#aChromeS");if(!j||!v)return;
  const was=!!(S.chrome&&S.chrome.ready&&S.chrome.use);S.chrome=j;if(was!==!!(j.ready&&j.use)&&tab()==="accounts")return loadAccounts();
  const set=j.set||j.connected||j.ready;v.innerHTML=set?(j.use?'<span class="ok">✓</span>':"Off"):'<span style="color:var(--tint)">Set Up</span>';
  sm.style.color="";if(j.outdated){sm.textContent="Extension update ready · tap to refresh";sm.style.color="var(--orange)";}else if(set&&!j.use)sm.textContent="Turned off";else if(j.ready&&!j.connected)sm.textContent="Opens by itself when needed";else if(j.connected)sm.textContent=j.email?`${name()} works in your Chrome · ${j.email}`:`${name()} works in your Chrome`;}
async function chromeSheet(){let j=await api("/api/chrome").catch(e=>{toast(e.message);return null;});if(!j)return;
  if(j.set||j.connected||j.ready){sheet({title:"Google Chrome",left:"Done",body:`<div class="section" style="margin-top:12px"><div class="list">
      <div class="row"><span class="txt"><b>Use my Chrome</b><small>${esc(j.email||(j.connected?"Connected":"Opens by itself when needed"))}</small></span><label class="switch"><input type="checkbox" id="chUse" ${j.use?"checked":""}><span></span></label></div></div>
      <div class="list" style="margin-top:12px"><button class="row tap" id="chReload"><span class="txt"><b style="color:var(--tint)">Refresh Extension</b>${j.outdated?`<small style="color:var(--orange)">Update ready</small>`:""}</span></button>
        <button class="row tap" id="chExt"><span class="txt"><b>Open Chrome Extensions</b><small>${j.here?"Opens in Chrome":"Opens in Chrome on your Mac"}</small></span>${CHEV}</button>
        <button class="row tap" id="chQuiet"><span class="txt"><b>Hide Chrome's "debugging" bar</b></span>${CHEV}</button></div>
      <p class="foot">Every login lives in your Chrome. ${esc(name())} works in its own tabs there, signed in wherever you are. It never opens your other tabs, and never sees your passwords or cards.</p></div>`,
    onOpen:sh=>{sh.querySelector("#chReload").onclick=async e=>{const b=e.currentTarget;b.disabled=true;b.querySelector("b").textContent="Refreshing…";
        try{const k=await post("/api/chrome",{reload:true});S.chrome=k;toast(k.reloaded?"✓ Extension refreshed":(k.here?"Opened Chrome's Extensions: click ↻ on Yolkee, just this once":"Opened Chrome's Extensions on your Mac: click ↻ on Yolkee, just this once"),!!k.reloaded);}
        catch(er){toast(er.message);}b.disabled=false;b.querySelector("b").textContent="Refresh Extension";b.querySelector("small")?.remove();chromeRow();};
      sh.querySelector("#chExt").onclick=()=>post("/api/chrome",{extensions:true}).then(()=>toast(j.here?"Opened in Chrome":"Opened in Chrome on your Mac",true)).catch(e=>toast(e.message));
      sh.querySelector("#chQuiet").onclick=()=>actionSheet({title:"Restart Chrome?",message:"Chrome shows that bar whenever an assistant works in it. Restarted by Yolkee, it doesn't. Your windows come back if Chrome is set to continue where you left off.",
        actions:[{label:"Restart Chrome",fn:()=>post("/api/chrome",{quiet:true}).then(()=>toast("Chrome is restarting",true)).catch(e=>toast(e.message))},{label:"Cancel",style:"cancel"}]});
      sh.querySelector("#chUse").onchange=async e=>{try{S.chrome=await post("/api/chrome",{use:e.target.checked});if(tab()==="accounts")loadAccounts();}catch(err){toast(err.message);e.target.checked=!e.target.checked;}};}});return;}
  if(!j.installed){toast("Install Google Chrome on your Mac first");return;}
  let poll=null;
  sheet({title:"Use My Chrome",left:"Cancel",body:`<div class="section" style="margin-top:12px"><div class="list">
      <div class="row"><span class="g-ic" style="background:var(--tint)">1</span><span class="txt"><b>Open Chrome's Extensions</b><small>On your Mac</small></span><button class="pill-btn fill" id="chGo">Open</button></div>
      <div class="row"><span class="g-ic" style="background:var(--tint)">2</span><span class="txt"><b>Turn on Developer mode</b><small>Top right</small></span></div>
      <div class="row"><span class="g-ic" style="background:var(--tint)">3</span><span class="txt"><b>Load unpacked → “Chrome Extension”</b><small>The folder Finder shows</small></span></div></div>
      <p class="foot" id="chWait">Waiting for Chrome…</p></div>`,
    onOpen:(sh,close)=>{sh.querySelector("#chGo").onclick=async()=>{try{await post("/api/chrome",{setup:true});toast(j.here?"Opened on this Mac":"Opened on your Mac",true);}catch(e){toast(e.message);}};
      const t0=Date.now(),st=sh.querySelector("#chWait");
      poll=setInterval(async()=>{if(!sh.isConnected){clearInterval(poll);return;}const k=await api("/api/chrome").catch(()=>null);
        if(k&&k.connected){clearInterval(poll);close();if(!k.use)await post("/api/chrome",{use:true}).catch(()=>{});toast("✓ Chrome connected",true);chromeRow();return;}
        const why=k?.tried?.why, wait=(Date.now()-t0)/1000;   // say what's happening, so you know if it worked
        st.textContent=why==="key"?"Chrome reached Yolkee with an old key. In Chrome's Extensions, click ↻ on Yolkee."
          :why?"Chrome reached Yolkee but couldn't connect. In Chrome's Extensions, remove Yolkee and load it again."
          :wait>25?"Not connected yet. In Chrome's Extensions, make sure Yolkee is on, then click ↻ on it.":"Waiting for Chrome…";},2000);}});}
async function loadAccounts(fresh){
  const box=$("#acctBox"); if(!box) return;
  const again=()=>{if(tab()==="accounts")loadAccounts();};
  let d,L=[];   // shown at once from what we had; quietly refreshed
  api("/api/chrome").then(c=>{S.chrome=c;}).catch(()=>{});
  try{[d,L]=await Promise.all([fresh?api("/api/accounts?fresh=1"):apiFast("/api/accounts",again),apiFast("/api/logins",again).then(j=>j.logins||[]).catch(()=>[]),
      apiFast("/api/sites/popular").then(j=>{if(Array.isArray(j.sites)&&j.sites.length)POPULAR=j.sites.map(x=>[x.name,x.site,x.login]);}).catch(()=>{})]);}catch{return;}
  if(!$("#acctBox")) return;
  const A=d.accounts||[];
  const fold=store.get("yolkee.sitesfold")==="1";
  const useCh=!!(S.chrome&&S.chrome.ready&&S.chrome.use);   // your Chrome keeps every login: nothing to keep here
  box.innerHTML=`<div class="section">${secH("Connected")}<div class="list">
      <button class="row tap" id="aChrome"><span class="txt"><b>Google Chrome</b><small id="aChromeS">Use your Chrome sign-ins</small></span><span class="val" id="aChromeV"></span>${CHEV}</button>
      <button class="row tap" id="gOpen"><span class="txt"><b>Google</b>${A.length?A.map(a=>`<small>${esc(a.email)}</small>`).join(""):""}</span><span class="val">${A.length?'<span class="ok">✓</span>':'<span style="color:var(--tint)">Connect</span>'}</span>${CHEV}</button>
      ${d.drive_app?`<div class="row"><span class="txt"><b>Google Drive</b></span><label class="switch"><input type="checkbox" id="gDrive" ${d.drive_on?"checked":""}><span></span></label></div>`:""}
      <button class="row tap" id="aConn"><span class="txt"><b>Connected Apps</b><small>Other apps and tools ${esc(name())} can use</small></span><span class="val" id="aConnN"></span>${CHEV}</button>
    </div></div>
    ${useCh?"":`<div class="section"><h3>Logins</h3><div class="list" id="lgList">
      ${L.map(l=>`<button class="row tap" data-site="${l.id}">${siteBadge(l.site,30)}<span class="txt"><b>${esc(siteName(l.site))}</b><small>${esc([l.username||"Signed in",...(l.also||[]).map(a=>"also "+siteName(a))].join(" · "))}</small></span><span class="val" style="font-size:15px">${l.nopw?"":l.auto?"Automatic":"Asks first"}</span>${CHEV}</button>`).join("")}
      <button class="row tap add-row" id="siteAdd"><span class="txt"><b style="color:var(--tint)">Add Login…</b></span></button>
      <button class="row tap add-row" id="lgImport"><span class="txt"><b style="color:var(--tint)">Import Passwords…</b></span></button>
    </div>${L.length?"":`<p class="foot">Sites you sign in to show up here.</p>`}</div>`}
    <div id="walletBox"></div>
    `;
  $("#gOpen").onclick=()=>googleSheet(d);
  $("#aConn").onclick=()=>connectionsSheet();
  $("#aChrome").onclick=()=>chromeSheet();chromeRow();
  api("/api/connectors").then(j=>{const n=j.apps.filter(a=>a.connected&&a.kind!=="store").length,v=$("#aConnN");if(v)v.textContent=n?`${n} connected`:"";}).catch(()=>{});
  if($("#lgImport"))$("#lgImport").onclick=importLoginsSheet;loadWallet();
  if($("#siteAdd"))$("#siteAdd").onclick=()=>sheet({title:"Add a Login",right:"Next",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="owU" type="url" inputmode="url" placeholder="e.g. chase.com" autocapitalize="off" autocorrect="off" spellcheck="false"></div></div>`,
    onOpen:sh=>setTimeout(()=>sh.querySelector("#owU").focus(),120),
    onRight:sh=>{const v=sh.querySelector("#owU").value.trim().replace(/^https?:\/\//,"").replace(/\/.*$/,"").replace(/^www\./,"");
      if(!/^[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(v)){toast("Add the website, like chase.com");return false;}
      setTimeout(()=>loginFlow(v.toLowerCase(),"",""),300);}});
  box.querySelectorAll("[data-site]").forEach(b=>b.onclick=()=>loginSheet(L.find(x=>x.id===b.dataset.site)));
  const dr=$("#gDrive"); if(dr) dr.onchange=async e=>{try{await post("/api/switch",{name:"drive",on:e.target.checked});}catch(err){toast(err.message);e.target.checked=!e.target.checked;}};
}
/* websites people sign in to most; tap one to add its login */
let POPULAR=[];   // the built-in list; the Mac sends extensions/sites.json (open to contributions)
/* add a login: you sign in once, right here (your iPhone fills it from Passwords); Yolkee signs in on the site,
   and when it works asks whether Yolkee should keep it. Google/Apple sign-in: on your own device instead. */
function loginFlow(site,label,url,after){ return macSignin({site,url:url||("https://"+site),after}); }
function webSheet(o){   // the real website inside Yolkee: what you tap and type happens on the page, live
  // o: {site,label,url (open it), mode:"signin"|"view", after(), aid, hash}
  const site=o.site||"", nm=o.label||siteName(site)||site, phone=IS_PHONE||innerWidth<700, signin=o.mode==="signin";
  let alive=true, asked=false, ended=false, shotUrl="";
  sheet({title:"",left:signin?"Cancel":"Done",right:signin?"Done":undefined,body:`<div class="ws">
      <div class="ws-bar">${site?siteBadge(brandOf(site),22,o.label):""}<span class="ws-host" id="wsHost">${esc(nm)}</span><svg class="ws-lock" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg></div>
      <div id="wsSaved"></div>
      <div class="ws-screen ${phone?"phone":""}" id="wsScreen" tabindex="0"><img id="wsShot" alt=""><div class="ws-msg" id="wsMsg">${yolkee(46,"typing")}<span>Opening ${esc(nm)}…</span></div><div class="ws-code" id="wsCode" hidden></div><div class="ws-save ws-wall in" id="wsWall" hidden></div>
        <div class="ws-save" id="wsSave" hidden></div></div>
      <input class="ws-keys" id="wsKeys" autocapitalize="off" autocorrect="off" autocomplete="username" spellcheck="false" enterkeyhint="go" placeholder="${phone?"Tap a box on the page, then type":"Click the page and type"}"></div>`,
    onOpen:(el,close0)=>{
      el.classList.add("ws-sheet");
      const close=()=>{alive=false;if(shotUrl)URL.revokeObjectURL(shotUrl);close0();};
      const approve=()=>{if(o.aid)post(`/api/approvals/${o.aid}/approve`,{hash:o.hash}).catch(()=>{});};
      const finish=()=>{close();try{loadAccounts();}catch{}approve();if(o.after)o.after();try{refresh();}catch{}};
      el.querySelector(".navbtn.l").onclick=()=>{if(signin){ended=true;post("/api/sites/done",{site,save:false}).catch(()=>{});}close();};
      const img=el.querySelector("#wsShot"), scr=el.querySelector("#wsScreen"), msg=el.querySelector("#wsMsg"), kb=el.querySelector("#wsKeys"), box=el.querySelector("#wsSave");
      // keys go out in order; letters typed while one is on its way travel together (smooth, never out of order)
      let lastKey=0; const Q=[]; let sending=false;
      const pump=async()=>{if(sending||!Q.length)return;sending=true;
        let it=Q.shift(); while(it.text&&Q.length&&Q[0].text)it={text:it.text+Q.shift().text};
        try{await post("/api/browser/keys",it);}catch{} sending=false;pump();};
      const k=b=>{lastKey=Date.now();Q.push(b);pump();};
      const askSave=()=>{if(asked||!signin)return;asked=true;box.hidden=false;requestAnimationFrame(()=>box.classList.add("in"));
        box.innerHTML=`<b>Signed in to ${esc(nm)}?</b><span>Let ${esc(name())} remember this login.</span>
          <button class="ws-go" data-keep="ask">Save · Ask Before Using</button>
          <div class="ws-more"><button data-keep="auto">Use Automatically</button><span>·</span><button data-keep="no">Not Now</button></div>`;
        box.querySelectorAll("[data-keep]").forEach(b=>b.onclick=async()=>{const kk=b.dataset.keep;
          try{ended=true;const j=await post("/api/sites/done",{site,save:kk!=="no",learn:!o.aid,signed_in:true});
            if(kk==="auto"&&j.login)await withFace(f=>post(`/api/logins/${j.login.id}/auto`,{on:true,...f}));
            if(kk!=="no")toast(`${nm} saved`,true);finish();}
          catch(e){toast(e.message);}});
        };
      const r=el.querySelector(".navbtn.r"); if(r) r.onclick=askSave;
      // saved logins for this site: one tap and Yolkee types it in (Face ID), nothing to retype
      if(signin)api("/api/logins"+(o.url?"?url="+encodeURIComponent(o.url):"")).then(j=>{const saved=(j.logins||[]).filter(l=>!l.nopw&&(!site||l.site===site||site.endsWith("."+l.site)));if(!saved.length)return;
        const sv=el.querySelector("#wsSaved");sv.innerHTML=`<div class="ws-chips">${saved.slice(0,3).map(l=>`<button class="ws-chip" data-lid="${l.id}">${I('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>')}${esc(l.username)}</button>`).join("")}</div>`;
        sv.querySelectorAll("[data-lid]").forEach(b=>b.onclick=async()=>{b.disabled=true;
          try{const r2=await withFace(f=>post("/api/browser/signin_saved",{aid:o.aid||0,id:b.dataset.lid,...f}));
            if(r2.ok){ended=true;post("/api/sites/done",{site,save:false}).catch(()=>{});toast("Signed in",true);finish();}
            else toast(r2.message||"Finish on the page.");}catch(e){toast(e.message);}b.disabled=false;});}).catch(()=>{});
      // tap on the page = tap on the website
      img.onclick=async e=>{const rc=img.getBoundingClientRect();
        await post("/api/browser/tap",{x:(e.clientX-rc.left)/rc.width,y:(e.clientY-rc.top)/rc.height}).catch(err=>toast(err.message));
        try{const st=await api("/api/browser/state");if(st.input_focus){kb.type=st.password_focus?"password":"text";kb.autocomplete=st.password_focus?"current-password":"username";
          kb.placeholder=st.password_focus?"Password":"Type";if(phone)kb.focus();else scr.focus();}}catch{}};
      // typing goes straight into the page, letter by letter
      kb.addEventListener("beforeinput",e=>{e.preventDefault();
        if(e.inputType==="deleteContentBackward")return k({key:"Backspace"});
        if(e.inputType==="insertLineBreak")return k({key:"Enter"});
        const t=e.data||(e.dataTransfer&&e.dataTransfer.getData("text"))||"";if(t)k({text:t});});
      kb.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();k({key:"Enter"});}else if(e.key==="Tab"){e.preventDefault();k({key:"Tab"});}});
      scr.addEventListener("keydown",e=>{if(e.metaKey||e.ctrlKey)return;const sp=["Enter","Backspace","Tab","Escape","ArrowDown","ArrowUp"];
        if(sp.includes(e.key)){e.preventDefault();k({key:e.key});}else if(e.key.length===1){e.preventDefault();k({text:e.key});}});
      scr.addEventListener("paste",e=>{const t=e.clipboardData?.getData("text");if(t){e.preventDefault();k({text:t});}});
      scr.addEventListener("wheel",e=>{e.preventDefault();post("/api/browser/scroll",{dy:Math.round(e.deltaY*2)}).catch(()=>{});},{passive:false});
      let y0=null;scr.addEventListener("touchstart",e=>{y0=e.touches[0].clientY;},{passive:true});
      scr.addEventListener("touchend",e=>{if(y0==null)return;const dy=y0-e.changedTouches[0].clientY;y0=null;if(Math.abs(dy)>30)post("/api/browser/scroll",{dy:Math.round(dy*3)}).catch(()=>{});},{passive:true});
      (async()=>{
        try{if(o.url)await post("/api/sites/open",{url:o.url,phone});
          else{await post("/api/browser/view",{phone});if(signin){const st=await api("/api/browser/state");await post("/api/sites/arm",{url:st.url||"",site});}}}
        catch(e){msg.innerHTML=`<span>${esc(e.message)}</span>`;return;}
        let seq=0, seen=0, codeSince=0, usedCode="", wallShown=false;
        (async()=>{while(alive&&el.isConnected){   // is it signed in? only ask once you've stopped typing and the page moved on
          try{const st=await api("/api/browser/state");
            if(st.blocked&&!st.window&&!wallShown){wallShown=true;   // a bot wall (Cloudflare): this site needs a real window
              const w=el.querySelector("#wsWall");w.hidden=false;
              w.innerHTML=`<b>${esc(nm)} blocks the built-in browser</b><span>Open it in a small window instead.</span><button class="ws-go" id="wsWin">Use a Window</button>`;
              w.querySelector("#wsWin").onclick=async e=>{e.target.disabled=true;e.target.textContent="Opening…";
                try{await post("/api/browser/window-site",{});w.hidden=true;seq=0;}catch(err){toast(err.message);e.target.disabled=false;e.target.textContent="Use a Window";}};}
            if(st.code_field&&Date.now()-lastKey>4000){   // the page wants a code: it's probably just arrived in your mail or texts, fill it in
              if(!codeSince)codeSince=Date.now()/1000-120;
              const c=await api(`/api/browser/otp?since=${codeSince}`).catch(()=>({}));
              if(c.code&&c.code!==usedCode){usedCode=c.code;
                const pill=el.querySelector("#wsCode");pill.innerHTML=`${I('<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7l8.5 6 8.5-6"/>')}<span>Code <b>${esc(c.code)}</b> from ${esc(c.from)}</span>`;pill.hidden=false;
                post("/api/sites/code",{code:c.code,site}).catch(()=>{});setTimeout(()=>{pill.hidden=true;},6000);}}
            else if(!st.code_field)codeSince=0;
            const h=el.querySelector("#wsHost");if(h&&!o.label&&st.url)h.textContent=st.url.split("/")[2]||nm;
            if(st.signed_in&&Date.now()-lastKey>2500&&document.activeElement!==kb){if(++seen>=2)askSave();}else seen=0;}catch{}
          await new Promise(res=>setTimeout(res,1200));}})();
        while(alive&&el.isConnected){
          try{const rr=await fetch(`/api/browser/frame?after=${seq}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
            if(rr.status===200){seq=+(rr.headers.get("X-Seq")||seq+1);const u=URL.createObjectURL(await rr.blob());
              img.onload=()=>{if(shotUrl&&shotUrl!==u)URL.revokeObjectURL(shotUrl);shotUrl=u;};img.src=u;msg.hidden=true;}
            else if(rr.status!==204)await new Promise(res=>setTimeout(res,1000));}
          catch{await new Promise(res=>setTimeout(res,1000));}
          if(document.hidden)await new Promise(res=>setTimeout(res,1500));
        }
        if(signin&&!ended)post("/api/sites/done",{site,save:false}).catch(()=>{});   // closed another way: keep nothing
        else if(!signin)post("/api/browser/view",{phone:false}).catch(()=>{});})();
    }});
}
function siteName(site){const p=POPULAR.find(x=>x[1]===site);return p?p[0]:site;}
function brandOf(site){const p=String(site||"").toLowerCase().replace(/^https?:\/\//,"").split("/")[0].replace(/^www\./,"").split(".");   // cloud.ouraring.com → ouraring.com
  return p.length>=3&&p[p.length-1].length===2&&["co","com","org","ac","gov","net","edu"].includes(p[p.length-2])?p.slice(-3).join("."):p.slice(-2).join(".");}
function siteBadge(site,sz,label){const words=String(label||siteName(site)).replace(/\.[a-z.]+$/,"").replace(/[^A-Za-z0-9 ]/g,"").split(" ").filter(Boolean);
  const ini=(words.length>1?words[0][0]+words[1][0]:(words[0]||"?")[0]).toUpperCase();let h=0;for(const c of site)h=(h*31+c.charCodeAt(0))%360;
  return badgeHTML(sz,ini,`hsl(${h} 45% 45%)`,`/api/site-icon/${encodeURIComponent(site)}`);}
function loginSheet(l){
  if(!l) return;
  const draw=()=>`<div style="display:flex;flex-direction:column;align-items:center;gap:10px;padding:18px 0 6px">${siteBadge(l.site,64)}<b style="font-size:20px">${esc(siteName(l.site))}</b></div>
    <div class="section"><div class="list">
      <div class="row"><span class="txt"><b style="font-weight:400">Username</b></span><span class="val">${esc(l.username||"—")}</span></div>
      ${l.nopw?"":`<div class="row"><span class="txt"><b style="font-weight:400">Password</b></span><span class="val" style="letter-spacing:2px">••••••••</span></div>`}
    </div></div>
    ${l.nopw?"":`<div class="section"><h3>When ${esc(name())} needs it</h3><div class="list">
      <button class="row tap theme-row ${l.auto?"":"on"}" data-auto="0"><span class="txt"><b style="font-weight:400">Always ask before using this login</b></span><span class="ok">✓</span></button>
      <button class="row tap theme-row ${l.auto?"on":""}" data-auto="1"><span class="txt"><b style="font-weight:400">Use this login automatically</b><small>Only on ${esc(l.site)}</small></span><span class="ok">✓</span></button>
    </div></div>`}
    <div class="section"><div class="list">
      <button class="row tap" id="lgOpen"><span class="txt"><b style="color:var(--tint);font-weight:400">Open ${esc(siteName(l.site))}</b></span></button>
      <button class="row tap" id="lgLearn"><span class="txt"><b style="color:var(--tint);font-weight:400">Update What ${esc(name())} Knows</b></span></button>
      <button class="row tap" id="lgDel"><span class="txt"><b style="color:var(--red);font-weight:400">Remove Login</b></span></button>
    </div></div>`;
  const bind=sh=>{
    sh.querySelectorAll("[data-auto]").forEach(b=>b.onclick=async()=>{const on=b.dataset.auto==="1";if(on===!!l.auto)return;
      try{await withFace(f=>post(`/api/logins/${l.id}/auto`,{on,...f}));l.auto=on;sh.querySelector(".sheet-body").innerHTML=draw();bind(sh);loadAccounts();}catch(e){toast(e.message);}});
    sh.querySelector("#lgOpen").onclick=()=>{if(IS_PHONE){window.open("https://"+(l.host||l.site),"_blank","noopener");return;}
      [...document.querySelectorAll(".scrim")].forEach(x=>x.click());S.macSeg="browser";   // opens in Mac → Browser
      post("/api/browser/tabs",{op:"new",url:"https://"+(l.host||l.site)}).catch(e=>toast(e.message)).finally(()=>{nav("#/mac");});};
    sh.querySelector("#lgLearn").onclick=async()=>{try{await post(`/api/sites/${l.id}/refresh`,{});toast(`${name()} is looking through ${l.site}…`,true);}catch(e){toast(e.message);}};
    sh.querySelector("#lgDel").onclick=()=>actionSheet({message:`Remove the ${l.site} login from your Keychain?`,actions:[{label:"Remove",style:"destructive",fn:async()=>{await del("/api/logins/"+l.id);sh.querySelector(".navbtn.l").click();loadAccounts();}},{label:"Cancel",style:"cancel"}]});};
  sheet({title:"",left:"Done",body:draw(),onOpen:bind});
}
function addSiteSheet(preset){
  sheet({title:preset?siteName(preset):"Add a Website",right:"Continue",body:`${preset?`<div style="display:flex;justify-content:center;padding:16px 0 4px">${siteBadge(preset,64)}</div>`:""}<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="sU" type="url" inputmode="url" placeholder="Website, e.g. starbucks.com" autocapitalize="off" autocorrect="off" spellcheck="false" value="${esc(preset||"")}" ${preset?'hidden':""}>${preset?"":'<div style="border-top:.5px solid var(--sep)"></div>'}
      <input class="inp" id="sUser" autocomplete="username" autocapitalize="off" spellcheck="false" placeholder="Email or username (optional)"><div style="border-top:.5px solid var(--sep)"></div>
      <input class="inp" id="sPass" type="password" autocomplete="current-password" placeholder="Password (optional)"></div>
      <p class="foot" id="sMsg"></p>
      <div id="sCodeBox"></div></div>`,
    onOpen:sh=>{const u=sh.querySelector("#sU");setTimeout(()=>(preset?sh.querySelector("#sUser"):u).focus(),150);u.onkeydown=e=>{if(e.key==="Enter")sh.querySelector(".navbtn.r")?.click();};},
    onRight:async sh=>{const v=sh.querySelector("#sU").value.trim(), user=sh.querySelector("#sUser").value.trim(), pw=sh.querySelector("#sPass"), msg=sh.querySelector("#sMsg");
      if(!v){toast("Add the website.");return false;}
      const onPage=async(m)=>{try{const r=await post("/api/sites/open",{url:v});S.siteAdd={site:r.site};}catch(e){toast(e.message);}
        if(m)toast(m);webSheet({site:(S.siteAdd||{}).site||v,label:siteName(v),mode:"signin"});};
      if(!pw.value){msg.textContent="Opening on your Mac…";await onPage();return;}
      msg.textContent="Signing in on your Mac…";
      try{const j=await withFace(f=>post("/api/sites/signin",{url:v,username:user,password:pw.value,...f}));pw.value="";
        if(j.ok){toast(`Signed in to ${j.site}. ${name()} is getting to know your account.`,true);loadAccounts();return;}
        if(j.need_code){msg.textContent=j.message;const box=sh.querySelector("#sCodeBox");
          box.innerHTML=`<div class="list" style="padding:0 16px;margin-top:10px"><input class="inp" id="sCode" inputmode="numeric" autocomplete="one-time-code" maxlength="10" placeholder="Code" style="letter-spacing:6px;text-align:center;font-size:22px"></div>`;
          const c=box.querySelector("#sCode");c.focus();
          c.oninput=async()=>{if(c.value.replace(/\D/g,"").length<6)return;try{const r=await post("/api/sites/code",{code:c.value,site:j.site});
            if(r.ok){toast("Signed in",true);loadAccounts();sh.querySelector(".navbtn.l")?.click();}else msg.textContent=r.message;}catch(e){msg.textContent=e.message;}};
          return false;}
        if(j.need_human){await onPage(j.message);return;}
        msg.textContent=j.message||"That didn't work. Check the password, or leave it empty and sign in on the page.";return false;}
      catch(e){msg.textContent=e.message;return false;}}});
}
function googleSheet(d){
  const A=d.accounts||[], tick=v=>v?'<span class="ok">✓</span>':"—";
  const need=[!d.mail_on&&"Mail",!d.calendar_on&&"Calendar"].filter(Boolean);
  sheet({title:"Google",left:"Done",body:`${A.map(a=>`<div class="section" style="margin-top:12px"><h3>${esc(a.email)}</h3><div class="list">
        <div class="row"><span class="txt"><b>Gmail</b></span><span class="val">${tick(a.mail)}</span></div>
        <div class="row"><span class="txt"><b>Calendar</b></span><span class="val">${tick(a.calendar)}</span></div>
        <div class="row"><span class="txt"><b>Drive</b></span><span class="val">${tick(a.drive)}</span></div></div></div>`).join("")}
      ${need.length?`<div class="section"><div class="list"><button class="row tap" id="gAllow"><span class="txt"><b style="color:var(--tint)">Allow ${need.join(" and ")}</b></span>${CHEV}</button></div></div>`:""}
      <div style="padding:${A.length?"4px":"18px"} 16px 8px"><button class="btn-wide" id="gAdd">${A.length?"Add Another Account":"Connect Google"}</button></div>
      <p class="foot" id="gMsg"></p>`,
    onOpen:(el)=>{{const ga=el.querySelector("#gAllow");if(ga)ga.onclick=()=>allowAllSheet();}el.querySelector("#gAdd").onclick=async()=>{try{const r=await post("/api/accounts/google",{});el.querySelector("#gMsg").textContent=r.message;
        let n=0;const t=setInterval(async()=>{n++;if(n>12||tab()!=="accounts"){clearInterval(t);return;}
          await loadAccounts(true);if(document.querySelector("#gOpen .ok")){clearInterval(t);if(el.isConnected)el.querySelector("#gMsg").textContent="Connected.";}},10000);}catch(e){toast(e.message);}};}});
}
/* ---------- About you: one USER.md you can share with any assistant ---------- */
/* ---------- Friends: your Yolkee and theirs plan things over iMessage ---------- */
// ---- Friends: your Yolkee and your friends' Yolkees, over signed iMessage texts (no server of ours in between)
const FR_I='<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><circle cx="17" cy="9.5" r="2.8"/><path d="M15.5 14.2A5 5 0 0 1 21.5 19"/>';
const POST_K={offer:["Giving away","#34c759",'<rect x="4" y="11" width="16" height="9" rx="1.5"/><path d="M3 7.5h18V11H3zM12 7.5V20M12 7.5c-1.4-2.8-5-3.2-5-1s3.2 1 5 1c1.8 0 5 1.2 5-1s-3.6-1.8-5 1"/>'],
  sell:["Selling","#ff9f0a",'<path d="M3 12l9-9h8v8l-9 9z"/><circle cx="15.5" cy="8.5" r="1.3"/>'],
  want:["Looking for","#0a84ff",'<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>'],
  plan:["Plans","#af52de",'<rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>'],
  note:["Sharing","#5ac8fa",'<path d="M4 5h16v11H8l-4 4z"/>']};
const MEET_I='<rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4M9 15l2 2 4-4"/>', POST_I='<path d="M12 19V5M5.5 11.5L12 5l6.5 6.5"/>';
const frColor=n=>["#ff9f0a","#34c759","#0a84ff","#af52de","#ff2d55","#5ac8fa","#ff6b3d"][[...String(n||"")].reduce((t,c)=>t+c.charCodeAt(0),0)%7];
const frAv=(n,sz=56)=>`<span class="fr-av" style="width:${sz}px;height:${sz}px;background:${frColor(n)};font-size:${Math.round(sz*.42)}px">${esc(((n||"?").trim()[0]||"?").toUpperCase())}</span>`;
const frAgo=ts=>{const x=Date.now()/1000-ts;return x<3600?`${Math.max(1,Math.round(x/60))}m`:x<86400?`${Math.round(x/3600)}h`:`${Math.round(x/86400)}d`;};
let FRD=null;
/* ---------- People: the people in your life, from your texts (personal only). What's going on with them, birthdays,
   gift ideas, and a gentle nudge to reach out. "Text" makes a draft in your voice; nothing is sent without you. ---------- */
let PPL=null;
const pAv=(p,sz=36)=>p.contact?frAv(p.name,sz).replace(/<\/span>$/,`<img src="/api/people/photo/${encodeURIComponent(p.contact)}" alt="" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border-radius:50%" onerror="this.remove()"></span>`).replace('class="fr-av" style="','class="fr-av" style="position:relative;overflow:hidden;'):frAv(p.name,sz);
const REL_L={partner:"Partner",family:"Family",friend:"Friend",other:""};
function pplText(p){askChat(`Draft a short, warm text to ${p.name} (${p.handle}) in my own voice${p.reach_out?`: ${p.reach_out}`:""}. Keep it natural, the way I'd write it. Show me the draft and send nothing until I say so.`,`Text ${p.name}`);
  post("/api/people/"+encodeURIComponent(p.key),{done:true}).catch(()=>{});}
const BD_REMIND={"-1":"Off",0:"On the Day",1:"1 Day Before",3:"3 Days Before",7:"1 Week Before",14:"2 Weeks Before"};
const bdayDate=b=>new Date(`2000-${b}T12:00`).toLocaleDateString("en-US",{month:"long",day:"numeric"});
function pplBdayText(p){if(!p)return;   // they matter: a happy-birthday text in your voice, sent only when you say so
  askChat(`Draft a short, warm happy-birthday text to ${p.name} (${p.handle}) in my own voice${p.bday_in?` for their birthday on ${bdayDate(p.birthday)}`:""}. Keep it natural, the way I'd write it. Show me the draft and send nothing until I say so.`,`Happy Birthday, ${p.name.split(" ")[0]}`);}
function pplGift(p){shopGuide(`a gift for ${p.name}${(p.likes||[]).length?` (likes ${p.likes.slice(0,3).join(", ")})`:""}`);}
/* your people: partner, children, parents… with what helps Yolkee book and plan for them; their private details
   (passport, date of birth…) go to the Keychain under their name, like yours, and the AI only sees they're saved */
const CI_PRIV=["Date of birth","Passport number","Passport expiry","Driver's license number","Known Traveler Number","Frequent flyer number"];
const CI_READ=["Name on passport","Nationality","ID number","ID expiry","Name on ID","Driver's license expiry","Driver's license state","Name on driver's license"];   // what a scan can add, in order
/* private details (yours or one of your people's): saved ones show only their last two characters; a tap shows
   the whole thing (Face ID first where it's on), with Copy, and it hides again after 30 seconds. Not saved: Add. */
function privHTML(list){const by=Object.fromEntries((list||[]).map(x=>[x.what,x]));
  const kinds=[...new Set([...CI_PRIV,...CI_READ,...(list||[]).map(x=>x.what)])].filter(k=>by[k]||CI_PRIV.includes(k));
  return `<div class="list ci-priv">${scanRow("data-pscan")}
    ${kinds.map(k=>by[k]?`<div class="row pv-row" data-pvkey="${esc(by[k].key)}"><button type="button" class="txt pv-show" data-pvshow><b style="font-weight:400">${esc(k)}</b><small class="pv-val">${esc(by[k].hint)}</small></button>
        <button type="button" class="pill-btn pv-copy" hidden>Copy</button><button type="button" class="vc-try pv-more" data-pvmore aria-label="More">${I('<circle cx="5" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="19" cy="12" r="1.6" fill="currentColor"/>')}</button></div>`
      :`<button type="button" class="row tap" data-pvadd="${esc(k)}"><span class="txt"><b style="font-weight:400">${esc(k)}</b></span><span class="val" style="color:var(--tint)">Add</span></button>`).join("")}</div>`;}
function privBind(el,who,after){   // who: "" for you, or the person's name
  const label=k=>who?`${who} · ${k}`:k;
  const hide=row=>{row.dataset.shown="";row.querySelector(".pv-val").textContent=row.dataset.hint;row.querySelector(".pv-copy").hidden=true;};
  el.querySelectorAll("[data-pvshow]").forEach(b=>b.onclick=async()=>{const row=b.closest("[data-pvkey]"),val=row.querySelector(".pv-val");
    if(row.dataset.shown)return hide(row);
    try{const j=await post(`/api/vault/${row.dataset.pvkey}/reveal`,{});row.dataset.hint=row.dataset.hint||val.textContent;row.dataset.shown="1";
      row._v=j.value;val.textContent=j.value;row.querySelector(".pv-copy").hidden=false;
      clearTimeout(row._t);row._t=setTimeout(()=>{if(row.isConnected&&row.dataset.shown)hide(row);},60000);}
    catch(e){toast(e.message);}});
  el.querySelectorAll(".pv-copy").forEach(b=>b.onclick=async e=>{e.stopPropagation();const row=b.closest("[data-pvkey]");
    if(row._v&&await copyText(row._v))toast("Copied",true);});
  el.querySelectorAll("[data-pvmore]").forEach(b=>b.onclick=()=>{const row=b.closest("[data-pvkey]"),k=row.querySelector("b").textContent;
    actionSheet({title:k,actions:[{label:"Change",fn:()=>privEdit(k,label(k),after)},
      {label:"Remove",style:"destructive",fn:async()=>{await del("/api/vault/"+row.dataset.pvkey);row.remove();toast("Removed",true);after?.();}},{label:"Cancel",style:"cancel"}]});});
  el.querySelectorAll("[data-pvadd]").forEach(b=>b.onclick=()=>privEdit(b.dataset.pvadd,label(b.dataset.pvadd),after));}
function privEdit(what,lab,after){sheet({title:what,right:"Save",body:`<div class="me-box"><div class="me-sec">${esc(what)}</div>
    <input class="me-in" id="pvV" ${/date|expiry/i.test(what)?'type="date"':'autocomplete="off"'}></div>`,
  onOpen:e2=>setTimeout(()=>e2.querySelector("#pvV").focus(),150),
  onRight:async e2=>{const v=e2.querySelector("#pvV").value.trim();if(!v)return false;await post("/api/vault",{label:lab,value:v});toast("Saved to your Keychain",true);after?.();}});}
function youSheet(Y,CI){sheet({title:Y?.name||"You",left:"Done",body:`<div class="me-box"><div class="me-sec">Your private details</div>${privHTML(Y?.private)}</div>`,
  onOpen:(el,close)=>{privBind(el,"",()=>{close();loadFriends();});el.querySelector("[data-pscan]").onclick=()=>{close();idScan(CI,"me");};}});}
const PASS_I='<rect x="5" y="3" width="14" height="18" rx="2.2"/><circle cx="12" cy="10" r="3.2"/><path d="M8.5 16.5h7"/>';
const scanRow=attr=>`<button type="button" class="row tap ci-scan" ${attr}><span class="g-ic" style="background:#5e5ce6">${I(PASS_I)}</span><span class="txt"><b style="color:var(--tint)">Scan an ID</b></span></button>`;
/* an ID: one photo; the Mac reads it by code (a passport's or ID card's lines, every detail checked by its check
   digit, or a driver's license's barcode), guesses whose it is, and one tap saves it to the Keychain under that
   person. Nothing to type, and no AI sees it. */
function idScan(CI,forId){const inp=document.createElement("input");inp.type="file";inp.accept="image/*";
  inp.onchange=async()=>{const f=inp.files?.[0];if(!f)return;toast("Reading the ID…",true);
    const fd=new FormData();fd.append("file",f,f.name||"id.jpg");
    let j;try{const r=await fetch("/api/passport/read",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1"},body:fd});j=await r.json();if(!r.ok)throw new Error(j.error||"Couldn't read it");}
    catch(e){toast(e.message);return;}
    idConfirm(j.passport,forId==="me"?{kind:"me"}:forId?{kind:"person",id:forId}:j.whose,CI);};
  inp.click();}
function idConfirm(p,whose,CI){const doc=p.doc||"Passport";const ppl=CI?.people||[];let to=whose.kind==="me"?"me":whose.kind==="person"?whose.id:"new",rel="";
  const R=(CI?.relations||["Partner","Spouse","Child","Mom","Dad","Parent","Sibling","Friend","Other"]);
  const kv=(k,v)=>v?`<div class="row"><span class="txt"><small>${esc(k)}</small><b style="font-weight:500">${esc(v)}</b></span></div>`:"";
  const fmt=d=>d?new Date(d+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"}):"";
  sheet({title:doc,right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list">
      ${kv("Name",p.name)}${kv(doc==="ID card"?"ID number":doc+" number",p.number)}${kv("Nationality",p.nationality)}${kv("State",p.state)}${kv("Date of birth",fmt(p.birth))}${kv("Expires",fmt(p.expiry))}</div>
      ${p.complete?"":`<p class="foot">Some details didn't read clearly. What's shown is what checked out.</p>`}</div>
    <div class="section"><h3>Whose</h3><div class="ci-rel" style="margin:0 16px">
      <button type="button" class="chip ${to==="me"?"on":""}" data-to="me">You</button>
      ${ppl.map(x=>`<button type="button" class="chip ${to===x.id?"on":""}" data-to="${esc(x.id)}">${esc(x.name.split(" ")[0])}</button>`).join("")}
      <button type="button" class="chip ${to==="new"?"on":""}" data-to="new">Someone New</button></div>
      <div id="ppRel" ${to==="new"?"":"hidden"}><div class="ci-rel" style="margin:10px 16px 0">${R.map(r=>`<button type="button" class="chip" data-prel="${esc(r)}">${esc(r)}</button>`).join("")}</div></div></div>`,
    onOpen:el=>{el.querySelectorAll("[data-to]").forEach(b=>b.onclick=()=>{to=b.dataset.to;el.querySelectorAll("[data-to]").forEach(x=>x.classList.toggle("on",x===b));el.querySelector("#ppRel").hidden=to!=="new";});
      el.querySelectorAll("[data-prel]").forEach(b=>b.onclick=()=>{rel=b.dataset.prel;el.querySelectorAll("[data-prel]").forEach(x=>x.classList.toggle("on",x===b));});},
    onRight:async()=>{const j=await post("/api/passport/save",{passport:p,to,relation:rel});
      toast(`Saved to your Keychain${j.who&&j.who!=="you"?` for ${j.who}`:""}`,true);if(tab()==="friends")loadFriends();}});}
function circleSheet(c,rels,CI){const o=c||{},R=rels||["Partner","Spouse","Child","Mom","Dad","Parent","Sibling","Friend","Other"];let rel=o.relation||"";
  const has=new Set(o.private||[]);
  sheet({title:c?o.name:"Add Someone",right:c?"Save":"Add",body:`<div class="me-box">
      ${c?"":`<div class="list ci-scan-add">${scanRow('id="ciScan"')}</div>`}
      <div class="me-sec">Name</div><input class="me-in" id="ciN" value="${esc(o.name||"")}" placeholder="Their name" autocomplete="off">
      <div class="me-sec">They're your</div><div class="ci-rel">${R.map(r=>`<button type="button" class="chip ${r===rel?"on":""}" data-rel="${esc(r)}">${esc(r)}</button>`).join("")}</div>
      ${c?`<div class="me-sec">Private details</div>${privHTML(o.private)}`:""}
      <div class="me-sec">Birthday</div><input class="me-in" id="ciB" type="date" value="${esc(/^\d{4}-/.test(o.birthday||"")?o.birthday:"")}">
      <div class="me-sec">Phone</div><input class="me-in" id="ciP" type="tel" value="${esc(o.phone||"")}" autocomplete="off">
      <div class="me-sec">Email</div><input class="me-in" id="ciE" type="email" value="${esc(o.email||"")}" autocomplete="off">
      <div class="me-sec">About them</div><textarea class="me-in" id="ciA" style="min-height:84px;font-family:var(--font)" placeholder="Allergic to shellfish. Aisle seat. Shoe size 8.">${esc(o.about||"")}</textarea>
      ${c?`<button type="button" class="row tap ci-del" id="ciDel"><span class="txt"><b style="color:var(--red)">Remove ${esc(o.name)}</b></span></button>`:""}</div>`,
    onOpen:(el,close)=>{el.querySelectorAll("[data-rel]").forEach(b=>b.onclick=()=>{rel=rel===b.dataset.rel?"":b.dataset.rel;el.querySelectorAll("[data-rel]").forEach(x=>x.classList.toggle("on",x.dataset.rel===rel));});
      if(!c){el.querySelector("#ciScan").onclick=()=>{close();idScan(CI);};setTimeout(()=>el.querySelector("#ciN").focus(),150);}
      if(c){privBind(el,o.name,()=>{close();loadFriends();});el.querySelector("[data-pscan]").onclick=()=>{close();idScan({people:[o]},o.id);};}
      const dl=el.querySelector("#ciDel");if(dl)dl.onclick=()=>actionSheet({message:`Remove ${o.name}? Their private details are deleted too.`,actions:[
        {label:"Remove",style:"destructive",fn:async()=>{await del("/api/circle/"+o.id);close();loadFriends();}},{label:"Cancel",style:"cancel"}]});},
    onRight:async el=>{const v=k=>el.querySelector(k).value.trim();
      const b={name:v("#ciN"),relation:rel,birthday:v("#ciB"),phone:v("#ciP"),email:v("#ciE"),about:el.querySelector("#ciA").value.trim()};
      if(!b.name){toast("Add their name");return false;}
      await post(c?"/api/circle/"+o.id:"/api/circle",b);toast(c?"Saved":`${b.name} added`,true);loadFriends();}});}
async function loadFriends(){   // your people, right away: everyone you text, newest first (Messages + Contacts, no AI)
  const el=$("#v-friends"); if(!el)return;
  let d,P,CI; try{[d,P,CI]=await Promise.all([api("/api/friends").catch(()=>({on:false})),api("/api/people"),api("/api/circle").catch(()=>({people:[]}))]);}
  catch(e){el.innerHTML=`<div class="large">People</div>${failHTML(e)}`;failBind(el,()=>loadFriends());return;}
  if(tab()!=="friends")return; P={people:[],book:[],...P}; FRD=d; PPL=P;
  const L=P.people, B=P.book, all=loadFriends.all, W=P.remind??7, closeK=new Set(L.map(p=>p.key));
  const U=[...L,...B.filter(p=>!closeK.has(p.key))].sort((x,y)=>String(x.name).localeCompare(String(y.name),undefined,{sensitivity:"base"})), shownB=U;   // everyone, in one list
  const bd=p=>p.bday_in==null||p.bday_in>Math.max(W,0)?"":p.bday_in===0?"🎂 Today":p.bday_in===1?"🎂 Tomorrow":`🎂 In ${p.bday_in} days`;
  const hasBd=[...L,...B].some(p=>p.birthday), soon=W<0?[]:[...L,...B].filter(p=>p.bday_in!=null&&p.bday_in<=W).sort((a,b)=>a.bday_in-b.bday_in);
  const sub=p=>bd(p)||REL_L[p.relation]||(closeK.has(p.key)?"Close to you":"");
  const row=p=>`<div class="row pp-row"><button class="txt pp-open" data-pp="${esc(p.key)}">${pplAv(p,40)}<span><b>${esc(p.name)}${closeK.has(p.key)?'<i class="pp-heart" aria-label="Close to you">♥</i>':""}</b>${sub(p)?`<small>${esc(sub(p))}</small>`:""}</span></button>
    ${pplMeter(p)}${p.handle&&!p.yolkee?`<button class="pill-btn pp-invb" data-pinv="${esc(p.key)}">Invite</button>`:""}${iconBtn(`data-ptext="${esc(p.key)}"`,"Text",'<path d="M4 5h16v11H8l-4 4z"/>')}</div>`;
  el.innerHTML=`<div class="large">People</div>
    ${P.error==="messages"&&!L.length?`<div class="section"><div class="list"><button class="row tap" id="pplPerm"><span class="g-ic" style="background:#34c759">${I('<path d="M4 5h16v11H8l-4 4z"/>')}</span><span class="txt"><b>Allow Messages</b><small>So your people show up here</small></span>${CHEV}</button></div></div>`:""}
    ${P.contacts===false?`<div class="section"><div class="list"><button class="row tap" id="pplCt"><span class="g-ic" style="background:#8e8e93">${I('<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>')}</span><span class="txt"><b>Use Contacts</b><small>Names, photos and birthdays</small></span>${CHEV}</button></div></div>`:""}
    ${soon.length?`<div class="section" id="pplBd"><div class="list"><button class="row tap" id="pplBdOpen"><span class="pp-avw"><span class="fr-av pp-inv pp-bd">🎂</span></span><span class="txt"><b>Birthdays</b></span><span class="val">${soon.length}</span><span class="g-fold ${S.pplBdOpen?"on":""}">${CHEV}</span></button>
      ${!S.pplBdOpen?"":soon.map(p=>`<div class="row pp-row"><button class="txt pp-open" data-pb="${esc(p.key)}">${pplAv(p,40)}<span><b>${esc(p.name)}</b><small>${esc(bd(p))} · ${esc(bdayDate(p.birthday))}</small></span></button>
        <button class="pill-btn" data-pbtext="${esc(p.key)}">Text</button></div>`).join("")}</div></div>`:""}
    <div class="section" id="pplCircle">${secH("Important People")}<div class="list">
      <button class="row tap" id="ciYou">${pplAv({name:CI.you?.name||"You"},40)}<span class="txt"><b>You</b><small>${esc(CI.you?.private?.length?`${CI.you.private.length} private detail${CI.you.private.length>1?"s":""} saved`:"Your IDs and more")}</small></span>${CHEV}</button>
      ${(CI.people||[]).map((c,i)=>`<button class="row tap" data-ci="${i}">${pplAv({name:c.name},40)}<span class="txt"><b>${esc(c.name)}</b>
        <small>${esc([c.relation,c.private?.length?`${c.private.length} private detail${c.private.length>1?"s":""} saved`:""].filter(Boolean).join(" · "))}</small></span>${CHEV}</button>`).join("")}
      <button class="row tap" id="ciAdd"><span class="g-ic" style="background:var(--tint)">${I('<path d="M12 5v14M5 12h14"/>')}</span><span class="txt"><b style="color:var(--tint)">Add Someone</b></span></button></div></div>
    <div class="section">${secH("Groups")}<div class="list">
      ${(P.groups||[]).map(g=>`<button class="row tap gp-row" data-gp="${esc(g.id)}">${gpAv(g)}<span class="txt"><b>${esc(g.name)}</b><small>${esc(g.members.map(m=>m.name.split(" ")[0]).join(", "))}</small></span>${CHEV}</button>`).join("")}
      <button class="row tap gp-row" id="pplGroup"><span class="g-ic" style="background:#34c759">${I('<circle cx="9" cy="9" r="3.2"/><circle cx="16.5" cy="10" r="2.6"/><path d="M3.5 19c.8-3 3-4.6 5.5-4.6s4.7 1.6 5.5 4.6M14.5 14.6c2.6-.3 4.9 1.2 5.6 4.4"/>')}</span><span class="txt"><b style="color:var(--tint)">New Group</b></span></button>
      <div id="gpInline" class="gp-inline" hidden></div>
    </div></div>
    <div class="section"><div class="list">
      <button class="row tap" id="pplInvite"><span class="pp-avw"><span class="fr-av pp-inv">${I('<circle cx="10" cy="8.5" r="3.6"/><path d="M3.5 20a6.5 6.5 0 0 1 13 0M19 8v6M16 11h6"/>')}</span></span><span class="txt"><b style="color:var(--tint)">Invite a Friend</b></span></button>

    </div></div>
    ${U.length?`<div class="section"><div class="list"><button class="row tap pp-row" id="pplBook"><span class="pp-avw"><span class="fr-av pp-inv pp-book">${I('<rect x="5" y="3" width="14" height="18" rx="2.5"/><circle cx="12" cy="10" r="2.6"/><path d="M8 16.5c.8-1.8 2.2-2.7 4-2.7s3.2.9 4 2.7"/>')}</span></span><span class="txt"><b>People You Know</b></span><span class="val">${U.length}</span><span class="g-fold ${S.pplBookOpen?"on":""}">${CHEV}</span></button>
      ${S.pplBookOpen?shownB.map((p,i)=>{const ch=(p.name[0]||"#").toUpperCase(),prev=i?(shownB[i-1].name[0]||"#").toUpperCase():"";
        const r=row(p),x=!all&&i>=60?r.replace('class="row pp-row"','class="row pp-row aa-extra"'):r;return (ch!==prev?`<div class="pp-letter${!all&&i>=60?" aa-extra":""}">${esc(/[A-Z]/.test(ch)?ch:"#")}</div>`:"")+x;}).join("")+(!all&&U.length>60?`<button class="row tap" id="pplAll"><span class="txt"><b style="color:var(--tint);font-weight:500">Show all ${U.length}</b></span></button>`:""):""}</div></div>`:""}
    <div id="ykFriends"></div><div style="height:24px"></div>`;
  if(d&&d.on&&(d.friends||[]).length)ykFriends($("#ykFriends"),d);   // friends on Yolkee: plans and posts, only when you have some
  const byK=k=>L.find(p=>p.key===k)||B.find(p=>p.key===k);
  el.querySelectorAll("[data-pp]").forEach(b=>b.onclick=()=>personSheet(byK(b.dataset.pp)));
  el.querySelectorAll("[data-ptext]").forEach(b=>b.onclick=()=>pplText(byK(b.dataset.ptext)));
  el.querySelectorAll("[data-pinv]").forEach(b=>b.onclick=()=>inviteSheet(byK(b.dataset.pinv)));   // the invite text, yours to change; goes only when you tap Send
  el.querySelectorAll("[data-pb]").forEach(b=>b.onclick=()=>personSheet(byK(b.dataset.pb)));
  el.querySelectorAll("[data-pbtext]").forEach(b=>b.onclick=()=>pplBdayText(byK(b.dataset.pbtext)));
  const rm=$("#pplRemind");if(rm)rm.onclick=()=>actionSheet({title:"Remind me of birthdays",actions:[...Object.entries(BD_REMIND).map(([k,l])=>({label:l,fn:async()=>{
      try{await post("/api/people/remind",{days:+k});loadFriends();}catch(e){toast(e.message);}}})),{label:"Cancel",style:"cancel"}]});
  $("#pplInvite").onclick=inviteAny;
  const bo=$("#pplBdOpen");if(bo)bo.onclick=()=>{S.pplBdOpen=!S.pplBdOpen;loadFriends();};   // birthdays coming up: folded until you tap
  const cl=$("#pplClose");if(cl)cl.onclick=()=>{S.pplCloseOpen=!S.pplCloseOpen;loadFriends();};   // the people you text most: folded too
  const bk=$("#pplBook");if(bk)bk.onclick=()=>{S.pplBookOpen=!S.pplBookOpen;loadFriends();};   // everyone else in your Contacts: folded until you want them
  el.querySelectorAll("[data-ci]").forEach(b=>b.onclick=()=>circleSheet(CI.people[+b.dataset.ci],CI.relations));
  {const a=$("#ciAdd");if(a)a.onclick=()=>circleSheet(null,CI.relations,CI);}
  {const yb=$("#ciYou");if(yb)yb.onclick=()=>youSheet(CI.you,CI);}
  {const gb=$("#pplGroup"),box=$("#gpInline");if(gb&&box)gb.onclick=()=>{const open=box.hidden;box.hidden=!open;gb.classList.toggle("on",open);
    if(open){const done=j=>{box.hidden=true;gb.classList.remove("on");if(j){toast(`✓ ${j.name} is ready`,true);nav("#/group/"+j.id);}};done.inline=true;
      groupForm(box,[...L,...B],null,done);setTimeout(()=>box.querySelector("#gpName")?.focus(),60);}};}   // the form opens right below the row
  el.querySelectorAll("[data-gp]").forEach(b=>b.onclick=()=>nav("#/group/"+b.dataset.gp));   // a group is a chat
  const al=$("#pplAll");if(al)al.onclick=()=>{loadFriends.all=true;loadFriends();};
  const pm=$("#pplPerm");if(pm)pm.onclick=()=>allowAllSheet();   // the permission itself, not a page about it
  const ct=$("#pplCt");if(ct)ct.onclick=async()=>{ct.disabled=true;ct.querySelector("b").textContent="Allow on your Mac…";
    try{await post("/api/people/contacts",{});toast("Contacts on",true);}catch(e){toast(e.message);}loadFriends();};
}
// the Mac's basic voices sound robotic; the free Premium ones sound like people. Download happens on the Mac
function betterVoices(){
  sheet({title:"Better Voices",left:"Done",body:`<div class="bv"><button class="btn-wide" id="bvNat">Add Natural Voices</button>
    <p class="foot" style="text-align:center">Free and private: a small voice model that runs on your Mac (about 120 MB). Sounds like a person, for answers read aloud and your morning show.</p>
    <p style="margin-top:22px"><b>Or</b> Apple's Premium voices: <button class="linkbtn" id="bvApple">open Voice Settings on the Mac</button>, then:</p>
    <ol><li>Click the <b>ⓘ</b> next to <b>System Voice</b></li><li>Open <b>English</b>, download <b>Ava (Premium)</b> and <b>Evan (Premium)</b></li><li>For Chinese, open <b>Chinese</b> and download <b>Lili (Premium)</b></li></ol></div>`,
    onOpen:(el,close)=>{el.querySelector("#bvNat").onclick=()=>{close();runAction("install_natural","","natvoice");};
      el.querySelector("#bvApple").onclick=()=>{post("/api/voice/settings",{open_mac_voices:true}).then(()=>toast(IS_PHONE?"Opened on your Mac":"Opened",true)).catch(e=>toast(e.message));};}});}
