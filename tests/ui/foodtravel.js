// Food: today in one card (calories, macros, what you ate) with one thing Yolkee noticed, Plan My Week.
// Travel: the next trip up top with one-tap help; a packing list Yolkee writes.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,iso=d=>new Date(Date.now()+d*864e5).toISOString().slice(0,10);
const trip={id:"t1",title:"Tokyo",place:"Tokyo",start:iso(12),end:iso(18),items:[{kind:"flight",title:"UA 837 SFO → NRT",when:iso(12)+"T11:00"}],packing:[],notes:""};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/food":{prefs:{quiz_at:1},meals:{today:[{id:1,kind:"Breakfast",text:"Oatmeal with berries",kcal:320,at:now-3e4}],totals:{kcal:320,protein:9,carbs:55,fat:6},daily:[]}},
 "/api/health/meals/plan":{ok:true,chat:42},
 "/api/travel":{upcoming:[trip],past:[],life:{prefs:{quiz_at:1},learned:{},suggest:{},bookings:[]}},
 "/api/travel/t1/packai":{upcoming:[{...trip,packing:[{text:"Passport",done:false},{text:"Universal adapter (Type A)",done:false}]}],past:[]}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/food",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;let v=d.querySelector("#v-food");
 ok(/320/.test(v.querySelector(".nt-top").textContent)&&/9 g/.test(v.querySelector(".nt-mac").textContent),"Food: today's calories and macros");
 ok(/Oatmeal with berries/.test(v.querySelector(".nt-meals").textContent),"…and what you ate");
 const acts=v.querySelector(".nb-acts"),card=v.querySelector(".nt-card");
 ok(acts&&acts.querySelector("#fdLog")&&acts.querySelector("#fdPlan")&&(acts.compareDocumentPosition(card)&4),"Log a Meal and Plan Meals sit right above the kcal card");
 ok(/Low protein \(9 g\)/.test(v.querySelector(".nt-say").textContent)&&v.querySelector("#ntAsk"),"one thing Yolkee noticed, with a one-tap follow-up");
 v.querySelector("#ntAsk").click();await W(700);ok(posts.some(p=>p[0]==="/api/tasks"&&/high-protein/.test(p[1])),"→ ideas in a chat");
 w.location.hash="#/food";await W(800);v=d.querySelector("#v-food");
 v.querySelector("#fdPlan").click();await W(400);ok(posts.some(p=>p[0]==="/api/health/meals/plan")&&w.location.hash==="#/chat/42","Plan My Week → Yolkee plans it in a chat");
 w.location.hash="#/travel";await W(900);v=d.querySelector("#v-travel");
 const nx=v.querySelector(".tr-next");ok(nx&&/In 1[123] days/.test(nx.textContent)&&/Tokyo/.test(nx.textContent)&&/1 flight/.test(nx.textContent),"Travel: the next trip up top");
 posts.length=0;nx.querySelector('[data-tx="weather"]').click();await W(700);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/weather be like in Tokyo/.test(p[1])),"Weather → asked about this trip");
 w.location.hash="#/travel";await W(800);v=d.querySelector("#v-travel");
 v.querySelector('[data-tx="pack"]').click();await W(500);
 ok(posts.some(p=>p[0]==="/api/travel/t1/packai"),"Pack for me → Yolkee writes the list");
 const sh=[...d.querySelectorAll(".sheet")].pop();ok(sh&&/Universal adapter/.test(sh.textContent)&&/Add what I'm missing/.test(sh.textContent),"…and the trip opens on it");
 // Travel: no box up top; the message field at the bottom asks Yolkee, who knows it's about travel
 w.location.hash="#/travel";await W(800);posts.length=0;v=d.querySelector("#v-travel");
 ok(!v.querySelector(".ai-ask"),"Travel: no ask box on the page");
 const i2=d.querySelector("#input");i2.value="weekend trip";i2.dispatchEvent(new w.Event("input",{bubbles:true}));await W(200);
 d.querySelector("#send").click();await W(700);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/weekend trip/.test(p[1])&&/travel preferences/.test(p[1])),"type it below and send → straight to Yolkee, about travel");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
