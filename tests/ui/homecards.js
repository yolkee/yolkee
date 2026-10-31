// Home under the sky: a dark "Ask Yolkee" card that opens a new chat, and a ring with last night's sleep
// (tap: Health). No ring before there's anything to show.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const made=[];
let home={greeting:"Good morning",line:"",items:[],people:[],opener:"How did the talk with Alex go?",body:{sleep:6.13,usual:7.5,readiness:72,steps:3214}};
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const url=new URL(String(u),"http://127.0.0.1:8787");const p=url.pathname;let body={};
    if(p==="/api/chats"&&o?.method==="POST"){made.push(1);body={id:31};}
    else if(p==="/api/ping")body={ok:true,authed:true};
    else if(p==="/api/home")body=home;
    else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[],main:0};
    else if(p.startsWith("/api/chats/"))body={id:+p.split("/").pop(),title:"",messages:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;
  const yk=d.querySelector("#ykCard");
  ok(yk&&/Ask Yolkee/.test(yk.textContent)&&/talk with Alex/.test(yk.textContent),"the dark card: Ask Yolkee, with today's question");
  const ring=d.querySelector(".bd-ring");
  ok(ring&&/6h 08m/.test(ring.textContent)&&/Last night/.test(ring.textContent),"the ring: last night's sleep in the middle");
  ok(/7h 30m/.test(d.querySelector(".bd-side").textContent)&&/3,214/.test(d.querySelector(".bd-side").textContent),"next to it: your usual and steps, in tiles");
  d.querySelector(".bd-card").click();await W(100);
  ok(w.location.hash==="#/health","tap the ring: Health");
  w.location.hash="#/";await W(400);
  d.querySelector("#ykCard").click();await W(300);
  ok(made.length===1&&w.location.hash==="#/chat/31","tap the card: a new chat");
  home={...home,body:null};w.location.hash="#/";await W(300);w.eval("loadHome()");await W(300);
  ok(!d.querySelector(".bd-ring"),"nothing from Health yet: no ring");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
