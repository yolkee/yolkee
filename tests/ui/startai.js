// Setup's "Choose your AI": the private model's Install sends which model (it once sent none, and Ollama said
// "That isn't a model name"); the line says it was picked for this Mac's memory and free space.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const item=(id,status,title,detail,actions=[])=>({id,kind:id==="local"?"local":"ai",status,title,detail,actions,listed:true});
const SETUP={items:[item("claude","ok","Claude","Your plan"),item("codex","ok","ChatGPT","Your plan"),
  item("local","todo","Private model on this Mac","Free · Gemma 4 12B, 7.7 GB · right for this Mac (16 GB memory, 80 GB free)",
    [{action:"local_ai",label:"Install",primary:true,arg:"gemma4:12b-mlx"}])],ai_off:[]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/setup")body=SETUP;else if(p==="/api/setup/action")body={id:"j1",status:"running",message:"Downloading…"};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;
  w.eval('S.setup=null;ST.i=ST.steps.indexOf("ai");startDraw()');await W(500);
  const box=d.querySelector("#stAis");ok(box&&/Claude/.test(box.textContent)&&/ChatGPT/.test(box.textContent),"Choose your AI: Claude and ChatGPT");
  ok(/right for this Mac \(16 GB memory, 80 GB free\)/.test(box.textContent),"the private model: picked for this Mac's memory and free space");
  box.querySelector('[data-action="local_ai"]').click();await W(300);
  const a=posts.find(x=>x[0]==="/api/setup/action");ok(a&&a[1].action==="local_ai"&&a[1].arg==="gemma4:12b-mlx","Install: sends which model");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
