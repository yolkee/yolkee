// The workspace, each thing in one place: Home is the brief, Chat is one conversation kept going (what's working shows
// under the name, what needs you is in the conversation; no separate Tasks); who Yolkee is and what it knows
// about you, plus settings, are Profile (Soul and Memory under the avatar). The sidebar: Home, Chat, Profile; every other page folded under More.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const TASKS=[{id:3,prompt:"Reply that I'll sign it Thursday",status:"awaiting_approval",thread_id:7,created_at:now-60,updated_at:now-60,source:"web"},
  {id:4,prompt:"Order my usual from Starbucks",status:"running",thread_id:7,created_at:now-20,updated_at:now-5,source:"web"},
  {id:2,prompt:"What did Dana say?",status:"done",thread_id:7,created_at:now-600,updated_at:now-590,source:"web"},
  {id:1,prompt:"Book a table",status:"failed",error_text:"The site was down",thread_id:7,created_at:now-900,updated_at:now-880,source:"web"}];
let main=null;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/home",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"});
  Object.defineProperty(w,"innerWidth",{value:1400,configurable:true});
  w.matchMedia=q=>({matches:/min-width:\s*(900|1240)px/.test(q),addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([p,JSON.parse(o.body||"{}")]);
    if(p==="/api/tasks"&&o&&o.method==="POST"){const b=JSON.parse(o.body);main=main||7;return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>({id:9,chat_id:main})};}
    const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
      "/api/chats":{chats:main?[{id:7,title:"Lease renewal",updated_at:now}]:[],main},"/api/chats/7":{id:7,title:"Lease renewal",messages:[]},
      "/api/tasks":{tasks:TASKS},"/api/identity":{memory:[{text:"Prefers oat milk",date:"2026-10-20"}],fields:{name:"Yolkee"}},"/api/home":{greeting:"Hi",line:""}};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};w.WebSocket=undefined;}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2600);const d=dom.window.document,w=dom.window;
 const side=[...d.querySelectorAll("#side > .navrow[data-nav]")].map(r=>r.dataset.nav);
 ok(side.join(",")==="home,chat,yolkee","the sidebar: Home, Chat, Profile ("+side.join(",")+")");
 ok(d.querySelector("#navHist")?.getAttribute("href")==="#/chats","…History right under Chat");
 const more=d.querySelector("#side .side-more");
 ok(more&&["tasks","mac","inbox","accounts"].every(k=>more.querySelector(`[data-nav=${k}]`))&&/More/.test(d.querySelector("#moreFold").textContent),"every other page (Tasks, Browser, Inbox… Accounts) folded under More");
 ok(!d.querySelector("[data-nav=memory],#v-memory,#v-more,#rail,.side-foot"),"no Memory or More page, no right side: nothing shown twice");
 ok(d.querySelector("#side .side-top")&&!d.querySelector("#side > .brand"),"nothing at the top (the window's red/yellow/green buttons sit there)");
 ok(d.querySelector("#helloH")&&!d.querySelector("#composer").hidden&&!d.querySelector("#askRow").hidden&&d.querySelector("[data-nav=home]").classList.contains("active"),"Home: the brief, and the field to ask from with your shortcuts above it (Log a Meal…)");
 w.location.hash="#/chat/main";await W(700);
 ok(!d.querySelector("#composer").hidden&&d.querySelector(".ce")&&d.querySelector("[data-nav=chat]").classList.contains("active"),"Chat, nothing said yet: who you're talking to, a few ideas, the field");
 d.querySelector("#input").value="What's the rent?";await w.eval("submit")();await W(600);
 const sent=(w.__p||[]).filter(x=>x[0]==="/api/tasks").pop();
 ok(sent&&sent[1].main===true&&!sent[1].new_chat,"your first message starts the one conversation (not a new chat each time)");
 ok(/^#\/chat\/7/.test(w.location.hash),"…and you're in it: "+w.location.hash);
 await w.eval("tasksFetch()");w.eval("paint()");await W(100);
 ok(d.querySelector("#navChatBadge")&&!d.querySelector("#navChatBadge").hidden,"the Chat badge: what needs your OK (it's in the conversation)");
 w.location.hash="#/tasks";await W(500);ok(w.location.hash==="#/tasks"&&!d.querySelector("#v-tasks").hidden,"a Tasks link opens the Tasks page");
 // Profile: who Yolkee is, About you, what it remembers, and the settings, in one place
 w.location.hash="#/memory";await W(900);ok(!d.querySelector("#v-yolkee").hidden,"an old Memory link opens Profile");
 const pf=d.querySelector("#v-yolkee");
 ok(pf.querySelector("#knowOpen")&&pf.querySelector("#soulTop")&&pf.querySelector("#memTop")&&pf.querySelector("#aboutYou")&&pf.querySelector("#pf-ai"),"Profile: the avatar (tap: name, colour, personality), Soul and Memory under it, About you, the settings");
 pf.querySelector("#memTop").click();await W(500);ok(/Prefers oat milk/.test([...d.querySelectorAll(".sheet")].pop()?.textContent||""),"…Memory opens from there");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
