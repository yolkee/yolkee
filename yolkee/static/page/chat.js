/* ---------- chat ---------- */
const CHATS={   // the last few chats you opened stay on this device: they open instantly, and with the Mac off
  all(){try{return JSON.parse(store.get("yolkee.chats")||"{}");}catch{return {};}},
  get(id){return this.all()[id]||null;},
  put(id,c){const a=this.all();a[id]={...c,saved:Date.now()};const keep=Object.entries(a).sort((x,y)=>y[1].saved-x[1].saved).slice(0,12);
    try{store.set("yolkee.chats",JSON.stringify(Object.fromEntries(keep)));}catch{}},
  drop(id){const a=this.all();delete a[id];store.set("yolkee.chats",JSON.stringify(a));}};
async function loadChat(){
  if(S.chatId&&!document.hidden)chatSeen();
  if(S.chatId&&BRF?.chat===S.chatId)briefsRead();   // reading the Briefs chat clears its New
  if(S.sending&&!S.chatId) return;      // the first message is on its way: keep showing it
  try{
    if(S.chatId){
      const id=S.chatId, had=CHATS.get(id);
      if(had&&!S.chat){S.chat=had;S.msgs=had.messages||[];renderChat();}      // what we had, right away
      try{S.chat=await api("/api/chats/"+id);CHATS.put(id,S.chat);}
      catch(e){if(e.status===404){CHATS.drop(id);setChat(null);S.chat=null;}      // really gone
        else{S.chat=had||S.chat;S.chatErr=!S.chat;}}
      if(S.chat)S.chatErr=false;
      if(S.chatId!==id)return loadChat();
    }else S.chat=null;
    const prev=S.msgs; S.msgs=[...(S.chat?.messages||[]),...OFF.mine(S.chatId)];
    const justDone=S.msgs.find(m=>m.status==="done"&&prev.find(p=>p.id===m.id&&p.status==="running"));
    if(justDone)SND.play("in"); else if(S.msgs.find(m=>m.status==="failed"&&prev.find(p=>p.id===m.id&&p.status==="running")))SND.play("oops");   // a reply lands like a text coming in
    renderChat(justDone?.id); paint();
  }catch(e){toast(e.message);}
}
function renderChat(happyId){
  const ed=document.querySelector("#msgs .ed-txt"); if(ed&&!ed.dataset.done&&ed.dataset.chat===String(S.chatId??"")){clearTimeout(S.edWait);S.edWait=setTimeout(()=>renderChat(),1500);return;}   // you're editing an email: don't redraw under your fingers
  try{grow();}catch{}                                // Send, Stop or the mic, for what's going on now
  if(happyId&&S.voiceTasks.has(happyId)){S.voiceTasks.delete(happyId);const t=S.msgs.find(m=>m.id===happyId);   // read aloud, unless the morning show is on
    if(t&&!(typeof podPlaying==="function"&&podPlaying()))speak(t.result);}
  const el=$("#msgs");
  compSync(!S.st?.onboarded);   // chat first: the field at the bottom, everything else just above it
  if(!S.msgs.length&&S.chatId&&(S.chatErr||!S.chat)){   // a chat that hasn't arrived yet: never the home screen in its place
    el.innerHTML=`<div class="empty" style="padding-top:18vh">${yolkee(64,S.chatErr?"oops":"typing")}<br>${S.chatErr?`Couldn't reach your Mac.<br><button class="linkbtn" id="chatRetry">Try Again</button>`:"Opening…"}</div>`;
    const r=$("#chatRetry"); if(r) r.onclick=()=>{S.chatErr=false;renderChat();loadChat();}; return; }
  if(!S.msgs.length&&inChat()){ el.innerHTML=chatEmptyHTML(); bindChatEmpty(el); return; }   // Chat with nothing said yet
  if(!S.msgs.length){ el.innerHTML=hello(); bindHello(el); return; }
  let last=0;
  const doc=document.documentElement, wasNear=innerHeight+scrollY>=doc.scrollHeight-160;   // were you at the end?
  const seen=S.seenTurns&&S.seenChat===S.chatId?S.seenTurns:null, now=new Set();
  const job=jobOf(S.chatId);document.body.classList.toggle("taskchat",!!job);   // a task's own chat looks like a task, not a conversation
  el.innerHTML=(job?taskHead(job):"")+S.msgs.map(t=>{   // like texting: a new message slides in once; when the reply comes, only the reply does (yours stays put)
    const tk=t.id+":"+t.status+":"+(t.approvals||[]).map(a=>a.status).join(","); now.add(tk); now.add("#"+t.id);
    return `<div class="turn ${!seen||seen.has(tk)?"":seen.has("#"+t.id)?"fresh-r":"fresh"}">${turnHTML(t)}</div>`;}).join("");
  S.seenTurns=now; S.seenChat=S.chatId;
  try{taskPaneSync();}catch{}
  if(job)bindTaskHead(el,job);
  function turnHTML(t){
    const gap=t.created_at-last>900; last=t.created_at;
    const stamp=gap?`<div class="stamp">${new Date(t.created_at*1000).toDateString()===new Date().toDateString()?"Today":new Date(t.created_at*1000).toLocaleDateString("en-US",{weekday:"long",month:"short",day:"numeric"})} <span>${new Date(t.created_at*1000).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"})}</span></div>`:"";
    const lp=(S.localPics||{})[t.id], atts=(t.attachments||[]).length?t.attachments:lp?[{name:"meal.jpg",url:lp.url}]:[];
    const pics=atts.map(a=>/\.(png|jpe?g|gif|webp|heic|heif)$/i.test(a.name)?`<a href="${a.url}" target="_blank" rel="noopener"><img src="${a.url}" alt="${esc(a.name)}" loading="lazy"></a>`:`<a class="file" href="${a.url}" target="_blank" rel="noopener"><span class="ext">${esc((a.name.split(".").pop()||"").slice(0,4).toUpperCase())}</span><span class="nm">${esc(a.name)}</span></a>`).join("");
    if(t.source==="job"){if(!job&&t.status==="done"&&/^nothing new\.?$/i.test((t.result||"").trim()))return "";   // a routine's quiet run stays out of Chat (it's in its history)
      return stamp+`<div class="tk-run rt-run${job?"":" in-main"}">${I('<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>')}<span>Routine · ${esc(t.label||"Task")}</span></div>`+reply(t, t.id===happyId);}   // a routine's run: a labelled card you can reply to, not a message from you
    const hideText=(pics&&t.prompt==="Take a look at this.")||t.source==="yolkee";   // Yolkee wrote first (a brief): no bubble from you
    return stamp+(pics?`<div class="me-pics">${pics}</div>${lp?`<div class="pic-acts"><button class="pic-save ${lp.saved?"done":""}" data-psave="${t.id}">${lp.saved?I('<path d="M5 12.5l4.5 4.5L19 7"/>')+"Saved":I('<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/>')+"Save"}</button></div>`:""}`:"")+(hideText?"":t.voice?`<div class="me me-voice" data-tid="${t.id}"><span class="mv-wave"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></span><span>${(S.voiceSecs||{})[t.id]||t.secs?`0:${String((S.voiceSecs||{})[t.id]||t.secs).padStart(2,"0")}`:"Voice"}</span></div>`:t.label?`<div class="me me-fold" data-tid="${t.id}"><span class="mf-l">${esc(t.label)}<button class="mf-x" aria-label="Show the full ask" aria-expanded="false"><svg viewBox="0 0 12 12" width="11" height="11"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg></button></span><span class="mf-p" hidden>${esc(t.prompt)}</span></div>`:`<div class="me${t.source==="dev-link"?" me-dev":""}" data-tid="${t.id}">${esc(t.prompt.replace(/^\((Texted from Messages|Asked by voice through Siri)\.[^)]*\)\s*/,""))}</div>`)+`<div class="me-actions" id="ma-${t.id}" hidden><button data-retry="${t.id}">Try Again</button><button data-deltask="${t.id}" style="color:var(--red)">Delete</button></div>`+reply(t, t.id===happyId);
  }
  bindChat(el);
  // Like a chat app: you see the end of the conversation, right above where you type. A new message (yours, or a
  // reply) brings you there, but a long answer is never scrolled past: it stops at its first line so you read it from
  // the top. If you've scrolled up to read, nothing moves.
  const key=(S.chatId||"new")+":"+S.msgs.length, fresh=S.anchorKey!==key&&!(String(S.anchorKey).startsWith("new:")&&S.anchorKey.split(":")[1]==String(S.msgs.length));
  const opened=S.anchorChat!==S.chatId; S.anchorChat=S.chatId; S.anchorKey=key;
  if(!(fresh||opened||wasNear)) return;
  const place=()=>{const nav=$("#nav")?.offsetHeight||0;
    const bottom=doc.scrollHeight-innerHeight;
    const lastT=S.msgs[S.msgs.length-1], turns=el.querySelectorAll(".turn"), lastTurn=turns[turns.length-1];
    const ans=lastTurn&&[...lastTurn.querySelectorAll(".they")].pop();
    const to=y=>{y=Math.max(0,Math.round(y));scrollTo(0,y);const se=document.scrollingElement;if(se&&Math.abs(se.scrollTop-y)>2)se.scrollTop=y;};
    if(ans&&lastT&&lastT.status!=="running"){   // going to the end would hide the answer's first line: stop at it
      const top=ans.getBoundingClientRect().top+scrollY-nav-10;
      if(top<bottom){to(top);return;}}
    to(bottom);};
  // the page may still be settling (fonts, pictures, the splash going away): place it again a few times, unless
  // you've started scrolling yourself
  const run=++S.placeRun, again=()=>{if(run===S.placeRun&&tab()==="chat")place();};
  requestAnimationFrame(again); [120,400,900].forEach(ms=>setTimeout(again,ms));
}
S.placeRun=0; ["touchstart","wheel","keydown"].forEach(ev=>addEventListener(ev,()=>{S.placeRun++;},{passive:true}));
/* ---------- one tidy format for every AI: places, events, contacts, links → Apple's own apps ---------- */
function hideSources(text){   // keep replies clean: drop "Sources:" sections, citation marks and bare link lists
  return text
    .replace(/\n+\s*(\*\*|#+\s*)?(sources?|references?|citations?|\u6765\u6e90|\u53c2\u8003(\u8d44\u6599|\u94fe\u63a5)?|\u8cc7\u6599\u4f86\u6e90)\s*(\*\*)?\s*[:\uff1a]?\s*\n[\s\S]*?(?=\n```cards|$)/i,"")
    .replace(/\s*\[(\d{1,2}|source)\](?!\()/gi,"")
    .replace(/\(\s*(source|via)\s*:[^)]*\)/gi,"")
    .replace(/^\s*[-*•]?\s*<?https?:\/\/\S+>?\s*$/gim,"")
    .replace(/\[([^\]]+)\]\(https?:\/\/[^)]+\)/g,"$1")
    .replace(/[ \t]+([.,;!?\u3002\uff0c\uff1b\uff01\uff1f])/g,"$1").replace(/\n{3,}/g,"\n\n").trim();
}
function parseCards(text){   // every ```cards block (a list or a single card); never show their raw text
  text=hideSources(text); const cards=[];
  const take=body=>{try{const v=JSON.parse(body.trim());(Array.isArray(v)?v:[v]).forEach(c=>{if(c&&typeof c==="object")cards.push(c);});}catch{}};
  text=text.replace(/```cards\s*([\s\S]*?)```/g,(m,body)=>{take(body);return "";});
  const open=text.search(/```cards/); if(open>=0){take(text.slice(open+8));text=text.slice(0,open);}   // cut off mid-way
  return autoChoices(text.trim(),cards.slice(0,10));
}
// The AI wrote its options as a list and asked which one: make it a card you tap, like every other choice
const OPT_RE=/^\s*(?:[-•*·]|\d{1,2}[.)]|[A-Fa-f][.)])\s+(.+?)\s*$/;
function optText(l){let o=String(l).replace(OPT_RE,"$1").replace(/\*\*|__|`/g,"").trim();
  const head=o.split(/\s+[—–-]\s+|:\s+|\s+\(/)[0].trim();if(o.length>40&&head.length&&head.length<=40)o=head;return o.replace(/[.。]$/,"");}
function autoChoices(text,cards){
  const same={text,cards};if(cards.some(c=>c.type==="choices"||c.type==="form"))return same;
  const L=text.split("\n"),blank=i=>i>=0&&!L[i].trim();let end=L.length-1;while(blank(end))end--;
  let qa=-1;if(end>=0&&/[?？]\s*$/.test(L[end])&&!OPT_RE.test(L[end])){qa=end;end--;while(blank(end))end--;}
  let st=end;while(st>=0&&OPT_RE.test(L[st]))st--;const items=L.slice(st+1,end+1);
  if(items.length<2||items.length>6)return same;
  let k=st;while(blank(k))k--;const qb=k>=0&&/[?？]\s*$/.test(L[k]);
  if(qa<0&&!qb)return same;                                     // a list of facts, not a question: leave it
  const opts=items.map(optText);if(opts.some(o=>!o||o.length>40)||new Set(opts).size<opts.length)return same;
  return {text:L.slice(0,st+1).concat(qa>=0?[L[qa]]:[]).join("\n").trim(),cards:[...cards,{type:"choices",options:opts}]};
}
function distanceTo(c){
  if(!(LOC.last&&typeof c.lat==="number"&&typeof c.lon==="number"))return "";
  const R=6371,r=x=>x*Math.PI/180,dLat=r(c.lat-LOC.last.lat),dLon=r(c.lon-LOC.last.lon);
  const a=Math.sin(dLat/2)**2+Math.cos(r(LOC.last.lat))*Math.cos(r(c.lat))*Math.sin(dLon/2)**2, km=2*R*Math.asin(Math.sqrt(a));
  const mi=/-US$|-GB$/.test(navigator.language||"en-US");
  const d=mi?km*0.621:km; return (d<10?d.toFixed(1):Math.round(d))+(mi?" mi":" km");
}
const AMAP="https://maps.apple.com/";
function mapsOpen(c){const p=new URLSearchParams({q:c.name||c.address||""});if(c.address)p.set("address",c.address);if(typeof c.lat==="number")p.set("ll",c.lat+","+c.lon);return AMAP+"?"+p;}
function mapsGo(c){const p=new URLSearchParams({daddr:[c.name,c.address].filter(Boolean).join(", ")});return AMAP+"?"+p;}
function tel(n){return "tel:"+String(n).replace(/[^\d+]/g,"");}
function safeUrl(u){   // AI-written links: only web, phone, message and mail links; never javascript:/data:
  try{const x=new URL(String(u||""),location.href);return ["https:","http:","tel:","sms:","mailto:","facetime:"].includes(x.protocol)?x.href:"#";}catch{return "#";}
}
function cardsHTML(cards,live,tid){
  if(!cards.length) return "";
  const A=(href,label,icon,blank)=>`<a class="ca" href="${esc(href)}" ${blank?'target="_blank" rel="noopener"':""}>${icon}<span>${label}</span></a>`;
  const IC={go:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2 4 21l8-4 8 4z"/></svg>',call:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"/></svg>',
    web:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>',
    cal:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>',
    msg:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3.5c-4.97 0-9 3.47-9 7.75 0 2.3 1.17 4.37 3.03 5.79-.13 1.2-.6 2.38-1.53 3.36 2.06-.09 3.74-.84 4.97-1.74.8.22 1.65.34 2.53.34 4.97 0 9-3.47 9-7.75S16.97 3.5 12 3.5z"/></svg>',
    mail:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/></svg>'};
  {const ch=cards.filter(c=>c.type==="choices"&&Array.isArray(c.options));   // several questions → one form, answered at once
   if(ch.length>1)cards=[{type:"form",fields:ch.map(c=>({label:c.question||"",options:c.options,multi:c.multi}))},...cards.filter(c=>!ch.includes(c))];}
  return `<div class="rcards">${cards.map((c,ci)=>{
    if(c.type==="form"&&Array.isArray(c.fields)){   // everything to decide in one card: pick, then one tap sends it all
      const fs=c.fields.filter(f=>Array.isArray(f.options)&&f.options.length).slice(0,6);
      return `<div class="rc rc-form ${live?"":"stale"}" data-form="${tid}-${ci}">${c.title?`<div class="fm-title">${esc(c.title)}</div>`:""}
        ${fs.map((f,fi)=>`<div class="fm-field" data-fi="${fi}" data-multi="${f.multi?1:""}" data-label="${esc(f.label||"")}">${f.label?`<div class="fm-label">${esc(f.label)}</div>`:""}
          <div class="choices">${f.options.slice(0,8).map(o=>{o=String(o);const on=f.multi?(Array.isArray(f.pick)&&f.pick.map(String).includes(o)):String(f.pick??"")===o;
            return `<button class="choice ${on?"on":""}" data-fopt="${esc(o)}" ${live?"":"disabled"}>${esc(o)}</button>`;}).join("")}</div></div>`).join("")}
        ${live?`<button class="fm-go" data-fgo>${esc(c.submit||"Done")}</button>`:""}</div>`;}
    if(c.type==="choices"&&Array.isArray(c.options)){   // tap to answer
      const multi=!!c.multi;
      return `<div class="rc rc-choice ${live?"":"stale"}" data-choices="${tid}-${ci}" data-multi="${multi?1:""}">${c.question?`<div class="rc-t">${esc(c.question)}</div>`:""}
        <div class="choices">${c.options.slice(0,8).map((o,oi)=>`<button class="choice" data-choice="${esc(String(o))}" ${live?"":"disabled"}><i class="ck">${String.fromCharCode(65+oi)}</i><span>${esc(String(o))}</span></button>`).join("")}
        ${live?`<button class="choice other" data-other="1"><i class="ck">${I('<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>')}</i><span>Something else</span></button>`:""}</div>
        ${multi&&live?`<button class="pill-btn fill choice-send" disabled>Send</button>`:""}</div>`;}
    if(c.type==="event"&&c.start){const q=new URLSearchParams({title:c.title||"Event",start:c.start});if(c.end)q.set("end",c.end);if(c.location)q.set("location",c.location);if(c.notes)q.set("notes",c.notes);
      const when=fmtWhen(c.start);
      return `<div class="rc"><div class="rc-t">${esc(c.title||"Event")}</div><div class="rc-s">${esc(when)}${c.location?" · "+esc(c.location):""}</div>
        <div class="rc-a">${(()=>{const ev={title:c.title||"Event",start:c.start,end:c.end||"",location:c.location||""},k=ev.title+"|"+ev.start,done=c.added||CAL_ADDED.has(k);
          if(c.added&&live&&!CAL_ADDED.has(k)){CAL_ADDED.add(k);setTimeout(()=>{try{confetti();}catch{}},300);}   // Yolkee put it on your calendar: 🎉
          return `<button class="ca" data-addcal="${esc(JSON.stringify(ev))}" ${done?"disabled":""}>${IC.cal}<span>${c.added?"On your calendar ✓":done?"Added ✓":"Add to Calendar"}</span></button>`;})()}${c.location?A(mapsGo({address:c.location}),"Directions",IC.go,true):""}</div></div>`;}
    if(c.type==="contact"){c={...c,email:/^[^\s@<>"']+@[^\s@<>"']+$/.test(c.email||"")?c.email:"",phone:String(c.phone||"").replace(/[^\d+ ()-]/g,"")};return `<div class="rc"><div class="rc-t">${esc(c.name||"Contact")}</div><div class="rc-s">${esc([c.phone,c.email].filter(Boolean).join(" · "))}</div>
        <div class="rc-a">${c.phone?A(tel(c.phone),"Call",IC.call):""}${c.phone?A("sms:"+String(c.phone).replace(/[^\d+]/g,""),"Message",IC.msg):""}${c.email?A("mailto:"+c.email,"Mail",IC.mail):""}</div></div>`;}
    if(c.type==="mail"){
      const imp=(Array.isArray(c.important)?c.important:[]).slice(0,6), oth=(Array.isArray(c.other)?c.other:[]).slice(0,8);
      const n=oth.reduce((a,g)=>a+(+g.count||0),0);
      return `<div class="rc rc-mail">${imp.length?imp.map(m=>`<button class="mrow" ${/^\d+$/.test(String(m.id||""))?`data-mid="${esc(String(m.id))}"`:""}><span class="mr-top"><b>${esc(m.from||"")}</b><i>›</i></span><span class="mr-why">${esc(m.why||m.subject||"")}</span></button>`).join(""):`<div class="mrow"><span class="mr-why">Nothing needs you today.</span></div>`}
        ${oth.length?`<div class="m-rest">${n?`${n} other${n>1?"s":""}: `:""}${oth.map(g=>`${esc(g.label||"Other")}${+g.count?" "+(+g.count):""}`).join(" · ")}</div>`:""}</div>`;}
    if(c.type==="routine"&&c.title&&c.prompt)return rtCardHTML(c,tid);   // Yolkee offers a routine: tap Create (tasks.js)
    if(c.type==="dev"){if((S.msgs||[]).find(m=>m.id===tid)?.source!=="dev-link"||!/^\d+$/.test(String(c.chat)))return "";
      return `<div class="rc rc-dev" data-devlive="${+c.chat}" data-devtask="${+c.task||0}"></div>`;}
    if(c.type==="update"){if((S.msgs||[]).find(m=>m.id===tid)?.source!=="yolkee")return "";   // only Yolkee's own note, never an AI reply
      const head=String(c.head||"").replace(/[^0-9a-f]/g,""),done=head&&String(S.build||"").includes(head);
      return `<div class="rc rc-upd"><button class="pill-btn fill" data-updnow ${done?"disabled":""}>${done?"Installed ✓":"Update Now"}</button></div>`;}
    if(c.type==="week"){const st=/^\d{4}-\d{2}-\d{2}$/.test(c.start||"")?c.start:ymd(new Date());
      return `<div class="rc rc-week" data-week="${st}" data-days="${Math.min(Math.max(+c.days||7,1),7)}"><div class="empty" style="padding:30px 0">Loading your calendar…</div></div>`;}
    if(c.type==="files"&&Array.isArray(c.items)){return `<div class="rc rc-files">${c.items.slice(0,12).map(f=>`<a class="frow" href="${esc(/^\/api\/file\//.test(f.link||"")?f.link:"#")}" target="_blank" rel="noopener">
        <span class="fic">${I('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>')}</span>
        <span class="ftx"><b>${esc(f.name||"File")}</b><small>${esc([f.folder,f.date,f.size].filter(Boolean).join(" · "))}</small></span></a>`).join("")}</div>`;}
    if(c.type==="photos"&&Array.isArray(c.items)){const ok=u=>/^\/api\/file\//.test(u||"");return `<div class="rc rc-photos">${c.items.slice(0,24).filter(p=>ok(p.thumb)).map(p=>`<a class="ph" href="${esc(ok(p.full)?p.full:p.thumb)}" target="_blank" rel="noopener" title="${esc(p.date||"")}"><img loading="lazy" src="${esc(p.thumb)}" alt="">${p.video?'<i>▶</i>':""}</a>`).join("")}</div>`;}
    if(c.type==="chart"&&Array.isArray(c.points)){const svg=vzChart(c.points.slice(0,60),{kind:c.kind,color:c.color,unit:c.unit,range:c.range});if(!svg)return "";
      return `<div class="rc rc-viz">${c.title?`<div class="vz-h">${esc(c.title)}</div>`:""}${c.subtitle?`<div class="vz-s">${esc(c.subtitle)}</div>`:""}${svg}</div>`;}
    if(c.type==="stats"&&Array.isArray(c.items)){return `<div class="rc rc-viz">${c.title?`<div class="vz-h" style="margin-bottom:10px">${esc(c.title)}</div>`:""}<div class="vz-stats">${c.items.slice(0,8).map(x=>`<div class="vz-stat"><small style="color:${vzCol(x.color)}">${esc(x.label||"")}</small><b>${esc(String(x.value??"—"))}${x.unit?`<span>${esc(x.unit)}</span>`:""}</b>${x.change?`<em class="${x.good===true?"good":x.good===false?"bad":""}">${esc(String(x.change))}</em>`:""}</div>`).join("")}</div></div>`;}
    if(c.type==="bars"&&Array.isArray(c.items)){const it=c.items.filter(x=>!isNaN(+x.value)).slice(0,12),mx=Math.max(...it.map(x=>Math.abs(+x.value)),1);
      return `<div class="rc rc-viz">${c.title?`<div class="vz-h" style="margin-bottom:12px">${esc(c.title)}</div>`:""}<div class="vz-bars">${it.map((x,i)=>`<div class="vz-bar"><small>${esc(x.label||"")}</small><i><b style="width:${(Math.abs(+x.value)/mx*100).toFixed(1)}%;background:${vzCol(x.color||c.color||Object.keys(VZC)[i%10])}"></b></i><span>${c.unit==="$"?"$":""}${vzNice(+x.value)}${c.unit&&c.unit!=="$"?" "+esc(c.unit):""}</span></div>`).join("")}</div></div>`;}
    if(c.type==="link"&&c.url){return `<a class="rc rc-link" href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener"><div class="rc-t">${esc(c.title||c.url)}</div><div class="rc-s">${esc(c.note||c.url.replace(/^https?:\/\/(www\.)?/,"").split("/")[0])}</div></a>`;}
    // place (default)
    const meta=[c.category,c.price,c.rating?"★ "+c.rating:"",distanceTo(c)].filter(Boolean).join(" · ");
    return `<div class="rc"><a class="rc-main" href="${esc(mapsOpen(c))}" target="_blank" rel="noopener"><div class="rc-t">${esc(c.name||c.address||"Place")}</div>
        ${meta?`<div class="rc-s">${esc(meta)}</div>`:""}${c.address?`<div class="rc-s">${esc(c.address)}</div>`:""}${c.hours?`<div class="rc-s">${esc(c.hours)}</div>`:""}${c.note?`<div class="rc-n">${esc(c.note)}</div>`:""}</a>
      <div class="rc-a">${(c.address||c.name)?A(mapsGo(c),"Directions",IC.go,true):""}${c.phone?A(tel(c.phone),"Call",IC.call):""}${c.url?A(safeUrl(c.url),"Website",IC.web,true):""}</div></div>`;
  }).join("")}</div>`;
}
// The draft lives in its card: if the answer above it repeats the draft, that part is left out (no "Hi Sam…" twice)
function noDraft(text,aps){const drafts=(aps||[]).filter(a=>a.kind==="send_message"||a.kind==="send_email").map(a=>a.payload?.text||a.payload?.body||"").filter(Boolean);
  if(!drafts.length)return text;const n=x=>String(x).toLowerCase().replace(/[“”"'>*_`]/g,"").replace(/\s+/g," ").trim();
  const D=drafts.map(n);
  const keep=String(text).split(/\n{2,}/).filter(p=>{const q=n(p.replace(/^(draft|reply|here'?s (the|a|my) (draft|reply))\s*:?\s*/i,""));
    if(q.length<12)return !/^(draft|reply)\s*:?$/i.test(n(p));return !D.some(d=>d.includes(q)||q.includes(d.slice(0,Math.min(60,d.length))));});
  return keep.join("\n\n").trim()||"Here's a reply for you to check.";}
// above Send and Place Order: your OK covers exactly what's on the card, nothing else
const trustLine=k=>`<div class="trust">${I('<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>')}<span>${k==="buy"?"Places exactly this order":"Sends exactly this"}</span></div>`;
// a purchase says exactly where and how: the store's own address (not just the name the AI gave it) and the card
const buyFacts=p=>{const store=tpHost(p.url||"");return store||p.card?`<div class="kv buy-kv">${store?`<div>Store</div><div>${esc(store)}</div>`:""}${p.card?`<div>Card</div><div>${esc(p.card)}</div>`:""}</div>`:"";};
function reply(t, happy){
  if(t.status==="waiting")return `<div class="live off-q"><span>Sends when your Mac is back</span><button data-askphone="${t.offq}">Ask iPhone</button><button data-askweb="claude" data-q="${t.offq}">Claude</button><button data-askweb="chatgpt" data-q="${t.offq}">ChatGPT</button></div>`;
  if(t.phone)return `<div class="they"><div class="bubble" style="white-space:pre-wrap">${linkify(t.result||"")}</div></div><div class="off-by">Answered on this iPhone</div>`;
  const running=t.status==="running"||t.status==="queued", steps=t.steps.filter(s=>s.kind==="tool"&&s.text);
  // the one-time way out when its AI can't run (one task; nothing switches by itself): your cloud AI if this wasn't
  // it, else another plan, then a paid key (it says so), then a model on this Mac
  const fd=(S.st?.ai_choice?.found||[]).filter(f=>f.id!==t.backend&&f.id!=="apple"), cl=fd.filter(f=>f.where==="cloud");
  const other=(fd.find(f=>f.id===S.st?.ai_choice?.cloud)||cl.find(f=>!/^api:/.test(f.id))||cl[0]||fd[0]||{}).id;
  const av=()=>"";   // no little face beside each answer: who you talk to is already at the top
  if(running){
    const last=steps[steps.length-1];
    return `<div class="they">${av("typing")}<div class="bubble" style="padding:0"><div class="dots3"><i></i><i></i><i></i></div></div></div>
      <div class="live"><span>${t.status==="queued"?"Waiting…":last?esc(last.text):""}</span><button data-stop="${t.id}">Stop</button></div>`
      +(webTask(t)&&tpWide()?(tpHas(t.id)?tpCard(t):""):webTask(t)?`<button class="live-web ${S.liveBig!==false?"big":""} ${S.held?.[t.id]?"yours":""}" data-liveweb data-task="${t.id}" aria-label="Smaller or bigger"><img alt="" ${S.liveShots?.[t.id]?`src="${S.liveShots[t.id]}"`:""}></button>${lwCtl(t)}`:"")
      +(t.approvals||[]).filter(x=>x.status==="pending").map(x=>card(x,t.mail_from)).join("");   // asks that can't wait (sign in, approve order)
  }
  let h="";
  if(t.status==="failed"||t.status==="cancelled"){
    h=`<div class="they">${av(t.status==="cancelled"?"idle":"oops")}<div class="bubble failbox"><span class="why">${t.status==="cancelled"?"Okay, I stopped.":esc(t.error_text||"I couldn't finish this.")}</span>${t.error_detail&&t.status!=="cancelled"?`<details class="detail"><summary>Details</summary>${esc(t.error_detail.slice(0,300))}</details>`:""}</div></div>
      <div class="chips"><button class="chip fill" data-retry="${t.id}">Try Again</button>
      ${other&&["QUOTA_EXHAUSTED","AUTH_REQUIRED","CLI_NOT_FOUND","API_KEY_LOGIN","API_AUTH","API_QUOTA","API_MODEL","NETWORK"].includes(t.error_code)?`<button class="chip" data-retry="${t.id}" data-ai="${esc(other)}">Use ${esc(aiName(other))} This Time${/^api:/.test(other)&&aiWhere(other)==="cloud"?" (Paid)":""}</button>`:""}
      ${t.can_continue?`<button class="chip" data-cont="${t.id}">Keep Going</button>`:""}
      ${["AUTH_REQUIRED","CLI_NOT_FOUND","NO_BACKEND","API_KEY_LOGIN","API_AUTH","API_MODEL"].includes(t.error_code)?'<a class="chip" href="javascript:void 0" onclick="addAiSheet()">Fix the AI</a>':""}</div>`;
  } else {
    const st=t.approvals.some(a=>a.status==="pending")?"waiting":happy?"happy":"idle";
    const pc=parseCards(noDraft(t.result||"All done.",t.approvals));
    h=`<div class="they">${av(st)}<div class="bubble">${linkify(pc.text||"Here you go.")}${(t.files||[]).map(f=>{const url=`/api/files/${t.id}/${f.name.split("/").map(encodeURIComponent).join("/")}`;
      return /\.(png|jpe?g|gif|webp)$/i.test(f.name)?`<a href="${url}" target="_blank" rel="noopener"><img class="thumb" src="${url}" alt="${esc(f.name)}" loading="lazy"></a>`
        :`<a class="file" href="${url}" target="_blank" rel="noopener"><span class="ext">${esc((f.name.split(".").pop()||"").slice(0,4).toUpperCase())}</span><span class="nm">${esc(f.name)}<br><small>${size(f.size)}</small></span></a>`;}).join("")}</div></div>`;
    h+=cardsHTML(pc.cards,S.msgs.length&&S.msgs[S.msgs.length-1].id===t.id,t.id);
    // "Sent." over a card that already says "Sent": just the card (one thing, said once)
    const bare=/^(sent|done|all done|ok(ay)?|it'?s sent|sent it|booked|ordered)[.!]*$/i.test(String(pc.text||"").trim());
    if(bare&&!(t.files||[]).length&&!pc.cards.length&&t.approvals.some(a=>a.status!=="superseded"&&a.status!=="pending"))h="";
  }
  h+=t.approvals.filter(a=>a.status!=="superseded").map(a=>card(a,t.mail_from)).join("");
  h+=lwFin(t);
  const canListen=t.status==="done"&&t.result;
  if(steps.length||canListen){const open=S.open.has(t.id);
    h+=`<div class="sub-line">${canListen?`<button class="listen" data-listen="${t.id}" aria-label="Listen">${SPEAK_SVG}Listen</button>`:""}${steps.length?`<button data-steps="${t.id}">${steps.length} step${steps.length>1?"s":""} ${open?"▾":"›"}</button>`:""}</div>${open?`<ul class="steps">${steps.map(s=>`<li>${esc(s.text)}</li>`).join("")}${t.backend&&!/failed|cancelled/.test(t.status)?`<li class="by">Answered by ${esc(aiName(t.backend))}</li>`:""}</ul>`:""}`;}
  return h;
}
function card(a,from){
  if(a.kind==="money_check"){const p=a.payload,done=a.status!=="pending",tag={done:"It was you",not_me:"Not you",rejected:"Not you"}[a.status]||"";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="money_check">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2.5" y="5.5" width="19" height="13" rx="2.5"/><path d="M2.5 10h19"/></svg>Was this you?${done?" · "+tag:""}</div>
      <div class="body" style="white-space:normal"><b>${esc(p.merchant)} · $${(+p.amount).toFixed(2)}</b><br><span style="color:var(--label2)">${esc(p.date)} · ${esc(p.account)}${p.mask?" ••"+esc(p.mask):""}</span><div class="ct-src" style="color:var(--orange)">${esc(p.reason)}</div>${a.status==="not_me"&&a.result?`<div class="ct-src">${esc(a.result)}</div>`:""}</div>
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Not Me</button><button class="go" data-act="approve">It Was Me</button></div>`}</div>`;}
  if(a.kind.startsWith("friend_")){const p=a.payload,done=a.status!=="pending",nm=esc(p.name||"Your friend");
    const when=x=>fmtWhen(x);
    const head=`<div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"/><circle cx="17" cy="9" r="2.6"/><path d="M16.5 14.6c2.5.2 4.3 1.9 5 5.4"/></svg>`;
    const tag=done?` · ${a.status==="rejected"?"No":a.status==="failed"?"Didn't work":a.status==="unsure"?"Not Sure It Went":"Done"}`:"";
    const res=done&&a.result?`<div class="body" style="color:var(--label2)">${esc(a.result)}</div>`:"";
    const wrap=(title,body,acts)=>`<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="${a.kind}">${head}${title}${tag}</div><div class="body" style="white-space:normal">${body}</div>${res}${done?"":acts}</div>`;
    if(a.kind==="friend_pair") return wrap(`Connect with ${nm}?`,`${nm} wants to connect.${p.rekey?" <b>Their Yolkee has a new key</b>. Accept only if expected.":""}<div class="ct-src">Safety code ${esc(p.code)}. It should match on their phone.</div>`,
      `<div class="acts"><button class="no" data-act="reject">Not Now</button><button class="go" data-act="approve">Connect</button></div>`);
    if(a.kind==="friend_free") return wrap(`${nm} wants to find a time`,`For ${esc((p.req?.what||"plans").toLowerCase())}, ${esc(p.req?.start||"")} to ${esc(p.req?.end||"")}. Share when you're free? Only times are shared.`,
      `<div class="acts"><button class="no" data-act="reject">Not Now</button><button data-act="always">Always</button><button class="go" data-act="approve">Share</button></div>`);
    if(a.kind==="friend_share") return wrap(p.what==="taste"?`${nm} wants to pick a place you'd both like`:`${nm}'s agent wants a few gift hints`,
      p.what==="taste"?`Share what you like to eat${p.about?` (for ${esc(p.about.toLowerCase())})`:""}? Only food likes and allergies.`:`Share a few likes?`,
      `<div class="acts"><button class="no" data-act="reject">Not Now</button><button data-act="always">Always</button><button class="go" data-act="approve">Share</button></div>`);
    if(a.kind==="friend_slots") return wrap(`${esc(p.what||"Plans")} with ${nm}: pick a time`,(p.slots||[]).length?`<div class="slot-list">${p.slots.map((x,i)=>`<button class="pill-btn slot" data-act="pick" data-slot="${i}" ${done?"disabled":""}>${esc(when(x.start))}</button>`).join("")}</div>`:`${nm} doesn't have a free time then. Try another week.`,
      `<div class="acts"><button class="no" data-act="reject">None of These</button></div>`);
    if(a.kind==="friend_invite"){const v=p.invite||{};return wrap(`${nm} invites you`,`<b>${esc(v.title||"Plans")}</b><br><span style="color:var(--label2)">${esc(when(v.start))}${v.place?" · "+esc(v.place):""}</span>`,
      `<div class="acts"><button class="no" data-act="reject">Can't Make It</button><button class="go" data-act="approve">I'm In</button></div>`);}
    if(a.kind==="friend_place"){const v=p.place||{};return wrap(`${nm} recommends a place`,`<b>${esc(v.name||"")}</b>${v.address?`<br><span style="color:var(--label2)">${esc(v.address)}</span>`:""}${v.note?`<div class="ct-src">${esc(v.note)}</div>`:""}`,
      `<div class="acts"><button class="no" data-act="reject">Not Now</button><button data-act="always">Always</button><button class="go" data-act="approve">Save</button></div>`);}
  }
  if(a.kind==="takeover"){const p=a.payload,done=a.status!=="pending";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="takeover">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>Your Turn${done?` · ${a.status==="rejected"?"Skipped":"Done"}`:""}</div>
      <div class="body">${esc(p.reason||"Something on your Mac needs you.")}</div>
      ${done?"":IS_PHONE&&a.task_id!=null&&!(S.chrome?.ready&&S.chrome?.use)?`<div class="acts" data-tkacts="${a.task_id}"><button class="no" data-act="reject">Not Now</button><a class="go btn-a" data-pgurl="${a.task_id}" data-tkopen href="${esc(safeUrl(S.pageUrl?.[a.task_id]||"#"))}" target="_blank" rel="noopener">Open on iPhone</a><button class="go" data-act="approve" hidden>Done</button></div>`
        :`<div class="acts"><button class="no" data-act="reject">Not Now</button><button class="go" data-act="takeover">Take Over</button></div>`}</div>`;}
  if(a.kind==="app_action"){const p=a.payload,done=a.status!=="pending",tag={done:"Done",rejected:"Not done",failed:"Didn't work",unsure:"Not Sure It Went"}[a.status]||"";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="app_action">
      <div class="head">${appBadge(p.app,p.app_name,16,p.color)}${esc(p.app_name)} · ${esc(p.action)}${done&&tag?` · ${tag}`:""}</div>
      <div class="kv">${(p.rows||[]).map(([k,v])=>`<div>${esc(k)}</div><div style="white-space:pre-wrap">${esc(v)}</div>`).join("")}</div>
      ${done&&a.result&&(a.status==="failed"||a.status==="unsure")?`<div class="body bad">${esc(a.result)}</div>`:""}
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Don't Allow</button><button class="go" data-act="approve">Allow</button></div>`}</div>`;}
  if(a.kind==="shortcut"){const p=a.payload,done=a.status!=="pending";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="shortcut">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/></svg>Run “${esc(p.name)}”?${done?` · ${a.status==="rejected"?"Skipped":a.status==="failed"?"Didn't run":"Done"}`:""}</div>
      ${p.text?`<div class="body">${esc(p.text)}</div>`:""}${done&&a.result?`<div class="body" style="color:var(--label2)">${esc(a.result)}</div>`:""}
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Not Now</button><button data-act="always">Always</button><button class="go" data-act="approve">Run</button></div>`}</div>`;}
  if(a.kind==="send_message"){const p=a.payload,done=a.status!=="pending",tag={sent:"Sent",rejected:"Not sent",failed:"Didn't send",unsure:"Not Sure It Went",approved:"Sending…"}[a.status]||"";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="send_message">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M21 12a8.5 8.5 0 0 1-12.6 7.4L3 21l1.6-5.2A8.5 8.5 0 1 1 21 12z"/></svg>Text ${esc(p.name||p.to)}${done?` · ${tag}`:""}</div>
      <div class="body"><div class="imsg">${esc(p.text)}</div></div>${a.status==="failed"||a.status==="unsure"?`<div class="body bad">${esc(a.result||"")}</div>`:""}
      ${done?"":`${trustLine("send")}<div class="acts"><button class="no" data-act="reject">Not Now</button><button data-act="revise">Edit</button><button class="go" data-act="approve">Send</button></div>`}</div>`;}
  if(a.kind==="call"){const p=a.payload,done=a.status!=="pending";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="call">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z"/></svg>Call ${esc(p.name)}${done?` · ${a.status==="rejected"?"Skipped":"Called"}`:""}</div>
      <div class="body" style="color:var(--label2)">${esc(p.number)}</div>
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Not Now</button><a class="go" href="${esc(p.tel)}" data-callgo>Call</a></div>`}</div>`;}
  if(a.kind==="files_change"){const p=a.payload,done=a.status!=="pending",tag={done:"Done",rejected:"Left as is",failed:"Didn't work",unsure:"Not Sure It Went"}[a.status]||"";
    const ch=p.changes||[], tr=ch.filter(x=>x.action==="trash"), mv=ch.filter(x=>x.action==="move");
    const short=x=>esc(x.replace(/^\/Users\/[^/]+\//,"~/"));
    const groups={};mv.forEach(x=>{const d=x.to.slice(0,x.to.lastIndexOf("/"));(groups[d]=groups[d]||[]).push(x);});
    const li=arr=>`<ul class="ct-list">${arr.map(x=>`<li>${esc(x.name)}${x.to&&x.to.split("/").pop()!==x.name?` <span>→ ${esc(x.to.split("/").pop())}</span>`:""}</li>`).join("")}</ul>`;
    const body=Object.entries(groups).map(([d,arr])=>`<details class="ct" open><summary><b>${arr.length} → ${short(d)}</b></summary>${li(arr)}</details>`).join("")
      +(tr.length?`<details class="ct" open><summary><b>${tr.length} to the Trash</b></summary>${li(tr)}</details>`:"");
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="files_change">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2 2h8.5A1.5 1.5 0 0 1 21 8.5v9A1.5 1.5 0 0 1 19.5 19h-15A1.5 1.5 0 0 1 3 17.5z"/></svg>Tidy ${ch.length} file${ch.length>1?"s":""}?${done?` · ${tag}`:""}</div>
      <div class="body" style="white-space:normal">${body}</div>${a.status==="failed"||a.status==="done"?`<div class="body ${a.status==="failed"?"bad":""}" style="color:var(--label2)">${esc(a.result||"")}</div>`:""}
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Not Now</button><button class="go" data-act="approve">Approve</button></div>`}</div>`;}
  if(a.kind==="calendar_change"){const p=a.payload,done=a.status!=="pending",tag={done:"Done",rejected:"Left as is",failed:"Didn't work",unsure:"Not Sure It Went"}[a.status]||"";
    const when=x=>fmtWhen(x);
    const ch=p.changes||[], del=ch.filter(x=>x.action==="delete"), ed=ch.filter(x=>x.action==="edit"), dec=ch.filter(x=>x.action==="decline");
    const what=x=>[x.new.title&&`→ “${esc(x.new.title)}”`,x.new.start&&`→ ${esc(when(x.new.start))}`,x.new.location&&`→ ${esc(x.new.location)}`].filter(Boolean).join(" ");
    const li=(arr,f)=>`<ul class="ct-list">${arr.map(x=>`<li>${f(x)}</li>`).join("")}</ul>`;
    const row=x=>`${esc(x.title)} <span>${esc(when(x.start))} · ${esc(x.calendar)}${x.series?" · and future repeats":""}</span>`;
    const kinds=[del.length,ed.length,dec.length].filter(Boolean).length;
    const title=kinds>1?`Change ${ch.length} events?`:del.length?`Delete ${del.length} event${del.length>1?"s":""}?`:dec.length?`Decline ${dec.length} invitation${dec.length>1?"s":""}?`:`Change ${ed.length} event${ed.length>1?"s":""}?`;
    const body=`${dec.length?`<details class="ct" open><summary><b>Decline ${dec.length}</b></summary>${li(dec,row)}<div class="ct-src">The organizer may be told you won't come.</div></details>`:""}${del.length?`<details class="ct" open><summary><b>Delete ${del.length}</b></summary>${li(del,row)}</details>`:""}
      ${ed.length?`<details class="ct" open><summary><b>Change ${ed.length}</b></summary>${li(ed,x=>row(x)+`<span>${what(x)}</span>`)}</details>`:""}`;
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="calendar_change">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>${title}${done?` · ${tag}`:""}</div>
      <div class="body" style="white-space:normal">${body}</div>${a.status==="failed"||a.status==="done"?`<div class="body ${a.status==="failed"?"bad":""}" style="color:var(--label2)">${esc(a.result||"")}</div>`:""}
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Keep</button><button class="go ${del.length||dec.length?"danger":""}" data-act="approve">${kinds>1?"Approve":del.length?"Delete":dec.length?"Decline":"Approve"}</button></div>`}</div>`;}
  if(a.kind==="add_event"||a.kind==="calendar_tidy"){const p=a.payload,done=a.status!=="pending",tag={done:"Done",rejected:"Skipped",failed:"Didn't work",unsure:"Not Sure It Went"}[a.status]||"";
    const when=x=>fmtWhen(x);
    const li=(arr,f)=>`<ul class="ct-list">${arr.map(x=>`<li>${f(x)}</li>`).join("")}</ul>`;
    const body=a.kind==="add_event"?`<b>${esc(p.title)}</b><br><span style="color:var(--label2)">${esc(when(p.start))}${p.location?" · "+esc(p.location):""}</span>${p.subject?`<div class="ct-src">From “${esc(p.subject)}”</div>`:""}`
      :`${p.remove?.length?`<details class="ct" open><summary><b>Remove ${p.remove.length} duplicate${p.remove.length>1?"s":""}</b></summary>${li(p.remove,x=>`${esc(x.title)} <span>${esc(when(x.start))} · ${esc(x.calendar)}</span>`)}</details>`:""}
        ${p.move?.length?`<details class="ct" open><summary><b>Move ${p.move.length} event${p.move.length>1?"s":""} to ${esc(p.to)}</b></summary>${li(p.move,x=>`${esc(x.title)} <span>${esc(when(x.start))} · from ${esc(x.calendar)}</span>`)}</details>`:""}`;
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="${a.kind}">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>${a.kind==="add_event"?"Add to Calendar?":"Tidy your calendar"}${done?` · ${tag}`:""}</div>
      <div class="body" style="white-space:normal">${body}</div>${a.status==="failed"?`<div class="body bad">${esc(a.result||"")}</div>`:""}
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Not Now</button><button class="go" data-act="approve">${a.kind==="add_event"?"Add":"Tidy Up"}</button></div>`}</div>`;}
  if(a.kind==="card"){const p=a.payload,done=a.status!=="pending";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="card">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2.5" y="5" width="19" height="14" rx="2.5"/><path d="M2.5 10h19"/></svg>${esc(p.site||"Checkout")}${done?" · "+({done:"Card added",rejected:"Skipped",expired:"Expired"}[a.status]||""):""}</div>
      <div class="body">Add a card to finish.</div>
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Not Now</button><button class="go" data-act="card">Add Card</button></div>`}</div>`;}
  if(a.kind==="signin"||a.kind==="purchase"){const p=a.payload,done=a.status!=="pending",buy=a.kind==="purchase";
    const tag={approved:buy?(a.result==="applepay"?"Apple Pay":"Approved"):"Done",used:buy?(a.result==="applepay"?"Apple Pay":"Approved"):"Done",done:"Signed in",rejected:buy?"Not ordered":"Skipped",expired:"Expired",handoff:"Paying on iPhone"}[a.status]||"";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="${a.kind}" data-url="${esc(p.url||"")}">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${buy?'<path d="M6 7h12l-1 13H7z"/><path d="M9 7a3 3 0 0 1 6 0"/>':'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'}</svg>${esc(p.site||"Website")}${done?" · "+tag:""}</div>
      <div class="body">${buy?`${esc(p.summary)}<div class="total">${esc(p.page_total||p.total)}</div>${(()=>{const q=parseFloat(String(p.quoted||"").replace(/[^\d.]/g,"")),t=parseFloat(String(p.page_total||p.total||"").replace(/[^\d.]/g,""));
          return q&&t&&Math.abs(t-q)>Math.max(.5,q*.02)?`<div class="buy-diff">You picked it at ${esc(p.quoted)}: the price changed.</div>`:"";})()}`:(p.reason?esc(p.reason):"Your account is needed to continue.")}</div>${buy?buyFacts(p):""}
      ${done?"":buy&&p.applepay?`${trustLine("buy")}<div class="acts"><button class="no" data-act="reject">Don't Order</button><button data-act="view">See Page</button><button class="go apay" data-act="applepay">${I(APPLE_I)}Pay</button></div><div class="acts-more"><button data-act="approve">Pay with a card instead</button></div>`
        :buy?`${trustLine("buy")}<div class="acts"><button class="no" data-act="reject">Don't Order</button><button data-act="view">See Page</button><button class="go" data-act="approve">Place Order</button></div>`
        :`<div class="acts"><button class="no" data-act="reject">Not Now</button><button class="go" data-act="signin">Sign In</button></div>`}</div>`;}
  if(a.kind==="private_notes"){const p=a.payload,done=a.status!=="pending",tag={approved:"Shared",used:"Shared",rejected:"Not shared",expired:"Expired"}[a.status]||"";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="private_notes">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>${done?`Private · ${tag}`:"Private"}</div>
      <div class="body"><b>Share your ${esc(p.label)}?</b>${p.reason?`<br><span style="color:var(--label2)">${esc(p.reason)}</span>`:""}</div>
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Not Now</button><button data-act="always">Always</button><button class="go" data-act="approve">Allow</button></div>`}</div>`;}
  if(a.kind==="app_share"){const p=a.payload,done=a.status!=="pending",tag={approved:"Sent",used:"Sent",rejected:"Not sent",expired:"Expired"}[a.status]||"";   // after a private read: exactly what goes to the app
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="app_share">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h12M12 6l6 6-6 6"/></svg>${esc(p.app_name)}${done?` · ${tag}`:""}</div>
      <div class="body"><b>Send this to ${esc(p.app_name)}?</b>${(p.what||[]).map(x=>`<br><span style="color:var(--label2)">${esc(x)}</span>`).join("")}</div>
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Don't Send</button><button class="go" data-act="approve">Send</button></div>`}</div>`;}
  if(a.kind==="private_info"){const p=a.payload,done=a.status!=="pending",tag={approved:"Allowed",used:"Allowed",rejected:"Not allowed",expired:"Expired"}[a.status]||"";
    return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="private_info">
      <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>${done?`Private · ${tag}`:"Private"}</div>
      <div class="body"><b>Use your ${esc(p.label)}?</b>${p.reason?`<br><span style="color:var(--label2)">${esc(p.reason)}</span>`:""}</div>
      ${done?"":`<div class="acts"><button class="no" data-act="reject">Don't Allow</button><button class="go" data-act="approve">Allow Once</button></div>`}</div>`;}
  const p=a.payload, done=a.status!=="pending", tag={sent:"Sent",rejected:"Not sent",failed:"Couldn't send",unsure:"Not Sure It Went",superseded:"Rewritten",approved:"Sending…",handoff:"Opened in Mail"}[a.status]||a.status;
  return `<div class="card ${done?"done":""}" data-aid="${a.id}" data-hash="${a.hash}" data-kind="${esc(a.kind||"send_email")}">
    <div class="head"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg>${done?`Email · ${tag}`:"Email"}</div>
    <div class="kv"><div>To</div><div>${esc(p.to.join(", "))}</div>${p.cc?.length?`<div>Cc</div><div class="cc-list">${done?esc(p.cc.join(", ")):p.cc.map(x=>`<span class="cc-chip">${esc(x)}<button data-ccdrop="${esc(x)}" aria-label="Take ${esc(x)} off">${I('<path d="M6 6l12 12M18 6 6 18"/>')}</button></span>`).join("")}</div>`:""}${(a.from||from)?`<div>From</div><div>${esc(a.from||from)}</div>`:""}<div>Subject</div><div>${esc(p.subject)}${p.replying?`<small class="kv-re">In reply to ${esc(String(p.replying.from).replace(/\s*<.*$/,""))}</small>`:""}</div></div>
    <div class="body">${esc(p.body)}</div>${a.status==="unsure"?`<div class="body bad">${esc(a.result||"")}</div>`:""}${a.status==="failed"?`<div class="body bad">${esc(a.result||"")}</div><div class="acts-more"><a href="${esc("mailto:"+encodeURIComponent((p.to||[]).join(","))+"?subject="+encodeURIComponent(p.subject||"")+"&body="+encodeURIComponent(p.body||""))}" style="display:block;padding:10px;color:var(--tint);text-decoration:none;font-weight:600">Send It from Mail</a></div>`:""}
    ${done?"":`${trustLine("send")}<div class="acts"><button class="no" data-act="reject">Don't Send</button><button data-act="revise">Edit</button><button data-act="handoff" data-mailto="${esc("mailto:"+encodeURIComponent((p.to||[]).join(","))+"?"+[p.cc?.length?"cc="+encodeURIComponent(p.cc.join(",")):"","subject="+encodeURIComponent(p.subject||""),"body="+encodeURIComponent(p.body||"")].filter(Boolean).join("&"))}"${p.reply_to?` data-reply="${esc(p.reply_to)}"`:""} hidden>Open in Mail</button><button class="go" data-act="approve">Send</button></div>`}</div>`;
}
function sendFx(b){   // Send: a paper plane takes off from the button (and a small tap in the hand)
  try{navigator.vibrate?.(12);}catch{}
  if(!b?.getBoundingClientRect||matchMedia("(prefers-reduced-motion: reduce)").matches)return;
  const r=b.getBoundingClientRect(),p=document.createElement("i");p.className="send-fx";p.setAttribute("aria-hidden","true");
  p.innerHTML=`<svg viewBox="0 0 24 24" width="26" height="26"><path d="M2.5 11.2 20.6 3.4c.7-.3 1.4.4 1.1 1.1l-7.8 18.1c-.3.7-1.3.6-1.5-.1l-2-6.6-6.6-2c-.7-.2-.8-1.2-.1-1.5Z" fill="currentColor"/><path d="m9.9 14 4.4-4.4" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/></svg>`;
  p.style.left=(r.left+r.width/2-13)+"px";p.style.top=(r.top+r.height/2-13)+"px";document.body.appendChild(p);
  const a=p.animate?.([{transform:"translate(0,0) rotate(0) scale(.6)",opacity:0},{transform:"translate(-6px,4px) rotate(-8deg) scale(1)",opacity:1,offset:.18},
    {transform:"translate(70px,-90px) rotate(8deg) scale(.9)",opacity:1,offset:.6},{transform:"translate(180px,-260px) rotate(14deg) scale(.5)",opacity:0}],
    {duration:850,easing:"cubic-bezier(.3,.1,.3,1)"});
  if(a)a.onfinish=()=>p.remove();else setTimeout(()=>p.remove(),900);
}
function editInline(c,aid,hash,after){   // change the draft right in the card: send it as you wrote it, or let AI polish it first
  const bd=c.querySelector(".body"), acts=c.querySelector(".acts"); if(!bd||!acts||c.querySelector(".ed-txt"))return;
  const isText=c.dataset.kind==="send_message", orig=(bd.querySelector(".imsg")||bd).textContent, oldActs=acts.innerHTML, oldBody=bd.outerHTML;
  bd.outerHTML=`<textarea class="ed-txt ${isText?"ed-imsg":""}" data-chat="${esc(String(S.chatId??""))}">${esc(orig)}</textarea>`;   // left this chat: the draft stops holding the screen
  const ta=c.querySelector(".ed-txt"); const fit=()=>{ta.style.height="auto";ta.style.height=ta.scrollHeight+"px";}; ta.oninput=fit; fit(); ta.focus();
  // emails: who it goes to and the subject are yours to change here too (tap ✕ to drop someone, type to add)
  const kv=c.querySelector(".kv"), oldKv=kv?kv.outerHTML:"";let R=null;
  if(!isText&&kv){const cells=[...kv.children],val=k=>{const i=cells.findIndex(x=>x.textContent===k);return i>=0?cells[i+1].textContent:"";};
    R={to:val("To").split(/,\s*/).filter(Boolean),cc:val("Cc").split(/,\s*/).filter(Boolean)};const from=val("From"),subj=val("Subject");
    const chips=f=>R[f].map((x,i)=>`<i>${esc(x)}<button type="button" data-rm="${f}|${i}" aria-label="Remove">×</button></i>`).join("")+`<input data-add="${f}" placeholder="${f==="to"?"Add":"Add Cc"}" inputmode="email" autocapitalize="off" autocomplete="off" spellcheck="false">`;
    kv.outerHTML=`<div class="ed-kv">${from?`<label>From</label><div style="padding:4px 0">${esc(from)}</div>`:""}<label>To</label><div class="ed-rc" data-f="to">${chips("to")}</div>
      <label>Cc</label><div class="ed-rc" data-f="cc">${chips("cc")}</div><label>Subject</label><input class="ed-subj" value="${esc(subj)}"></div>`;
    const ek=c.querySelector(".ed-kv"),draw=f=>{const box=ek.querySelector(`[data-f="${f}"]`);box.innerHTML=chips(f);bindRc(box);};
    const add=(f,inp)=>{const v=inp.value.trim().replace(/[,;]$/,"");if(!v)return;if(!/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(v))return toast("That isn't an email address");R[f].push(v);draw(f);ek.querySelector(`[data-add="${f}"]`).focus();};
    const bindRc=box=>{box.querySelectorAll("[data-rm]").forEach(b=>b.onclick=()=>{const [f,i]=b.dataset.rm.split("|");R[f].splice(+i,1);draw(f);});
      const inp=box.querySelector("[data-add]");inp.onkeydown=e=>{if(e.key==="Enter"||e.key===","||e.key===";"){e.preventDefault();add(inp.dataset.add,inp);}};inp.onblur=()=>add(inp.dataset.add,inp);};
    ek.querySelectorAll(".ed-rc").forEach(bindRc);}
  const fields=()=>{if(!R)return {};[...c.querySelectorAll(".ed-rc [data-add]")].forEach(i=>{const v=i.value.trim();if(/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(v)){R[i.dataset.add].push(v);i.value="";}});
    return {to:R.to,cc:R.cc,subject:c.querySelector(".ed-subj")?.value.trim()};};
  acts.innerHTML=`<button class="no" data-ed="cancel">Cancel</button><button data-ed="check">✨ Improve</button><button class="go" data-ed="send">Send</button>`;
  acts.querySelectorAll("[data-ed]").forEach(b=>b.onclick=async()=>{const e=b.dataset.ed, text=ta.value.trim();
    if(e==="cancel"){ta.outerHTML=oldBody;const ek=c.querySelector(".ed-kv");if(ek&&oldKv)ek.outerHTML=oldKv;acts.innerHTML=oldActs;bindCards(c.parentElement||c,after);return;}
    if(R&&e==="send"&&!fields().to.length)return toast("Add at least one person to send it to.");
    if(!text)return toast(isText?"The message is empty.":"The email is empty.");
    acts.querySelectorAll("button").forEach(x=>x.disabled=true); ta.dataset.done="1"; if(e==="send")sendFx(b);
    try{
      if(e==="check"){b.textContent="Polishing…";ta.classList.add("polishing");
        const j=await post(`/api/approvals/${aid}/edit`,{hash,body:text,check:true});   // polished in place, in this same card
        hash=j.hash;c.dataset.hash=j.hash;ta.value=j.text;fit();ta.classList.remove("polishing");b.textContent="✨ Improve";
        delete ta.dataset.done;acts.querySelectorAll("button").forEach(x=>x.disabled=false);return;}   // read it, then Send
      const j=await post(`/api/approvals/${aid}/edit`,{hash,body:text,...fields()});      // your version (and who it's to), same card…
      hash=j.hash;c.dataset.hash=j.hash;                                                   // a second tap (after Face ID) uses the new version
      await withFace(f=>post(`/api/approvals/${aid}/approve`,{hash,...f}));toast(isText?"Sent":"Sending…",true);}   // …and it goes
    catch(err){toast(err.message);if(/already handled/.test(err.message)){loadState();after?.();return;}   // gone on the Mac: show what's really there
      ta.classList.remove("polishing");b.textContent=e==="check"?"✨ Improve":"Send";delete ta.dataset.done;acts.querySelectorAll("button").forEach(x=>x.disabled=false);return;}
    loadState();after?.();});
}
function bindCards(root, after){
  root.querySelectorAll(".card[data-aid]").forEach(c=>{
    const aid=c.dataset.aid, hash=c.dataset.hash, kind=c.dataset.kind||"send_email", to=c.querySelector(".kv div:nth-child(2)")?.textContent;
    c.querySelectorAll("[data-ccdrop]").forEach(b=>b.onclick=async()=>{   // reply all by default: take someone off
      const ap=(S.msgs||[]).flatMap(m=>m.approvals||[]).find(x=>String(x.id)===String(aid));if(!ap)return;const p=ap.payload;
      const cc=[...c.querySelectorAll("[data-ccdrop]")].map(x=>x.dataset.ccdrop).filter(x=>x!==b.dataset.ccdrop);   // what the card shows now
      const acts=[...c.querySelectorAll("button")];acts.forEach(x=>x.disabled=true);   // nothing sends until the card and the Mac agree
      try{const j=await post(`/api/approvals/${aid}/edit`,{hash:c.dataset.hash||hash,body:p.body,to:p.to,cc});
        b.closest(".cc-chip")?.remove();p.cc=cc;if(j?.hash)c.dataset.hash=j.hash;acts.forEach(x=>x.disabled=false);loadState();after?.();}
      catch(e){toast(e.message);acts.forEach(x=>x.disabled=false);after?.();}});   // not changed: the card shows what will really go
    c.querySelectorAll("[data-callgo]").forEach(a=>a.addEventListener("click",()=>{        // the phone dials (it asks first)
      post(`/api/approvals/${aid}/approve`,{hash}).then(()=>{loadState();after?.();}).catch(()=>{});}));
    c.querySelectorAll("[data-act]").forEach(b=>b.onclick=()=>{
      const act=b.dataset.act;
      const sends=act==="approve"&&(kind==="send_email"||kind==="send_message");
      const go=async(body={})=>{c.querySelectorAll("[data-act]").forEach(x=>x.disabled=true);c.classList.add("busy");
        if(sends){sendFx(b);const ac=c.querySelector(".acts");if(ac)ac.outerHTML=`<div class="acts-status"><i class="spin"></i>Sending…</div>`;}   // the card says it, right away
        const slow=setTimeout(()=>{if(S.here&&["approve","handoff"].includes(act))toast("Confirm with Touch ID if your Mac asks…");},1200);
        try{const j=await withFace(f=>post(`/api/approvals/${aid}/${act}`,{hash,...body,...f}));clearTimeout(slow);
          if(!sends)toast(act==="revise"?"Rewriting the email…":j.message,act==="approve");}
        catch(e){clearTimeout(slow);toast(e.message);c.querySelectorAll("[data-act]").forEach(x=>x.disabled=false);}
        c.classList.remove("busy");setTimeout(()=>{if(c.isConnected)c.querySelectorAll("[data-act]").forEach(x=>x.disabled=false);},4000);   // in case the card isn't redrawn
        loadState();after();};
      if(act==="revise"&&(kind==="send_email"||kind==="send_message")) return editInline(c,aid,hash,after);   // edit in the same card
      if(kind==="call"&&act==="reject") return go();
      if(kind==="takeover"&&act==="takeover"&&S.chrome?.ready&&S.chrome?.use){   // the page right here in this chat: it's yours until Done
        const ap=(S.msgs||[]).flatMap(m=>m.approvals||[]).find(x=>String(x.id)===String(aid)), tk=ap?.task_id;
        if(tk!=null&&IS_PHONE)return takeFull(tk);   // iPhone: the page full screen, yours until Done
        if(tk!=null&&document.querySelector(`[data-liveweb][data-task="${tk}"]`)){lwHold(tk,true).then(()=>document.querySelector(`[data-liveweb][data-task="${tk}"]`)?.scrollIntoView({behavior:"smooth",block:"center"}));return;}
        if(tk!=null)return lwHold(tk,true).then(()=>{loadState();setTimeout(()=>document.querySelector(`[data-liveweb][data-task="${tk}"]`)?.scrollIntoView({behavior:"smooth",block:"center"}),400);});
        return chromeView({task:-1,title:"Your Turn",onDone:()=>post(`/api/approvals/${aid}/approve`,{hash}).then(()=>loadState()).catch(()=>{})});}
      if(kind==="takeover"&&act==="takeover"){S.takeoverPending={id:+aid,hash,reason:c.querySelector(".body")?.textContent||""};S.macSeg="screen";nav("#/mac");return;}   // a Mac app needs your hand: your Mac's screen (not Browser)
      if(kind==="takeover") return go();
      if(kind.startsWith("friend_")) return act==="pick"?go({slot:+b.dataset.slot}):go();
      if(kind==="private_notes") return act==="always"?post(`/api/approvals/${aid}/always`,{hash}).then(j=>{toast(j.message||"Shared",true);after?.();loadState();}).catch(e=>toast(e.message)):go();
      if(kind==="private_info"||kind==="app_share"||kind==="app_action"||kind==="add_event"||kind==="calendar_tidy"||kind==="calendar_change"||kind==="files_change"||kind==="send_message"||kind==="shortcut"||kind==="money_check") return go();
      if(kind==="signin"){
        if(act==="signin"){const all=[...(S.msgs||[]).flatMap(m=>m.approvals||[])];const a=all.find(x=>String(x.id)===aid)||{id:+aid,hash,payload:{site:c.querySelector(".head").textContent.split(" · ")[0]}};return loginCard({site:(a.payload||{}).site||"",url:(a.payload||{}).url||"",aid:a.status==="pending"?a.id:0,hash:a.hash,task:a.task_id||0});}
        return go();}
      if(act==="view"){let lv=c.querySelector("[data-liveweb]");if(lv){lv.remove();return;}
        const all=[...(S.msgs||[]).flatMap(m=>m.approvals||[])];const ap=all.find(x=>String(x.id)===aid)||{};
        c.querySelector(".acts").insertAdjacentHTML("beforebegin",`<button class="live-web in-card big" data-liveweb data-task="${ap.task_id||0}"><img alt=""></button>`);
        liveWeb(c.querySelector("[data-liveweb]"));return;}
      if(kind==="card"&&act==="card") return cardSheet({id:+aid,hash,site:c.querySelector(".head").textContent.split(" · ")[0]});
      if(kind==="card") return go();
      if(kind==="purchase"&&act==="approve") return go();
      if(kind==="purchase"&&act==="applepay"){S.liveBig=true;return go().then(()=>{if(IS_PHONE)actionSheet({title:"Pay with Apple Pay",message:"Scan the code on your Mac to pay.",actions:[...(c.dataset.url?[{label:"Open the Store Here",fn:()=>window.open(c.dataset.url,"_blank","noopener")}]:[]),{label:"OK",style:"cancel"}]});});}
      if(kind==="purchase") return go();
      if(act==="handoff"&&b.dataset.mailto){if(!S.here)location.href=b.dataset.mailto;return go();}   // phone: Mail opens with your reply written in; Mac: Yolkee opens the reply in Apple Mail
      if(act==="approve") return go();   // Send on the card is the yes: no second question
      if(act==="reject"){   // Don't Send: no second question; the draft and its ask simply go away
        const m=c.closest(".msg,.turn,.task,.ap-wrap")||c;m.style.transition="opacity .2s, transform .2s";m.style.opacity="0";m.style.transform="scale(.98)";
        return post(`/api/approvals/${aid}/reject`,{hash}).then(j=>{memDrop("/api/chats");if(j.chat_gone){S.chats=(S.chats||[]).filter(x=>x.id!==S.chatId);CHATS.drop?.(S.chatId);setChat(null);nav("#/chat");loadSideChats();return;}
          setTimeout(()=>{m.remove();after?.();},200);}).catch(e=>{m.style.opacity="";m.style.transform="";toast(e.message);});}
      sheet({title:"Edit Email",right:"Rewrite",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px"><textarea class="inp" id="revTxt" style="min-height:120px;font-family:var(--font);font-size:17px" placeholder="What should change?"></textarea></div></div>`,
        onOpen:sh=>setTimeout(()=>sh.querySelector("#revTxt").focus(),100),
        onRight:async sh=>{const text=sh.querySelector("#revTxt").value.trim();if(!text){toast(`Tell ${name()} what to change.`);return false;}await go({text});}});
    });
  });
}
function bindChat(el){
  el.querySelectorAll("[data-who]").forEach(b=>b.onclick=()=>{nav("#/yolkee");});
  el.querySelectorAll(".me").forEach(b=>b.onclick=()=>{const m=$("#ma-"+b.dataset.tid);m.hidden=!m.hidden;});
  el.querySelectorAll("[data-psave]").forEach(b=>b.onclick=()=>savePic(+b.dataset.psave));
  el.querySelectorAll(".mf-x").forEach(x=>x.onclick=e=>{e.stopPropagation();const me=x.closest(".me"),p=me.querySelector(".mf-p"),open=p.hidden;p.hidden=!open;me.classList.toggle("open",open);x.setAttribute("aria-expanded",open);});
  el.querySelectorAll("[data-tpopen]").forEach(b=>b.onclick=()=>{if(S.tpShut)delete S.tpShut[b.dataset.tpopen];S.tp=null;taskPaneSync();});
  el.querySelectorAll("[data-stop]").forEach(b=>b.onclick=async()=>{try{toast((await post(`/api/tasks/${b.dataset.stop}/stop`)).message);}catch(e){toast(e.message);}});
  el.querySelectorAll("[data-retry]").forEach(b=>b.onclick=async()=>{try{await post(`/api/tasks/${b.dataset.retry}/retry`,b.dataset.ai?{ai:b.dataset.ai}:{});refresh();}catch(e){toast(e.message);}});
  el.querySelectorAll("[data-cont]").forEach(b=>b.onclick=async()=>{try{await post(`/api/tasks/${b.dataset.cont}/continue`);refresh();}catch(e){toast(e.message);}});
  el.querySelectorAll("[data-deltask]").forEach(b=>b.onclick=()=>actionSheet({message:`Delete this message and ${name()}'s reply?`,actions:[{label:"Delete",style:"destructive",fn:async()=>{await del("/api/tasks/"+b.dataset.deltask);refresh();}},{label:"Cancel",style:"cancel"}]}));
  el.querySelectorAll("[data-steps]").forEach(b=>b.onclick=()=>{const id=+b.dataset.steps;S.open.has(id)?S.open.delete(id):S.open.add(id);renderChat();});
  el.querySelectorAll("[data-form]").forEach(box=>{
    const fields=[...box.querySelectorAll(".fm-field")], go=box.querySelector("[data-fgo]");
    const ready=()=>{if(go)go.disabled=fields.some(f=>!f.dataset.multi&&!f.querySelector(".choice.on"));};
    fields.forEach(f=>f.querySelectorAll("[data-fopt]").forEach(b=>b.onclick=()=>{
      if(!f.dataset.multi)f.querySelectorAll(".choice").forEach(x=>x.classList.toggle("on",x===b));else b.classList.toggle("on");ready();}));
    ready();
    if(go)go.onclick=()=>{const ans=fields.map(f=>{const v=[...f.querySelectorAll(".choice.on")].map(x=>x.dataset.fopt);
        if(!v.length)return "";return (f.dataset.label?f.dataset.label+": ":"")+v.join(", ");}).filter(Boolean).join(" · ");
      box.classList.add("stale");box.querySelectorAll("button").forEach(x=>x.disabled=true);submit(ans||"Done");};
  });
  el.querySelectorAll("[data-choices]").forEach(box=>{
    const multi=!!box.dataset.multi, picked=new Set(), send=box.querySelector(".choice-send");
    box.querySelectorAll("[data-choice]").forEach(b=>b.onclick=()=>{
      if(!multi){box.classList.add("stale");box.querySelectorAll("button").forEach(x=>x.disabled=true);b.classList.add("on");if(PHOTO_Q[b.dataset.choice])return PHOTO_Q[b.dataset.choice]();if(REPORT_Q[b.dataset.choice]){b.closest("button,.choices")&&box.classList.remove("stale");box.querySelectorAll("button").forEach(x=>x.disabled=false);return REPORT_Q[b.dataset.choice]();}if(b.dataset.choice==="Try Again"&&(S.msgs||[]).some(m=>m.retryMeal))return quickMeal();submit(b.dataset.choice);return;}
      const v=b.dataset.choice;picked.has(v)?picked.delete(v):picked.add(v);b.classList.toggle("on");if(send)send.disabled=!picked.size;});
    if(send)send.onclick=()=>{box.classList.add("stale");box.querySelectorAll("button").forEach(x=>x.disabled=true);submit([...picked].join(", "));};
    const o=box.querySelector("[data-other]"); if(o)o.onclick=()=>{setMode("text");input.focus();};
  });
  el.querySelectorAll("[data-listen]").forEach(b=>b.onclick=()=>{
    unlockAudio();
    if(b.classList.contains("on")){stopVoice();return;}
    document.querySelectorAll(".listen.on").forEach(x=>x.classList.remove("on"));
    const t=S.msgs.find(m=>m.id===+b.dataset.listen);if(t){b.classList.add("on");speak(t.result);}});
  el.querySelectorAll("[data-mid]").forEach(b=>{b.onclick=()=>openInMail(b.dataset.mid);mailLink(b.dataset.mid);});   // links ready before you tap
  el.querySelectorAll("[data-liveweb]").forEach(liveWeb);bindLwCtl(el);devLive(el);devLock();
  el.querySelectorAll("[data-week]").forEach(fillWeek);
  bindCards(el,refresh);
}
// The page the agent is working on, in its chat: locked while it works; Take Over makes it yours (tap, type,
// 🔑 passwords), Hand Back gives it back and the agent goes on (⌘. does both on the Mac). The same everywhere.
// The same four words everywhere, and on its tab group in Chrome: Working · Needs you · You're driving · Done.
const LW_ST={work:"Working",needs:"Needs you",drive:"You're driving",done:"Done"};
function lwState(t){if(!["running","queued"].includes(t.status))return "done";if(S.held?.[t.id])return "drive";
  return (t.approvals||[]).some(x=>x.status==="pending")?"needs":"work";}
