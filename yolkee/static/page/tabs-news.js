/* ---------- your tab order: drag in the Mac's sidebar; the first 6 are the iPhone's tab bar, the rest under More ---------- */
// One fixed order everywhere. iPhone tab bar: Inbox · Calendar · Health · Chat · Goals · Finance · Profile; the rest in the drawer.
const TAB_DEFAULT=["home","chat","yolkee","tasks","mac","inbox","calendar","notes","drive","health","mac","yolkee","food","shopping","travel","goals","friends","news","money","accounts"];
// Mac sidebar: the five you live in, then everything else under More (folded until you open it)
const TAB_MAIN=["home","chat","yolkee"];   // the three you live in; every other page is one list below (Mac) or the drawer (iPhone)
const TAB_GROUPS=[["tasks","mac","inbox","calendar","notes","drive"],["health","money","food","shopping","travel"],["goals","friends","news"],["accounts"]];
const TAB_LABEL={home:"Home",tasks:"Routines",dev:"Developer",chat:"Chat",inbox:"Inbox",calendar:"Calendar",notes:"Notes",drive:"Drive",health:"Health",money:"Finance",shopping:"Shopping",food:"Food",yolkee:"Profile",goals:"Goals",friends:"People",travel:"Travel",news:"News",insurance:"Insurance",mac:"Browser",accounts:"Accounts"};
const PHONE_OK=k=>k!=="mac";   // no Browser on the iPhone (your Mac's screen is under Profile → Your Mac)
let TAB_ORDER=[...TAB_DEFAULT];
function tabOrder(){return [...TAB_DEFAULT];}   // fixed: the same order for everyone, always
// iPhone: five tabs to start (Inbox · Calendar · Chat · Health · Profile), everything else in a drawer from the left
// iPhone tab bar: yours to build (long-press a tab): up to 6, plus Profile, always last
const BAR_DEFAULT=["chat","inbox","calendar","health"], BAR_MAX=6;   // everyone starts here; yours is kept on the Mac (tabs.json) through every update
let BAR=(()=>{try{const v=JSON.parse(localStorage.getItem("yolkee.bar")||"null");return Array.isArray(v)?v:null;}catch{return null;}})();
// Chat always sits in the middle of the bar, Profile always last
// iPhone: three tabs, the same for everyone (Home · Chat · Profile); every other page is in the drawer (swipe in from the left)
function phoneBar(){return ["home","chat","yolkee"];}
const FIXED_TAB=k=>phoneBar().includes(k);   // the three tabs stay where they are
// Home pins: up to 6 pages you keep on Home (hold one in the drawer, or right-click it in the Mac's sidebar). Kept on
// the Mac (tabs.json), the same on every device.
const PINS_MAX=6;
function homePins(){return (BAR||[]).filter(k=>TAB_DEFAULT.includes(k)&&!phoneBar().includes(k)).slice(0,PINS_MAX);}
async function saveBar(b){BAR=b;try{localStorage.setItem("yolkee.bar",JSON.stringify(b));}catch{}applyTabOrder();if($("#drawer"))drawDrawer();homePinsPaint();
  try{await post("/api/tabs",{order:b});}catch(e){toast(e.message);}}
