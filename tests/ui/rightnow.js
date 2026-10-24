// Home: Right Now shows a few things to ask; a tap asks it, the x hides it.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},
 "/api/suggest":{items:[{id:"reply:m1",kind:"reply",label:"Reply to Dana",why:"Asks you to sign by Friday",prompt:"Help me reply to Dana's email."},
   {id:"start:week",kind:"start",label:"Plan My Week",why:"What's coming",prompt:"Plan my week."}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,String(o.body||"")]);
    const body=p==="/api/tasks"?{task_id:1,chat_id:1}:R[p]||{ok:true};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document;const box=d.querySelector("#forYou");
 ok(box&&/Right Now/.test(box.textContent)&&/Reply to Dana/.test(box.textContent)&&/Asks you to sign/.test(box.textContent),"Right Now: what to ask, and why");
 box.querySelector('[data-fyx="start:week"]').click();await W(300);
 ok(!/Plan My Week/.test(d.querySelector("#forYou").textContent)&&posts.some(p=>p[0]==="/api/suggest/hide"&&/start:week/.test(p[1])),"the x hides it");
 d.querySelector('#forYou [data-fy="reply:m1"]').click();await W(800);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/reply to Dana/i.test(p[1])),"a tap asks it");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
