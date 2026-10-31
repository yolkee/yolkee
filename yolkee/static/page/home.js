/* ---- Right Now: up to three things to ask, from what's going on (made on the Mac, no AI): nobody has to know what to ask ---- */
var FY=(()=>{try{return JSON.parse(localStorage.getItem("yolkee.fy")||"null");}catch{return null;}})();
const FY_I={reply:'<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 6 6v4"/>',prep:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18"/>',
  bill:'<rect x="2.5" y="5" width="19" height="14" rx="2"/><path d="M2.5 10h19"/>',charge:'<path d="M12 3l9 16H3z"/><path d="M12 10v4M12 17h.01"/>',
  package:'<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',trip:'<path d="M2.5 13.5l19-7-5.5 13-3.5-5.5z"/>',
  start:'<path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>',
  know:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'};
function knowOn(){try{const d=new Date(),t=`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;   // kept like FY, so the row is there on the first paint instead of pushing Home down
  return localStorage.getItem("yolkee.fyKnow")==="1"&&localStorage.getItem("yolkee.knowLater")!==t;}catch{return false;}}
var FY_KNOW=knowOn();
const FY_KNOW_ITEM={id:"know",kind:"know",label:"Let Me Get to Know You",why:""};
function forYouHTML(){const onHome=new Set(goMail().map(m=>"reply:"+m.id));   // already in Going On: not twice
  const it=[...(FY||[]).filter(x=>!onHome.has(x.id)),...(FY_KNOW?[FY_KNOW_ITEM]:[])].slice(0,3);if(!it.length)return "";
  return `<div class="section fy-sec">${secH("Right Now")}<div class="list">${it.map(x=>`<div class="row tap fy" data-fy="${esc(x.id)}" data-k="${esc(x.kind||"")}"><span class="fy-i">${I(FY_I[x.kind]||FY_I.start)}</span><span class="txt"><b>${esc(x.label)}</b>${x.why?`<small>${esc(x.why)}</small>`:""}</span><button class="fy-x" data-fyx="${esc(x.id)}" aria-label="Not now">${I('<path d="M6 6l12 12M18 6L6 18"/>')}</button></div>`).join("")}</div></div>`;}
function bindForYou(){const box=$("#forYou");if(!box)return;const h=forYouHTML();if(box.dataset.h===h&&box.childElementCount)return;box.innerHTML=h;box.dataset.h=h;   // the same list: leave it be
  box.querySelectorAll("[data-fy]").forEach(r=>r.onclick=e=>{if(e.target.closest("[data-fyx]"))return;
    if(r.dataset.fy==="know"){store.set("yolkee.knowLater",ymd(new Date()));FY_KNOW=false;memDrop("/api/identity/knowledge");submit(KNOW_ASK,false,"Getting to know you");return;}
    const x=(FY||[]).find(y=>y.id===r.dataset.fy);if(!x)return;
    post("/api/suggest/hide",{id:x.id}).catch(()=>{});FY=FY.filter(y=>y.id!==x.id);if(x.mail)return mailReply(x.mail,x.who);submit(x.prompt,false,x.label);});
  box.querySelectorAll("[data-fyx]").forEach(b=>b.onclick=e=>{e.stopPropagation();
    if(b.dataset.fyx==="know"){store.set("yolkee.knowLater",ymd(new Date()));FY_KNOW=false;bindForYou();return;}
    post("/api/suggest/hide",{id:b.dataset.fyx}).catch(()=>{});
    FY=(FY||[]).filter(y=>y.id!==b.dataset.fyx);try{localStorage.setItem("yolkee.fy",JSON.stringify(FY));}catch{}bindForYou();});}
/* ---- News on Home: the newest story you haven't opened (opening it brings the next one); ones you haven't seen say New. Opening News counts as seen.
   The story is fetched while it waits on Home, so tapping it opens straight to its photo and text ---- */
const NEWS_SEEN="yolkee.newsSeen",NEWS_OPENED="yolkee.newsOpened";
function homeNewsPick(){const it=BR.d?.items||[],op=lsSet(NEWS_OPENED);return it.length?Math.max(0,it.findIndex(x=>!op.has(x.id))):-1;}
function homeNewsHTML(){const i=homeNewsPick();if(i<0)return "";const x=BR.d.items[i],seen=lsSet(NEWS_SEEN);
  return `<div class="section fy-sec">${secH("News","",`<a class="ed-btn" href="#/news">See All</a>`)}<div class="list"><a class="row tap" href="javascript:void 0" data-hnews="${i}"><span class="txt"><b>${esc(x.title)}</b><small>${seen.has(x.id)?"":`<em class="nw-new">New</em>`}${esc([x.topic,x.source].filter(Boolean).join(" · "))}</small></span>${CHEV}</a></div></div>`;}
function bindHomeNews(){const box=$("#homeNews");if(!box)return;const h=homeNewsHTML();if(box.dataset.h!==h)box.innerHTML=box.dataset.h=h;
  box.querySelectorAll("[data-hnews]").forEach(a=>{const x=BR.d.items[+a.dataset.hnews];storyAhead(x.id,x.url);
    a.onclick=()=>{for(const k of [NEWS_SEEN,NEWS_OPENED]){const s=lsSet(k);s.add(x.id);lsSave(k,s);}bindHomeNews();
      readStory({id:x.id,title:x.title,link:x.url,source:x.source,ts:Date.now()/1000});};});}
async function loadHomeNews(){try{BR.d=await apiFast("/api/briefing",d=>{BR.d=d;bindHomeNews();});}catch{return;}bindHomeNews();}
async function loadForYou(){try{const j=await api("/api/suggest");FY=j.items||[];try{localStorage.setItem("yolkee.fy",JSON.stringify(FY));}catch{}bindForYou();}catch{}}
/* ---- Morning & evening briefs on Home: today's two, tap to read; not made yet → make it now ---- */
var BRF=null;
const SUN_I='<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4L6 18M18 6l1.4-1.4"/>', MOON_I='<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>';
function lsSet(k){try{return new Set(JSON.parse(localStorage.getItem(k)||"[]"));}catch{return new Set();}}
function lsSave(k,set){try{localStorage.setItem(k,JSON.stringify([...set].slice(-300)));}catch{}}
function briefsRead(){["morning","evening"].forEach(k=>{const r=briefToday(k);if(r)repSeen(r.id);});updateBadges();}
function repSeen(id){const s=lsSet("yolkee.repSeen2");s.add(id);lsSave("yolkee.repSeen2",s);}
function briefToday(k){return (BRF?.reports||[]).find(r=>r.id===`${ymd(new Date())}-${k}`);}
function briefsNew(){const s=lsSet("yolkee.repSeen2");return ["morning","evening"].filter(k=>{const r=briefToday(k);return r&&!s.has(r.id)&&store.get("yolkee.repSeen")!==r.id;});}
async function loadBriefs(){try{BRF=await api("/api/reports");}catch{return;}
  updateBadges(); arrivals();}
/* ---- Something new came in: a little banner from Yolkee (+1, +2…), red counts on Inbox and the app icon ---- */
// only the red dots you can see: the rows in For you (the first 8), not pinned ones (pinning means you've seen it)
function unseenNY(){const s=lsSet("yolkee.seenNY");return (S.important||[]).slice(0,8).filter(m=>m.id&&!m.pinned&&!s.has(m.id));}
function seenOne(id){if(!id)return;const s=lsSet("yolkee.seenNY");if(s.has(id))return;s.add(id);lsSave("yolkee.seenNY",s);
  document.querySelectorAll(`[data-ny="${window.CSS?.escape?CSS.escape(id):id}"]`).forEach(r=>r.classList.remove("new"));updateBadges();}
function markInboxSeen(){const s=lsSet("yolkee.seenNY");(S.important||[]).forEach(m=>m.id&&s.add(m.id));lsSave("yolkee.seenNY",s);updateBadges();}
function updateBadges(){let ny=0,br=0;try{ny=unseenNY().length;br=briefsNew().length;}catch{}
  const n=ny;   // only new mail, texts and calls (drafts waiting for you are on the Chat tab, in their chat)
  for(const b of [$("#inboxBadge"),$("#navInboxBadge"),$("#drInboxBadge")]){if(!b)continue;b.hidden=!n;b.textContent=n>99?"99+":n;}
  const cu=(S.chats||[]).reduce((t,c)=>t+unreadOf(c),0);
  for(const b of [$("#tabBadge"),$("#sideBadge")]){if(!b||b.classList.contains("dot"))continue;b.hidden=!cu;b.textContent=cu>99?"99+":cu;}
  const dn=devNews().length;   // developer requests with news: Done or Needs You, not opened yet
  for(const b of [$("#navDevBadge"),$("#drDevBadge")]){if(!b)continue;b.hidden=!dn;b.textContent=dn;}
  const pg=Object.values(S.dots||{}).reduce((t,v)=>t+(v===true?1:+v||0),0);   // News, Shopping, Tasks: new things there too
  try{const all=n+cu+dn+pg; if(navigator.setAppBadge){all?navigator.setAppBadge(all):navigator.clearAppBadge?.();}}catch{}}
var ARR={ny:null,br:null,ch:null,el:null,t:null};
function arrivals(){   // compare with what was here before; anything new gets a banner
  const ids=new Set((S.important||[]).map(m=>m.id)), brs=new Set(briefsNew());
  const freshNY=ARR.ny?(S.important||[]).filter(m=>!ARR.ny.has(m.id)&&unseenNY().some(u=>u.id===m.id)):[];
  const freshBR=ARR.br&&BRF?[...brs].filter(k=>!ARR.br.has(k)):[];
  const first=ARR.ny===null&&S.important!=null; if(S.important!=null)ARR.ny=ids; if(BRF)ARR.br=brs;
  if(first&&tab()!=="inbox"){const u=unseenNY();if(u.length)return arrivalBanner(u,"inbox");}
  if(freshBR.length)return arrivalBanner(freshBR.map(k=>({brief:k})),"brief");
  if(freshNY.length&&tab()!=="inbox")arrivalBanner(freshNY,"inbox");}
function arrivalBanner(list,kind){
  ARR.el?.remove();clearTimeout(ARR.t);
  const a=list[0], more=list.length-1, who=x=>String(x.from||"").replace(/\s*<.*$/,"").replace(/"/g,"");
  const line=kind==="dev"?(a.short||a.title):kind==="chat"?(a.title||"Chat"):kind==="brief"?`Your ${a.brief} brief is ready`:`${who(a)}${a.src==="text"?" texted you":a.src==="call"?" called":" emailed you"}`;
  const sub=kind==="dev"?(a.status==="need_me"?"The developer needs you":"Your change is done"):kind==="chat"?(a.pending?"Needs your OK":"Done"):kind==="brief"?(briefToday(a.brief)?.summary||"").slice(0,90):(a.why||a.subject||"");
  const el=document.createElement("button");el.className="arr";el.setAttribute("role","status");
  el.innerHTML=`<span class="arr-av">${yolkee(34,"happy")}</span><span class="arr-t"><b>${esc(line)}</b><small>${esc(sub)}</small></span>${more>0?`<em class="arr-n">+${more}</em>`:""}`;
  el.onclick=()=>{el.remove();if(kind==="dev")nav("#/dev/"+a.chat);else if(kind==="chat"){setChat(a.id);nav("#/chat/"+a.id);}else if(kind==="brief"){if(BRF?.chat){briefsRead();setChat(BRF.chat);nav("#/chat/"+BRF.chat);}else{const r=briefToday(a.brief);if(r)reportSheet(r.id);}}else nav("#/inbox");};
  document.body.appendChild(el);try{SND.play("in");}catch{}requestAnimationFrame(()=>el.classList.add("on"));
  let y0=null;el.addEventListener("touchstart",e=>{y0=e.touches[0].clientY;},{passive:true});
  el.addEventListener("touchend",e=>{if(y0!=null&&y0-e.changedTouches[0].clientY>20){el.classList.remove("on");setTimeout(()=>el.remove(),250);}y0=null;},{passive:true});
  ARR.el=el;ARR.t=setTimeout(()=>{el.classList.remove("on");setTimeout(()=>el.remove(),300);},7000);}
const HEART_I='<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>', BRAIN_I='<path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z"/><path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.77 4 4 0 0 1-.556 6.588A4 4 0 1 1 12 18Z"/><path d="M15 13a4.5 4.5 0 0 1-3-4 4.5 4.5 0 0 1-3 4"/><path d="M17.599 6.5a3 3 0 0 0 .399-1.375"/><path d="M6.003 5.125A3 3 0 0 0 6.401 6.5"/><path d="M3.477 10.896a4 4 0 0 1 .585-.396"/><path d="M19.938 10.5a4 4 0 0 1 .585.396"/><path d="M6 18a4 4 0 0 1-1.967-.516"/><path d="M19.967 17.484A4 4 0 0 1 18 18"/>';
const I=(d)=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
/* ---- Ask: your own shortcuts on the home screen (up to 6), picked from a library or written yourself ---- */
const ASK_LIB=[   // [id, label, prompt, icon]; a prompt ending in a space: Yolkee asks you for the rest in the chat
  ["meal","Log a Meal","__meal__",'<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>'],
  ["catchup","Catch Me Up","Catch me up: what needs me today? Look at my email, messages, calendar and packages, and give me the 3 things that matter most, shortest first.",'<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>'],
  ["note","Take a Note","Take a note: ",'<path d="M5 3h10l4 4v14H5z"/><path d="M15 3v4h4M8 12h8M8 16h5"/>'],
  ["remind","Remind Me","Remind me to ",'<path d="M12 21a2 2 0 0 0 2-2h-4a2 2 0 0 0 2 2z"/><path d="M18 16V11a6 6 0 0 0-12 0v5l-2 2h16z"/>'],
  ["food","Order Food","I'd like to order food or coffee. Use what you know about my tastes to pick the place and dish, ask only what you can't tell, and build the order for me to OK.",'<path d="M4 8h13v5a6 6 0 0 1-6 6h-1a6 6 0 0 1-6-6z"/><path d="M17 10h1.5a2.5 2.5 0 0 1 0 5H17M8 2.5v2.5M12 2.5v2.5"/>'],
  ["trip","Plan a Trip","I'd like to plan a trip. Ask me where, when and who's coming in one form.",'<path d="M2.5 13.5l19-7-5.5 13-3.5-5.5z"/><path d="M12.5 14l3.5-4"/>'],
  ["reply","Reply to Email","Find the most important email waiting for my reply and draft an answer for my OK.",'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>'],
  ["week","Plan My Week","Look at my calendar for this week and help me plan it: what's busy, where the free time is, and what I should protect.",'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>'],
  ["meet","Find a Time","Find a time this week to meet with ",'<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M17 8v6M14 11h6"/>'],
  ["buy","Buy Something","I want to buy ",'<path d="M6 7h12l-1 13H7z"/><path d="M9 7a3 3 0 0 1 6 0"/>'],
  ["find","Find a File","Find a file on my Mac: ",'<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>'],
  ["write","Write a Message","Help me write a message to ",'<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>'],
  ["spend","My Spending","How's my spending this month? Anything unusual, and bills coming up?",'<rect x="2.5" y="5.5" width="19" height="13" rx="2.5"/><path d="M2.5 10h19M6.5 14.5h4"/>'],
  ["health","How Am I Doing","How's my health lately? Look at my Apple Health numbers and tell me simply what stands out and one thing to do.",'<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>'],
  ["workout","Plan a Workout","Plan a workout for me today based on how I slept and what I did this week.",'<path d="M6.5 6.5v11M17.5 6.5v11M3 9.5v5M21 9.5v5M6.5 12h11"/>'],
  ["gift","Gift Ideas","Help me pick a gift for ",'<rect x="4" y="11" width="16" height="9" rx="1.5"/><path d="M3 7.5h18V11H3zM12 7.5V20"/>'],
  ["translate","Translate","Translate this: ",'<path d="M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c0 4-3 7-7 9"/><path d="M13 21l4-9 4 9M14.5 18h5"/>'],
  ["summary","Summarize","Summarize this for me in a few lines: ",'<path d="M5 7h14M5 12h14M5 17h9"/>'],
];
const ASK_DEFAULT=["meal","catchup","note","remind","food","trip"], ASK_MAX=6, CUSTOM_I='<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z"/>';
let ASK=null;
function askState(){if(!ASK){try{ASK=JSON.parse(localStorage.getItem("yolkee.ask")||"null");}catch{}ASK=ASK||{home:null,custom:[]};}return ASK;}
const PLUG_I='<path d="M9 3v4M15 3v4M7 7h10v4a5 5 0 0 1-10 0zM12 16v5"/>';let PLUG_ASKS=[];
const askAll=()=>{askState();return [...ASK_LIB.map(([id,label,prompt,ic])=>({id,label,prompt,ic})),...(ASK.custom||[]).map(c=>({...c,ic:CUSTOM_I,mine:true})),
  ...PLUG_ASKS.map(a=>({...a,ic:PLUG_I}))];};
// Home shows the 6 you use most (taps counted); the arrow opens every one of them right here
const askRank=()=>{askState();const pri=ASK.home||ASK_DEFAULT,all=askAll(),u=ASK.uses||{};
  return all.map((x,i)=>({...x,_r:pri.includes(x.id)?pri.indexOf(x.id):100+i})).sort((a,b)=>(u[b.id]||0)-(u[a.id]||0)||a._r-b._r);};
const askHome=()=>askRank().slice(0,ASK_MAX);
const askTile=x=>`<button class="ask-t" data-p="${esc(x.prompt)}" data-l="${esc(x.label)}" data-id="${esc(x.id)}"${x.mine?' data-mine="1"':""}><span class="ask-i">${I(x.ic)}</span><b>${esc(x.label)}</b></button>`;
function askTiles(){const open=ASK_OPEN,R=askRank(),list=open?R:R.slice(0,ASK_MAX);
  return list.map(askTile).join("")+(open?`<button class="ask-t ask-new" id="askNew"><span class="ask-i">${I('<path d="M12 5v14M5 12h14"/>')}</span><b>Your Own</b></button>`:"");}
var ASK_OPEN=false;
const askChev=()=>`<button class="ask-more ${ASK_OPEN?"open":""}" id="askMore" aria-label="${ASK_OPEN?"Show fewer":"Show all"}" aria-expanded="${ASK_OPEN}"><span>${ASK_OPEN?"Less":"All"}</span><svg viewBox="0 0 12 12" width="12" height="12"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg></button>`;
function askPaint(){const g=$("#askGrid");if(g){g.innerHTML=askTiles();g.classList.toggle("open",ASK_OPEN);bindAsk(g);}const m=$("#askMore");if(m)m.outerHTML=askChev(),bindAskMore();askRowPaint();}
// Chat and Home: the shortcuts you use most, one row above the field (Log a Meal, Catch Me Up…); All opens every one
const askChip=x=>`<button class="ask-c" data-p="${esc(x.prompt)}" data-l="${esc(x.label)}" data-id="${esc(x.id)}"${x.mine?' data-mine="1"':""}>${I(x.ic)}<span>${esc(x.label)}</span></button>`;
function askRowPaint(){const r=$("#askRow");if(!r)return;const on=tab()==="chat"&&!(document.getElementById("input")?.value||"").trim();r.hidden=!on;if(!on)return;
  const h=askHome().map(askChip).join("")+`<button class="ask-c ask-all" id="askAll">All</button>`;if(r.dataset.h!==h){r.innerHTML=h;r.dataset.h=h;bindAsk(r);
    r.querySelector("#askAll").onclick=()=>{ASK_OPEN=true;sheet({title:"Shortcuts",left:"Done",body:`<div class="ask-grid open" id="askGrid">${askTiles()}</div>`,onOpen:(el,close)=>{bindAsk(el);el.addEventListener("click",e=>{if(e.target.closest("[data-p]"))close();});}});};}}
function bindAskMore(){const m=$("#askMore");if(m)m.onclick=()=>{ASK_OPEN=!ASK_OPEN;askPaint();};}
async function plugAsksLoad(){try{const j=await api("/api/plugins");PLUG_ASKS=j.asks||[];askPaint();}catch{}}
async function askLoad(){plugAsksLoad();try{const j=await api("/api/shortcuts");ASK={home:j.home,custom:j.custom||[],uses:{...(j.uses||{}),...Object.fromEntries(Object.entries(askState().uses||{}).filter(([k,v])=>v>((j.uses||{})[k]||0)))}};store.set("yolkee.ask",JSON.stringify(ASK));askPaint();}catch{}}
let askSaveT=null;
async function askSave(){store.set("yolkee.ask",JSON.stringify(ASK));askPaint();clearTimeout(askSaveT);
  askSaveT=setTimeout(async()=>{try{const j=await post("/api/shortcuts",{home:ASK.home||ASK_DEFAULT,custom:ASK.custom||[],uses:ASK.uses||{}});ASK={...ASK,home:j.home,custom:j.custom};}catch(e){toast(e.message);}},400);}
function askUsed(id){askState();ASK.uses={...(ASK.uses||{}),[id]:((ASK.uses||{})[id]||0)+1};store.set("yolkee.ask",JSON.stringify(ASK));
  clearTimeout(askSaveT);askSaveT=setTimeout(()=>post("/api/shortcuts",{home:ASK.home||ASK_DEFAULT,custom:ASK.custom||[],uses:ASK.uses}).catch(()=>{}),400);}
// An ask that needs details ("Remind me to …") doesn't hand you a keyboard: Yolkee asks you, like a person, with choices
function askStarter(p){p=String(p);if(!p.endsWith(" "))return p;
  return `${p.trim().replace(/[\s:]+$/,"")}. Ask me what you need first: one short, friendly question at a time, with tap-to-pick choices when they help, and suggest options from what you already know about me.`;}
function bindAsk(root){root.querySelectorAll("[data-p]").forEach(b=>{b.onclick=()=>{if(b.dataset.held)return delete b.dataset.held;const p=b.dataset.p;askUsed(b.dataset.id);
    if(ASK_OPEN){ASK_OPEN=false;setTimeout(askPaint,300);}
    if(p==="__meal__")return quickMeal();
    submit(askStarter(p),false,b.dataset.l);};   // every ask opens a chat and Yolkee takes it from there
    if(b.dataset.mine){let t=null;const go=()=>{b.dataset.held="1";actionSheet({title:b.dataset.l,actions:[{label:"Delete Shortcut",style:"destructive",fn:()=>{ASK.custom=(ASK.custom||[]).filter(c=>c.id!==b.dataset.id);askSave();}},{label:"Cancel",style:"cancel"}]});};
      b.addEventListener("touchstart",()=>{t=setTimeout(go,480);},{passive:true});["touchend","touchmove"].forEach(ev=>b.addEventListener(ev,()=>clearTimeout(t),{passive:true}));
      b.addEventListener("contextmenu",e=>{e.preventDefault();go();});}});
  const n=root.querySelector("#askNew");if(n)n.onclick=()=>askNewSheet(c=>{ASK.custom=[...(ASK.custom||[]),c];ASK.uses={...(ASK.uses||{}),[c.id]:Math.max(1,...Object.values(ASK.uses||{0:0}))};askSave();toast(`Added “${c.label}”`,true);});}
function askNewSheet(done){
  sheet({title:"New Shortcut",left:"Cancel",right:"Add",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="anL" placeholder="Name, e.g. Morning Run" maxlength="24" autocomplete="off"><div style="border-top:.5px solid var(--sep)"></div>
      <textarea class="inp" id="anP" rows="4" placeholder="What should it do?" maxlength="600"></textarea></div>
      </div>`,
    onOpen:el=>setTimeout(()=>el.querySelector("#anL").focus(),200),
    onRight:el=>{const l=el.querySelector("#anL").value.trim(),pr=el.querySelector("#anP").value;if(!l||!pr.trim()){toast("Add a name and what to do");return false;}
      done({id:"c_"+Math.random().toString(36).slice(2,10),label:l,prompt:pr.trim()+(pr.endsWith(" ")?" ":"")});}});
}
const IDEAS=[  // things to ask right now; Inbox, Calendar, Health, Travel… have their own tabs
  ["Log a Meal","__meal__",I('<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>'),"Snap a photo, I'll do the rest"],
  ["Catch Me Up","Catch me up: what needs me today? Look at my email, messages, calendar and packages, and give me the 3 things that matter most, shortest first.",I('<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>'),"What needs you today"],
  ["Take a Note","Take a note: ",I('<path d="M5 3h10l4 4v14H5z"/><path d="M15 3v4h4M8 12h8M8 16h5"/>'),""],
  ["Order Food","I'd like to order food or coffee. Use what you know about my tastes to pick the place and dish, ask only what you can't tell, and build the order for me to OK.",I('<path d="M4 8h13v5a6 6 0 0 1-6 6h-1a6 6 0 0 1-6-6z"/><path d="M17 10h1.5a2.5 2.5 0 0 1 0 5H17M8 2.5v2.5M12 2.5v2.5"/>'),""],
  ["Plan a Trip","I'd like to plan a trip. Ask me where, when and who's coming in one form.",I('<path d="M2.5 13.5l19-7-5.5 13-3.5-5.5z"/><path d="M12.5 14l3.5-4"/>'),""],
];
function renameSheet(){   // the owner names their assistant; the name shows on top of every chat
  sheet({title:"Name",right:"Save",body:`<div style="display:flex;justify-content:center;padding:16px 0 4px">${yolkee(90,"happy")}</div>
      <div class="section"><div class="list" style="padding:0 16px"><input class="inp" id="rnName" value="${esc(name())}" maxlength="24" autocomplete="off" placeholder="Name" style="text-align:center;font-size:20px;font-weight:600"></div></div>
      <div class="name-ideas">${["Yolkee","Nova","Milo","Juno","Pip","Momo"].map(n=>`<button class="chip" data-nm="${n}">${n}</button>`).join("")}</div>`,
    onOpen:el=>{const i=el.querySelector("#rnName");setTimeout(()=>{i.focus();i.select();},120);
      el.querySelectorAll("[data-nm]").forEach(b=>b.onclick=()=>{i.value=b.dataset.nm;});},
    onRight:async el=>{const v=el.querySelector("#rnName").value.trim();if(!v)return false;
      await post("/api/identity",{name:v});await loadState();paint();if(tab()==="chat")renderChat();if(tab()==="yolkee")loadYolkee();toast(`Hi, I'm ${v}!`,true);}});
}
/* the home screen greets you for the time of day; the Mac adds one line and a few things worth a look */
function slotOf(h){return h>=23||h<5?"night":h<12?"morning":h<18?"afternoon":"evening";}
function homeNow(){
  const h=new Date().getHours(), slot=slotOf(h), you=S.youName?`, ${S.youName}`:"";
  const g={night:`Still up${you}?`,morning:`Good morning${you}`,afternoon:`Good afternoon${you}`,evening:`Good evening${you}`}[slot];
  const fallback=slot==="night"?"Time to rest.":"What can I do for you?";
  const sameSlot=S.home&&S.home.slot===slot;
  return {slot, greeting:g, line:(sameSlot&&S.home.line)||fallback, items:(sameSlot&&S.home.items)||[], people:(S.home&&S.home.people)||[], report:(S.home&&S.home.report)||null};
}
const CHIRPS={night:["Shh… bedtime soon?","I'll keep watch. Go rest.","Sweet dreams when you're ready."],
  morning:["Morning! I'm all warmed up.","Ready when you are.","Let's have a good one."],
  afternoon:["Still here!","Need a hand with anything?","Halfway there."],
  evening:["Nice work today.","Winding down?","Anything before tonight?"]};