const lwChip=k=>`<span class="lw-st st-${k}" data-lwst="${k}"><i></i>${LW_ST[k]}</span>`;
function lwCtl(t){if(!["running","queued"].includes(t.status))return "";
  const st=lwState(t),chip=lwChip(st),fill=st==="needs"?"":"fill",   // a card below asks (an OK, a card): its button is the one to tap
    row=(x,c="")=>`<div class="lw-ctl ${c}" data-lwctl="${t.id}">${chip}${x}</div>`;
  if(!(S.chrome?.ready&&S.chrome?.use))return row("");
  if(st!=="drive"&&(t.approvals||[]).some(x=>x.status==="pending"&&x.kind==="takeover"))return row("");   // the card below already asks: one Take Over, not two
  if(IS_PHONE)return st==="drive"?row(`<button class="pill-btn" data-lwfull="${t.id}">Open</button><button class="pill-btn fill" data-lwdone="${t.id}">Hand Back</button>`)
    :row(`<button class="pill-btn ${fill}" data-lwfull="${t.id}">Take Over</button>`);   // the page full screen, laid out for the phone
  if(st!=="drive")return row(`<button class="pill-btn ${fill}" data-lwtake="${t.id}" title="Take Over (⌘.)">Take Over</button>`);
  return row(`<button class="pill-btn fill lw-done" data-lwdone="${t.id}" title="Hand Back (⌘.)">Hand Back</button><form class="cv-type lw-type" data-lwform="${t.id}"><button type="button" class="cv-k" data-lwpw aria-label="Password">🔑</button>
    <input name="username" placeholder="Tap a field on the page, then type" autocomplete="username" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="go">
    <button type="button" class="cv-k" data-lwk="Backspace" aria-label="Delete">⌫</button><button type="button" class="cv-k" data-lwk="Tab" aria-label="Next field">⇥</button><button class="cv-go" type="submit">Go</button></form>`,"yours");}