function tabMenu(k){   // hold a page: add it to Home (or take it off)
  const nm=TAB_LABEL[k]||k, pins=homePins();
  if(FIXED_TAB(k)||!TAB_LABEL[k])return;
  if(pins.includes(k))return actionSheet({title:nm,actions:[{label:"Remove from Home",style:"destructive",fn:()=>saveBar(pins.filter(x=>x!==k))},{label:"Cancel",style:"cancel"}]});
  if(pins.length<PINS_MAX)return actionSheet({title:nm,actions:[{label:"Add to Home",fn:()=>{closeDrawer();saveBar([...pins,k]);toast(`${nm} is on Home`,true);}},{label:"Cancel",style:"cancel"}]});
  actionSheet({title:`Add ${nm} to Home`,message:`Home holds ${PINS_MAX}. Which one should it replace?`,
    actions:[...pins.map(x=>({label:`Instead of ${TAB_LABEL[x]||x}`,fn:()=>{closeDrawer();saveBar(pins.map(y=>y===x?k:y));}})),{label:"Cancel",style:"cancel"}]});
}
// the pins on Home: plain tiles (the page's own icon, its name); hold one to take it off
// your own tabs join them when it's their time (On Home: weekends, mornings…), first, in their own color
function homePinsHTML(){const P=homePins(),C=CT.list.filter(t=>t.due);if(!P.length&&!C.length)return `<p class="hp-hint">Hold any page in the menu to add it here.</p>`;
  const ic=k=>(document.querySelector(`.side [data-nav="${k}"] svg`)||document.querySelector(`.tabs .tab[data-tab="${k}"] svg`))?.outerHTML||"";
  return `<div class="hp-grid">${C.map(t=>`<a class="hp-t ct" href="#/t/${t.id}" style="--c:${ctColor(t)}">${I(CT.icons[t.icon]||"")}<span>${esc(t.title)}</span></a>`).join("")}${P.map(k=>`<a class="hp-t" href="#/${k}" data-pin="${k}">${ic(k)}<span>${esc(TAB_LABEL[k]||k)}</span></a>`).join("")}</div>`;}
function homePinsPaint(){const b=$("#homePins");if(b)b.innerHTML=homePinsHTML();try{paintTabDots();}catch{}}
document.addEventListener("contextmenu",e=>{const r=e.target.closest?.(".side .navrow[data-nav], .hp-t");if(!r)return;e.preventDefault();tabMenu(r.dataset.nav||r.dataset.pin);});   // Mac: right-click
(function tabLongPress(){   // long-press a tab: in the bar, pick it up and slide it left or right (lift it up to send it
  // to the sidebar; let go without moving for the menu). In the sidebar: the menu to bring it to the bar.
  let t=null,fired=false,x0=0,y0=0,drag=null;
  const target=e=>e.target.closest?.(".tabs .tab[data-tab], #drawer .dr-list .dr-row, .hp-t");
  const keyOf=el=>el.dataset.tab||el.dataset.pin||(el.getAttribute("href")||"").slice(2);
  const pick=el=>{const bar=el.closest(".tabs"),tabs=[...bar.querySelectorAll(":scope > .tab[data-tab]:not(.pt-off)")];
    drag={el,k:el.dataset.tab,tabs,mid:tabs.map(x=>{const r=x.getBoundingClientRect();return r.left+r.width/2;}),dx:0,dy:0};
    bar.classList.add("arranging");el.classList.add("lifted");};
  const others=()=>drag.tabs.filter(t=>!FIXED_TAB(t.dataset.tab)&&t!==drag.el);   // Chat stays in the middle, Profile last
  const midOf=t=>drag.mid[drag.tabs.indexOf(t)];
  const slot=x=>others().filter(t=>midOf(t)<x).length;   // where it would land among the others
  const end=()=>{if(!drag)return;const {el,k,dx,dy}=drag,bar=el.closest(".tabs"),to=slot(midOf(el)+dx);bar?.classList.remove("arranging");
    el.classList.remove("lifted");el.style.transform="";drag.tabs.forEach(x=>x.style.transform="");drag=null;
    if(Math.abs(dx)<8&&Math.abs(dy)<8)return tabMenu(k);
    const cur=phoneBar().filter(x=>!FIXED_TAB(x));
    if(dy<-60){saveBar(cur.filter(x=>x!==k));toast(`${TAB_LABEL[k]||k} is in the sidebar now`,true);return;}
    const next=cur.filter(x=>x!==k);next.splice(to,0,k);
    if(next.join()!==cur.join()){saveBar(next);try{navigator.vibrate?.(8);}catch{}}};
  document.addEventListener("touchstart",e=>{const el=target(e);if(!el)return;fired=false;x0=e.touches[0].clientX;y0=e.touches[0].clientY;
    clearTimeout(t);t=setTimeout(()=>{fired=true;try{navigator.vibrate?.(10);}catch{}
      if(el.matches(".tabs .tab[data-tab]")&&!FIXED_TAB(el.dataset.tab))pick(el);else tabMenu(keyOf(el));},420);},{passive:true});
  document.addEventListener("touchmove",e=>{
    if(drag){e.preventDefault();drag.dx=e.touches[0].clientX-x0;drag.dy=Math.min(0,e.touches[0].clientY-y0);
      drag.el.style.transform=`translate(${drag.dx}px,${drag.dy}px) scale(1.12)`;
      const from=drag.tabs.indexOf(drag.el),to=slot(midOf(drag.el)+drag.dx);
      const w=drag.tabs.length>1?drag.mid[1]-drag.mid[0]:60;   // the others step aside to show where it goes
      others().forEach((t,n)=>{t.style.transform=n<from&&n>=to?`translateX(${w}px)`:n>=from&&n<to?`translateX(${-w}px)`:"";});
      return;}
    if(t&&(Math.abs(e.touches[0].clientX-x0)>10||Math.abs(e.touches[0].clientY-y0)>10)){clearTimeout(t);t=null;}},{passive:false});
  document.addEventListener("touchend",()=>{clearTimeout(t);t=null;end();},{passive:true});
  document.addEventListener("touchcancel",()=>{clearTimeout(t);t=null;end();},{passive:true});
  document.addEventListener("click",e=>{if(fired&&target(e)){e.preventDefault();e.stopPropagation();fired=false;}},true);
  document.addEventListener("contextmenu",e=>{if(target(e))e.preventDefault();},true);
})();
function phoneRest(){const top=[...phoneBar(),...homePins()],r=TAB_ORDER.filter(PHONE_OK).filter(k=>!top.includes(k));   // what's on Home isn't in the drawer too; Notes never leads it
  return r.includes("notes")?[...r.filter(k=>k!=="notes"),"notes"]:r;}