setInterval(()=>{if($("#helloH")&&!document.hidden){loadHome();loadHomeNews();}},5*60*1000);   // stays current if left open
// The Today card is the sky where you are: dawn, morning, day, golden hour, dusk or night (from sunrise and sunset
// there, else the clock), and clear, cloudy, rain, snow, fog or storm. One glance tells the time and the weather.
function skyPhase(){const w=S.home&&S.home.weather, now=new Date(), m=now.getHours()*60+now.getMinutes();
  const mins=t=>{const x=/^(\d{1,2}):(\d{2})$/.exec(String(t||""));return x?+x[1]*60+ +x[2]:null;};
  const up=mins(w&&w.sun&&w.sun[0])??390, down=mins(w&&w.sun&&w.sun[1])??1080;
  if(m<up-40||m>=down+45)return "night"; if(m<up+40)return "dawn"; if(m<up+180)return "morning";
  if(m<down-70)return "day"; if(m<down)return "golden"; return "dusk";}
function skyKind(){const k=String((S.home&&S.home.weather&&S.home.weather.sky)||"").toLowerCase();
  return /thunder|storm/.test(k)?"storm":/snow|sleet|ice/.test(k)?"snow":/rain|drizzle|shower/.test(k)?"rain":/fog|mist|haze/.test(k)?"fog":/cloud|overcast/.test(k)?"cloudy":"clear";}
