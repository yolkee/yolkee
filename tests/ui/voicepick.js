// Voice & Sounds: pick the voice that reads Chinese too, with a Preview for every voice; and one sound at a time
// (reading a reply pauses the morning show, the show stops a reply being read).
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let VS={engine:"natural",natural:true,natural_voices:[{id:"nat:af_heart",name:"Heart",kind:"natural"}],chinese_voices:[{id:"nat:zf_xiaoxiao",name:"Xiaoxiao",kind:"natural"},{id:"nat:zm_yunxi",name:"Yunxi",kind:"natural"}],
  voice_zh:"",voices:[],voice:"",mac_quality:2,here:false};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.HTMLMediaElement.prototype.play=function(){this.__playing=true;Object.defineProperty(this,"paused",{value:false,configurable:true});return Promise.resolve();};
  w.HTMLMediaElement.prototype.pause=function(){Object.defineProperty(this,"paused",{value:true,configurable:true});};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee",persona:"calm"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/voice/settings"){if(o?.method==="POST"){const b=JSON.parse(o.body);if(b.voice_zh!=null)VS.voice_zh=b.voice_zh;}body=VS;}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob(["a"])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;w.eval("voiceSheet()");await W(500);let sh=[...d.querySelectorAll(".sheet")].pop();
  ok(/Chinese Voice/.test(sh.textContent)&&sh.querySelector('[data-vzh="nat:zf_xiaoxiao"]').parentNode.querySelector(".ok"),"Voice & Sounds: a Chinese voice, Xiaoxiao until you pick");
  sh.querySelector('[data-tryzh="nat:zm_yunxi"]').click();await W(300);
  const t=posts.find(x=>x[0]==="/api/speak");ok(t&&t[1].voice==="nat:zm_yunxi"&&/会/.test(t[1].text)&&!posts.some(x=>x[0]==="/api/voice/settings"),"Preview plays that voice, saving nothing");
  sh.querySelector('[data-vzh="nat:zm_yunxi"]').click();await W(600);
  ok(posts.some(x=>x[0]==="/api/voice/settings"&&x[1].voice_zh==="nat:zm_yunxi"),"tap a voice: it reads Chinese from now on");
  w.eval('podToggle({date:"2026-10-27",url:"/x.m4a",title:"Show"})');await W(100);ok(w.eval("podPlaying()"),"the morning show plays");
  await w.eval('speakNatural("Hello there","calm")');await W(100);ok(!w.eval("podPlaying()"),"reading a reply pauses the show: never two at once");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