// Done: the tabs that task opened in Chrome close with one tap (only asked for a while after it ran; they close by themselves later)
function lwFin(t){if(!(S.chrome?.ready&&S.chrome?.use)||["running","queued"].includes(t.status)||!webTask(t)||Date.now()/1000-(t.updated_at||t.created_at||0)>3*3600)return "";
  if([...(S.msgs||[])].reverse().find(webTask)?.id!==t.id)return "";   // the chat's latest web task (a newer one carries on in its tab)
  S.lwTabs=S.lwTabs||{};const n=S.lwTabs[t.id];
  if(n==null){S.lwTabs[t.id]=0;api(`/api/chrome/url?task=${t.id}&tabs=1`).then(j=>{if(j.tabs>0){S.lwTabs[t.id]=j.tabs;if(tab()==="chat")renderChat();}}).catch(()=>{});return "";}
  return n>0?`<div class="lw-ctl lw-fin" data-lwctl="${t.id}">${t.status==="done"?lwChip("done"):""}<button class="pill-btn" data-lwclose="${t.id}">Close Tabs</button></div>`:"";}
// ⌘. on the Mac: take over the page the agent is working on, or hand it back (one key, both ways)
document.addEventListener("keydown",e=>{if(IS_PHONE||!e.metaKey||e.ctrlKey||e.altKey||!(e.key==="."||e.code==="Period"))return;
  if(!(S.chrome?.ready&&S.chrome?.use))return;
  const t=[...(S.msgs||[])].reverse().find(m=>["running","queued"].includes(m.status)&&webTask(m));if(!t)return;
  e.preventDefault();lwHold(t.id,!S.held?.[t.id]);});
