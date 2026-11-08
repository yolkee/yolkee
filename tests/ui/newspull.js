// News: pull down for fresh stories (at once when some are already found, else with a progress bar); opening News never waits on RSS feeds.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[],gets=[];
const BR={topics:[{name:"AI",weight:1}],suggested:[],date:new Date().toISOString().slice(0,10),times:["07:00"],archive:[],running:false,elapsed:0,took:90,
  items:[{id:"br-n1",topic:"AI",title:"Today's story",summary:"s",url:"https://x.org/1",source:"X"}]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/news":{prefs:{quiz_at:1,topics:["AI"]}},"/api/briefing":BR};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/news",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET"){posts.push([p,o.body||""]);if(p==="/api/briefing/refresh"&&!R[p])Object.assign(BR,{running:true,elapsed:30});}else gets.push(String(u));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const d=dom.window.document,w=dom.window,v=d.querySelector("#v-news");
 ok(gets.some(u=>u==="/api/news?only=prefs")&&!gets.some(u=>u==="/api/news"),"opening News asks only for your picks (no waiting on every feed)");
 ok(posts.some(p=>p[0]==="/api/briefing/open"),"opening News asks for the newest stories already found");
 ok(/Today's story/.test(v.textContent)&&v.querySelector(".nw-mine")&&!v.querySelector("#brBar"),"stories and your topics show; no bar when nothing is running");
 const touch=(type,y)=>{const e=new w.Event(type);e.touches=y==null?[]:[{clientY:y}];w.dispatchEvent(e);};
 touch("touchstart",10);touch("touchmove",140);ok(/Release to refresh/.test(v.textContent),"pull down: Release to refresh");
 touch("touchend");await W(600);
 ok(posts.some(p=>p[0]==="/api/briefing/refresh"),"let go: it looks for new stories");
 const bar=v.querySelector("#brBar");ok(bar&&/Finding new stories… about 1 min left/.test(v.textContent),"a progress bar, with about how long is left");
 const w1=parseFloat(bar.firstChild.style.width);ok(w1>30&&w1<45,"…a third of the way (30s of 90s): "+w1);
 await W(2200);const w2=parseFloat(v.querySelector("#brBar").firstChild.style.width);ok(w2>w1,"…and it moves: "+w2);
 Object.assign(BR,{running:false,items:[{id:"br-n2",topic:"AI",title:"Fresh story",summary:"s",url:"https://x.org/2",source:"X"}]});
 await W(4500);ok(/Fresh story/.test(v.textContent)&&!v.querySelector("#brBar"),"done: the new stories replace the bar");
 R["/api/briefing/refresh"]={ok:true,running:false};BR.items=[{id:"br-n3",topic:"AI",title:"Waiting story",summary:"s",url:"https://x.org/3",source:"X"}];
 const pull=()=>{touch("touchstart",10);touch("touchmove",140);touch("touchend");};
 pull();await W(600);ok(/Waiting story/.test(v.textContent)&&!v.querySelector("#brBar"),"stories already found show at once, no bar");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
