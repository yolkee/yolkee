/* ---------- composer ---------- */
const input=$("#input");
// While Yolkee works on this chat and the field is empty, the field's one button is Stop (where Send will be);
// typing turns it back into Send (the message waits its turn), and stopping never clears what you've written.
function runningHere(){if(tab()!=="chat")return null;const t=(S.msgs||[]).find(m=>m.id>0&&["running","queued"].includes(m.status));return t?t.id:null;}
// the field grows with what you type (hidden, off Chat: sized again when it shows)
function grow(){input.style.height="auto";if(input.offsetParent)input.style.height=Math.min(input.scrollHeight,140)+"px";const has=!!input.value.trim()||S.atts.length>0;$("#send").hidden=!has;$("#send").disabled=S.atts.some(a=>!a.id);
  const run=!has&&!input.disabled&&runningHere();$("#stopRun").hidden=!run;$("#mic").hidden=has||!!run;}
$("#stopRun").onclick=async()=>{const id=runningHere();if(!id)return grow();try{navigator.vibrate?.(8);}catch{}
  try{toast((await post(`/api/tasks/${id}/stop`)).message);}catch(e){toast(e.message);}};
input.addEventListener("input",()=>{grow();askRowPaint();});
// the Ask button on a page: the field comes up, ready; left empty, it goes back when you're done
$("#askFab").onclick=()=>{S.compOpen=true;compSync();setTimeout(()=>input.focus(),30);};
input.addEventListener("blur",()=>setTimeout(()=>{if(S.compOpen&&!input.value.trim()&&!S.atts.length&&document.activeElement!==input&&!$("#composer").contains(document.activeElement)){S.compOpen=false;compSync();}},250));
input.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing&&matchMedia("(pointer:fine)").matches){e.preventDefault();submit();}});
$("#send").onclick=submit;
/* ---------- this device: location & notifications ---------- */
const IS_PHONE=/iPhone|iPad|iPod|Android/i.test(navigator.userAgent);
const store0={get:k=>{try{return localStorage.getItem(k);}catch{return null;}},set:(k,v)=>{try{v==null?localStorage.removeItem(k):localStorage.setItem(k,v);}catch{}}};
const store={get:store0.get,set:(k,v)=>{store0.set(k,v);if(typeof PREF_KEYS!=="undefined"&&PREF_KEYS.includes(k))prefSync();}};   // a setting changed: kept on the Mac too
const LOC={
  last:null,
  on:()=>store.get("yolkee.loc")==="1"&&!!navigator.geolocation,
  get(maxAge=300000,timeout=5000){return new Promise(res=>navigator.geolocation.getCurrentPosition(
    p=>{LOC.last={lat:p.coords.latitude,lon:p.coords.longitude,acc:p.coords.accuracy,t:Date.now()};res(LOC.last);},
    e=>res({error:e}),{maximumAge:maxAge,timeout,enableHighAccuracy:false}));},
  async now(){if(!LOC.on())return null;if(LOC.last&&Date.now()-LOC.last.t<300000)return LOC.last;const r=await LOC.get();return r.error?null:r;},
  async set(on,box){const o=$("#out-loc");
    if(!on){store.set("yolkee.loc",null);LOC.last=null;if(o){o.className="out";o.textContent="";}return false;}
    if(o){o.className="out warn";o.textContent="";}
    const r=await LOC.get(0,15000);
    if(r.error){if(box)box.checked=false;if(o){o.className="out bad";o.textContent=r.error.code===1?(IS_PHONE?"Location is off. Turn it on in Settings → Privacy → Location.":(S.here||["127.0.0.1","localhost"].includes(location.hostname)?"Location is off for Chrome.":"Location is blocked for this site in your browser settings.")):"Couldn't get your location. Try again with Wi-Fi on.";}
      if(!o)toast(r.error.code===1?(IS_PHONE?"Location is off.":"Location is off for this browser."):"Couldn't get your location.");return false;}
    store.set("yolkee.loc","1");if(o){o.className="out";o.textContent="";}return true;}
};
document.addEventListener("focusin",e=>{if(e.target.id==="input"&&LOC.on()&&!(LOC.last&&Date.now()-LOC.last.t<240000))LOC.get();}); // warm up while typing
const PUSH={
  ok:()=>!!navigator.serviceWorker&&"PushManager" in window&&"Notification" in window,
  why:()=>IS_PHONE&&!navigator.standalone?"Open Yolkee from your Home Screen to turn on":"Not available in this browser",
  async sub(){const reg=await navigator.serviceWorker.ready;return reg.pushManager.getSubscription();},
  async refresh(){if(!PUSH.ok()){S.pushOn=false;return;}try{S.pushOn=Notification.permission==="granted"&&!!(await PUSH.sub());}catch{S.pushOn=false;}},
  async set(on,box){const o=$("#out-push");const say=(c,t)=>{if(o){o.className="out "+c;o.textContent=t;}};
    try{
      if(!on){const s=await PUSH.sub();if(s){await post("/api/push/unsubscribe",{endpoint:s.endpoint});await s.unsubscribe();}S.pushOn=false;say("","");return;}
      const perm=await Notification.requestPermission();    // must run straight from the tap
      if(perm!=="granted"){if(box)box.checked=false;say("bad",IS_PHONE?"Notifications are off. Turn them on in Settings → Notifications.":"Notifications are blocked for this site in your browser settings.");return;}
      say("warn","");
      const {key}=await api("/api/push/key");const reg=await navigator.serviceWorker.ready;
      const raw=Uint8Array.from(atob(key.replace(/-/g,"+").replace(/_/g,"/")+"=".repeat((4-key.length%4)%4)),c=>c.charCodeAt(0));
      const sub=(await reg.pushManager.getSubscription())||await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:raw});
      await post("/api/push/subscribe",{subscription:sub.toJSON(),device:IS_PHONE?"iPhone":navigator.platform||"Browser"});
      S.pushOn=true;say("","");
    }catch(e){if(box)box.checked=!on;say("bad","Couldn't turn on notifications: "+e.message);}
  }
};