let DR_CHATS=false;   // the drawer's chats start folded, every time it opens
function applyTabOrder(){
  const first=document.querySelector(".side .navrow[data-nav]"); if(first){const par=$("#side"), rows=[...par.querySelectorAll(".navrow[data-nav]")];
    par.querySelectorAll(".nav-cut,.nav-gap,.side-more,#moreFold").forEach(x=>{if(x.classList.contains("side-more"))[...x.children].forEach(c=>par.appendChild(c));x.remove();});
    const anchor=par.querySelector("#navCustom");
    TAB_MAIN.forEach(k=>{const r=rows.find(x=>x.dataset.nav===k);if(r){r.draggable=false;par.insertBefore(r,anchor);}
      if(k==="chat"){let h=par.querySelector("#navHist");if(!h){h=document.createElement("a");h.id="navHist";h.className="navsub";h.href="#/chats";h.textContent="History";}par.insertBefore(h,anchor);}});
    const fold=document.createElement("button");fold.id="moreFold";fold.className="side-morebtn";fold.innerHTML='<span class="chev-s">›</span> More';
    const more=document.createElement("div");more.className="side-more";
    par.insertBefore(fold,anchor);par.insertBefore(more,anchor);
    TAB_GROUPS.forEach(g=>{                                                  // one list, no lines between groups
      g.forEach(k=>{const r=rows.find(x=>x.dataset.nav===k);if(r){r.draggable=false;r.hidden=homePins().includes(k);more.appendChild(r);}});});   // pinned on Home: not listed here too
    const dv=rows.find(x=>x.dataset.nav==="dev");if(dv)more.appendChild(dv);
    let open=false;try{open=localStorage.getItem("yolkee.more")==="1";}catch{}
    const set=o=>{par.classList.toggle("more-open",o);try{localStorage.setItem("yolkee.more",o?"1":"0");}catch{}};
    set(open||rows.some(r=>r.parentNode===more&&r.classList.contains("active")));
    fold.onclick=()=>set(!par.classList.contains("more-open"));}
  const bar=document.querySelector(".tabs"); if(!bar)return;
  const top=phoneBar();
  bar.querySelectorAll(":scope > .tab[data-tab]").forEach(t=>t.classList.toggle("pt-off",!top.includes(t.dataset.tab)));
  top.forEach(k=>{const t=bar.querySelector(`:scope > .tab[data-tab="${k}"]`);if(t)bar.appendChild(t);});
  bar.querySelector("#tabMore")?.remove();
  if($("#drawer"))drawDrawer();
}
function drawDrawer(){
  const dr=$("#drawer");if(!dr)return;const t=tab();
  dr.querySelector(".dr-list").innerHTML=CT.list.map(c=>`<a class="dr-row ${location.hash==="#/t/"+c.id?"on":""}" href="#/t/${c.id}">${I(CT.icons[c.icon]||"")}<span>${esc(c.title)}</span></a>`).join("")+`<a class="dr-row" href="#" id="drSpace">${I('<path d="M12 5v14M5 12h14"/>')}<span>Create space</span></a>`+[...phoneRest(),...(S.devm?.on?["dev"]:[])].map(k=>{const ic=document.querySelector(`.tabs .tab[data-tab="${k}"] svg`)||document.querySelector(`[data-nav="${k}"] svg`);
    return `<a class="dr-row ${t===k?"on":""}" href="#/${k}">${ic?ic.outerHTML:""}<span>${esc(TAB_LABEL[k]||k)}</span>${k==="inbox"?'<i class="badge" id="drInboxBadge" hidden></i>':k==="dev"?'<i class="badge" id="drDevBadge" hidden></i>':""}</a>`;}).join("");
  const C=(S.chats||[]).slice(0,8), G=(S.groups||[]).slice(0,6);
  const un=C.reduce((n,c)=>n+(unreadOf(c)||0),0);
  dr.querySelector(".dr-chats").innerHTML="";updateBadges();   // conversations: tap Chat in the tab bar again for History (not repeated here)
  dr.querySelectorAll(".dr-row").forEach(a=>a.onclick=()=>closeDrawer());
  const sp=dr.querySelector("#drSpace");if(sp)sp.onclick=e=>{e.preventDefault();closeDrawer();ctNew(null);};
  try{paintTabDots();}catch{}
}
function openDrawer(){
  let dr=$("#drawer");
  if(!dr){dr=document.createElement("div");dr.id="drawer";dr.className="drawer";
    dr.innerHTML=`<div class="dr-scrim"></div><nav class="dr-panel"><div class="dr-head">${yolkee(34,"happy")}<b>${esc(name())}</b></div><div class="dr-list"></div><div class="dr-chats"></div></nav>`;
    document.body.appendChild(dr);dr.querySelector(".dr-scrim").onclick=closeDrawer;
    let x0=null;dr.addEventListener("touchstart",e=>{x0=e.touches[0].clientX;},{passive:true});
    dr.addEventListener("touchend",e=>{if(x0!=null&&x0-e.changedTouches[0].clientX>60)closeDrawer();x0=null;},{passive:true});}
  DR_CHATS=false;drawDrawer();requestAnimationFrame(()=>dr.classList.add("open"));Promise.all([loadChats(),loadGroups()]).then(drawDrawer).catch(()=>{});
}
function closeDrawer(){$("#drawer")?.classList.remove("open");}
(function composerSpace(){   // the chat always leaves room for whatever floats at the bottom (field, hint, tab bar)
  const comp=$("#composer"); if(!comp) return;
  let K=0;   // how far the field sits above the bottom while the keyboard is up
  const set=()=>{document.body.classList.toggle("chatdock",!comp.hidden);if(comp.hidden)return;
    const R=document.documentElement.style, r=comp.getBoundingClientRect(), up=document.body.classList.contains("kb");R.setProperty("--compH",Math.round(r.height)+"px");
    const bar=document.body.classList.contains("chatdock")&&!up?$("#tabs"):null, bt=bar&&!bar.hidden?bar.getBoundingClientRect().top:0;
    // with the keyboard up, room is made for where the field is going, not where it is mid-way: the chat can follow it all the way
    let top=up?innerHeight-K-r.height:bt>0?Math.min(bt,r.top):r.top;
    const ar=$("#askRow");if(ar&&!ar.hidden&&!up){const at=ar.getBoundingClientRect().top;if(at>0)top=Math.min(top,at);}   // the shortcuts above the dock too
    if(top>0)R.setProperty("--compSpace",Math.max(0,innerHeight-top)+"px");};
  try{new ResizeObserver(set).observe(comp);}catch{} addEventListener("resize",set); setInterval(set,1500);
  // iPhone keyboard: the field rides on top of it (like Messages); the tab bar steps aside
  const vv=window.visualViewport; if(!vv) return;
  // While the keyboard comes and goes, what you were reading stays right above the field: the chat moves exactly
  // as far as the field does (it never jumps to the end, so the start of an answer doesn't slide away up top)
  let top0=null, hold=0, wait=0, nkb=null, H=0;
  const upd=()=>{const a=document.activeElement, typing=a&&(a.tagName==="TEXTAREA"||(a.tagName==="INPUT"&&!/checkbox|radio|range|file|button/.test(a.type)));
    // Typing on a phone = the keyboard is up. (A Home Screen app often shrinks the whole page for the keyboard
    // instead of overlaying it, so the overlap can be 0: the tab bar still steps aside and the field sits on the keys.)
    // Wait for the keyboard before anything moves: stepping aside first and catching up later made the field jump.
    // The keys' height is kept apart from how far the phone has panned the page: the chat only moves when the keys
    // do, so scrolling it can't pan the page, move the field and scroll it again (that loop made the screen flicker).
    const h=nkb!=null?nkb:Math.max(0,Math.round(innerHeight-vv.height)), pan=nkb!=null?0:Math.max(0,Math.round(vv.offsetTop)),
      open=typing&&(h>80||(IS_PHONE&&Date.now()>wait)), was=K, wasH=H;
    K=open?Math.max(0,h-pan):0;H=open?h:0;document.body.classList.toggle("kb",open);document.documentElement.style.setProperty("--kb",K+"px");
    document.body.style.paddingBottom=nkb&&open&&!comp.contains(a)?K+"px":"";   // a field lower down the page can still scroll clear of the keys
    document.documentElement.style.setProperty("--vvTop",(open?pan:0)+"px");set();   // the title bar stays put up top; only the chat moves
    if(nkb==null&&H!==wasH)ride(was,wasH);};   // older app builds: the page hears the keys from the visible area
  vv.addEventListener("resize",upd);vv.addEventListener("scroll",upd);
  // The iPhone app says how tall the keyboard will be, and how long it takes, as it starts to come up, and the page no
  // longer slides up under it: the field rises together with the keys in one move, like Messages. The chat isn't
  // scrolled frame by frame chasing the field: it's put where it ends up at once and glides there on the keyboard's
  // own timing, so the phone draws the keys, the field and the chat as one. (Older app builds go by the visible area above.)
  let lift=0;
  const glide=(dy,y0)=>{const m=$("#msgs");if(!m||!dy||comp.hidden||tab()!=="chat"||!(S.msgs||[]).length)return 0;
    scrollTo(0,Math.max(0,y0+dy));const moved=scrollY-y0;if(!moved)return 0;
    m.style.transition="none";m.style.transform=`translateY(${moved}px)`;m.getBoundingClientRect();   // still showing what you saw…
    m.style.transition="transform var(--kbT,.25s) var(--kbE)";m.style.transform="";   // …then moving with the field
    clearTimeout(m._kb);m._kb=setTimeout(()=>{m.style.transition="";},1200);return moved;};
  const ride=(was,wasH)=>{const y0=scrollY, mine=comp.contains(document.activeElement);
    if(H&&!wasH&&top0!=null&&mine)lift=glide(top0-(innerHeight-K-comp.getBoundingClientRect().height),y0);
    else if(H&&wasH&&mine)lift+=glide(H-wasH,y0);   // the keys grew or shrank (suggestions, emoji)
    else if(!H&&wasH){if(!dragged)glide(-lift,y0);lift=0;dragged=false;}};   // keyboard down: back where you were (unless you're scrolling)
  // Scrolling the chat while you type puts the keys away, like WeChat: a page moving under a field held up on the
  // keys made the two shake. What you typed stays in the field, and the chat isn't moved under your finger.
  let sy=null, dragged=false;
  addEventListener("touchstart",e=>{sy=document.body.classList.contains("kb")&&comp.contains(document.activeElement)&&!comp.contains(e.target)?e.touches[0].clientY:null;},{passive:true});
  addEventListener("touchmove",e=>{if(sy==null||Math.abs(e.touches[0].clientY-sy)<10)return;sy=null;dragged=true;document.activeElement.blur();},{passive:true});
  window.__yolkeeKeyboard=(h,s)=>{const R=document.documentElement, was=K, wasH=H;if(!K)top0=comp.hidden?null:comp.getBoundingClientRect().top;
    nkb=Math.max(0,Math.round(+h||0));R.classList.add("nkb");R.style.setProperty("--kbT",(s>0?Math.min(+s,1):.25)+"s");hold=Date.now()+1200;upd();ride(was,wasH);
    const a=document.activeElement;if(nkb&&a&&!comp.contains(a)&&a.getBoundingClientRect)setTimeout(()=>{const r=a.getBoundingClientRect();   // a field elsewhere stays in view
      if(r.bottom>innerHeight-nkb-12)a.scrollIntoView({block:"center",behavior:"smooth"});},300);};
  comp.addEventListener("transitionend",e=>{if(e.target===comp&&Date.now()<hold)upd();});
  addEventListener("focusin",()=>{const was=document.body.classList.contains("kb");dragged=false;hold=Date.now()+1200;if(!was)wait=Date.now()+500;   // the page shrinks instead (Home Screen app): settle after the keyboard
    if(!was)top0=comp.hidden?null:comp.getBoundingClientRect().top;upd();setTimeout(upd,80);setTimeout(upd,520);});
  addEventListener("focusout",()=>{hold=Date.now()+900;setTimeout(upd,120);});
})();

