// Inbox: the counts at the top open what they count. "N today" → everything screened today (For you marked),
// "N filtered" → what was set aside, "N for you" → the For you list.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;let scrolled=0;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/mail-important":{items:[{id:"1",from:"Sam Lee <sam@example.org>",subject:"Dinner",why:"Asks about dinner",ts:now,src:"email"}],stats:{seen:3,kept:1,filtered:2,checked:now}},
 "/api/mail-log":{items:[{id:"1",src:"email",from:"Sam Lee",subject:"Dinner",state:"kept",ts:now},{id:"2",src:"email",from:"Deals Weekly",subject:"50% off",why:"A promotion",state:"filtered",ts:now},{id:"3",src:"text",from:"Pharmacy",why:"Automated",state:"filtered",ts:now}],kept:1,filtered:2},
 "/api/home":{items:[],people:[]},"/api/chats":{chats:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=function(){if(this.id==="needsYou")scrolled++;};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const top=d=>[...d.querySelectorAll(".sheet")].pop(),close=async d=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}};
(async()=>{await W(2500);const d=dom.window.document;
  const f=d.querySelector('[data-ibgo="filtered"]');ok(f&&/2 filtered/.test(f.textContent),"the counts are there, and tappable");
  f.click();await W(300);let s=top(d);
  ok(s&&/Filtered Today/.test(s.textContent)&&/Deals Weekly/.test(s.textContent)&&/Pharmacy/.test(s.textContent)&&!/Sam Lee/.test(s.textContent),"filtered: what was set aside");
  await close(d);d.querySelector('[data-ibgo="all"]').click();await W(300);s=top(d);
  ok(s&&/Today/.test(s.querySelector(".sheet-title,h2,.title")?.textContent||s.textContent)&&/Sam Lee/.test(s.textContent)&&/For you/.test(s.textContent)&&/Deals Weekly/.test(s.textContent),"today: everything, For you marked");
  await close(d);d.querySelector('[data-ibgo="kept"]').click();await W(100);
  ok(scrolled===1,"for you: goes to the For you list");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