function skyClass(){const p=skyPhase();return `ph-${p} sk-${skyKind()}${["night","dusk"].includes(p)||skyKind()==="storm"?" td-dark":""}`;}
function wxIcon(sky,night){const k=String(sky||"").toLowerCase();   // one glyph per kind of sky
  const sun='<circle cx="12" cy="12" r="4.2"/><path d="M12 2.8v2M12 19.2v2M4.6 4.6 6 6M18 18l1.4 1.4M2.8 12h2M19.2 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>',
    moon='<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',cloud='<path d="M7 18h10a4 4 0 0 0 .6-7.95A6 6 0 0 0 6.1 9.5 4.3 4.3 0 0 0 7 18z"/>';
  if(/thunder|storm/.test(k))return cloud+'<path d="M12.5 13l-2 3.5h3l-2 3.5"/>';
  if(/snow|sleet|ice/.test(k))return cloud+'<path d="M9 21h.01M12 22h.01M15 21h.01"/>';
  if(/rain|drizzle|shower/.test(k))return cloud+'<path d="M9 20.5l-.8 1.5M13 20.5l-.8 1.5M17 20.5l-.8 1.5"/>';
  if(/fog|mist|haze/.test(k))return '<path d="M4 10h16M6 14h12M8 18h8"/>';
  if(/partly|mostly|some cloud|few cloud/.test(k))return (night?'<path d="M16 3.5a5 5 0 0 0 4.5 7 5 5 0 0 1-4.5-7z"/>':'<circle cx="15.5" cy="7.5" r="2.8"/><path d="M15.5 2.5v1M20.5 7.5h-1M19 4l-.7.7"/>')+'<path d="M6.5 20h8a3.3 3.3 0 0 0 .4-6.6A5 5 0 0 0 5.6 12.3 3.6 3.6 0 0 0 6.5 20z"/>';
  if(/cloud|overcast/.test(k))return cloud;
  return night?moon:sun;}