async function loadTabOrder(){TAB_ORDER=tabOrder();ctLoad();
  try{const j=await api("/api/tabs");if(Array.isArray(j.order)&&j.order.length){BAR=j.order;try{localStorage.setItem("yolkee.bar",JSON.stringify(BAR));}catch{}}}catch{}
  applyTabOrder();homePinsPaint();}   // Home's pins, now that the Mac's list is here
setTimeout(applyTabOrder,0);


/* ---------- News: sources you can read (The Guardian, your RSS feeds, your research briefing), and sites you browse
   yourself in Yolkee's browser (Yolkee doesn't read those for you) ---------- */
const BROWSE_SITES=[["LinkedIn","https://www.linkedin.com/feed/","linkedin.com"],["X","https://x.com/home","x.com"],["Reddit","https://www.reddit.com/","reddit.com"],
  ["YouTube","https://www.youtube.com/","youtube.com"],["Instagram","https://www.instagram.com/","instagram.com"],["Facebook","https://www.facebook.com/","facebook.com"]];
let NEWS={rss:{items:[],sources:[],suggested:[]},top:[]};
async function loadNews(force){   // News = Yolkee's own research on the topics you pick (no feeds that can't open)
  const el=$("#v-news");
  if(!el.querySelector("#brBox")||el.classList.contains("snap")){el.innerHTML=`<div class="large">News</div><div id="nwTop"></div><div id="podBox"></div><div id="brBox"></div><div style="height:28px"></div>`;}
  post("/api/briefing/open",{}).then(j=>j.fresh&&memDrop("/api/briefing"),()=>0).then(()=>tab()=="news"&&loadBriefing());   // newest first
  const r=await api("/api/news?only=prefs").catch(()=>({prefs:{}}));
  const top=el.querySelector("#nwTop"); if(tab()!=="news"||!top)return;
  top.innerHTML=r.prefs?.quiz_at?`<button class="nw-mine" id="nwQuiz"><span>${(r.prefs.topics||[]).map(t=>`<i>${esc(t)}</i>`).join("")||"Your topics"}</span><b>Edit</b></button>`
      :quizHero("nwQuiz",false,"What do you like to read?","Pick topics · under a minute","🗞️🔬💻🌍");
  $("#nwQuiz").onclick=()=>newsQuiz(r.prefs);
}
function newsSourceSheet(){
  const sug=NEWS.rss.suggested||[];
  sheet({title:"Add Source",left:"Cancel",body:`<div class="section" style="margin-top:12px">${sug.length?secH("Suggested"):""}<div class="list">${sug.map((x,i)=>`<button class="row tap" data-sug="${i}"><span class="txt"><b>${esc(x.name)}</b><small>${esc(x.url.split("/")[2])}</small></span><span class="val" style="color:var(--tint)">Add</span></button>`).join("")}</div></div>
    <div class="section">${secH("Your own")}<div class="me-box" style="padding:0">
      <input class="me-in" id="rsN" placeholder="Name (optional)" autocomplete="off"><input class="me-in" id="rsU" placeholder="https://… feed address" inputmode="url" autocapitalize="off" autocorrect="off" spellcheck="false" style="margin-top:8px">
      <button class="hs-go" id="rsGo" style="margin-top:12px">Add</button></div>
      <p class="foot" style="padding:8px 4px 0">Paste a site's RSS feed link.</p></div>`,
    onOpen:(el,close)=>{const add=async(n,u)=>{try{await post("/api/news/sources",{name:n,url:u});close();toast("Added",true);loadNews(true);}catch(e){toast(e.message);}};
      el.querySelectorAll("[data-sug]").forEach(b=>b.onclick=()=>{const x=sug[+b.dataset.sug];add(x.name,x.url);});
      el.querySelector("#rsGo").onclick=()=>{const u=el.querySelector("#rsU").value.trim();if(!u)return toast("Paste the feed address");add(el.querySelector("#rsN").value.trim(),u);};}});
}

