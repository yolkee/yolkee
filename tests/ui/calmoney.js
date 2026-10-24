// Calendar: what Yolkee found for your calendar (events in mail, tidy-ups) right on the page, approve there; what Yolkee did by itself, with Undo (no Tidy button).
// Finance: one line on how the month is going, from the numbers, with "Why so much?".
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,iso=d=>new Date(Date.now()+d*864e5).toISOString().slice(0,10);
let AP=[{id:7,kind:"add_event",hash:"h7",task_id:3,payload:{title:"Dentist",start:iso(3)+"T10:00",location:"Main St",subject:"Your appointment"}}];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/calendar":{events:[],calendars:[]},"/api/calendar/done":{items:[{i:0,kind:"removed",title:"Team sync",start:iso(2)+"T09:00",at:now-600},{i:1,kind:"added",title:"Flight to SFO",start:iso(5)+"T08:00",at:now-300}]},"/api/calendar/undo":{ok:true,message:"Undone: Team sync."},
 "/api/money":{ready:true,flags:[],upcoming:[],totals:{cash:100,owed:20,invest:0},accounts:[],holdings:[],banks:[{item:"b",institution:"Bank",status:"ok",synced:now}],env:"sandbox",
   month_total:1840.5,month_spend:[{category:"Food and Drink",total:640},{category:"Travel",total:300}],recent:[]}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/calendar",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET"){posts.push([p,o.body]);if(/approvals\/7/.test(p))AP=[];}
    const body=p==="/api/approvals"?{approvals:AP}:R[p]||{ok:true};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;let v=d.querySelector("#v-calendar");
 ok(/From Yolkee/.test(v.textContent)&&/Dentist/.test(v.querySelector("#calSug").textContent),"Calendar: an event Yolkee found in your mail, right on the page");
 v.querySelector('#calSug [data-act="approve"]').click();await W(700);
 ok(posts.some(p=>/\/api\/approvals\/7/.test(p[0])),"Add → approved there");
 ok(!/Dentist/.test(v.querySelector("#calSug").textContent),"…and it leaves the list");
 ok(!v.querySelector("#calTidy")&&!/Tidy My Calendar/.test(v.textContent),"no Tidy button: Yolkee keeps the calendar by itself");
 ok(/Done for You/.test(v.textContent)&&!/Removed a duplicate of Team sync/.test(v.textContent),"what it did: folded into one Done for You row");
 ok(v.querySelector("#calBox").compareDocumentPosition(v.querySelector("#calDone"))&4,"Done for You sits at the bottom, below your calendar");
 v.querySelector("#calDone").click();await W(600);
 ok(/Removed a duplicate of Team sync/.test(v.textContent)&&/Added Flight to SFO/.test(v.textContent),"tap it: what it did, each with Undo");
 v.querySelector('[data-cundo="0"]').click();await W(600);
 ok(posts.some(p=>p[0]==="/api/calendar/undo"&&/"i":0/.test(p[1])),"one tap undoes it");
 w.location.hash="#/money";await W(1200);v=d.querySelector("#v-money");
 ok(/\$1,840\.50 this month · mostly Food and Drink/.test(v.querySelector(".pg-note")?.textContent||"")&&!v.querySelector(".ai-ask"),"Finance: how the month is going, in one line (no box)");
 ok(v.querySelector(".large > .pg-note")&&/^Finance/.test(v.querySelector(".large").textContent),"…written on the green title, under Finance, so it never covers the page");
 posts.length=0;v.querySelector(".pg-note [data-pgn]").click();await W(700);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/Why did I spend \$640/.test(p[1])),"Why? → explained in a chat");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