function wxHTML(){const w=S.home&&S.home.weather;
  if(!w)return navigator.geolocation?`<button class="td-wx td-wx-ask" id="wxLoc"><i class="td-wxi">${I(wxIcon("partly"))}</i><span>Show Local Weather</span>${CHEV}</button>`:"";
  const night=["night","dusk"].includes(skyPhase()), sky=String(w.sky||"").replace(/^./,c=>c.toUpperCase());
  return `<button class="td-wx wx" aria-label="Weather"><i class="td-wxi">${I(wxIcon(w.sky,night))}</i>
    <span class="td-t">${esc(String(w.now))}<sup>${esc(w.unit||"°")}</sup></span>
    <span class="td-sky"><b>${esc(sky)}</b><small>${navigator.geolocation||w.here?`<i class="wx-pin">${I('<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>')}</i>`:""}${w.place?`${esc(w.place)} · `:""}H ${esc(String(w.high))}° L ${esc(String(w.low))}°${w.rain>=30?` · ${esc(String(w.rain))}% rain`:""}</small></span>${CHEV}</button>`;}
// Weather follows you: every tap fetches where you are right now (asks once for location), then shows today
async function wxHere(){if(!navigator.geolocation)return;
  if(!LOC.on()){if(!(await LOC.set(true)))return false;}else{const r=await LOC.get(0,8000);if(r.error)return false;}
  await loadHome();return true;}
function bindWx(){const b=$("#wxLoc");if(b)b.onclick=async()=>{const t=b.querySelector("span")||b;t.textContent="Finding you…";if(!(await wxHere()))t.textContent="Show Local Weather";};
  const c=$("#helloWx .td-wx.wx");if(c)c.onclick=async()=>{c.classList.add("wx-busy");await wxHere();c.classList.remove("wx-busy");weatherSheet();};}
/* tap the weather: today where you are, hour by hour, what to wear, and °F or °C (it stays until you change it) */
async function weatherSheet(){
  let w; try{w=await api("/api/weather");}catch(e){toast(e.message);return;}
  const cap=t=>String(t||"").replace(/^./,c=>c.toUpperCase());
  const hr=t=>new Date(t).toLocaleTimeString("en-US",{hour:"numeric"});
  const cur=w.unit==="°F"?"F":"C";
  sheet({title:"",left:"Done",body:`<div class="wx-sheet">
      <div class="wx-top"><small>${w.here?I('<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>'):""}${esc(w.place||"")}</small>
        <b>${w.now}${esc(w.unit)}</b><span>${esc(cap(w.sky_now))}</span>
        <em>Feels like ${w.feels}° · H ${w.today.high}° L ${w.today.low}°${w.today.rain?` · ${w.today.rain}% rain`:""}</em></div>
      <div class="seg wx-unit">${[["F","°F"],["C","°C"]].map(([k,l])=>`<button data-u="${k}" class="${cur===k?"on":""}">${l}</button>`).join("")}</div>
      ${w.hours?.length?`<div class="wx-hours">${w.hours.slice(0,12).map((h,i)=>`<div><small>${i?hr(h.t):"Now"}</small><b>${h.temp}°</b><em>${h.rain>=20?h.rain+"%":"&nbsp;"}</em></div>`).join("")}</div>`:""}
      ${w.wear?.length?`<div class="section"><h3>What to wear</h3><div class="list">${w.wear.map(x=>`<div class="row"><span class="txt"><b>${esc(x.part)} · ${x.low===x.high?x.high:`${x.low}–${x.high}`}°</b><small>${esc(x.wear)}${x.rain>=40?` ${esc(cap(x.sky))}, ${x.rain}% chance.`:""}</small></span></div>`).join("")}</div></div>`:""}
      <div style="padding:4px 16px 20px"><button class="btn-wide" id="wxAsk">Ask ${esc(name())}</button></div></div>`,
    onOpen:(sh,close)=>{
      sh.querySelectorAll("[data-u]").forEach(b=>b.onclick=async()=>{if(b.dataset.u===cur)return;try{await post("/api/daily",{temp_unit:b.dataset.u});close();loadHome();setTimeout(weatherSheet,250);}catch(e){toast(e.message);}});
      sh.querySelector("#wxAsk").onclick=()=>{close();askChat("Look at today's weather where I am. What should I wear this morning, afternoon and evening, and anything I should plan around?","Today's weather");};
    }});
}
async function loadHome(){
  let q="";
  if(LOC.on()){const p=await LOC.now();if(p)q=`?lat=${p.lat.toFixed(4)}&lon=${p.lon.toFixed(4)}`;}
  try{S.home=await api("/api/home"+q);}catch{return;}
  const H=homeNow(), hh=$("#helloH"), hp=$("#helloP");
  {const mb=$("#homeMeeting");if(mb){const h=meetingHTML();if(mb.dataset.h!==h){mb.innerHTML=h;mb.dataset.h=h;}}}
  for(const[id,f]of[["#homeYk",ykCardHTML],["#homeBody",bodyRingHTML]]){const x=$(id);if(x){const h=f();if(x.dataset.h!==h){x.innerHTML=h;x.dataset.h=h;}}}
  {const lb=$("#homeLetter");if(lb){const h=letterHTML();if(lb.dataset.h!==h){lb.innerHTML=h;lb.dataset.h=h;bindLetter();}}}   // the letter arrives while Home is open
  if(hh)hh.textContent=H.greeting; if(hp)hp.textContent=H.line; const hw=$("#helloWx"), wh=wxHTML(); if(hw&&hw.innerHTML!==wh&&hw.dataset.h!==wh){hw.innerHTML=wh;hw.dataset.h=wh;bindWx();}   // only when it changed: no flicker
  const td=$("#today"), tc=`hello hello-row today ${skyClass()}`; if(td&&td.className!==tc)td.className=tc;   // the sky moves on with the day
  const box=$("#needsYou"); if(box){box.innerHTML=needsYouHTML();bindNeedsYou(box);}
}
/* important email Yolkee spotted on its own, at the top of the home screen */
S.important=S.important||[];
function telOf(n){return /@/.test(n)?"facetime-audio:"+n:"tel:"+String(n).replace(/[^\d+]/g,"");}
function prepRow(p){
  return `<div class="row ny-row prep-row"><span class="txt"><b><span class="ny-ic">${I('<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>')}</span>${esc(p.who)}</b><small>${esc(p.text)}</small>
    ${(p.lines||[]).length?`<ul class="prep-lines">${p.lines.map(l=>`<li>${esc(l)}</li>`).join("")}</ul>`:""}${p.ask?`<div class="prep-ask">Bring up: ${esc(p.ask)}</div>`:""}</span>
    <span class="ny-acts"><button class="pill-btn" data-mrec="${esc(p.who)}">Record</button><button class="ny-done" data-hdone="${esc(p.id)}" aria-label="Done">✓</button></span></div>`;}