// iPhone: Take Over opens the page full screen, laid out for the phone, live; tap, type (🔑 for passwords), scroll.
// Hand Back gives it back and the agent goes on.
async function takeFull(tk){
  if(!S.held?.[tk])await lwHold(tk,true);
  if(!S.held?.[tk])return;
  document.querySelector(".tkfull")?.remove();
  const ov=document.createElement("div");ov.className="tkfull";let open=true;
  ov.innerHTML=`<div class="tkf-h">${lwChip("drive")}<small class="tkf-w">${esc(name())} waits</small><button class="pill-btn fill" id="tkfDone">Hand Back</button></div><div class="tkf-b"></div>`;
  document.body.appendChild(ov);requestAnimationFrame(()=>ov.classList.add("on"));
  chromePane(ov.querySelector(".tkf-b"),()=>open&&ov.isConnected,tk);
  ov.querySelector("#tkfDone").onclick=async()=>{open=false;ov.classList.remove("on");setTimeout(()=>ov.remove(),250);
    await post("/api/chrome/act",{task:tk,op:"view",phone:false}).catch(()=>{});await lwHold(tk,false);};}
async function lwHold(task,on){S.held=S.held||{};
  const phone=on&&matchMedia("(max-width:899px)").matches;   // on a phone the page takes the phone's layout and size
  const size=phone?{phone:true,w:Math.round(innerWidth),h:Math.max(480,Math.round(innerHeight-190))}:{};
  try{await post("/api/chrome/hold",{task,on,...size});}catch(e){toast(e.message);return;}
  if(on){S.held[task]=1;(S.tpWasHeld=S.tpWasHeld||{})[task]=1;}else delete S.held[task];
  renderChat();if(!on)toast(`${name()} is back on it`,true);}
