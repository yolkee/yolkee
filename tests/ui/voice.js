// Composer: mic → Hold to Talk (no recording yet), hold records, release sends, slide up cancels, keyboard switches back,
// and the microphone is asked for once. Swipe right opens the drawer instead of changing tabs.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];let gum=0,recs=0;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let VTEXT="remind me to call mom";const TASKS=[];const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,voice:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/voice":{text:"remind me to call mom"}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){if(!w.Blob.prototype.arrayBuffer)w.Blob.prototype.arrayBuffer=function(){return new Promise(r=>{const f=new w.FileReader();f.onload=()=>r(f.result);f.readAsArrayBuffer(this);});};   /* jsdom's Blob has no arrayBuffer(); every browser's does */
 Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  const track={readyState:"live",enabled:true,stop(){this.readyState="ended";}};
  w.navigator.mediaDevices={getUserMedia:async()=>{gum++;return {getTracks:()=>[track],getAudioTracks:()=>[track]};}};
  w.MediaRecorder=class{constructor(){this.state="inactive";recs++;}static isTypeSupported(){return true;}start(){this.state="recording";}
    stop(){this.state="inactive";this.ondataavailable?.({data:new w.Blob(["x".repeat(w.__tiny?100:5000)])});setTimeout(()=>this.onstop?.(),10);}};
  w.speechSynthesis={cancel(){},speak(){},getVoices:()=>[]};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push(p);if(p==="/api/tasks/voice"){w.__bodies=(w.__bodies||[]).concat([o.body]);TASKS.push({id:TASKS.length+10,prompt:VTEXT||"🎙",voice:true,status:"done",result:VTEXT?"Sure, I'll remind you.":"Sorry, I didn't quite catch that. Could you say it again?",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000});}
    const b=p==="/api/tasks/voice"?{id:TASKS.length+9,chat_id:3}:p.startsWith("/api/chats/3")?{messages:TASKS,id:3,title:"Voice"}:(R[p]||{id:1,chat_id:1});return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(b))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const hold=()=>d.querySelector("#hold"), bar=()=>d.querySelector("#rec"), sent=()=>posts.filter(p=>p==="/api/tasks/voice").length;
 d.querySelector("#mic").click();await W(100);
 ok(!hold().hidden&&d.querySelector("#field").hidden&&!d.querySelector("#toKeys").hidden,"mic → one button: Tap to Talk");
 ok(/Tap to Talk/.test(hold().textContent)&&!/Hold|Release/.test(hold().textContent),"no hold / release wording");
 ok(recs===0&&gum<=1,"switching asks for the mic once, but doesn't record");
 hold().click();await W(30);ok(!bar().hidden&&hold().hidden,"tap: the recording bar shows at once");
 await W(600);ok(recs===1&&bar().querySelector("#recStop")&&bar().querySelector("#recCancel")&&bar().querySelector("#recWave"),"it listens: ✕, a live waveform with the time, and ↑ send");
 w.location.hash="#/inbox";await W(300);hold().click();await W(700);d.querySelector("#recStop").click();await W(500);
 ok(sent()===1&&!posts.includes("/api/voice")&&w.location.hash.startsWith("#/chat"),"↑: the voice note goes to Yolkee as a message, straight into the conversation");
 ok(bar().hidden&&!hold().hidden,"…and the button is back, ready for the next one");
 {const b=w.__bodies[0];ok(b&&!(b instanceof w.Blob)&&b.byteLength===5000,"the recording goes as plain bytes, so the iPhone app's link carries all of it");}
 ok(d.querySelector("#msgs .me-voice")&&!/remind me to call mom/.test(d.querySelector("#msgs").querySelector(".me-voice").textContent),"your bubble is a voice note, not the transcript");
 VTEXT="";hold().click();await W(700);d.querySelector("#recStop").click();await W(500);{const last=[...d.querySelectorAll("#msgs .they")].pop();ok(last&&/didn.t|missed|catch/i.test(last.textContent),"not understood: Yolkee asks again, in the chat, like a person");}
 VTEXT="call mom";const n=sent();hold().click();await W(700);d.querySelector("#recCancel").click();await W(300);ok(sent()===n&&bar().hidden,"✕: nothing sent");
 hold().click();await W(150);d.querySelector("#recStop").click();await W(300);ok(sent()===n,"too short: nothing sent (a gentle hint instead)");
 ok(gum===1,"microphone opened once for "+recs+" recordings");
 w.__tiny=true;const s0=sent();hold().click();await W(800);d.querySelector("#recStop").click();await W(500);w.__tiny=false;
 {const last=[...d.querySelectorAll("#msgs .they")].pop();ok(sent()===s0&&last&&/microphone didn.t give me any sound/.test(last.textContent),"no sound from the mic: Yolkee says so (and the mic starts fresh next time)");}
 ok(w.localStorage.getItem("yolkee.inmode")==="voice","voice mode remembered");
 d.querySelector("#toKeys").click();await W(100);ok(!d.querySelector("#field").hidden&&hold().hidden,"keyboard switches back");
 // "Hey Siri, talk to Yolkee": the app opens the chat, already listening
 w.location.hash="#/inbox";await W(300);const r0=recs;w.__yolkeeTalk();await W(300);
 ok(w.location.hash.startsWith("#/chat")&&!bar().hidden&&recs===r0+1,"Siri / Action button: the chat opens, listening");
 d.querySelector("#recCancel").click();await W(300);
 // swipe right anywhere: the drawer, never a tab change
 w.location.hash="#/inbox";await W(400);const T=(t,x)=>{const e=new w.Event("touch"+t,{bubbles:true});const pt={clientX:x,clientY:300};e.touches=t==="start"?[pt]:[];e.changedTouches=[pt];d.querySelector("#v-inbox").dispatchEvent(e);};
 T("start",120);T("end",260);await W(150);ok(w.location.hash==="#/inbox"&&d.querySelector("#drawer.open"),"swipe right opens the drawer, tab unchanged");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
