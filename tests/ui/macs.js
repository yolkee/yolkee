// One main Mac: a new Mac finds the main one on your Tailscale and can just open it (a window: it keeps nothing);
// the window says which Mac is the main one; the iPhone gives the code for another Mac.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];let role="new",scenario="found",tsState={installed:true,running:true};
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const MAIN={name:"studio",dns:"studio.tail1.ts.net",url:"https://studio.tail1.ts.net",role:"main",mac:"Mac Studio"};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};w.confirm=()=>true;
  w.fetch=async(u,o)=>{const url=new URL(String(u),"http://127.0.0.1:8787");const p=url.pathname;let body={};
    if(o?.method==="POST"){posts.push([p,JSON.parse(o.body||"{}")]);if(p==="/api/macs/window"){role="window";body={ok:true,main:{url:MAIN.url,name:"Mac Studio",online:true}};}}
    else if(p==="/api/ping")body={ok:true,authed:true};
    else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:false,onboarded:false,waiting:[],mac_role:role};
    else if(p==="/api/start")body={here:true,name:"",agent:"Yolkee"};
    else if(p==="/api/macs")body={role,mac:"MacBook Air",here:true,tailscale:tsState,others:scenario==="none"?[]:[MAIN],mains:scenario==="none"?[]:[MAIN],...(role==="window"?{main:{url:MAIN.url,name:"Mac Studio",online:true}}:{})};
    else if(p==="/api/chats")body={chats:[]};
    else if(p==="/api/setup/qr")body={svg:"",url:"https://studio.tail1.ts.net/login?code=AbC123",expires_in:600};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document,v=()=>d.querySelector("#v-start");
  w.eval("ST.i=0;startDraw()");await W(300);
  ok(!v().hidden&&/Yolkee is already on your Mac Studio/.test(v().textContent)&&/keeps nothing/.test(v().textContent),"a new Mac finds your main Mac");
  ok(d.querySelector("#stGo").textContent==="Use Mac Studio"&&d.querySelector("#stOwn"),"use it, or set this Mac up as its own");
  d.querySelector("#stGo").click();await W(300);
  ok(posts.some(([p,b])=>p==="/api/macs/window"&&b.url===MAIN.url),"chosen on this Mac");
  ok(/This Mac opens Yolkee on Mac Studio/.test(v().textContent)&&/Main Mac · online/.test(v().textContent)&&/files aren't read/.test(v().textContent),"the window says which Mac is the main one");
  ok(d.querySelector("#wnGo").getAttribute("href")==="https://studio.tail1.ts.net/?mac=MacBook%20Air","Open Yolkee goes to the main Mac, saying which Mac this is");
  w.eval("S.dev={mac:'Mac Studio',devices:[]};addMacSheet()");await W(300);
  ok(/Add a Mac/.test(d.body.textContent)&&/Type this code/.test(d.body.textContent)&&/AbC123/.test(d.body.textContent),"the iPhone gives the code for another Mac");
  // ---- a new Mac that can't see any main Mac yet: it asks first, instead of quietly becoming a second main Mac
  scenario="none";tsState={installed:false,running:false};role="new";posts.length=0;
  w.eval("ST.macs=undefined;ST.own=false;ST.i=0;startDraw()");await W(300);
  ok(/Already use Yolkee on another computer/.test(v().textContent)&&d.querySelector("#cnNo"),"nothing found: it asks whether you already use Yolkee elsewhere");
  d.querySelector("#cnNo").click();await W(200);
  ok(d.querySelector("#stYou"),"'No, my first' goes on to set up this Mac");
  w.eval("ST.macs=undefined;ST.own=false;ST.i=0;startDraw()");await W(300);
  d.querySelector("#stGo").click();await W(200);
  ok(/Install Tailscale/.test(v().textContent)&&/tailscale\.com\/download/.test(v().innerHTML),"no Tailscale: it says to install it, with the link");
  tsState={installed:true,running:false};d.querySelector("#stGo").click();await W(300);
  ok(/Open Tailscale and sign in/.test(v().textContent)&&/Not found yet/.test(v().textContent),"Check again: not signed in yet, and it says so");
  tsState={installed:true,running:true};scenario="found";d.querySelector("#stGo").click();await W(400);
  ok(/Yolkee is already on your Mac Studio/.test(v().textContent)&&d.querySelector("#stGo").textContent==="Use Mac Studio","once it appears, it offers to use your main Mac");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