const FACE={  // Face ID / Touch ID lock with a passkey made in the Secure Enclave
  ok:()=>!!window.PublicKeyCredential&&location.protocol==="https:"&&!["127.0.0.1","localhost"].includes(location.hostname),
  label:()=>IS_IOS?"Face ID Lock":"Touch ID Lock",
  on:()=>!!(S.dev?.devices||[]).find(d=>d.current&&d.faceid),
  b2u:b=>btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,""),
  u2b:s=>Uint8Array.from(atob(s.replace(/-/g,"+").replace(/_/g,"/")+"=".repeat((4-s.length%4)%4)),c=>c.charCodeAt(0)),
  async set(on,box){const o=$("#out-face");const say=(c,t)=>{if(o){o.className="out "+c;o.textContent=t;}};
    try{
      if(!on){await withFace(f=>api("/api/passkey",{method:"DELETE",body:JSON.stringify(f)}));say("","");S.setup=null;loadSettings();return;}
      const c=await post("/api/passkey/challenge");
      const cred=await navigator.credentials.create({publicKey:{challenge:new TextEncoder().encode(c.challenge),
        rp:{name:"Yolkee",id:c.rp_id},user:{id:new TextEncoder().encode(c.user_id),name:"Yolkee on "+deviceLabel(),displayName:"Yolkee"},
        pubKeyCredParams:[{type:"public-key",alg:-7}],timeout:60000,attestation:"none",
        authenticatorSelection:{authenticatorAttachment:"platform",userVerification:"required",residentKey:"discouraged"}}});
      await post("/api/passkey/register",{clientDataJSON:FACE.b2u(cred.response.clientDataJSON),attestationObject:FACE.b2u(cred.response.attestationObject)});
      say("","");S.setup=null;setTimeout(loadSettings,900);
    }catch(e){if(box)box.checked=!on;say("bad",e.name==="NotAllowedError"?"Cancelled.":e.message);}
  }
};
// The challenge is fetched ahead (when the lock shows): a tap then goes straight to Face ID, because iOS only
// shows Face ID at once while the tap is fresh; waiting on the network first makes it ask "Continue?" too
FACE.pre=null;FACE.prefetch=async()=>{try{FACE.pre={c:await post("/api/passkey/challenge"),t:Date.now()};}catch{FACE.pre=null;}};
FACE.assertion=async()=>{const p=FACE.pre;FACE.pre=null;const c=p&&Date.now()-p.t<90000?p.c:await post("/api/passkey/challenge");
  if(!c.cred_id) throw new Error("Do this on the iPhone that has Face ID Lock.");
  const a=await navigator.credentials.get({publicKey:{challenge:new TextEncoder().encode(c.challenge),rpId:c.rp_id,timeout:60000,
    userVerification:"required",allowCredentials:[{type:"public-key",id:FACE.u2b(c.cred_id)}]}});
  return {id:FACE.b2u(a.rawId),clientDataJSON:FACE.b2u(a.response.clientDataJSON),authenticatorData:FACE.b2u(a.response.authenticatorData),signature:FACE.b2u(a.response.signature)};};
async function lockShown(){   // the lock appears: get ready, then try Face ID by itself (iOS may want a tap first)
  clearInterval(lockShown.t);await FACE.prefetch();lockShown.t=setInterval(()=>{if(S.locked)FACE.prefetch();else clearInterval(lockShown.t);},80000);
  if(!lockShown.tried&&!document.hidden){lockShown.tried=true;unlockFaceID(true);}}
// back in the app: try Face ID again, unless one is on its way (the Face ID sheet itself hides the page for a
// moment; coming back from it is not a new visit, or you'd be asked twice)
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&S.locked&&!unlockFaceID.busy&&Date.now()-(unlockFaceID.at||0)>8000){lockShown.tried=false;lockShown();}});
async function unlockFaceID(auto){
  if(unlockFaceID.busy)return;unlockFaceID.busy=true;unlockFaceID.at=Date.now();
  $("#lockErr").textContent="";const b=$("#unlockBtn");b.classList.add("busy");setTimeout(()=>b.classList.remove("busy"),1600);
  try{const N=window.YOLKEE_NATIVE;let done=false;
    if(N?.faceUnlock&&store.get("yolkee.faceKey")==="1"){   // the iPhone app: one Face ID, no passkey sheet
      try{const k=await N.faceUnlock();await post("/api/passkey/faceunlock",{secret:k});done=true;}catch{store.set("yolkee.faceKey","0");}}
    if(!done){await post("/api/passkey/unlock",await FACE.assertion());
      if(N?.faceSave)post("/api/passkey/facekey",{}).then(j=>N.faceSave(j.secret)).then(()=>store.set("yolkee.faceKey","1")).catch(()=>{});}   // next time: just Face ID
    S.locked=false;S.unlockedAt=Date.now();lockShown.tried=false;clearInterval(lockShown.t);await loadState();connectStream();route();loadTabOrder();
  }catch(e){if(auto){FACE.prefetch();return;}$("#lockErr").textContent=e.name==="NotAllowedError"?"Try again.":e.message;FACE.prefetch();}
  finally{unlockFaceID.busy=false;unlockFaceID.at=Date.now();}
}

/* ---------- photos & files ---------- */
async function shrink(file){ // big phone photos → ≤2400px JPEG before upload (keeps PNG / non-images as they are)
  if(!/^image\/(jpeg|heic|heif)$/i.test(file.type)||file.size<1.5e6) return file;
  try{const bmp=await createImageBitmap(file);const k=Math.min(1,2400/Math.max(bmp.width,bmp.height));
    const c=document.createElement("canvas");c.width=Math.round(bmp.width*k);c.height=Math.round(bmp.height*k);c.getContext("2d").drawImage(bmp,0,0,c.width,c.height);
    const blob=await new Promise(r=>c.toBlob(r,"image/jpeg",.9));if(!blob)return file;
    return new File([blob],(file.name||"photo").replace(/\.[^.]+$/,"")+".jpg",{type:"image/jpeg"});}catch{return file;}
}
function paintAtts(){const box=$("#atts");box.hidden=!S.atts.length;
  box.innerHTML=S.atts.map((a,i)=>`<div class="att ${a.id?"":"busy"}">${a.preview?`<img src="${a.preview}" alt="">`:esc((a.name.split(".").pop()||"").toUpperCase())}<button class="x" data-rm="${i}" aria-label="Remove">×</button></div>`).join("");
  box.querySelectorAll("[data-rm]").forEach(b=>b.onclick=()=>{S.atts.splice(+b.dataset.rm,1);paintAtts();});grow();}