/* a dot on a page with something new since you last opened it (tabnews.py): News, Shopping, Tasks. What you
   already saw in a chat or a notification doesn't leave one; opening the page clears it everywhere */
S.dots={};
async function tabDots(){if(!S.authed)return;try{S.dots=await api("/api/tabdots");}catch{return;}tabDotsSeen();paintTabDots();}
function paintTabDots(){const D=S.dots||{},n=v=>v===true?1:+v||0,mark=(x,c)=>{x.classList.toggle("has-new",c>0);x.dataset.n=c>99?"99+":c||"";};   // a red count: how many new things
  for(const k of Object.keys(D))document.querySelectorAll(`.side [data-nav="${k}"],.dr-row[href="#/${k}"],.hp-t[data-pin="${k}"]`).forEach(x=>mark(x,n(D[k])));
  const off=Object.entries(D).reduce((t,[k,v])=>t+(phoneBar().includes(k)?0:n(v)),0);
  document.querySelectorAll('#moreFold,.tabs .tab[data-tab="home"]').forEach(x=>mark(x,off));   // iPhone: on Home, where the drawer swipes in
  try{updateBadges();}catch{}}
function tabDotsSeen(){const t=tab();if(S.dots?.[t]&&!document.hidden){S.dots[t]=false;paintTabDots();post("/api/tabdots",{tab:t}).then(j=>{S.dots=j;paintTabDots();}).catch(()=>{});}}
addEventListener("hashchange",()=>setTimeout(tabDotsSeen,200));
setInterval(()=>{if(!document.hidden)tabDots();},90000);document.addEventListener("visibilitychange",()=>{if(!document.hidden)tabDots();});
