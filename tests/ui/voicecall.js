// A call, like on the phone: the voice button opens the call screen. Your words show as you say them, a pause sends
// them, Yolkee says a little "mm" at once and then answers a sentence at a time; talking over it cuts it off, real
// work goes on in the chat and Yolkee says on the call when it's done. The red End hangs up, back to typing.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];let proc=null,played=[],paused=0,jobDone=false,gone=false;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,voice:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
  "/api/call/start":{call:"c1",chat_id:3},"/api/call/reply":{say:"Sure, I'll look. Give me a second.",job:{id:41,title:"Check tomorrow's weather"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  const track={readyState:"live",enabled:true,muted:false,stop(){this.readyState="ended";}};
  w.navigator.mediaDevices={getUserMedia:async()=>({getTracks:()=>[track],getAudioTracks:()=>[track]})};w.MediaRecorder=class{static isTypeSupported(){return true;}};
  w.AudioContext=class{constructor(){this.sampleRate=48000;this.destination={};}resume(){}close(){}createMediaStreamSource(){return {connect(){},disconnect(){}};}
    createScriptProcessor(){return proc={connect(){},disconnect(){},onaudioprocess:null};}};
  w.URL.createObjectURL=b=>"blob:"+(++w.__n||(w.__n=1));w.HTMLMediaElement.prototype.play=function(){played.push(this.src);const a=this;setTimeout(()=>a.onended?.(),60);return Promise.resolve();};
  w.HTMLMediaElement.prototype.pause=function(){paused++;};w.speechSynthesis={cancel(){},speak(){},getVoices:()=>[]};
  w.fetch=async(u,o)=>{const full=String(u),p=full.split("?")[0];if(o&&o.method==="POST")posts.push(full);
    let b=R[p]||{id:1,chat_id:1};
    if(p==="/api/call/audio")b=/end=1/.test(full)?{heard:"What's the weather tomorrow?",lang:"en"}:{partial:"What's the weather"};
    if(p==="/api/call/audio"&&gone){gone=false;b={error:"The call ended."};}
    if(p==="/api/call/report")b=jobDone?{say:"Okay, tomorrow is sunny, 18 degrees.",state:"done"}:{pending:true};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(b)),blob:async()=>new w.Blob(["a"])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const feed=async(amp,secs)=>{for(let t=0;t<secs;t+=4096/48000){const x=new Float32Array(4096);for(let i=0;i<x.length;i++)x[i]=amp*Math.sin(i/7);proc.onaudioprocess({inputBuffer:{getChannelData:()=>x}});await W(5);}};
(async()=>{await W(2500);const d=dom.window.document;
 const cv=()=>d.querySelector("#callView"),say=()=>d.querySelector("#cvS")?.textContent||"",txt=s=>d.querySelector(s)?.textContent||"";
 const n=re=>posts.filter(p=>re.test(p)).length;
 ok(!cv(),"no call screen before a call");
 d.querySelector("#mic").click();await W(400);
 ok(cv()&&/Listening/.test(say())&&d.querySelector("#cvEnd")&&d.querySelector("#cvMute")&&n(/call\/start/)===1,"the voice button calls: Yolkee, Listening…, Mute and a red End");
 await feed(.002,.5);await feed(.3,1.2);await W(100);
 ok(n(/call\/audio\?call=c1&fresh=1/)===1&&/weather/.test(txt("#cvMe")),"your words show while you're still talking");
 await feed(.002,1);await W(300);
 ok(n(/end=1/)===1&&n(/call\/reply/)===1,"a pause sends them, and Yolkee answers");
 await W(300);ok(/Sure, I'll look/.test(txt("#cvYou"))&&n(/api\/speak/)>=2&&played.length>=1,"…out loud, a sentence at a time");
 ok(/Working on: Check tomorrow/.test(txt("#cvJobs")),"real work goes on meanwhile, and the call shows it");
 R["/api/call/reply"]={say:"This is a long answer that goes on. And on. And on some more.",job:null};
 await feed(.3,1);await feed(.002,1);await W(150);const p0=paused;
 await feed(.4,.5);await W(50);ok(paused>p0&&/Listening/.test(say()),"talk over it: it stops at once and listens");
 await feed(.002,1.2);
 jobDone=true;await W(3300);ok(/sunny, 18/.test(txt("#cvYou"))&&/✓ Check tomorrow/.test(txt("#cvJobs")),"when the work is done, Yolkee says what came of it");
 gone=true;await feed(.3,1);await feed(.002,1.2);await W(400);   // the Mac restarted (an update) and forgot the call
 ok(cv()&&n(/call\/start/)===2,"the Mac forgot the call: it starts again by itself, and the call screen stays");
 ok(cv().classList.contains("mini")&&!d.querySelector("#field").closest("#callView"),"you stay in the chat: the call is a small overlay, not a full screen");
 d.querySelector("#cvExp").click();await W(30);ok(cv().classList.contains("full")&&!cv().classList.contains("mini"),"Full screen opens the big call screen");
 d.querySelector("#cvExp").click();await W(30);ok(cv().classList.contains("mini"),"…and back to the chat");
 d.querySelector("#cvMute").click();await W(50);ok(/Muted/.test(say()),"Mute");
 d.querySelector("#cvEnd").click();await W(400);
 ok(!cv()&&n(/call\/end/)===1&&!d.querySelector("#field").hidden,"End hangs up, back to typing");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
