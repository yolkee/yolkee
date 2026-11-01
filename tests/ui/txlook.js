// Spending: a charge you don't recognise → ✨ Look Into It, right under the amount; Yolkee is asked to really check
// (receipts in mail, calendar, earlier charges) and to say plainly when it can't explain it, without acting itself.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,JSON.parse(o.body||"{}")]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/tasks")body={id:5,chat_id:7};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;
  w.eval(`txSheet({id:"t1",date:"2026-10-28",name:"Blue Bottle",raw:"SQ *BLUE BTL 8821",amount:6.5,category:"Coffee",account:"Example Card",mask:"4242"})`);await W(300);
  const s=[...d.querySelectorAll(".sheet")].pop(),b=s.querySelector("#txAsk");
  ok(b&&/Look Into It/.test(b.textContent)&&b.compareDocumentPosition(s.querySelector("#txCat"))&4,"✨ Look Into It sits right under the amount");
  b.click();await W(600);
  const t=posts.find(p=>p[0]==="/api/tasks")?.[1]?.prompt||"";
  ok(/SQ \*BLUE BTL 8821/.test(t)&&/receipt/.test(t)&&/calendar/.test(t)&&/earlier charges/.test(t)&&/don't do those yourself/.test(t),"Yolkee is asked to really check, and not to act on the card itself");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
