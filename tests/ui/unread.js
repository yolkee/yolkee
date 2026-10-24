// Unread chats: bold + a count on the row, a count on the Chat tab; opening the chat clears it everywhere.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0,unread:2},{id:6,title:"Briefs",updated_at:Date.now()/1000-60,last_prompt:"Morning brief",pending:0,active:0,unread:1},{id:7,title:"Old",updated_at:Date.now()/1000-9000,last_prompt:"hi",pending:0,active:0,unread:0}]},"/api/chats/5":{chat:{id:5,title:"Dinner plans"},messages:[]},"/api/approvals":{approvals:[]},"/api/tabs":{order:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chats",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body!==undefined)(w.__p=w.__p||[]).push(String(u));const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const rows=[...d.querySelectorAll("#v-chats .swipe")];
 ok(rows.find(r=>r.dataset.id==="5").classList.contains("unread")&&(rows.find(r=>r.dataset.id==="5").querySelector(".cr-n")?.textContent||"")==="1","unread chat: bold with its count");
 ok(!rows.find(r=>r.dataset.id==="7").classList.contains("unread"),"read chat: plain");
 ok(d.querySelector("#tabBadge")&&!d.querySelector("#tabBadge").hidden&&d.querySelector("#tabBadge").textContent==="2","Chat tab counts chats with something new (2), not every update");
 rows.find(r=>r.dataset.id==="5").querySelector("[data-open]").click();await W(1500);
 ok((w.__p||[]).some(u=>u==="/api/chats/5/seen"),"opening it tells the Mac it's read (every device)");
 ok(d.querySelector("#tabBadge").textContent==="1","count drops to 1");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