function pkgRow(p){const k=p.pkg||{}, pick=k.status==="ready_for_pickup";
  const when=x=>{const d=new Date(x);if(isNaN(d))return "";const t=new Date();const same=d.toDateString()===t.toDateString();
    return fmtWhen(d).replace(/^Today/,"today");};
  const state=pick?"Ready for pickup":k.status==="delivered"?"Delivered":k.status==="out_for_delivery"?"Arriving today":k.status==="delayed"?"Delayed":p.text.split(" · ")[0];
  const by=k.pickup_by?new Date(k.pickup_by+"T12:00").toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"}):"";
  const line1=[pick&&k.delivered_at?`Arrived ${when(k.delivered_at)} · ready for pickup`:k.status==="delivered"&&k.delivered_at?`Delivered ${when(k.delivered_at)}`:state,k.from].filter(Boolean).join(" · ");
  return `<div class="row ny-row pk-row ${k.pinned?"pinned":""}" data-pkid="${esc(p.id)}">
    <span class="txt"><b><span class="ny-ic">${I('<path d="M3 7.5L12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5l9 4.5 9-4.5M12 12v9"/>')}</span>${esc(p.who)}</b>
      <small>${esc(line1)}</small>
      ${k.where?`<a class="pk-where" href="https://maps.apple.com/?q=${encodeURIComponent(k.where)}" target="_blank" rel="noopener">${esc(k.where)}</a>`:""}
      ${k.code||by?`<span class="pk-line">${k.code?`<button class="pk-code" data-copy="${esc(k.code)}">${esc(k.code)}</button>`:""}${by?`<em class="pk-by">Pick up by ${esc(by)}</em>`:""}</span>`:""}</span>
    <span class="ny-acts"><button class="pk-pin ${k.pinned?"on":""}" data-pin="${esc(p.id)}" aria-label="${k.pinned?"Unpin":"Keep on home"}">${I('<path d="M9 3h6l-1 6 4 4H6l4-4z"/><path d="M12 13v8"/>')}</button>
      <button class="ny-done" data-hdone="${esc(p.id)}" aria-label="${pick?"Picked up":"Done"}">✓</button></span></div>`;}
function nyWhen(ts){const d=new Date(ts*1000),n=new Date(),mins=Math.round((n-d)/6e4);
  if(mins<1)return "now";if(mins<60)return `${mins} min ago`;
  const t=d.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
  if(d.toDateString()===n.toDateString())return t;if(d.toDateString()===new Date(n-864e5).toDateString())return "Yesterday "+t;
  return d.toLocaleDateString("en-US",{month:"short",day:"numeric"});}
const REPLY_I='<path d="M9 7L4 12l5 5"/><path d="M4 12h10a6 6 0 0 1 6 6v1"/>', CALL_I='<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z"/>', NUDGE_I='<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>';
const iconBtn=(attrs,label,path,tag="button")=>`<${tag} class="pk-pin ny-act" ${attrs} aria-label="${label}">${I(path)}</${tag}>`;
const pinBtn=(kind,id,on)=>`<button class="pk-pin ${on?"on":""}" data-npin="${kind}" data-nid="${esc(id)}" aria-label="${on?"Unpin":"Keep on home"}">${I('<path d="M9 3h6l-1 6 4 4H6l4-4z"/><path d="M12 13v8"/>')}</button>`;
const KIND_WORD={app_action:"app",add_event:"calendar",calendar_tidy:"calendar",calendar_change:"calendar",send_email:"email",send_message:"message",call:"call",files_change:"files",purchase:"purchase",shortcut:"Shortcut",signin:"sign-in",card:"card"};
function waitingRows(){return (S.st?.waiting||[]).map(w=>{const kinds=[...new Set(w.kinds.map(k=>KIND_WORD[k]||"other"))];
  const what=kinds.length===1&&kinds[0]==="calendar"?`${w.n} calendar change${w.n>1?"s":""}`:kinds.length===1&&kinds[0]==="email"?`${w.n} email${w.n>1?"s":""} to send`:`${w.n} thing${w.n>1?"s":""}`;
  return `<button class="row tap ny-row ny-wait" data-wchat="${w.chat_id}"><span class="txt"><b>${esc(what)}</b></span>${CHEV}</button>`;}).join("");}
const refreshLink=()=>"";
function needsYouHTML(){const SEEN=lsSet("yolkee.seenNY"), L=S.important||[], B=homeNow().items, P=homeNow().people||[], W="";   // drafts and OKs live in their chat, not here
  if(!L.length&&!B.length&&!P.length&&!W)return `<div class="ny-empty">${yolkee(56,"happy")}<span>Nothing needs you</span></div>`;
  return nyWrap(`${W}${P.map(p=>p.kind==="package"?pkgRow(p):p.kind==="prep"?prepRow(p):`<div class="row ny-row">
    <span class="txt" ${p.kind==="package"?`data-pkg="${esc(p.id)}" role="button" style="cursor:pointer"`:p.kind==="followup"?`data-fuopen="${esc(p.id)}" role="button" style="cursor:pointer"`:p.contact?`data-th="${esc(p.contact)}" data-tw="${esc(p.who)}" role="button" style="cursor:pointer"`:""}><b>${p.kind==="package"?`<span class="ny-ic">${I('<path d="M3 7.5L12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5l9 4.5 9-4.5M12 12v9"/>')}</span>`:p.kind==="followup"?`<span class="ny-ic">${I('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')}</span>`:""}${esc(p.who)}</b><small>${esc(p.text)}</small>${p.kind==="package"&&p.pkg?.code?`<span class="pk-code">${esc(p.pkg.code)}</span>`:""}</span>
    <span class="ny-acts">${p.kind==="call"?iconBtn(`href="${esc(telOf(p.number))}" data-pdone="${esc(p.id)}"`,"Call",CALL_I,"a"):p.kind==="followup"?iconBtn(`data-nudge="${esc(p.id)}"`,"Nudge",NUDGE_I):p.kind==="package"?"":iconBtn(`data-preply="${esc(p.who)}" data-ph="${esc(p.contact||"")}"`,"Reply",REPLY_I)}<button class="ny-done" data-hdone="${esc(p.id)}" aria-label="Done">✓</button></span></div>`).join("")}${B.map(b=>`<div class="row ny-row ny-note ${b.pinned?"pinned":""}">
    <button class="txt" data-hask="${esc(b.ask)}"><b style="font-weight:500">${esc(b.text)}</b></button>
    <span class="ny-acts">${pinBtn("home",b.id,b.pinned)}<button class="ny-done" data-hdone="${esc(b.id)}" aria-label="Done">✓</button></span></div>`).join("")}${L.slice(0,8).map(m=>{const who=esc(m.from.replace(/\s*<.*$/,"").replace(/"/g,"")), src=m.src||"email";
    const ic=src==="call"?`<span class="ny-ic">${I('<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z"/>')}</span>`:src==="text"?`<span class="ny-ic">${I('<path d="M21 12a8.5 8.5 0 0 1-12.6 7.4L3 21l1.6-5.2A8.5 8.5 0 1 1 21 12z"/>')}</span>`:"";
    const at=m.ts?`<em class="ny-t">${nyWhen(m.ts)}</em>`:"";
    const nw=m.id&&!m.pinned&&!SEEN.has(m.id)?"new":"";
    if(src==="email") return `<div class="row ny-row ny-email ${m.pinned?"pinned":""} ${nw}" data-ny="${esc(m.id)}">
    <button class="txt ny-open" data-mid="${esc(m.id)}"><b><span class="ny-ic">${I('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>')}</span>${who}${at}</b><small>${esc(m.why||m.subject)}</small></button>
    <span class="ny-acts">${iconBtn(`data-nyreply="${esc(m.id)}"`,"Reply",REPLY_I)}${pinBtn("mail",m.id,m.pinned)}<button class="ny-done" data-nydone="${esc(m.id)}" aria-label="Done">✓</button></span></div>`;
    return `<div class="row ny-row ny-${src} ${m.pinned?"pinned":""} ${nw}" data-ny="${esc(m.id)}">${src==="call"?`<span class="txt">`:`<button class="txt ny-open" data-th="${esc(m.handle||"")}" data-tw="${esc(m.from)}" data-tm="${msgIdOf(m.id)}">`}<b>${ic}${who}${at}</b><small>${esc(m.why||"")}</small>${src==="call"?"</span>":"</button>"}
    <span class="ny-acts">${src==="call"?iconBtn(`href="${esc(telOf(m.handle||""))}" data-nycall="${esc(m.id)}"`,"Call",CALL_I,"a"):iconBtn(`data-preply="${esc(m.from)}" data-ph="${esc(m.handle||"")}"`,"Reply",REPLY_I)}${pinBtn("mail",m.id,m.pinned)}<button class="ny-done" data-nydone="${esc(m.id)}" aria-label="Done">✓</button></span></div>`;}).join("")}`);}
const FOLD={get(k,d){const v=store.get("yolkee.fold."+k);return v==null?d:v==="1";},set(k,v){store.set("yolkee.fold."+k,v?"1":"0");}};
function nyWrap(rowsHTML){   // For you: foldable; pinned rows grouped (and folded when there are more than two)
  const tmp=document.createElement("div");tmp.innerHTML=rowsHTML;
  const pins=[...tmp.children].filter(r=>r.classList.contains("pinned"));pins.forEach(r=>r.remove());
  const n=tmp.children.length+pins.length, closed=FOLD.get("foryou",false), pinsClosed=FOLD.get("pins",pins.length>2);
  const chev=o=>`<svg class="ny-chev ${o?"":"open"}" viewBox="0 0 12 12" width="12" height="12"><path d="M4 2l4 4-4 4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>`;
  return `<div class="section ny"><button class="ny-h" data-fold="foryou">For You<span class="ny-n">${n}</span>${chev(closed)}</button>
    <div ${closed?"hidden":""}>
    ${pins.length?`<div class="list ny-pinbox"><button class="row tap ny-pinh" data-fold="pins"><span class="txt"><b>${I('<path d="M9 3h6l-1 6 4 4H6l4-4z"/><path d="M12 13v8"/>')}Pinned<span class="ny-n">${pins.length}</span></b></span>${chev(pinsClosed)}</button>
      <div class="ny-pins" ${pinsClosed?"hidden":""}>${pins.map(r=>r.outerHTML).join("")}</div></div>`:""}
    ${tmp.children.length?`<div class="list">${tmp.innerHTML}</div>`:""}</div>
    </div>`;}
