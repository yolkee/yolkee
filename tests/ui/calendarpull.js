// Pull to refresh on Calendar tidies it there and then: duplicates out, missing meeting links in, the wrong-calendar
// ones offered; one short line says what changed (nothing changed: nothing said).
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let tidy={ok:true,removed:2,links:1,tidy:true,offers:0};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/calendar",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u);let body={};if(o?.method==="POST")posts.push(p);
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats"))body={chats:[]};else if(p.startsWith("/api/calendar/tidy"))body=tidy;else if(p.startsWith("/api/calendar"))body={allowed:true,events:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2600);const w=dom.window,d=w.document;const toastText=()=>[...d.querySelectorAll(".toast,#toast")].map(t=>t.textContent).join(" ");
  await w.eval("homeRefresh()");await W(300);
  ok(posts.some(p=>p==="/api/calendar/tidy?quick=1"),"pull: Calendar is tidied there and then");
  ok(/Removed 2 duplicates · Added 1 meeting link · 1 to review/.test(toastText()),"…and one line says what changed: "+toastText());
  tidy={ok:true,removed:0,links:0,tidy:false,offers:0};d.querySelectorAll(".toast").forEach(t=>t.remove());
  await w.eval("homeRefresh()");await W(300);ok(!/Removed|Added|review/.test(toastText()),"nothing changed: nothing said");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