async function addFiles(list){
  for(const f0 of [...list].slice(0,10-S.atts.length)){
    const item={name:f0.name||"photo.jpg",preview:f0.type.startsWith("image/")?URL.createObjectURL(f0):"",id:null};
    S.atts.push(item);paintAtts();
    try{const f=await shrink(f0);
      const r=await fetch("/api/upload",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","X-Filename":encodeURIComponent(f.name||item.name),"Content-Type":f.type||"application/octet-stream"},body:f});
      const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||"Upload failed");item.id=j.id;item.name=j.name;
    }catch(e){S.atts.splice(S.atts.indexOf(item),1);toast(e.message);}
    paintAtts();
  }
}
S.atts=[];
$("#attach").onclick=()=>$("#filePick").click();
$("#filePick").onchange=e=>{addFiles(e.target.files);e.target.value="";};
input.addEventListener("paste",e=>{const fs=[...(e.clipboardData?.files||[])];if(fs.length){e.preventDefault();addFiles(fs);}});
const comp=$("#composer");
document.addEventListener("dragover",e=>{if(tab()==="chat"&&e.dataTransfer?.types?.includes("Files")){e.preventDefault();comp.classList.add("drop");}});
document.addEventListener("dragleave",e=>{if(!e.relatedTarget)comp.classList.remove("drop");});
document.addEventListener("drop",e=>{if(tab()!=="chat"||!e.dataTransfer?.files?.length)return;e.preventDefault();comp.classList.remove("drop");addFiles(e.dataTransfer.files);});
const NEEDS_LOC=/\b(near ?(me|by|here)|nearby|around (me|here)|close to me|where am i|my location|weather|directions?|how (do i|to) get)\b|\u9644\u8fd1|\u5468\u8fb9|\u5468\u56f4|\u8fd9\u91cc|\u8fd9\u513f|\u6211\u5728\u54ea|\u6211\u7684\u4f4d\u7f6e|\u5929\u6c14|\u6700\u8fd1\u7684|\u600e\u4e48\u53bb|\u5bfc\u822a/i;
function askLocation(){   // first time a message needs your location: ask right there, not in Settings
  return new Promise(res=>actionSheet({title:"Share your location?",message:`To find places near you.`,
    actions:[{label:"Allow",fn:async()=>res(await LOC.set(true))},{label:"Not Now",style:"cancel",fn:()=>{store.set("yolkee.locask",String(Date.now()));res(false);}}]}));
}
// One-tap asks (shortcuts, Reply, Follow Up…) send a long prompt; the chat shows only its short name, the prompt folds under it
function autoLabel(p){p=String(p||"").trim();if(p.length<=70)return "";
  let t=p.split(/\n|(?<=[a-z)"]{2}[.?!:])\s/)[0].replace(/\s*\(.*$/,"").replace(/[:.,;]+$/,"").trim();
  if(t.length>44)t=t.slice(0,42).replace(/\s+\S*$/,"")+"…";return t;}
// Asked from any page (Health, News, a sheet…): a new conversation about it, and you land right in it, your
// message there and the answer coming. Never Chat's home with nothing in it.
async function askChat(prompt,label){
  if(askChat.busy)return;askChat.busy=true;
  const lb=label||autoLabel(prompt)||undefined, now=Date.now()/1000;
  // straight into the new chat, your message already there: the Mac catches up a moment later (it may be waking
  // its model to sort the request), so a tap never sits waiting on the page you tapped it on
  setChat(null);S.chat=null;S.chatNew=true;S.sending=true;
  S.msgs=[{id:"tmp"+now,prompt,label:lb,status:"queued",steps:[],approvals:[],files:[],attachments:[],created_at:now,temp:true}];
  nav("#/chat");setTimeout(()=>{try{renderChat();}catch{}},0);
  try{const j=await post("/api/tasks",{prompt,new_chat:true,label:lb});
    try{SND.play("sent");}catch{}
    S.sending=false;setChat(j.chat_id);S.chatNew=false;nav("#/chat/"+j.chat_id);memDrop?.("/api/chats");loadSideChats?.();return j.chat_id;}
  catch(e){S.sending=false;S.msgs=[];toast("Couldn't send: "+e.message);try{renderChat();}catch{}}
  finally{askChat.busy=false;}}
/* tap a store, a travel or a food app: a new chat where Yolkee asks first; your answer goes with its question */
const APP_ASK={store:a=>[`What are you looking for at ${a.name}?`,["Bestsellers","Something under $100","In my size"]],
  travel:a=>[`Where to, and when? I'll search ${a.name}.`,["This weekend","Next month","Cheapest dates"]],
  food:a=>[`What are you in the mood for? I'll look on ${a.name}.`,["Near me","Something quick","My usual"]],
  routine:()=>["What would you like me to do for you, again and again?",[]]};
function appChat(a,kind){if(!a)return;const [ask,chips]=APP_ASK[kind](a);
  S.chatCtx={id:a.id,name:a.name,site:a.site||"",ask:`${ask}`,chips};setChat(null);S.chat=null;S.chatNew=true;S.msgs=[];
  nav("#/chat/new");setTimeout(()=>{try{renderChat();}catch{}input.focus();},30);}
async function submit(spoken,isVoice,label){
  const op=document.querySelector("#msgs .ce [data-opener]")?.textContent||"";   // the question a new chat opened with: your answer is to that
  let prompt=(typeof spoken==="string"?spoken:input.value).trim(); if(!prompt&&!S.atts.length) return;
  label=label||(typeof spoken==="string"&&!isVoice?autoLabel(prompt):"");
  if(typeof spoken==="string"&&!isVoice&&prompt&&!S.atts.length&&!/^#\/(chat\/(\d+|main)|dev)/.test(location.hash)&&!(tab()==="chat"&&S.chatId&&inChat()))
    return askChat(prompt,label);   // an ask from a page (a button, a card, a reply): its own conversation, and you're in it
  if(S.report?.ask&&!S.chatId){S.report.ask=false;label=prompt||"A screenshot";prompt=reportPrompt(prompt||"(see the screenshot)");}   // Report a Problem: your words, Yolkee writes it up
  if(!S.online){if(S.atts.length)return toast("Photos need your Mac.");
    if(!prompt)return;OFF.queue(prompt);if(typeof spoken!=="string"){input.value="";grow();}return;}
  if(S.sending) return;                              // a second tap while sending does nothing (no duplicates)
  if(S.devTo&&S.devm?.on){if(!prompt)return;const to=S.devTo;S.sending=true;   // Developer: the change goes to your Mac's developer, its progress shows here
    try{const {chat}=await withFace(f=>post("/api/dev/tasks",{text:prompt,from_chat:S.chatId||undefined,to_dev:to.dev||undefined,attachments:S.atts.map(a=>a.id),...f}));
      if(typeof spoken!=="string")input.value="";S.atts=[];paintAtts();grow();S.devTo=null;SND.play("sent");
      if(!S.chatId){DV.seg="running";nav("#/dev/"+chat);}   // from Home: you land in the request's own conversation
      else if(tab()!=="chat")nav("#/chat/"+S.chatId);else await loadChat();}   // asked from another page: you land in the chat, where it's working
    catch(e){toast(e.message);}finally{S.sending=false;devLock();}return;}
  {const m=location.hash.match(/^#\/dev\/(\d+)/);if(m&&S.devm?.on){   // a request's own page: the field at the bottom answers it (words, pictures or both)
    if(S.atts.some(a=>!a.id))return toast("Still uploading…");   // still working: it joins this request and goes on right after
    S.sending=true;try{await post("/api/tasks",{prompt:prompt||"(see the picture)",chat_id:+m[1],attachments:S.atts.map(a=>a.id)});
      if(typeof spoken!=="string")input.value="";S.atts=[];paintAtts();grow();input.blur();SND.play("sent");if(DV.live)toast("✓ Added: it does this right after",true);devDetail(+m[1]);}
    catch(e){toast(e.message);}finally{S.sending=false;}return;}}
  if(location.hash==="#/dev"&&S.devm?.on){S.sending=true;   // the Developer tab: the field at the bottom tells your AI what to change
    try{if(S.atts.some(a=>!a.id))return toast("Still uploading…");
      const {chat}=await post("/api/dev/tasks",{text:prompt||"(see the picture)",attachments:S.atts.map(a=>a.id)});
      if(typeof spoken!=="string")input.value="";S.atts=[];paintAtts();grow();input.blur();SND.play("sent");DV.seg="running";
      if(chat)nav("#/dev/"+chat);else loadDev();}   // you land in the request's own chat and watch it work
    catch(e){toast(e.message);}finally{S.sending=false;}return;}
  if((typeof spoken!=="string"||isVoice)&&prompt&&!label&&!S.atts.length){   // typed or said on a page: Yolkee knows which page
    if(tab()==="shopping"){if(typeof spoken!=="string"){input.value="";grow();}return shopGuide(prompt);}   // Shopping: what you need → guided picks
    const p=pageAsk(tab(),prompt);if(p){label=prompt;prompt=p;}}
  let fresh=false;
  if(!/^#\/chat\/(\d+|main)/.test(location.hash)){   // asked on Home, Chat's start or another page: a new conversation, never an old one, and you're in it at once
    fresh=true;setChat(null);S.chat=null;S.chatNew=true;S.msgs=[];
    if(tab()!=="chat"){history.replaceState(null,"","#/chat");route();}}
  if(navigator.geolocation&&!LOC.on()&&NEEDS_LOC.test(prompt)&&Date.now()-(+store.get("yolkee.locask")||0)>864e5) await askLocation();
  if(S.atts.some(a=>!a.id)) return toast("Still uploading…");
  S.sending=true; $("#send").disabled=true;
  const atts=S.atts.map(a=>a.id);
  // show it right away: your message and Yolkee starting, before the Mac has even answered
  const temp={id:-Date.now(),prompt,label,status:"running",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000};
  S.msgs=[...(S.msgs||[]),temp]; if(typeof spoken!=="string")input.value=""; const keptAtts=S.atts;S.atts=[];paintAtts();grow();$("#hint").hidden=true;
  renderChat(); paint();
  try{
    const location=await Promise.race([LOC.now(),new Promise(r=>setTimeout(()=>r(null),1200))]).catch(()=>null);
    SND.play("sent");
    const app=S.chatCtx;S.chatCtx=null;                // the app's question (and which app) goes with your answer
    const made=await post("/api/tasks",{prompt,chat_id:fresh?undefined:S.chatId||undefined,new_chat:fresh||undefined,main:!fresh&&!S.chatId||undefined,attachments:atts,location:location||undefined,voice:isVoice||undefined,label:label||undefined,opener:op||undefined,app:app?.id||undefined,app_name:app?.name||undefined});
    if((fresh||!S.chatId)&&made.chat_id){setChat(made.chat_id);if(!fresh)S.mainChat=S.mainChat||made.chat_id;S.chatNew=false;memDrop?.("/api/chats");history.replaceState(null,"","#/chat/"+made.chat_id);paint();}
    if(isVoice&&made?.id)S.voiceTasks.add(made.id);
    await loadChat();loadSideChats();
  }catch(e){S.msgs=S.msgs.filter(x=>x!==temp);renderChat();toast("Couldn't send: "+e.message);if(typeof spoken!=="string"&&!input.value)input.value=prompt;
    if(!S.atts.length){S.atts=keptAtts;paintAtts();}}   // the photos and files come back too
  finally{S.sending=false;$("#send").disabled=!input.value.trim();}
}

/* ---------- voice ---------- */
let rec=null,chunks=[],timer=null,t0=0,stream=null,cancelRec=false;
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
function hint(t){const h=$("#hint");h.hidden=!t;h.innerHTML=t||"";
  const fx=t&&fixFor(String(t).replace(/<[^>]+>/g,""));if(fx){const b=document.createElement("button");b.className="linkbtn";b.style.marginLeft="8px";b.textContent=fx.label;b.onclick=()=>{hint("");fx.fn();};h.appendChild(b);}}
/* voice first: the big button talks to Yolkee and sends; the keyboard button switches to typing */
S.mode="text"; S.voiceTasks=new Set();
/* a call, like on the phone: your words show as you say them (the Mac hears them as you go); when you pause,
   Yolkee answers in a moment, a sentence at a time, and you can cut in whenever you like. Real work goes on in the
   chat meanwhile and Yolkee tells you on the call when it's done (call.py). The words stay in the chat. */
const CALL={on:false},CV={};
const FILL={zh:["嗯，"],en:["Mm."]};   // only a soft "mm", and only when the answer is slow: no "okay, okay" on every turn
function callChime(ctx,up){   // a soft two-note chime when a call opens (rising) and closes (falling), like a real call
  try{if(!ctx)return;const t=ctx.currentTime,g=ctx.createGain();g.connect(ctx.destination);g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(.22,t+.02);g.gain.exponentialRampToValueAtTime(.001,t+.5);
    (up?[587,880]:[880,587]).forEach((f,i)=>{const o=ctx.createOscillator();o.type="sine";o.frequency.value=f;o.connect(g);o.start(t+i*.13);o.stop(t+i*.13+.3);});}catch{}}
function callUI(){const h=$("#hold");document.body.classList.toggle("oncall",CALL.on);h.classList.toggle("oncall",CALL.on);h.querySelector("span").textContent=CALL.on?"End Call":"Tap to Talk";
  $("#callBtn").hidden=CALL.on||h.hidden;}
function callView(){const v=document.createElement("div");v.id="callView";v.className="wait";
  v.innerHTML=`<span id="cvT">0:00</span><div class="cv-band"><div class="cv-av">${yolkee(112)}</div></div><b>${esc(name())}</b>
    <div class="cv-cap"><p id="cvYou"></p></div><div id="cvJobs"></div>
    <div class="cv-bar"><div id="cvPill"><span id="cvS">Connecting…</span><span id="cvMe"></span></div>
    <button id="cvMute" aria-label="Mute">${I('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>')}</button><button id="cvEnd" aria-label="End Call">${I('<path d="M6 6l12 12M18 6L6 18"/>')}</button></div>`;
  document.body.appendChild(v);$("#cvEnd").onclick=callEnd;
  $("#cvMute").onclick=e=>{CV.muted=!CV.muted;e.currentTarget.classList.toggle("on",CV.muted);if(CV.muted&&CV.utt)callDrop();callSay(CV.state);};}
function callSay(st){const v=$("#callView");if(!v)return;CV.state=st;v.className=st;
  $("#cvS").textContent=CV.muted?"Muted":{listen:"Listening…",hear:"Listening…",think:"Thinking…",speak:"Speaking… talk to cut in"}[st]||"";
  v.querySelector(".cv-av svg")?.setAttribute("class","yolkee "+{listen:"idle",hear:"idle",think:"typing",speak:"happy"}[st]);}
function callNext(){}
async function callStart(){   // every voice tap is a call: its own screen, just talk
  if(!canVoice())return actionSheet({title:"Voice is off",actions:[{label:"Turn On",fn:()=>flip("voice",true)},{label:"Cancel",style:"cancel"}]});
  if(CALL.on)return;input.blur();CALL.on=true;callUI();unlockSpeech();stopVoice();
  let ctx;try{ctx=new (window.AudioContext||window.webkitAudioContext)();ctx.resume?.();}catch{}
  callChime(ctx,true);callView();Object.keys(CV).forEach(k=>delete CV[k]);
  Object.assign(CV,{ctx,buf:[],pre:[],utt:false,fresh:true,chain:Promise.resolve(),gen:0,jobs:{},q:[],floor:.008,loud:0,quiet:0,spoke:0,n:0,lang:/^zh/.test(navigator.language)?"zh":"en",carry:"",t0:Date.now(),fill:{}});
  try{stream=await getMic();}catch{toast(`Allow the microphone to talk to ${name()}.`);return callEnd();}
  let st;try{st=await post("/api/call/start",{});}catch(e){toast(/off/i.test(e.message)?"Voice is off. Turn it on in Profile → Voice.":e.message);return callEnd();}
  if(!CALL.on)return;CV.id=st.call;CV.chat=st.chat_id;if(st.lang)CV.lang=st.lang;
  setChat(st.chat_id);nav("#/chat/"+st.chat_id);   // its own new conversation, ready behind the call: you land in it when you hang up
  try{const src=ctx.createMediaStreamSource(stream),pr=ctx.createScriptProcessor(4096,1,1);src.connect(pr);pr.connect(ctx.destination);
    pr.onaudioprocess=e=>callFrame(e.inputBuffer.getChannelData(0),ctx.sampleRate);CV.pr=pr;CV.src=src;}
  catch{toast("This phone can't do calls here yet.");return callEnd();}
  const fl=CV.lang;FILL[fl].forEach(t=>ttsUrl(t).then(u=>{(CV.fill[fl]=CV.fill[fl]||[]).push(u);}).catch(()=>{}));   // just your language: the Mac stays free for you
  CV.tick=setInterval(()=>{const s=Math.floor((Date.now()-CV.t0)/1000);$("#cvT").textContent=`${Math.floor(s/60)}:${String(s%60).padStart(2,"0")}`;
    const av=document.querySelector("#callView .cv-av");if(av)av.style.setProperty("--lv",String(Math.min(1,(CV.lv||0)*12).toFixed(2)));},120);
  CV.poll=setInterval(callJobs,3000);
  callSay("listen");try{navigator.vibrate?.(8);}catch{}}
function callFrame(x,sr){   // ~85 ms of sound: how loud, the 16 kHz piece for the Mac, and whether you're talking
  let e=0;for(let i=0;i<x.length;i++)e+=x[i]*x[i];const rms=Math.sqrt(e/x.length),dur=x.length/sr;CV.lv=rms;
  const r=sr/16000,n=Math.floor(x.length/r),pcm=new Int16Array(n);
  for(let i=0;i<n;i++){const v=x[Math.floor(i*r)];pcm[i]=Math.max(-1,Math.min(1,v))*32767;}
  if(CV.muted||!CV.id)return;
  const busy=CV.playing||CV.state==="speak"||CV.state==="think",start=Math.max(busy?.06:.016,CV.floor*(busy?6:3));
  if(!CV.utt){CV.pre.push(pcm);if(CV.pre.length>4)CV.pre.shift();
    if(rms<start)CV.floor=CV.floor*.97+rms*.03;
    CV.loud=rms>start?CV.loud+dur:0;
    if(CV.loud>=(busy?.4:.12)){   // Yolkee's own voice (and its "mm") never cuts itself off: you, clearly, do
      if(CV.state==="speak"||CV.state==="think")callCut();
      CV.utt=true;CV.buf=[...CV.pre];CV.pre=[];CV.fresh=true;CV.spoke=CV.loud;CV.quiet=0;CV.n=0;callSay("hear");}
    return;}
  CV.buf.push(pcm);CV.n+=n;
  if(rms>Math.max(.012,CV.floor*2)){CV.quiet=0;CV.spoke+=dur;}else CV.quiet+=dur;
  if(CV.n>=8000)callSend(false);
  if(CV.quiet>=.75&&CV.spoke>=.3||CV.spoke>45)callDone();
  else if(CV.spoke<.3&&CV.quiet>1.2)callDrop();}
function callSend(end){   // pieces go one after another, so nothing is lost or out of order
  const parts=CV.buf;CV.buf=[];CV.n=0;let len=0;parts.forEach(p=>len+=p.length);const all=new Int16Array(len);let o=0;parts.forEach(p=>{all.set(p,o);o+=p.length;});
  const q=`/api/call/audio?call=${CV.id}${CV.fresh?"&fresh=1":""}${end?"&end=1":""}`;CV.fresh=false;
  return CV.chain=CV.chain.then(()=>fetch(q,{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":"application/octet-stream"},body:all.buffer}).then(r=>r.json()))
    .then(j=>{if(j.error&&/call ended/i.test(j.error))return callRejoin().then(()=>({}));if(j.partial&&CV.utt)$("#cvMe").textContent=j.partial;return j;}).catch(()=>({}));}
async function callRejoin(){   // the Mac restarted (an update) and forgot the call: start it again quietly, the screen stays
  if(!CALL.on||CV.rejoining)return;CV.rejoining=true;
  try{const st=await post("/api/call/start",{chat_id:S.chatId||undefined});if(CALL.on){CV.id=st.call;CV.fresh=true;CV.buf=[];}}catch{}
  CV.rejoining=false;}
function callDrop(){CV.utt=false;CV.buf=[];CV.fresh=true;callSay(CV.q.length?"speak":"listen");}
async function callDone(){CV.utt=false;const g=++CV.gen,f=CV.fill[CV.lang]||[];
  const mm=setTimeout(()=>{if(g===CV.gen&&CALL.on&&CV.state==="think"&&f.length&&!CV.q.length&&!CV.playing)callPlay([Promise.resolve(f[0])],g);},1600);   // a thoughtful "mm" if it takes a while
  callSay("think");const j=await callSend(true);
  let heard=((CV.carry?CV.carry+" ":"")+(j.heard||"")).trim();if(j.lang)CV.lang=j.lang;
  if(g!==CV.gen){CV.carry=heard;return;}   // you went on talking: it's all one thing you're saying
  CV.carry="";if(!heard){CV.q=[];callSay("listen");$("#cvS").textContent=CV.lang==="zh"?"没听清，再说一遍":"Didn't catch that. Say it again?";return;}
  $("#cvMe").textContent=heard;
  S.msgs=[...(S.msgs||[]),{id:-Date.now(),prompt:heard,status:"running",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000}];if(tab()==="chat")renderChat();   // each sentence lands in the chat like a message you typed
  let r;try{r=await post("/api/call/reply",{call:CV.id,text:heard});}catch{await callRejoin();r={say:CV.lang==="zh"?"抱歉，我这边断了一下，你再说一遍？":"Sorry, I lost you for a second. Say that again?"};}
  if(g!==CV.gen||!CALL.on){CV.carry=g!==CV.gen?heard:"";return;}
  $("#cvYou").textContent=r.say;callPlay(callSplit(r.say).map(ttsUrl),g);
  callChat();
  if(r.job){CV.jobs[r.job.id]={...r.job,state:"working"};callChips();}}
function callChat(){if(S.chatId&&tab()==="chat")loadChat();}   // the chat behind the call keeps up with what is said
function callSplit(t){return String(t||"").match(/[^。！？!?.]+[。！？!?.]*\s*/g)?.map(x=>x.trim()).filter(Boolean)||[];}
function ttsUrl(t){return fetch("/api/speak",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":"application/json"},body:JSON.stringify({text:t,persona:S.st?.agent?.persona||"calm"})})
  .then(r=>{if(!r.ok)throw new Error("voice");return r.blob();}).then(b=>URL.createObjectURL(b));}
function callPlay(urls,g){CV.q.push(...urls.map(u=>({u,g})));if(!CV.playing)callPlayNext();}
async function callPlayNext(){const it=CV.q.shift();if(!it||!CALL.on){CV.playing=false;if(CALL.on&&!CV.utt&&CV.state==="speak")callSay("listen");return;}
  CV.playing=true;let u;try{u=await it.u;}catch{return callPlayNext();}
  if(it.g!==CV.gen&&it.g!==-1||!CALL.on)return callPlayNext();
  if(!CV.utt)callSay("speak");S.audio.src=u;S.audio.onended=S.audio.onerror=()=>callPlayNext();S.audio.play().catch(()=>callPlayNext());}
function callCut(){CV.gen++;CV.q=[];try{S.audio.pause();}catch{}CV.playing=false;}   // you cut in: it stops at once and listens
async function callJobs(){for(const [id,j] of Object.entries(CV.jobs)){if(j.state!=="working"||j.asking)continue;j.asking=true;
    try{const r=await post("/api/call/report",{call:CV.id,job:+id});if(!r.pending){j.state=r.state||"done";callChips();
      if(r.say&&CALL.on){$("#cvYou").textContent=r.say;callPlay(callSplit(r.say).map(ttsUrl),-1);callChat();}}}catch{}j.asking=false;}}
function callChips(){const b=$("#cvJobs");if(b)b.innerHTML=Object.values(CV.jobs).map(j=>`<span class="${j.state==="working"?"on":""}">${j.state==="working"?"Working on: ":"✓ "}${esc(j.title.slice(0,48))}</span>`).join("");}
function callEnd(){if(!CALL.on)return;CALL.on=false;callCut();clearInterval(CV.tick);clearInterval(CV.poll);
  try{CV.pr&&(CV.pr.onaudioprocess=null);CV.src?.disconnect();CV.pr?.disconnect();const cx=CV.ctx;callChime(cx,false);setTimeout(()=>{try{cx?.close();}catch{}},600);}catch{}
  if(CV.id)post("/api/call/end",{call:CV.id}).catch(()=>{});CV.id=null;
  if(rec&&rec.state==="recording"){cancelRec=true;rec.stop();}stopVoice();micRest();$("#callView")?.remove();callUI();if(UPD.last)updShow(UPD.last);if(S.chatId)loadChat();}
function setMode(m){if(m==="text"&&S.inMode==="voice")setInMode("text");}   // asked to type (Something else, Write a Note): the keyboard, even from voice
const SILENT="data:audio/mp4;base64,AAAAHGZ0eXBNNEEgAAACAE00QSBpc29taXNvMgAAAAhmcmVlAAAAAG1kYXQ=";
S.audio=new Audio(); S.audio.preload="auto";
function unlockAudio(){try{if(!S.audioReady){S.audio.src=SILENT;S.audio.play().catch(()=>{});S.audioReady=true;}}catch{}}
function stopVoice(){try{S.audio.pause();}catch{}try{speechSynthesis.cancel();}catch{}document.querySelectorAll(".listen.on").forEach(b=>b.classList.remove("on"));}
async function speakNatural(text,persona,voice){   // the Mac makes the voice (a free voice on the Mac)
  try{if(podPlaying())POD.audio.pause();}catch{}   // one thing plays at a time: reading pauses the morning show
  const r=await fetch("/api/speak",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":"application/json"},body:JSON.stringify({text,persona,voice:voice||undefined})});
  if(!r.ok) throw new Error("voice");
  const url=URL.createObjectURL(await r.blob());
  if(S.audioUrl)URL.revokeObjectURL(S.audioUrl); S.audioUrl=url;
  S.audio.src=url; S.audio.onended=()=>{document.querySelectorAll(".listen.on").forEach(b=>b.classList.remove("on"));callNext();};
  callSay("speak");await S.audio.play();
}

/* ---------- sounds: made right here (no files), one set per device, or off ---------- */
const SND={
  sets:{soft:"Soft",bubbly:"Bubbly",chime:"Chime",off:"Off"},
  get set(){const v=store.get("yolkee.sounds");return v&&this.sets[v]?v:"soft";}, set set(v){store.set("yolkee.sounds",v);},
  ctx:null, last:0,
  unlock(){try{this.ctx=this.ctx||new (window.AudioContext||window.webkitAudioContext)();if(this.ctx.state==="suspended")this.ctx.resume();this.idle(300);}catch{}},
  // a running sound engine makes the browser show a speaker in the title bar: switch it off when nothing's playing
  idle(ms){clearTimeout(this.sleepT);this.sleepT=setTimeout(()=>{try{this.ctx&&this.ctx.state==="running"&&this.ctx.suspend();}catch{}},ms);},
  // each moment has its own little tune: in (something for you), done (reply ready), sent, ask (needs your OK), oops
  tunes:{in:[[784,0],[1047,.09]],done:[[659,0],[831,.08],[988,.16]],sent:[[1175,0]],ask:[[880,0],[880,.16]],oops:[[523,0],[392,.12]]},
  play(kind,force){const set=force||this.set; if(set==="off"||document.hidden&&!force) return;
    if(!force&&Date.now()-this.last<400) return; this.last=Date.now();
    try{this.unlock();const c=this.ctx;if(!c)return;const t0=c.currentTime+.01,g=c.createGain();g.gain.value=.0001;g.connect(c.destination);
      for(const [f,at] of this.tunes[kind]||[]){
        const o=c.createOscillator(),e=c.createGain();o.connect(e);e.connect(g);
        if(set==="soft"){o.type="sine";o.frequency.value=f;e.gain.setValueAtTime(.0001,t0+at);e.gain.exponentialRampToValueAtTime(.22,t0+at+.015);e.gain.exponentialRampToValueAtTime(.0001,t0+at+.32);}
        else if(set==="bubbly"){o.type="sine";o.frequency.setValueAtTime(f*.6,t0+at);o.frequency.exponentialRampToValueAtTime(f*1.15,t0+at+.07);e.gain.setValueAtTime(.0001,t0+at);e.gain.exponentialRampToValueAtTime(.28,t0+at+.01);e.gain.exponentialRampToValueAtTime(.0001,t0+at+.14);}
        else {o.type="triangle";o.frequency.value=f*1.5;e.gain.setValueAtTime(.0001,t0+at);e.gain.exponentialRampToValueAtTime(.2,t0+at+.005);e.gain.exponentialRampToValueAtTime(.0001,t0+at+.9);
          const h=c.createOscillator(),he=c.createGain();h.type="sine";h.frequency.value=f*3.01;h.connect(he);he.connect(g);he.gain.setValueAtTime(.0001,t0+at);he.gain.exponentialRampToValueAtTime(.06,t0+at+.005);he.gain.exponentialRampToValueAtTime(.0001,t0+at+.5);h.start(t0+at);h.stop(t0+at+.6);}
        o.start(t0+at);o.stop(t0+at+(set==="chime"?1:.4));}
      g.gain.setValueAtTime(1,t0);
      this.idle(1600);
    }catch{}}
};
addEventListener("touchstart",()=>SND.unlock(),{once:true,passive:true});addEventListener("click",()=>SND.unlock(),{once:true});
function unlockSpeech(){unlockAudio();try{if(window.speechSynthesis&&!S.speechReady){const u=new SpeechSynthesisUtterance(" ");u.volume=0;speechSynthesis.speak(u);S.speechReady=true;}}catch{}}
function speak(text){
  if(!text)return;
  const persona=S.speakAs||S.st?.agent?.persona||"calm";
  try{S.audio.pause();}catch{} try{speechSynthesis.cancel();}catch{}
  speakNatural(text,persona).then(()=>{S.speakAs=null;}).catch(()=>speakLocal(text));
}
function speakTry(text,voice){unlockSpeech();stopVoice();speakNatural(text,S.st?.agent?.persona||"calm",voice).catch(e=>toast("Couldn't play that voice"));}   // Preview
function speakLocal(text){if(!window.SpeechSynthesisUtterance||!window.speechSynthesis)return callNext();
  if(!window.speechSynthesis||!text)return;
  const clean=text.replace(/https?:\/\/\S+/g,"").replace(/[*_#`>|]/g,"").replace(/\n+/g,". ").slice(0,900);
  speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(clean);
  u.lang=/[\u3040-\u30ff]/.test(clean)?"ja-JP":/[\uac00-\ud7af]/.test(clean)?"ko-KR":/[\u4e00-\u9fff]/.test(clean)?"zh-CN":/[\u0400-\u04ff]/.test(clean)?"ru-RU":"en-US";
  const v=(PERSONAS[S.speakAs]||persona()).v; u.rate=v[0]; u.pitch=v[1]; S.speakAs=null;
  const vs=speechSynthesis.getVoices().filter(x=>x.lang.replace("_","-").startsWith(u.lang.slice(0,2)));
  const pick=vs.find(x=>/premium|enhanced|siri/i.test(x.name))||vs.find(x=>x.localService)||vs[0]; if(pick)u.voice=pick;
  u.onend=()=>{document.querySelectorAll(".listen.on").forEach(b=>b.classList.remove("on"));callNext();};
  callSay("speak");speechSynthesis.speak(u);
}
let MIC=null, micIdle=null;
async function getMic(){   // one live mic; let go after a quiet minute
  clearTimeout(micIdle);
  if(MIC&&MIC.getAudioTracks().some(t=>t.readyState==="live"&&t.enabled&&!t.muted))return MIC;
  micDrop();
  MIC=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});return MIC;}
function micDrop(){try{MIC?.getTracks().forEach(t=>t.stop());}catch{}MIC=null;}
function micRest(){if(!MIC)return;clearTimeout(micIdle);micIdle=setTimeout(micDrop,60*1000);}
// a recording goes to the Mac as plain bytes: the iPhone app's link loses a Blob body, and the Mac heard silence
async function audioBytes(blob){try{return blob.arrayBuffer?await blob.arrayBuffer():blob;}catch{return blob;}}
const canVoice=()=>!!(S.st?.voice&&navigator.mediaDevices?.getUserMedia&&window.MediaRecorder)||!!SR;
function setInMode(m){S.inMode=m;store.set("yolkee.inmode",m);const v=m==="voice";
  $("#field").hidden=v;$("#hold").hidden=!v;$("#toKeys").hidden=!v;$("#callBtn").hidden=!v||CALL.on;}
// to the developer the mic is dictation: tap, say what to change, tap again; the words land in the field to check, then Send
const toDev=()=>!!S.devm?.on&&(tab()==="dev"||!!S.devTo), DVREC={rec:null};
async function devSay(){
  if(DVREC.rec)return DVREC.rec.stop();
  if(!(S.st?.voice&&window.MediaRecorder))return actionSheet({title:"Voice is off",actions:[{label:"Turn On",fn:()=>flip("voice",true)},{label:"Cancel",style:"cancel"}]});
  let s;try{s=await getMic();}catch{return toast("Allow the microphone to talk to the developer.");}
  const type=["audio/mp4","audio/webm;codecs=opus","audio/webm"].find(t=>MediaRecorder.isTypeSupported?.(t))||"",r=new MediaRecorder(s,type?{mimeType:type}:undefined),parts=[];
  r.ondataavailable=e=>{if(e.data.size)parts.push(e.data);};
  r.onstop=async()=>{DVREC.rec=null;$("#mic").classList.remove("on");micRest();
    const blob=new Blob(parts,{type:r.mimeType||type||"audio/mp4"});if(blob.size<2000)return;
    try{const res=await fetch("/api/voice",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":blob.type},body:await audioBytes(blob)}),j=await res.json();
      if(!res.ok)throw new Error(j.error||"Couldn't hear that.");
      if(j.text&&j.text.trim()){input.value=(input.value?input.value+" ":"")+j.text.trim();grow();input.focus();}else toast("Didn't catch that.");}catch(e){toast(e.message);}};
  r.start();DVREC.rec=r;$("#mic").classList.add("on");try{navigator.vibrate?.(8);}catch{}}
$("#mic").onclick=()=>toDev()?devSay():callStart();
$("#toKeys").onclick=()=>{setInMode("text");setTimeout(()=>input.focus(),50);};
if(store.get("yolkee.inmode")==="voice")setInMode("voice");
$("#hold").onclick=()=>CALL.on?callEnd():callStart();
$("#callBtn").onclick=callStart;
// "Hey Siri, talk to Yolkee" (or the Action button): the iPhone app opens the chat, already listening
window.__yolkeeTalk=(n=0)=>{window.__yolkeeTalkPending=false;
  if(!S.authed||S.locked)return n<20&&setTimeout(()=>window.__yolkeeTalk(n+1),300);
  if(tab()!=="chat"){history.replaceState(null,"","#/chat");route();}
  callStart();};
if(window.__yolkeeTalkPending)window.__yolkeeTalk();
$("#hold").addEventListener("contextmenu",e=>e.preventDefault());