async function mailLogSheet(){   // everything screened today: kept for you, or filtered
  let d; try{d=await api("/api/mail-log");}catch(e){toast(e.message);return;}
  const tag={kept:'<span class="ml-tag kept">For you</span>',filtered:'<span class="ml-tag">Filtered</span>',sorting:'<span class="ml-tag">Sorting…</span>'};
  const t=x=>new Date(x*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
  sheet({title:"Today",left:"Done",body:`<p class="foot" style="padding-top:12px">${d.kept} for you · ${d.filtered} filtered${d.sorting?` · ${d.sorting} sorting`:""}</p>
    <div class="section"><div class="list">${d.items.length?d.items.map((e,i)=>{const src=e.src||"email",op=src==="email"?`data-mid="${esc(e.id)}"`:src==="text"?`data-th="${esc(e.handle||"")}" data-tw="${esc(e.from||"")}" data-tm="${msgIdOf(e.id)}"`:"";
      return `<div class="row ny-row"><${op?`button class="txt ny-open" ${op}`:'span class="txt"'}><b style="font-weight:${e.state==="kept"?600:400}">${esc(e.from||(src==="call"?"Missed call":"Message"))}</b><small>${esc(e.subject||e.why||"")}</small></${op?"button":"span"}><span class="val ml-r">${tag[e.state]||""}<small>${t(e.ts)}</small></span>${op?`<span class="ny-acts">${iconBtn(`data-lreply="${i}"`,"Reply",REPLY_I)}</span>`:""}</div>`;}).join("")
      :'<div class="row"><span class="txt"><b style="font-weight:400">Nothing new yet today</b></span></div>'}</div></div>`,
    onOpen:(sh,close)=>{sh.querySelectorAll("[data-mid]").forEach(b=>b.onclick=()=>openInMail(b.dataset.mid));
      sh.querySelectorAll("[data-th]").forEach(b=>b.onclick=()=>textSheet(b.dataset.tw,b.dataset.th,null,b.dataset.tm));
      sh.querySelectorAll("[data-lreply]").forEach(b=>b.onclick=()=>{const e=d.items[+b.dataset.lreply];close();if((e.src||"email")==="email")return mailReply(e.id,e.from,e.subject);submit(replyAsk(e.from,e.handle),false,`Reply to ${String(e.from||"").replace(/\s*<.*$/,"").replace(/\s*\(in [^)]*\)$/,"").replace(/"/g,"")}`);});}});}
/* on the iPhone: swipe left turns to the next tab in the bar (the last one goes round to the first); swipe right opens the drawer with the other tabs */
const SW_ORDER=()=>phoneBar();
(function swipeDrawer(){let x0=null,y0=0,t0=0,edge=false;
  const blocked=el=>{for(let n=el;n&&n!==document.body;n=n.parentElement){
      if(n.matches&&n.matches(".swipe,.screen,.scr-live,.ws-screen,input,textarea,select,.seg,.sheet,.asheet,#composer,.mstat,.drawer,.tabs,[data-noswipe]"))return true;
      if(n.scrollWidth>n.clientWidth+4&&getComputedStyle(n).overflowX!=="visible"&&getComputedStyle(n).overflowX!=="hidden")return true;}return false;};
  addEventListener("touchstart",e=>{x0=null;if(e.touches.length!==1||matchMedia("(min-width:900px)").matches||CTL.on||$("#layer").querySelector(".sheet,.scrim,.asheet")||$("#drawer.open"))return;   // a toast doesn't stop a swipe
    edge=blocked(e.target);if(edge&&e.touches[0].clientX>=26)return;x0=e.touches[0].clientX;y0=e.touches[0].clientY;t0=Date.now();},{passive:true});
  addEventListener("touchend",e=>{if(x0==null)return;const c=e.changedTouches[0],dx=c.clientX-x0,dy=c.clientY-y0;x0=null;
    if(Math.abs(dx)<70||Math.abs(dy)>Math.abs(dx)*0.6||Date.now()-t0>700)return;
    if(dx>0){if(phoneRest().length)openDrawer();return;}
    if(edge)return;   // only the left edge reaches past a row or a scroller, and only to open the drawer
    const bar=SW_ORDER(),i=bar.indexOf(navKey()),to=bar[(i+1)%bar.length];
    if(i>=0)nav(to==="chat"?"#/chat/main":"#/"+to);},{passive:true});
})();
/* pull down on the home screen: check mail now and rewrite the home screen */
let REFRESHING=false;
/* pull down to refresh, the same on every page */
const PULL={
  inbox:{say:"Checking your mail…",run:async()=>{let j=await post("/api/refresh",{});const t0=Date.now();
    while(Date.now()-t0<120000){await new Promise(r=>setTimeout(r,1500));try{j=await api("/api/refresh");}catch{break;}if(!j.running)break;}
    await loadState(); await Promise.all([loadImportant(),loadHome(),loadMailRec()]);
    toast(j.found?`${j.found} new thing${j.found>1?"s":""} for you`:"You're all caught up",true);}},
  money:{say:"Checking your banks…",run:()=>loadMoney(true)},
  calendar:{say:"Tidying your calendar…",run:async()=>{   // each pull: duplicates, missing links, the wrong calendar
    const t=await post("/api/calendar/tidy?quick=1",{}).catch(()=>null);CAL.cache={};await renderCal();
    const said=[t?.removed?`Removed ${t.removed} duplicate${t.removed>1?"s":""}`:"",t?.links?`Added ${t.links} meeting link${t.links>1?"s":""}`:"",
      t?.tidy?"1 to review":""].filter(Boolean).join(" · ");
    if(said)toast(said,true);}},
  notes:{say:"Updating…",run:async()=>{memDrop("/api/notebook");await loadNotes();}},
  news:{say:"Finding new stories…",run:()=>newsRefresh()},
  shopping:{say:"Reading your orders…",run:async()=>{await post("/api/lifestyle/refresh",{}).catch(()=>{});await loadShopping();}},
  travel:{say:"Reading your bookings…",run:async()=>{await post("/api/lifestyle/refresh",{}).catch(()=>{});await loadTravel();}}};
function ptrEl(){const v=$("#v-"+tab());let p=$("#ptr");
  if(!p||p.parentElement!==v){p?.remove();p=document.createElement("div");p.id="ptr";p.innerHTML=`<div class="ptr-in">${yolkee(30,"idle")}<small>Pull to refresh</small></div>`;v.prepend(p);}return p;}
const ptrOpen=(p,h,anim)=>{p.style.transition=anim?"height .25s cubic-bezier(.2,.8,.2,1)":"none";p.style.height=h+"px";};
function onHome(){return !!PULL[tab()]&&!S.offView&&!document.querySelector(".sheet");}
async function homeRefresh(){
  const job=PULL[tab()]; if(REFRESHING||!job)return; REFRESHING=true;
  let p=ptrEl(); p.classList.add("show","busy"); ptrOpen(p,64,true); p.querySelector("small").textContent=job.say;
  try{await job.run();}catch(e){toast(e.message);}
  p=ptrEl(); ptrOpen(p,0,true); p.classList.remove("busy"); setTimeout(()=>p.classList.remove("show"),250); REFRESHING=false;
}
(function pull(){let y0=null,dy=0;
  addEventListener("touchstart",e=>{y0=(onHome()&&scrollY<=0&&!REFRESHING)?e.touches[0].clientY:null;dy=0;},{passive:true});
  addEventListener("touchmove",e=>{if(y0==null)return;dy=e.touches[0].clientY-y0;if(dy<=0)return;const p=ptrEl();
    p.classList.add("show");ptrOpen(p,Math.min(dy,140)*.5,false);p.querySelector("small").textContent=dy>80?"Release to refresh":"Pull to refresh";},{passive:true});
  addEventListener("touchend",()=>{if(y0==null)return;const go=dy>80;y0=null;if(go)homeRefresh();else{const p=$("#ptr");if(p){ptrOpen(p,0,true);setTimeout(()=>p.classList.remove("show"),250);}}});
})();

/* ---------- daily report: what you did, what's next, what you spent ---------- */
function fmtMoney(n){return "$"+(+n||0).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});}
function reportHTML(r){   // a short, warm note, like a message from a friend
  const ev=r.kind==="evening", when=new Date(r.date+"T12:00").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"});
  const paras=String(r.letter||r.summary||"").split(/\n\s*\n/).map(x=>x.trim()).filter(Boolean);
  return `<div class="rp ${ev?"eve":"morn"}"><div class="rp-top">${yolkee(46,ev?"sleep":"happy")}<div><b>${ev?"Good evening":"Good morning"}</b><small>${esc(when)}</small></div></div>
    ${paras.map(p=>`<p>${esc(p)}</p>`).join("")}<div class="rp-sign">${esc(name())}</div></div>
`;
}
async function reportSheet(id){
  let r; try{r=await api("/api/reports/"+encodeURIComponent(id));}catch(e){toast(e.message);return;}
  try{store.set("yolkee.repSeen",r.id);}catch{} repSeen(r.id); updateBadges();
  sheet({title:"",left:"Done",body:reportHTML(r)});
  const box=$("#needsYou"); if(box){box.innerHTML=needsYouHTML();bindNeedsYou(box);}
}
function reportRow(){const r=homeNow().report; if(!r||store.get("yolkee.repSeen")===r.id) return "";
  return `<button class="row tap ny-row ny-report ${r.kind==="evening"?"rp-eve":"rp-morn"}" data-report="${esc(r.id)}"><span class="txt"><b><span class="ny-ic">${I('<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h5"/>')}</span>${r.kind==="evening"?"Your evening report":"Your morning report"}</b><small>${esc(r.summary||"")}</small></span>${CHEV}</button>`;}