// Developer, from any chat: the request's timeline lives in the chat it was asked from; the chat waits while it works
S.devLive={};
function devLock(){const busy=Object.entries(S.devLive).some(([id,L])=>document.querySelector(`[data-devlive="${id}"]`)&&(L?.ms||[]).some(m=>["running","queued"].includes(m.status)));
  if(S.devTo&&(S.devToChat!==S.chatId||tab()==="dev"))S.devTo=null;   // on the Developer tab the field already goes to the developer
  if(input.dataset.ph==null)input.dataset.ph=input.placeholder;
  input.disabled=busy;input.placeholder=busy?"The developer is working…":S.devTo?(S.devTo.dev?"Answer the developer":"Tell the developer what to change"):inChat()&&jobOf(S.chatId)?"Tell it what to do better":input.dataset.ph;
  $("#compRow")?.classList.toggle("dev-on",!!S.devTo&&!busy);$("#compRow")?.classList.toggle("dev-busy",busy);
  const b=$("#devBtn");if(b){b.hidden=true;b.classList.toggle("on",!!S.devTo);}   // the field stays full width (Developer is in the drawer)
  if(busy){$("#send").hidden=true;}}
function devAim(to){S.devTo=to;S.devToChat=S.chatId;devLock();input.focus();}
function paintDev(b){const L=S.devLive[b.dataset.devlive],id=b.dataset.devlive,head=`<a class="dv-h" href="#/dev/${id}">${I('<path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/>')}<b>Developer</b>`;
  if(!L){b.innerHTML=`${head}<em>Starting</em></a>`;return;}
  if(L.gone){b.innerHTML=`${head}<em>Deleted</em></a>`;return;}
  const t=(L.ms||[]).find(m=>m.id===+b.dataset.devtask)||(L.ms||[]).slice(-1)[0]||{},run=["running","queued"].includes(t.status),t0=t.created_at||Date.now()/1000,ago=s=>{const d=Math.max(0,Math.round(s-t0));return Math.floor(d/60)+":"+String(d%60).padStart(2,"0");};
  const steps=(t.steps||[]).filter(x=>x.text&&x.kind!=="init").slice(-7);
  const mins=Math.max(1,Math.round((Date.now()/1000-t0)/60));
  const said=String(t.result||"").replace(/```[\s\S]*?(```|$)/g,"").replace(/[*_#`]/g,"").trim();
  b.innerHTML=`${head}<em>${run?(t.status==="queued"?"Waiting to start":`Working · ${mins} min`):t.status==="failed"?"Didn't finish":"Done"}</em></a>
    ${steps.length?`<ol class="dv-tl">${steps.map((x,i)=>`<li class="${run&&i===steps.length-1?"now":""}"><span>${esc(String(x.text).slice(0,90))}</span><time>${ago(x.ts||t0)}</time></li>`).join("")}</ol>`:""}
    ${!run&&said?`<div class="dv-said">${esc(said.slice(0,420))}${said.length>420?"…":""}</div>`:""}
    ${run?"":`<div class="dv-acts"><button class="pill-btn" data-devreply="${id}">Reply</button>${L.ready?`<button class="pill-btn fill" data-updnow>Update Now</button>`:""}</div>`}`;}
async function devLive(el){[...el.querySelectorAll("[data-devlive]")].forEach(paintDev);
  if(devLive.t||!el.querySelector("[data-devlive]"))return;
  const tick=async()=>{devLive.t=0;const ids=[...new Set([...document.querySelectorAll("[data-devlive]")].map(b=>b.dataset.devlive))];if(!ids.length)return;
    let ready=0;try{ready=(await api("/api/dev")).ready||0;}catch{}
    for(const id of ids){try{const j=await api("/api/chats/"+id);const ms=j.messages||[];S.devLive[id]={ms,ready};}catch(e){if(/not found|exist/i.test(e.message||""))S.devLive[id]={gone:1};}}
    document.querySelectorAll("[data-devlive]").forEach(paintDev);devLock();
    if(ids.some(id=>(S.devLive[id]?.ms||[]).some(m=>["running","queued"].includes(m.status))))devLive.t=setTimeout(tick,3000);};
  devLive.t=setTimeout(tick,50);}
// the Mac is away: your Claude or ChatGPT, in their app or site, with the question already typed (it goes to them, not to the Mac)
const ASK_WEB={claude:q=>"https://claude.ai/new?q="+encodeURIComponent(q),chatgpt:q=>"https://chatgpt.com/?q="+encodeURIComponent(q)};
document.addEventListener("click",e=>{const a=e.target.closest?.("[data-askweb]");if(!a)return;e.preventDefault();
  const it=OFF.q().find(x=>String(x.id)===a.dataset.q);if(it)window.open(ASK_WEB[a.dataset.askweb](it.prompt.slice(0,4000)),"_blank","noopener");});
document.addEventListener("click",e=>{const a=e.target.closest?.("[data-askphone]");if(a){e.preventDefault();const it=OFF.q().find(x=>String(x.id)===a.dataset.askphone);if(it)OFF.askPhone(it.prompt,it.id);}});
document.addEventListener("click",e=>{const r=e.target.closest?.("[data-devreply]");if(r){e.preventDefault();devAim({dev:+r.dataset.devreply});return;}
  if(e.target.closest?.("#devBtn")){e.preventDefault();S.devTo?(S.devTo=null,devLock()):devAim({});}});
// On iPhone, taking over opens the page itself (full size, the site's own app if you have it), not a picture of the Mac's
async function pageUrls(el){S.pageUrl=S.pageUrl||{};
  for(const tk of new Set([...el.querySelectorAll("[data-pgurl]")].map(a=>a.dataset.pgurl))){
    try{const j=await api(`/api/chrome/url?task=${tk}`);S.pageUrl[tk]=j.url||"";}catch{}
    document.querySelectorAll(`[data-pgurl="${tk}"]`).forEach(a=>{const u=safeUrl(S.pageUrl[tk]);if(u)a.href=u;});}}
function bindLwCtl(el){
  pageUrls(el);
  el.querySelectorAll("[data-pgurl]").forEach(a=>a.addEventListener("click",e=>{const tk=a.dataset.pgurl;
    if(!S.pageUrl?.[tk]){e.preventDefault();toast("Getting the page…");pageUrls(document);return;}
    if(a.dataset.lwopen)lwHold(+tk,true);
    if(a.hasAttribute("data-tkopen")){const box=a.closest("[data-tkacts]");a.hidden=true;box?.querySelector('[data-act="approve"]')?.removeAttribute("hidden");}}));
  el.querySelectorAll("[data-lwtake]").forEach(b=>b.onclick=()=>lwHold(+b.dataset.lwtake,true));
  el.querySelectorAll("[data-lwfull]").forEach(b=>b.onclick=()=>takeFull(+b.dataset.lwfull));
  el.querySelectorAll("[data-lwdone]").forEach(b=>b.onclick=()=>lwHold(+b.dataset.lwdone,false));
  el.querySelectorAll("[data-lwclose]").forEach(b=>b.onclick=async()=>{const id=+b.dataset.lwclose;b.disabled=true;
    try{await post("/api/chrome/act",{task:id,op:"close_tabs"});S.lwTabs[id]=0;renderChat();toast("Tabs closed",true);}catch(e){b.disabled=false;toast(e.message);}});
  el.querySelectorAll("[data-lwform]").forEach(f=>{const task=+f.dataset.lwform,inp=f.querySelector("input"),act=b=>post("/api/chrome/act",{task,...b}).catch(e=>toast(e.message));
    f.onsubmit=e=>{e.preventDefault();const v=inp.value;inp.value="";act({op:"type",text:v,key:"Enter"});};
    f.querySelectorAll("[data-lwk]").forEach(b=>b.onclick=()=>{const v=inp.value;inp.value="";act({op:"type",text:v,key:b.dataset.lwk});});
    f.querySelector("[data-lwpw]").onclick=e=>{const pw=inp.type!=="password";inp.type=pw?"password":"text";inp.name=pw?"password":"username";inp.autocomplete=pw?"current-password":"username";
      inp.placeholder=pw?"Password":"Tap a field on the page, then type";e.currentTarget.classList.toggle("on",pw);inp.focus();};});
}
// a task working on a web page (its steps say so, or it's yours right now)
function webTask(t){const steps=t.steps||[];return !!(S.held?.[t.id]||(t.approvals||[]).some(x=>x.status==="pending"&&x.kind==="takeover"&&S.chrome?.ready&&S.chrome?.use)
  ||steps.some(s=>/^(Open|Click|Type|Read the page|Scroll|Choose|Go back|Search|Press|Look at the page|Ask you to (sign in|approve|add a card|take over))/i.test(s.text)||/browser|chrome|https?:\/\/|\b[\w-]+\.(com|co|org|net|io|app|ai|gov|edu|us|uk|cn)\b/i.test(s.text)));}
/* ---------- the Mac: a task on the web opens its page beside the chat, live (Stop, Take Control, close). On the
   iPhone it stays in the conversation as the live picture. ---------- */
const tpWide=()=>!IS_PHONE&&innerWidth>=1180;
const tpHost=u=>{try{return new URL(u).hostname.replace(/^www\./,"");}catch{return "";}};
function tpTitle(t){return t.label||String(t.prompt||"").split(/\n/)[0].slice(0,80);}
function tpCard(t){const shot=S.liveShots?.[t.id];   // in the chat: a small card for the page that's open beside it
  return `<div class="tp-card"><div class="tp-ch">${I('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9S14.6 18.4 12 21c-2.6-2.6-3.8-5.6-3.8-9S9.4 5.6 12 3z"/>')}<span><b>${esc(tpTitle(t))}</b>${lwChip(lwState(t))}</span></div>
    <button class="tp-thumb" data-tpopen="${t.id}" data-tpshot="${t.id}"><img alt="" ${shot?`src="${shot}"`:""}></button><button class="tp-openb" data-tpopen="${t.id}">Open Browser</button></div>`;}
async function tpThumbs(){   // the card's little picture keeps up, a few seconds apart
  if(S.tpThumbLoop)return;S.tpThumbLoop=true;S.liveShots=S.liveShots||{};
  try{while(document.querySelector("[data-tpshot]")){
    for(const b of document.querySelectorAll("[data-tpshot]")){const tk=b.dataset.tpshot;
      try{const r=await fetch(`/api/browser/taskshot?task=${tk}&t=${Date.now()}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
        if(r.ok){const bl=await r.blob();if(bl.size){const u=URL.createObjectURL(bl),old=S.liveShots[tk];S.liveShots[tk]=u;
          document.querySelectorAll(`[data-tpshot="${tk}"] img`).forEach(i=>i.src=u);if(old)setTimeout(()=>URL.revokeObjectURL(old),3000);}}}catch{}}
    await new Promise(r=>setTimeout(r,document.hidden?5000:3000));}}
  finally{S.tpThumbLoop=false;}}
// only a task that really has a page open in Chrome gets the panel (a step that merely names a site doesn't)
function tpHas(id){S.tpHas=S.tpHas||{};const v=S.tpHas[id];
  if(v===true)return true;
  if(!v||(v.no&&Date.now()-v.at>5000)){S.tpHas[id]={at:Date.now(),no:false};
    api(`/api/chrome/url?task=${id}`).then(j=>{if(j.url){S.tpHas[id]=true;if(tab()==="chat")renderChat();}else S.tpHas[id]={at:Date.now(),no:true};})
      .catch(()=>{S.tpHas[id]={at:Date.now(),no:true};});}
  return false;}
function taskPaneSync(){
  if(document.querySelector("[data-tpshot]"))tpThumbs();
  const pane=$("#taskPane");if(!pane)return;
  const here=tpWide()&&inChat()&&tab()==="chat", shut=S.tpShut||{};
  let t=here?[...(S.msgs||[])].reverse().find(m=>["running","queued"].includes(m.status)&&webTask(m)&&!shut[m.id]&&tpHas(m.id)):null;
  if(!t&&here&&S.tp&&!shut[S.tp])t=(S.msgs||[]).find(m=>m.id===S.tp)||null;   // it finished: the last page stays until you close it
  if(!t){if(!pane.hidden){pane.hidden=true;pane.innerHTML="";document.body.classList.remove("tp-on");S.tp=null;}return;}
  if(S.tp!==t.id){S.tp=t.id;S.tpHost="";pane.hidden=false;document.body.classList.add("tp-on");
    pane.innerHTML=`<div class="tp-head"><div class="tp-t"><b></b><small></small></div><button class="tp-stop" data-tpstop>${I('<circle cx="12" cy="12" r="9"/><rect x="9" y="9" width="6" height="6" rx="1" fill="currentColor"/>')}Stop</button>
      <button class="tp-take" data-tptake></button><button class="tp-x" data-tpx aria-label="Close">${I('<path d="M6 6l12 12M18 6L6 18"/>')}</button></div><div class="tp-body"></div>`;
    const my=t.id;chromePane(pane.querySelector(".tp-body"),()=>S.tp===my&&!pane.hidden,t.id);
    pane.querySelector("[data-tpstop]").onclick=async()=>{try{toast((await post(`/api/tasks/${S.tp}/stop`)).message);}catch(e){toast(e.message);}};
    pane.querySelector("[data-tptake]").onclick=()=>lwHold(S.tp,!S.held?.[S.tp]);
    pane.querySelector("[data-tpx]").onclick=()=>{const id=S.tp;(S.tpShut=S.tpShut||{})[id]=1;if(S.held?.[id])lwHold(id,false);else if(S.tpWasHeld?.[id])post("/api/chrome/hold",{task:id,on:false}).catch(()=>{});   // closing it hands the page back
      taskPaneSync();renderChat();};
    (async()=>{while(S.tp===my&&!pane.hidden&&!pane.classList.contains("fin")){try{const j=await api(`/api/chrome/url?task=${my}`);const h=tpHost(j.url);const sm=pane.querySelector(".tp-t small");if(sm&&!pane.classList.contains("fin")){S.tpHost=h;tpSay(sm,(S.msgs||[]).find(m=>m.id===my));}}catch{}
      await new Promise(r=>setTimeout(r,2500));}})();}
  pane.querySelector(".tp-t b").textContent=tpTitle(t);
  const fin=!["running","queued"].includes(t.status);pane.classList.toggle("fin",fin);
  if(fin&&S.held?.[t.id])delete S.held[t.id];   // finished: nothing to hand back
  if(fin){const sm=pane.querySelector(".tp-t small");if(sm){if(t.status==="done")tpSay(sm,t);else{sm.dataset.say="";sm.textContent=t.status==="failed"?"Stopped: it didn't finish":"Stopped";}}}
  const mine=!fin&&!!S.held?.[t.id],tk=pane.querySelector("[data-tptake]");tk.textContent=mine?"Hand Back":"Take Over";tk.title=(mine?"Hand Back":"Take Over")+" (⌘.)";tk.classList.toggle("on",mine);tk.classList.toggle("soft",!fin&&lwState(t)==="needs");   // a card asks: its button is the one to tap
  pane.classList.toggle("yours",mine);
  const sm=pane.querySelector(".tp-t small");if(sm&&!fin)tpSay(sm,t);}
// the panel's line: its state, then the site it's on
function tpSay(sm,t){if(!t)return;const k=lwState(t),h=S.tp===t.id?S.tpHost:"";if(sm.dataset.say===k+h)return;sm.dataset.say=k+h;
  sm.innerHTML=lwChip(k)+(h?`<span class="tp-host">${esc(h)}</span>`:"");}
addEventListener("resize",()=>{clearTimeout(S.tpR);S.tpR=setTimeout(()=>{if(tab()==="chat")renderChat();},200);});
async function liveWeb(box){   // what the task is doing on its web page, right in the chat (its tab is in Mac → Browser)
  box.onclick=e=>{e.stopPropagation();const tk=+box.dataset.task;
    if(S.held?.[tk]){const img=box.querySelector("img"),r=img.getBoundingClientRect();if(!r.width)return;   // yours: the tap goes to the page
      post("/api/chrome/act",{task:tk,op:"tap",x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height}).catch(er=>toast(er.message));
      setTimeout(()=>box.parentNode?.querySelector(`[data-lwform="${tk}"] input`)?.focus(),120);return;}
    if(S.chrome?.ready&&S.chrome?.use&&document.querySelector(`[data-lwtake="${tk}"]`)){lwHold(tk,true).then(()=>toast("You're driving",true)).catch(er=>toast(er.message));return;}   // tap the page: it's yours right away
    S.liveBig=S.liveBig===false;document.querySelectorAll("[data-liveweb]").forEach(x=>x.classList.toggle("big",S.liveBig));};
  if(!box.dataset.wheel){box.dataset.wheel=1;box.addEventListener("wheel",e=>{const tk=+box.dataset.task;if(!S.held?.[tk])return;e.preventDefault();post("/api/chrome/act",{task:tk,op:"scroll",dy:e.deltaY}).catch(()=>{});},{passive:false});
    let y0=null;box.addEventListener("touchstart",e=>{y0=e.touches[0].clientY;},{passive:true});
    box.addEventListener("touchmove",e=>{const tk=+box.dataset.task;if(!S.held?.[tk]||y0==null)return;const dy=y0-e.touches[0].clientY;if(Math.abs(dy)>14){post("/api/chrome/act",{task:tk,op:"scroll",dy:dy*2.2}).catch(()=>{});y0=e.touches[0].clientY;}},{passive:true});}
  if(S.liveLoop) return; S.liveLoop=true; S.liveShots=S.liveShots||{};
  try{while(document.querySelector("[data-liveweb]")){
    const tasks=[...new Set([...document.querySelectorAll("[data-liveweb]")].map(x=>x.dataset.task||"0"))];
    for(const tk of tasks){try{const r=await fetch(`/api/browser/taskshot?task=${tk}&t=${Date.now()}`,{credentials:"same-origin",headers:{"X-Yolkee":"1"}});
      const boxes=document.querySelectorAll(`[data-liveweb][data-task="${tk}"]`);S.liveMiss=S.liveMiss||{};
      if(r.ok){const b=await r.blob();if(b.size){const u=URL.createObjectURL(b);const old=S.liveShots[tk];S.liveShots[tk]=u;S.liveMiss[tk]=0;
        boxes.forEach(x=>{x.removeAttribute("data-msg");const i=x.querySelector("img");if(i)i.src=u;});if(old)setTimeout(()=>URL.revokeObjectURL(old),3000);continue;}}
      S.liveMiss[tk]=(S.liveMiss[tk]||0)+1;   // no picture yet: say why instead of an empty box
      if(S.liveMiss[tk]>=3)boxes.forEach(x=>x.dataset.msg=S.chrome?.ready===false?"Chrome is closed on your Mac":"Loading…");}catch{}}
    await new Promise(r=>setTimeout(r,document.hidden?4000:1200));}}
  finally{S.liveLoop=false;}
}
const MAILLINK={}, MAILURL={};
function mailLink(id){return MAILLINK[id]||(MAILLINK[id]=api(`/api/mail/${id}/link`).then(j=>j.url).catch(()=>{delete MAILLINK[id];return null;}));}
// Tap an email anywhere: it opens right here, all of it, with Reply. "Open in Mail" is a real link (taps always work on iOS).
function openInMail(id){mailSheet(id);}
const mailReplyAsk=(id,from,subj)=>`Draft a reply to the email${from?` from ${from}`:""}${subj?` about "${subj}"`:""} (mail id ${id}). Read it first, keep it short, and reply in the same thread (reply_to ${id}). Show me the draft to approve. In your answer just tell me in a line what they wrote; don't repeat the draft.`;
// Reply to an email: first a quick "what do you want to say?", so the draft says what you mean. Or "Just Write It".
// a reply already on its way for this email: straight to its chat, where it's being written (never a second one)
const REPLIES={get(){try{return JSON.parse(localStorage.getItem("yolkee.replies")||"{}");}catch{return {};}},
  put(mid,cid){const r=this.get();r[mid]={cid,at:Date.now()};try{localStorage.setItem("yolkee.replies",JSON.stringify(Object.fromEntries(Object.entries(r).slice(-80))));}catch{}},
  open(mid){const r=this.get()[mid];if(!r||Date.now()-r.at>2*864e5)return 0;const c=(S.chats||[]).find(x=>x.id===r.cid);return c||!S.chats?.length?r.cid:0;}};
async function replyChat(mid,prompt,label){const cid=await askChat(prompt,label);if(cid&&mid)REPLIES.put(String(mid),cid);}
function mailReply(id,from,subj){const open=REPLIES.open(String(id));if(open){setChat(open);nav("#/chat/"+open);return;}   // already replying: go there
  const who=String(from||"").replace(/\s*<.*$/,"").replace(/\s*\(in [^)]*\)$/,"").replace(/"/g,"").trim(),ask=mailReplyAsk(id,from,subj);
  sheet({title:"",left:"Cancel",body:`<div class="to-hd">${yolkee(44,"happy")}<div><b>What do you want to say?</b>${who?`<small>to ${esc(who)}</small>`:""}</div></div>
    <div class="to-cmp"><textarea id="rpGist" rows="1" placeholder="Roughly, e.g. yes, Friday works" enterkeyhint="go"></textarea>
      <button class="to-send" id="rpGo" aria-label="Write It" disabled>${I('<path d="M12 19V5M5.5 11.5L12 5l6.5 6.5"/>')}</button></div>
    <div class="to-chips"><button data-rpjust>${I('<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>')}Just Write It</button></div>`,
    onOpen:(el,close)=>{const ta=el.querySelector("#rpGist"),sb=el.querySelector("#rpGo"),label=`Reply to ${who||"email"}`;
      const go=()=>{const v=ta.value.trim();if(!v)return;close();
        replyChat(id,`${ask}\nWhat I want to say: ${v}\nWrite the reply around that, in my words. Don't add promises, plans or details I didn't give.`,label);};
      sb.onclick=go;ta.oninput=()=>{sb.disabled=!ta.value.trim();ta.style.height="auto";ta.style.height=Math.min(ta.scrollHeight,140)+"px";};
      ta.onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();go();}};
      el.querySelector("[data-rpjust]").onclick=()=>{close();replyChat(id,ask,label);};setTimeout(()=>ta.focus(),200);}});}
const msgIdOf=id=>(String(id||"").match(/^(?:fu-)?t(\d+)$/)||[])[1]||"";
// Reading an email or a text: clean type, quoted history folded away; Reply asks Yolkee; the app icon opens Mail or Messages on the iPhone
const who0=f=>String(f||"").replace(/\s*<.*$/,"").replace(/"/g,"").trim();
const avatar=(n,sz=40)=>{const h=[...String(n||"?")].reduce((a,c)=>a+c.charCodeAt(0),0)%360,ini=String(n||"?").trim().split(/\s+/).slice(0,2).map(w=>w[0]||"").join("").toUpperCase();
  return `<span class="rd-av" style="width:${sz}px;height:${sz}px;background:hsl(${h} 38% 52%)">${esc(ini||"?")}</span>`;};
function mailBody(t){t=String(t||"").replace(/\r/g,"").replace(/[ \t]+\n/g,"\n").replace(/‌| /g," ");
  const L=t.split("\n");let cut=L.findIndex((l,i)=>/^On .{6,140}wrote:\s*$/.test(l)||/^-{2,}\s*(Original|Forwarded) Message/i.test(l)||/^From: .+/.test(l)&&i>2&&/^(Sent|Date): /.test(L[i+1]||"")||(/^>/.test(l)&&/^>/.test(L[i+1]||"")));
  const main=(cut>0?L.slice(0,cut):L).join("\n").trim(), quoted=cut>0?L.slice(cut).join("\n").trim():"";
  const para=x=>x.split(/\n{2,}/).map(p=>p.trim()).filter(Boolean).map(p=>`<p>${linkify(p).replace(/\n/g,"<br>")}</p>`).join("");
  return para(main)+(quoted?`<details class="rd-quote"><summary>Earlier messages</summary><div>${para(quoted.replace(/^> ?/gm,""))}</div></details>`:"");}
const appBtn=(k,href,label)=>`<a class="rd-app" ${href?`href="${esc(href)}"`:""} aria-label="${label}">${srcIcon(k,40)}</a>`;
const ACT_I={join:'<rect x="2.5" y="6" width="13" height="12" rx="2.5"/><path d="M15.5 10.5 21 7.5v9l-5.5-3"/>',track:'<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
  call:'<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',map:'<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
  code:'<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>'};
async function mailSheet(id,fu){   // fu: {label,ask,short}: a follow-up on an email you sent, in the same thread
  let m; try{m=await api("/api/mail/"+id);}catch(e){toast(e.message,false,{label:"Try Again",fn:()=>mailSheet(id,fu)});return;}
  const from=who0(m.from)||"Email", addr=(String(m.from||"").match(/<([^>]+)>/)||[])[1]||"";
  const when=fmtWhen(m.date);
  sheet({title:"",left:"Done",body:`<div class="rd">
      <div class="rd-top">${avatar(from)}<div class="rd-who"><b>${esc(from)}</b><small>${esc([addr,when].filter(Boolean).join(" · "))}</small></div></div>
      <h2 class="rd-subj">${esc(m.subject||"(No subject)")}</h2>
      ${(m.actions||[]).length?`<div class="rd-acts">${m.actions.map((a,i)=>a.url?`<a class="rd-act ${a.kind}" href="${esc(a.url)}" target="_blank" rel="noopener">${I(ACT_I[a.kind]||ACT_I.map)}<span>${esc(a.label)}</span></a>`:`<button class="rd-act ${a.kind}" data-copy="${esc(a.value)}">${I(ACT_I[a.kind]||ACT_I.code)}<span>${esc(a.label)}</span></button>`).join("")}</div>`:""}
      <div class="rd-body">${mailBody(m.body)}</div></div>
    <div class="rd-bar"><button class="rd-go" data-mreply>${I(fu?NUDGE_I:REPLY_I)}<span>${fu?fu.label:"Reply"}</span></button>${appBtn("mail","message://","Open in Mail")}</div>`,
    onOpen:(sh,close)=>{sh.classList.add("rd-sheet");
      sh.querySelectorAll("[data-copy]").forEach(b=>b.onclick=async()=>{try{await navigator.clipboard.writeText(b.dataset.copy);toast("Copied",true);}catch{toast(b.dataset.copy);}});
      sh.querySelector("[data-mreply]").onclick=()=>{close();const open=REPLIES.open(String(id));if(open){setChat(open);nav("#/chat/"+open);return;}
        if(fu)replyChat(id,fu.ask,fu.short);else mailReply(id,from,m.subject);};
      mailLink(id).then(u=>{const a=sh.querySelector(".rd-app");if(u&&a)a.href=u;});}});
}
async function textSheet(who,handle,fu,mid){
  const nm0=String(who||"").replace(/\s*\(in [^)]*\)$/,"");
  let c; try{c=await api(`/api/messages/thread?msg=${encodeURIComponent(mid||"")}&who=${encodeURIComponent(handle||"")}&name=${encodeURIComponent(nm0)}`);}catch(e){c={with:nm0,handle:handle||"",messages:[],err:e.message};}
  const h=handle||c.handle||"", name=c.with||nm0, grp=!!c.group;
  const open=grp?(c.members?.length?`sms://open?addresses=${c.members.join(",")}`:"sms:"):h?`sms:${h}`:"sms:";
  let last="";const day=(w,ts)=>ts?dayWord(new Date(ts*1000)):String(w||"").split(" ").slice(0,3).join(" ");
  /* newest first: today's message is the first thing you see */
  const bubbles=[...(c.messages||[])].reverse().map(x=>{const dd=day(x.when,x.ts),sep=dd&&dd!==last?`<div class="tx-day">${esc(dd)}</div>`:"";last=dd;
    return sep+`<div class="tx-b ${x.from==="me"?"me":""}">${grp&&x.from!=="me"?`<small>${esc(String(x.from).split(" ")[0])}</small>`:""}${linkify(x.text)}</div>`;}).join("");
  sheet({title:"",left:"Done",body:`<div class="rd"><div class="rd-top rd-center">${avatar(name,52)}<div class="rd-who"><b>${esc(name)}</b>${grp&&c.members?.length?`<small>${c.members.length} people</small>`:""}</div></div>
      <div class="tx-thread">${bubbles||`<div class="empty">${esc(c.err?"Couldn't load messages":"No messages")}</div>`}</div></div>
    <div class="rd-bar"><button class="rd-go" data-treply>${I(fu?NUDGE_I:REPLY_I)}<span>${fu?fu.label:"Reply"}</span></button>${appBtn("messages",open,"Open in Messages")}</div>`,
    onOpen:(sh,close)=>{sh.classList.add("rd-sheet");
      sh.querySelector("[data-treply]").onclick=()=>{close();submit(fu?fu.ask:replyAsk(name,h,mid),false,fu?fu.short:`Reply to ${name}`);};
      }});
}
async function fillWeek(box){
  if(box.dataset.done) return; box.dataset.done="1";
  const days=+box.dataset.days||7, s0=new Date(box.dataset.week+"T00:00"), s1=new Date(s0.getFullYear(),s0.getMonth(),s0.getDate()+days);
  let d; try{d=await api(`/api/calendar?start=${ymd(s0)}T00:00&end=${ymd(s1)}T00:00`);}catch(e){box.innerHTML=`${failHTML(e)}`;failBind(box,()=>{delete box.dataset.done;fillWeek(box);});return;}
  if(d.allowed===false){box.innerHTML=`<div class="empty">Calendar isn't allowed<br><button class="pill-btn fill" style="margin-top:10px" data-wkallow>Allow Calendar</button></div>`;
    box.querySelector("[data-wkallow]").onclick=()=>allowAllSheet();return;}
  const ev=d.events||[], H=26, cols=[...Array(days)].map((_,i)=>new Date(s0.getFullYear(),s0.getMonth(),s0.getDate()+i));
  const multi=e=>{const a=new Date(e.start),b=new Date(e.end);return ymd(a)!==ymd(new Date(b-1))||b-a>=20*36e5;};
  const timed=ev.filter(e=>!e.all_day&&!multi(e)), allday=ev.filter(e=>e.all_day||multi(e));
  let h0=8,h1=20; timed.forEach(e=>{const a=new Date(e.start),b=new Date(e.end);h0=Math.min(h0,a.getHours());h1=Math.max(h1,Math.min(24,b.getHours()+(b.getMinutes()?1:0)||24));});
  const today=ymd(new Date());
  const head=cols.map(c=>`<div class="wk-d ${ymd(c)===today?"on":""}"><span>${c.toLocaleDateString("en-US",{weekday:"short"})}</span><b>${c.getDate()}</b></div>`).join("");
  const ad=cols.map(c=>{const k=ymd(c);return `<div class="wk-ad">${allday.filter(e=>{const a=new Date(e.start),b=new Date(e.end);return a<=new Date(k+"T23:59")&&b>new Date(k+"T00:00");}).map(e=>`<button class="wk-e ad" data-wi="${ev.indexOf(e)}" style="--c:${e.color||"var(--tint)"}">${esc(e.title)}</button>`).join("")}</div>`;}).join("");
  const body=cols.map(c=>{const k=ymd(c);
    const mine=timed.filter(e=>ymd(new Date(e.start))===k).sort((a,b)=>a.start.localeCompare(b.start)), lanes=[];
    mine.forEach(e=>{const a=+new Date(e.start);let l=lanes.findIndex(end=>end<=a);if(l<0){l=lanes.length;lanes.push(0);}lanes[l]=+new Date(e.end);e._l=l;});
    const n=Math.max(1,lanes.length);
    return `<div class="wk-c">${mine.map(e=>{const a=new Date(e.start),b=new Date(e.end),sh=a.getHours()+a.getMinutes()/60,top=(sh-h0)*H,ht=Math.max(16,Math.min((b-a)/36e5,h1-sh)*H-2);
      return `<button class="wk-e" data-wi="${ev.indexOf(e)}" style="--c:${e.color||"var(--tint)"};top:${top}px;height:${ht}px;left:${e._l/n*100}%;width:calc(${100/n}% - 2px)">${esc(e.title)}</button>`;}).join("")}</div>`;}).join("");
  const hours=[...Array(h1-h0)].map((_,i)=>{const h=h0+i;return `<div class="wk-h" style="top:${i*H}px"><span>${h===12?"Noon":(h%12||12)+(h<12?" AM":" PM")}</span></div>`;}).join("");
  box.innerHTML=`<div class="wk" style="--days:${days}"><div class="wk-row"><div class="wk-g"></div>${head}</div>
    ${allday.length?`<div class="wk-row"><div class="wk-g"></div>${ad}</div>`:""}
    <div class="wk-row wk-body" style="height:${(h1-h0)*H}px"><div class="wk-g">${hours}</div>${body}</div></div>
    <button class="wk-open">Open Calendar</button>`;
  box.querySelectorAll("[data-wi]").forEach(b=>b.onclick=()=>eventSheet(ev[+b.dataset.wi]));
  box.querySelector(".wk-open").onclick=()=>{CAL.month=null;CAL.sel=null;nav("#/calendar");};
}
const SPEAK_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5L6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>';
// Chat, before the first message: who you're talking to (the shortcuts sit above the field, in one place)
function chatEmptyHTML(){   // a new chat greets you by name, and asks what a friend who knows you would ask (from memory)
  const A=S.chatCtx;   // opened from a store, a travel or a food app: it asks first, and you just answer
  const J=!A&&jobOf(S.chatId);   // a routine's own chat, nothing said yet: it asks how this routine should get better
  if(J){const n=(J.memory||[]).filter(m=>!m.check).length;
    return taskHead(J)+`<div class="ce ce-app ce-rt">${yolkee(64,"happy")}<p data-opener>How should “${esc(J.title)}” get better?</p>${n?`<small>Remembers ${n} thing${n>1?"s":""} you taught it</small>`:""}
      <div class="ce-chips">${["Make It Shorter","Add More Detail","Change the Time"].map(c=>`<button class="chip" data-cechip="${esc(c)}">${esc(c)}</button>`).join("")}</div></div>`;}
  if(A)return `<div class="ce ce-app">${A.site?siteBadge(A.site,56,A.name):yolkee(64,"happy")}<p data-opener>${esc(A.ask)}</p>${A.chips.length?`<div class="ce-chips">${A.chips.map(c=>`<button class="chip" data-cechip="${esc(c)}">${esc(c)}</button>`).join("")}</div>`:""}</div>`;
  const op=S.home?.opener||"";
  if(!S.home&&!chatEmptyHTML.asked){chatEmptyHTML.asked=1;api("/api/home").then(j=>{S.home=S.home||j;if(j.opener&&document.querySelector("#msgs .ce"))renderChat();}).catch(()=>{});}
  return `<div class="ce">${yolkee(72,"happy")}<h1>Hi${S.youName?", "+esc(S.youName):""}</h1>${op?`<p data-opener>${esc(op)}</p>`:`<p>What's on your mind?</p>`}</div>`;}
function bindChatEmpty(el){document.querySelectorAll("#msgs [data-cechip]").forEach(b=>b.onclick=()=>{input.value=b.dataset.cechip;submit();});
  const J=!S.chatCtx&&jobOf(S.chatId);document.body.classList.toggle("taskchat",!!J);if(J&&el)bindTaskHead(el,J);devLock();}
function hello(){
  const st=S.st||{};
  if(!st.onboarded&&S.online&&S.stFresh) return `<div class="hello">${yolkee(150,"happy")}<h1>Hi, I'm ${esc(name())}</h1><p>What should I call you?</p><button class="linkbtn" id="obRename">Rename</button></div>
    <div class="section"><div class="list" style="padding:0 16px;background:var(--fill2)"><input class="inp" id="obYou" placeholder="Your name" autocomplete="given-name" style="width:100%;border:0;background:transparent;font-size:17px;padding:12px 0;outline:0"></div>
</div>
    <div style="padding:20px 16px"><button class="btn-wide" id="obGo">Continue</button></div>`;
  const H=homeNow();
  const today=new Date().toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric"});
  return `<div class="hello hello-row today ${skyClass()}" id="today"><div class="td-sky-art" aria-hidden="true"></div><div class="td-top"><button class="hello-me" id="helloMe" aria-label="Say hi">${yolkee(96,H.slot==="night"?"sleep":H.slot==="morning"?"happy":"idle")}</button>
      <div class="hello-txt"><small class="td-date">${esc(today)}</small><h1 id="helloH">${esc(H.greeting)}</h1><p id="helloP">${esc(H.line)}</p></div></div>
    <div id="helloWx">${wxHTML()}</div></div>
    ${st.ais?.length?"":`<div class="section"><div class="list"><a class="row tap" href="javascript:void 0" onclick="addAiSheet()"><span class="txt"><b>Add an AI</b></span><svg class="chev" viewBox="0 0 8 14"><path d="M1 1l6 6-6 6" stroke="currentColor" stroke-width="2" fill="none"/></svg></a></div></div>`}
    <div id="homeMeeting">${meetingHTML()}</div>
    <div id="homeLetter">${letterHTML()}</div>
    <div id="homePins">${homePinsHTML()}</div>
    <div id="goingOn">${goingOnHTML()}</div>
    <div id="forYou">${(FY_KNOW=knowOn(),forYouHTML())}</div>
    <div id="homeNews">${homeNewsHTML()}</div>
    ${st.local_hint&&!store.get("yolkee.lhNo")?`<div class="section" id="lhCard"><div class="list"><div class="row"><span class="txt"><b>${esc(st.local_hint.name)} fits this Mac</b><small>${st.local_hint.ram?`${st.local_hint.ram} GB memory · `:""}${st.local_hint.size_gb} GB download · free, private, works offline</small></span>
      <button class="pill-btn" id="lhNo">Not Now</button><button class="pill-btn fill" id="lhGo">Install</button></div></div></div>`:""}`;
}
// what's on screen: the Mac doesn't send a notification for the chat you're reading (it's right here already)
const HERE_ID=(()=>{try{let v=localStorage.getItem("yolkee.here");if(!v){v=Math.random().toString(36).slice(2,10);localStorage.setItem("yolkee.here",v);}return v;}catch{return "p"+Math.random().toString(36).slice(2,8);}})();
function hereNow(){if(!S.authed)return;const c=!document.hidden&&tab()==="chat"&&S.chatId?+S.chatId:0;
  if(c===S.hereC&&Date.now()-(S.hereAt||0)<20000)return;S.hereC=c;S.hereAt=Date.now();post("/api/presence",{device:HERE_ID,chat:c,visible:!document.hidden}).catch(()=>{});}
setInterval(hereNow,10000);document.addEventListener("visibilitychange",()=>{S.hereAt=0;hereNow();});addEventListener("hashchange",()=>setTimeout(()=>{S.hereAt=0;hereNow();},300));
