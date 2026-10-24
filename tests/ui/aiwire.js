// Step 1 of AI-native: on Shopping, what you type below starts guided AI shopping; it shows Yolkee's picks and orders;
// a goal can get an AI plan with steps; Notes is its own tab.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},
 "/api/purchases":{prefs:{quiz_at:1},learned:{},suggest:{},packages:[],purchases:[{what:"Coffee beans",ts:now},{what:"Coffee beans",ts:now-9e5},{what:"Socks",ts:now}]},
 "/api/shopping":{searches:[{id:"s1",q:"Running shoes",created:now,status:"ready",results:[{title:"Pegasus 41",offers:[{store:"Nike",price:130}]}]},{id:"s2",q:"Desk lamp",created:now,status:"searching",doing:"Reading Google Shopping",results:[]}],
   orders:[{id:"o1",title:"Pegasus 41",store:"Nike",status:"shipped",events:[]}],profile:{},where:{}},
 "/api/goals":{goals:[{id:"g1",title:"Run a 10k",times:[],days:[0,1,2,3,4,5,6],score:40,streak:0,today:"",steps:[{text:"Run 3k twice this week",done:true},{text:"Run 5k on Saturday",done:false}]},
   {id:"g2",title:"Read more",times:[],days:[0,1,2,3,4,5,6],score:10,streak:0,today:"",steps:[]}],score:25,done:[]},
 "/api/news":{items:[],sources:[],suggested:[],prefs:{topics:[],quiz_at:0}},"/api/briefing":{topics:[],items:[]},"/api/feed":{items:[]},"/api/goals/g2/plan":{ok:true,prompt:"Make a plan for my goal \"Read more\""},"/api/notebook":{items:[]}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/shopping",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.method&&o.method!=="GET")posts.push([String(u),o.body]);const p=String(u).split("?")[0];
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 let v=d.querySelector("#v-shopping");
 ok(!v.querySelector(".ai-ask"),"Shopping: no ask box on the page (the field at the bottom does it)");
 ok(/Picks/.test(v.textContent)&&/pick ready/.test(v.textContent)&&/Looking…/.test(v.textContent)&&!/Reading Google Shopping/.test(v.textContent),"Picks: ready ones and the one still looking, in a few words");
 ok(/Orders/.test(v.textContent)&&/Pegasus 41/.test(v.querySelector("[data-ord]")?.textContent||""),"an order Yolkee placed shows under Orders");
 const fi=d.querySelector("#input");fi.value="a rain jacket";fi.dispatchEvent(new w.Event("input",{bubbles:true}));d.querySelector("#send").click();await W(300);
 ok(/Where would you like to shop for a rain jacket/.test(d.querySelector(".sheet")?.textContent||"")&&!posts.some(p=>p[0]==="/api/tasks"),"type what you need below → the guided AI shopping starts");
 [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(400);
 v.querySelector('[data-srch="s1"]').click();await W(300);
 ok(/Pegasus 41/.test([...d.querySelectorAll(".sheet")].pop()?.textContent||""),"tap ready picks → the 3 picks to buy from");
 [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(400);
 w.location.hash="#/goals";await W(900);v=d.querySelector("#v-goals");
 ok(/1\/2 steps/.test(v.querySelector('[data-goal="g1"]').textContent),"a goal with a plan shows its steps done");
 v.querySelector('[data-goal="g1"]').click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh.querySelectorAll("[data-gs]").length===2&&sh.querySelector('[data-gs="0"]').classList.contains("on"),"open it: the plan, with steps to tick");
 sh.querySelector('[data-gs="1"]').click();await W(200);
 ok(posts.some(p=>p[0]==="/api/goals/g1"&&/"step":1/.test(p[1])),"tick a step: saved");
 [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(400);
 v.querySelector('[data-goal="g2"]').click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
 ok(/Make a plan/.test(sh.textContent),"no plan yet: Make a plan");
 sh.querySelector("#gePlanGo").click();await W(900);
 ok(posts.some(p=>p[0]==="/api/goals/g2/plan")&&posts.some(p=>p[0]==="/api/tasks"&&/Read more/.test(p[1])),"→ Yolkee makes the plan in a chat");
 // no ask box on any page: the message field at the bottom does it, and Yolkee knows which page you asked from
 for(const t of ["inbox","calendar","notes","food","travel","goals","news"]){
   w.location.hash="#/"+t;await W(700);ok(!d.querySelector(`#v-${t} .ai-ask`),`${t}: no ask box`);}
 w.location.hash="#/calendar";await W(700);ok(d.querySelector("#input").placeholder==="Message Yolkee","Calendar: the field says Message Yolkee");
 w.location.hash="#/food";await W(700);posts.length=0;
 const fin=d.querySelector("#input");fin.value="a turkey sandwich for lunch";fin.dispatchEvent(new w.Event("input",{bubbles:true}));d.querySelector("#send").click();await W(700);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/turkey sandwich/.test(p[1])&&/log it as a meal/.test(p[1])&&/"label":"a turkey sandwich for lunch"/.test(p[1])),"Food: type what you ate below → Yolkee logs it (the chat shows just your words)");
 w.location.hash="#/notes";await W(700);
 ok(d.querySelector("#input").placeholder==="Search or ask Yolkee","Notes: the field says Search or ask Yolkee");
 ok(d.querySelector('.tabs [data-tab="notes"]'),"Notes is its own tab");
 w.location.hash="#/notes";await W(600);ok(d.querySelector('.tabs [data-tab="notes"]').classList.contains("active")&&!d.querySelector("#v-notes .cal-seg"),"…lit when open, no Calendar switch");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