/* ---------- Inbox: email, texts and calls in one place. What needs you on top, everything screened today below ---------- */
async function loadInbox(){
  const el=$("#v-inbox");
  if(!$("#needsYou")&&!S.watchStats) await loadImportant();
  if(!$("#needsYou")){el.innerHTML=`<div class="large">Inbox</div><div id="inboxLive">${liveHTML()}</div><div id="needsYou">${needsYouHTML()}</div><div id="mailRec"></div><div id="sendFrom"></div>`;bindNeedsYou($("#needsYou"));}
  await Promise.all([loadImportant(),loadHome(),loadMailRec()]);
}
// Where today's messages came from. App icons are the real ones from your Mac; email services use their own site icon.
const SRC_META={gmail:["Gmail",{site:"gmail.com"}],icloud:["iCloud",{site:"icloud.com"}],outlook:["Outlook",{site:"outlook.com"}],
  yahoo:["Yahoo",{site:"mail.yahoo.com"}],linkedin:["LinkedIn",{site:"linkedin.com"}],x:["X",{site:"x.com"}],mail:["Mail",{mac:"mail"}],messages:["Messages",{mac:"messages"}],calls:["Calls",{mac:"phone"}]};
const SRC_FALL={mail:["#1a8cff",'<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7l8.5 6 8.5-6"/>'],
  messages:["#34c759",'<path d="M12 4C7 4 3 7.2 3 11.2c0 2.2 1.2 4.2 3.2 5.5L5.5 20l3.6-1.8c.9.2 1.9.3 2.9.3 5 0 9-3.2 9-7.3S17 4 12 4z"/>'],
  calls:["#34c759",'<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z"/>']};
function srcIcon(k,sz){const m=(SRC_META[k]||SRC_META.mail)[1], f=SRC_FALL[k]||SRC_FALL[m.mac==="phone"?"calls":"mail"], st=sz?`style="width:${sz}px;height:${sz}px"`:"";
  if(m.mac&&!(S.st?.mac_icons&&!S.st.mac_icons.includes(m.mac)))   // Apple's own icon from your Mac (always tried); a plain tile only if it can't load
    return `<span class="src-ic tile" style="background:${f[0]}${sz?`;width:${sz}px;height:${sz}px`:""}">${I(f[1])}<img class="ovl" alt="" src="/api/mac-icon/${m.mac}" onload="const p=this.parentNode;if(p){p.style.background='none';p.classList.add('mac')}" onerror="this.remove()"></span>`;
  if(m.site)return `<span class="src-ic site" ${st}><img alt="" src="/api/site-icon/${encodeURIComponent(m.site)}" onerror="this.parentNode.classList.add('none');this.remove()"><i>${esc((SRC_META[k]||["?"])[0][0])}</i></span>`;
  return `<span class="src-ic tile" data-c="${f[0]}" style="background:${f[0]}${sz?`;width:${sz}px;height:${sz}px`:""}">${I(f[1])}</span>`;}


/* ---------- the letter on Home: this morning's (until 2 PM) or tonight's, there to read when you open the app,
   with the morning show one tap away. Read it here; it's also in Chat ---------- */
function meetingHTML(){const m=S.home?.meeting;if(!m||!m.join||(m.end&&new Date(m.end)<=Date.now()))return "";   // over: gone, a hard ruleconst st=new Date(m.start),mins=Math.round((st-Date.now())/6e4);
  const when=mins>1?`in ${mins} min`:mins>=-1?"starting now":"on now";
  return `<a class="lt join-now" href="${esc(m.join.url)}" target="_blank" rel="noopener"><span class="lt-row"><span class="lt-i join-ic">${I(VIDEO_I)}</span><span class="lt-t"><b>${esc(m.title)}</b><small>${esc(when)} · ${esc(m.join.app)}</small></span></span><span class="join-pill big"${m.join.register?" data-reg":""}>${m.join.register?"Register":"Join"}</span></a>`;}
function letterHTML(){const r=homeNow().report;if(!r||!r.letter)return "";
  const h=new Date().getHours();if(r.kind==="morning"&&h>=14)return "";
  return `<div class="lt ${r.kind}"><button class="lt-row" id="ltOpen"><span class="lt-i">${I(LETTER_I)}</span>
      <span class="lt-t"><b>${esc(r.kind==="evening"?"Your evening letter":"Your morning letter")}</b><small>${esc(r.summary||"")}</small></span>${CHEV}</button>
    ${r.show?`<button class="lt-play" id="ltShow" aria-label="Play the morning show">${I(podPlaying(r.show.date)?PAUSE_I:PLAY_I)}</button>`:""}</div>`;}
const LETTER_I='<rect x="3" y="5.5" width="18" height="13" rx="2.5"/><path d="M3.5 7.5 12 13l8.5-5.5"/>';
const podPlaying=day=>!!(POD.audio&&!POD.audio.paused&&(day==null||POD.audio.dataset.date===day));   // no day: any show
function podIcons(){   // every play button for the show says whether it's playing (Home's row, the letter, News)
  document.querySelectorAll("#ltShow,#lsShow").forEach(b=>{const r=homeNow().report;const on=!!(r?.show&&podPlaying(r.show.date));const svg=b.querySelector("svg");
    if(svg)svg.outerHTML=I(on?PAUSE_I:PLAY_I);b.setAttribute("aria-label",on?"Pause the morning show":"Play the morning show");});}
function letterParas(t){return t.split(/\n\n+/).filter(Boolean).map(x=>x.split("\n").every(l=>/^\s*[-•]\s/.test(l))?`<ul>${x.split("\n").map(l=>`<li>${esc(l.replace(/^\s*[-•]\s*/,""))}</li>`).join("")}</ul>`:`<p>${esc(x).replace(/\n/g,"<br>")}</p>`).join("");}
function letterSheet(r){
  const eve=r.kind==="evening"&&(r.parts?.hello||r.done?.length||r.did?.length||r.events?.length||r.body);
  const body=eve?eveningPage(r):r.kind==="morning"&&(r.parts?.hello||r.sleep||r.events?.length||r.news?.length)?morningPage(r):`<div class="lt-read">
    ${r.show?`<button class="lt-show" id="lsShow">${I(PLAY_I)}<span><b>Morning Show</b><small>${esc(r.show.title)} · ${r.show.min} min</small></span></button>`:""}
    <div class="lt-paper">${letterParas(r.letter)}<div class="lt-sign">${yolkee(34,"happy")}<span>${esc(name())}</span></div></div></div>`;
  sheet({title:"",left:"Done",body,onOpen:(el,close)=>{el.classList.add("lt-sheet");if(eve)el.classList.add("eve");
    el.querySelectorAll("[data-mpnews]").forEach(n=>n.onclick=e=>{e.stopPropagation();const x=r.news[+n.dataset.mpnews],it=(BR.d?.items||[]).find(y=>y.title===x.title);   // the story itself
      close();setTimeout(()=>it?readStory({id:it.id,title:it.title,link:it.url,source:it.source,ts:Date.now()/1000}):nav("#/news"),300);});
    el.querySelectorAll("[data-mpgo]").forEach(n=>n.onclick=e=>{if(e.target.closest("a,[data-mpnews],#lsShow"))return;e.stopPropagation();const to=n.dataset.mpgo;close();setTimeout(()=>nav(to),300);});   // every part leads to its page
    const s=el.querySelector("#lsShow");if(s)s.onclick=()=>podToggle({date:r.show.date,url:r.show.url,title:r.show.title});}});}
/* the morning letter, designed: the same warm page whichever AI wrote the words. The facts come from the Mac
   (sleep, calendar, plans, bills, news); the AI only adds a few short lines (hello, sleep, day, news, wish) */
