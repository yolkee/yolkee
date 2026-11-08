// Composer: voice mode is one button, Tap to Talk, which starts a call (voicecall.js covers the call itself); the
// keyboard switches back, Siri opens the chat in a call, and swipe right opens the drawer instead of changing tabs.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];let gum=0,recs=0;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let VTEXT="remind me to call mom";const TASKS=[];const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,voice:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/voice":{text:"remind me to call mom"},"/api/call/start":{call:"c1",chat_id:3}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){if(!w.Blob.prototype.arrayBuffer)w.Blob.prototype.arrayBuffer=function(){return new Promise(r=>{const f=new w.FileReader();f.onload=()=>r(f.result);f.readAsArrayBuffer(this);});};   /* jsdom's Blob has no arrayBuffer(); every browser's does */
 Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  const track={readyState:"live",enabled:true,stop(){this.readyState="ended";}};
  w.navigator.mediaDevices={getUserMedia:async()=>{gum++;return {getTracks:()=>[track],getAudioTracks:()=>[track]};}};
  w.MediaRecorder=class{constructor(){this.state="inactive";recs++;}static isTypeSupported(){return true;}start(){this.state="recording";}
    stop(){this.state="inactive";this.ondataavailable?.({data:new w.Blob(["x".repeat(w.__tiny?100:5000)])});setTimeout(()=>this.onstop?.(),10);}};
  w.speechSynthesis={cancel(){},speak(){},getVoices:()=>[]};
  w.AudioContext=class{constructor(){this.sampleRate=48000;this.destination={};}resume(){}close(){}createMediaStreamSource(){return {connect(){},disconnect(){}};}createScriptProcessor(){return {connect(){},disconnect(){}};}};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push(p);if(p==="/api/tasks/voice"){w.__bodies=(w.__bodies||[]).concat([o.body]);TASKS.push({id:TASKS.length+10,prompt:VTEXT||"🎙",voice:true,status:"done",result:VTEXT?"Sure, I'll remind you.":"Sorry, I didn't quite catch that. Could you say it again?",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000});}
    const b=p==="/api/tasks/voice"?{id:TASKS.length+9,chat_id:3}:p.startsWith("/api/chats/3")?{messages:TASKS,id:3,title:"Voice"}:(R[p]||{id:1,chat_id:1});return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(b))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const hold=()=>d.querySelector("#hold"),cv=()=>d.querySelector("#callView");
 w.setInMode("voice");await W(50);
 ok(!hold().hidden&&d.querySelector("#field").hidden&&!d.querySelector("#toKeys").hidden&&/Tap to Talk/.test(hold().textContent),"voice mode: one button, Tap to Talk");
 ok(!d.querySelector("#rec")&&recs===0,"no voice notes to record and send any more");
 hold().click();await W(300);ok(cv()&&/End Call/.test(hold().textContent),"tap: a call");
 d.querySelector("#cvEnd").click();await W(200);ok(!cv(),"…hung up");
 ok(w.localStorage.getItem("yolkee.inmode")==="voice","voice mode remembered");
 d.querySelector("#toKeys").click();await W(100);ok(!d.querySelector("#field").hidden&&hold().hidden,"keyboard switches back");
 w.location.hash="#/inbox";await W(300);w.__yolkeeTalk();await W(300);
 ok(w.location.hash.startsWith("#/chat")&&cv(),"Siri / Action button: the chat opens, in a call");
 d.querySelector("#cvEnd").click();await W(300);
 w.location.hash="#/inbox";await W(400);const T=(t,x)=>{const e=new w.Event("touch"+t,{bubbles:true});const pt={clientX:x,clientY:300};e.touches=t==="start"?[pt]:[];e.changedTouches=[pt];d.querySelector("#v-inbox").dispatchEvent(e);};
 T("start",120);T("end",260);await W(150);ok(w.location.hash==="#/inbox"&&d.querySelector("#drawer.open"),"swipe right opens the drawer, tab unchanged");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