function morningPage(r){const P=r.parts||{},sl=r.sleep||{},n=sl.numbers||{},u=sl.your_usual||{};
  const hm=h=>`${Math.floor(h)}h ${String(Math.round((h%1)*60)).padStart(2,"0")}m`;
  const day=new Date((r.date||ymd(new Date()))+"T12:00").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"});
  const wx=String(r.weather||""), cold=/snow|freez/i.test(wx), wet=/rain|shower|drizzle|storm/i.test(wx);
  const rd=n.readiness, tone=rd==null?"":rd>=85?"good":rd>=70?"ok":"low";
  const items=[...(r.events||[]).map(e=>({t:e.time,x:e.title,w:e.where,j:e.join,jr:e.register})),...(r.plans||[]).map(p=>({t:"",x:p}))];
  const bill=b=>{const d=new Date(b.due+"T12:00"),today=b.due===ymd(new Date());return `<span class="mp-chip" data-mpgo="#/money">${I(CARD_I)}${esc(b.what)}${b.minimum?` · $${Math.round(b.minimum)}`:""} · ${today?"due today":"due "+d.toLocaleDateString("en-US",{weekday:"short"})}</span>`;};
  const sleepLine=P.sleep||(sl.how_to_take_today||[])[0]||"";
  return `<div class="mp">
    <div class="mp-hero"><div class="mp-sun"></div><small>${esc(day)}</small><h1>Good morning, ${esc(S.youName||"")}</h1>${P.hello?`<p>${esc(P.hello)}</p>`:""}
      ${wx?`<span class="mp-wx">${I(wet?'<path d="M7 15a4 4 0 1 1 .8-7.9A5 5 0 0 1 17.5 9 3.5 3.5 0 0 1 17 16H7z"/><path d="M9 19l-1 2M13 19l-1 2M17 19l-1 2"/>':cold?'<path d="M12 2v20M4 6l16 12M20 6 4 18"/>':SUN_I)}${esc(wx)}</span>`:""}</div>
    ${n.sleep!=null||rd!=null?`<div class="mp-card mp-tap" data-mpgo="#/health"><div class="mp-h">${I(MOON_I)}<b>Last night</b>${CHEV}</div>
      <div class="mp-sleep">${rd!=null?`<div class="mp-ring ${tone}" style="--p:${Math.min(100,rd)}"><b>${Math.round(rd)}</b><small>Readiness</small></div>`:""}
        <div class="mp-sl">${n.sleep!=null?`<b>${hm(n.sleep)}</b><span>asleep${u.sleep?` · usual ${hm(u.sleep)}`:""}</span>`:""}${n.sleepscore!=null?`<span>Sleep score ${Math.round(n.sleepscore)}</span>`:""}${n.hrv!=null?`<span>HRV ${Math.round(n.hrv)} ms</span>`:""}</div></div>
      ${sleepLine?`<p class="mp-note">${esc(sleepLine)}</p>`:""}</div>`:""}
    <div class="mp-card mp-tap" data-mpgo="#/calendar"><div class="mp-h">${I(SUN_I)}<b>Today</b>${CHEV}</div>${P.day?`<p class="mp-note">${esc(P.day)}</p>`:""}
      ${items.length?`<div class="mp-tl">${items.map(i=>`<div class="mp-ev"><span class="mp-t">${esc(i.t||"·")}</span><span><b>${esc(i.x)}</b>${i.w?`<small>${esc(i.w)}</small>`:""}</span>${i.j?`<a class="join-pill" href="${esc(i.j)}" target="_blank" rel="noopener"${i.jr?" data-reg":""}>${i.jr?"Register":"Join"}</a>`:""}</div>`).join("")}</div>`:`<p class="mp-free">Nothing on the calendar: the day is yours.</p>`}
      ${(r.bills||[]).length?`<div class="mp-chips">${r.bills.map(bill).join("")}</div>`:""}</div>
    ${(r.news||[]).length?`<div class="mp-card mp-tap" data-mpgo="#/news"><div class="mp-h">${I('<rect x="3" y="4.5" width="18" height="15" rx="2"/><path d="M7 9h10M7 13h10M7 17h6"/>')}<b>Worth knowing</b>${CHEV}</div>
      ${r.news.slice(0,3).map((x,i)=>`<div class="mp-news" data-mpnews="${i}"><i style="--c:${["#ff9f0a","#0a84ff","#bf5af2"][i%3]}"></i><span><b>${esc(x.title)}</b><small>${esc((P.news||[])[i]||x.why_it_matters||"")}</small></span></div>`).join("")}</div>`:""}
    ${r.show?`<button class="lt-show mp-show" id="lsShow">${I(PLAY_I)}<span><b>Your morning show</b><small>${esc(r.show.title)} · ${r.show.min} min</small></span></button>`:""}
    <div class="mp-end"><p>${esc(P.wish||"Have a lovely day.")}</p><div class="lt-sign">${yolkee(36,"happy")}<span>${esc(name())}</span></div></div></div>`;}
/* the evening letter, designed: how today went, the body's day and when to sleep, what's first tomorrow, good
   night. The facts come from the Mac; the AI adds only a few short lines (hello, day, rest, tomorrow, wish) */
function eveningPage(r){const P=r.parts||{},b=r.body||{};
  const day=new Date((r.date||ymd(new Date()))+"T12:00").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"});
  const done=[...(r.done||[]).map(e=>({t:e.time,x:e.title,w:e.where})),...(r.did||[]).map(x=>({t:"",x}))].slice(0,6);
  const nxt=(r.events||[]).slice(0,4).map(e=>({t:e.time,x:e.title,w:e.where,j:e.join,jr:e.register}));
  const ev=i=>`<div class="mp-ev"><span class="mp-t">${esc(i.t||"✓")}</span><span><b>${esc(i.x)}</b>${i.w?`<small>${esc(i.w)}</small>`:""}</span>${i.j?`<a class="join-pill" href="${esc(i.j)}" target="_blank" rel="noopener"${i.jr?" data-reg":""}>${i.jr?"Register":"Join"}</a>`:""}</div>`;
  const money=r.spent!=null?`$${Number(r.spent).toLocaleString("en-US",{maximumFractionDigits:0})}`:"";
  const steps=b.steps!=null?`${Number(b.steps).toLocaleString("en-US")}`:"";
  return `<div class="mp eve">
    <div class="mp-hero"><div class="mp-moon"></div><small>${esc(day)}</small><h1>Good evening, ${esc(S.youName||"")}</h1>${P.hello?`<p>${esc(P.hello)}</p>`:""}</div>
    ${done.length||P.day?`<div class="mp-card mp-tap" data-mpgo="#/calendar"><div class="mp-h">${I(SUN_I)}<b>Today</b>${CHEV}</div>${P.day?`<p class="mp-note">${esc(P.day)}</p>`:""}
      ${done.length?`<div class="mp-tl">${done.map(ev).join("")}</div>`:""}</div>`:""}
    ${money?`<div class="mp-card mp-tap" data-mpgo="#/money"><div class="mp-h">${I(CARD_I)}<b>Spent today</b>${CHEV}</div>
      <div class="mp-big">${esc(money)}</div>${(r.spent_on||[]).length?`<div class="mp-chips">${r.spent_on.map(x=>`<span class="mp-chip">${esc(x.what)} · $${Math.round(x.amount)}</span>`).join("")}</div>`:""}</div>`:""}
    ${steps||b.bed||P.rest?`<div class="mp-card mp-tap" data-mpgo="#/health"><div class="mp-h">${I(MOON_I)}<b>Winding down</b>${CHEV}</div>
      <div class="mp-sleep">${steps?`<div class="mp-sl"><b>${esc(steps)}</b><span>steps today${b.usual_steps?` · usual ${Number(b.usual_steps).toLocaleString("en-US")}`:""}</span></div>`:""}
        ${b.bed?`<div class="mp-sl"><b>${esc(b.bed)}</b><span>in bed for a full night${b.wake?` · up at ${esc(b.wake)}`:""}</span></div>`:""}</div>
      ${P.rest?`<p class="mp-note">${esc(P.rest)}</p>`:""}</div>`:""}
    ${nxt.length||P.tomorrow?`<div class="mp-card mp-tap" data-mpgo="#/calendar"><div class="mp-h">${I('<path d="M3 17h18M6 17a6 6 0 0 1 12 0"/><path d="M12 5v2M4.6 9.6l1.4 1.4M19.4 9.6 18 11"/>')}<b>Tomorrow</b>${CHEV}</div>
      ${P.tomorrow?`<p class="mp-note">${esc(P.tomorrow)}</p>`:""}${nxt.length?`<div class="mp-tl">${nxt.map(ev).join("")}</div>`:""}
      ${r.weather?`<div class="mp-chips"><span class="mp-chip">${esc(r.weather)}</span></div>`:""}</div>`:""}
    <div class="mp-end"><p>${esc(P.wish||"Sleep well.")}</p><div class="lt-sign">${yolkee(36,"sleep")}<span>${esc(name())}</span></div></div></div>`;}
function bindLetter(){const b=$("#homeLetter");if(!b)return;const r=homeNow().report;
  const o=b.querySelector("#ltOpen");if(o)o.onclick=()=>letterSheet(r);
  const s=b.querySelector("#ltShow");if(s)s.onclick=e=>{e.stopPropagation();podToggle({date:r.show.date,url:r.show.url,title:r.show.title});};}
/* Home, under the sky: a dark card that opens a new chat, and a ring for last night's sleep (tap: Health) */
function ykCardHTML(){const op=S.home?.opener||"Ask me anything, or tell me what to do.";
  return `<div class="section yk-sec"><button class="yk-card" id="ykCard"><span class="yk-orb">${yolkee(36,"happy")}</span><span class="yk-t"><b>Ask ${esc(name())}</b><small>${esc(op)}</small></span><span class="yk-go">${I('<path d="M7 17L17 7M9 7h8v8"/>')}</span></button></div>`;}
function bodyRingHTML(){const b=S.home?.body;if(!b||(b.sleep==null&&b.steps==null))return "";
  const hm=h=>`${Math.floor(h)}h ${String(Math.round((h%1)*60)).padStart(2,"0")}m`, goal=b.usual||8;
  const p=b.sleep!=null?Math.min(100,Math.round(b.sleep/goal*100)):0, r=b.readiness;
  const tile=(ic,v,l)=>`<div class="bd-tile"><span class="bd-ic">${I(ic)}</span><span><b>${esc(v)}</b><small>${esc(l)}</small></span></div>`;
  return `<div class="section"><button class="bd-card" data-bdgo="#/health">
    ${b.sleep!=null?`<div class="bd-ring" style="--p:${p}"><b>${hm(b.sleep)}</b><small>Last night</small></div>`:""}
    <div class="bd-side">${b.usual?tile(MOON_I,hm(b.usual),"Your usual"):""}${r!=null?tile('<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',String(Math.round(r)),r>=85?"Ready to push":r>=70?"Readiness":"Go easy today"):""}${b.steps!=null?tile('<path d="M3 12h4l3-8 4 16 3-8h4"/>',Number(b.steps).toLocaleString("en-US"),"Steps today"):""}</div></button></div>`;}
document.addEventListener("click",e=>{if(e.target.closest("#ykCard")){newChat();return;}const g=e.target.closest("[data-bdgo]");if(g)nav(g.dataset.bdgo);});
