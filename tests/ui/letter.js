// Home in the morning: one row for the letter (its one line, the show to play); tap it to read the whole letter.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/shortcuts":{home:null,custom:[]},
 "/api/home":{slot:"morning",line:"Easy start today.",items:[],people:[],report:{id:"2026-10-26-morning",kind:new Date().getHours()<14?"morning":"evening",summary:"Slept 6h 10m.",made:Date.now()/1000,
   letter:"Good morning, Sam. You slept 6h 10m, a bit under your usual, so take it gently.\n\nToday you have lunch at noon.\n\n- Rates held, so your loan stays put.\n- A new AI model is out.\n- Snow up north.\n\nYour morning show is ready.",
   show:{date:"2026-10-26",title:"Rates hold",min:9,url:"/api/podcast/audio?date=2026-10-26"},
   parts:{hello:"Hope you slept well.",sleep:"A little short.",day:"One meeting.",news:["Matters to you."],wish:"Have a good day."},
   sleep:{numbers:{sleep:6.2,readiness:78},your_usual:{sleep:6.5}},events:[{time:"12 PM",title:"Lab meeting",where:"Room 4"}],news:[{title:"Rates held"}],bills:[{what:"Prime Visa",due:"2099-01-01",minimum:35}]}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/home",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST"){posts.push([p,o.body]);const b=JSON.parse(o.body||"{}");return J(p==="/api/shortcuts"?b:p==="/api/tabs"?{order:b.order}:{ok:true});}return J(R[p]||{});};
  const J=x=>({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(x))});
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
  const c=d.querySelector("#homeLetter .lt");
  ok(c&&/Your (morning|evening) letter/.test(c.textContent)&&/Slept 6h 10m/.test(c.textContent)&&!c.querySelector("p,li"),"Home: one row, the letter's one line, not the letter itself");
  let played=0;w.HTMLMediaElement.prototype.play=function(){played++;return Promise.resolve();};c.querySelector("#ltShow").click();await W(100);ok(played===1,"the morning show plays from the row");
  c.querySelector("#ltOpen").click();await W(300);const sh=[...d.querySelectorAll(".sheet")].pop();
  const eve=new Date().getHours()>=14;   // the fixture's letter is an evening one after 2 PM: its own page, no show
  ok(sh&&(eve?sh.querySelector(".mp.eve")&&/Good evening/.test(sh.textContent)
    :(sh.querySelector(".mp")?/Good morning/.test(sh.textContent)&&/Rates held/.test(sh.textContent):/You slept 6h 10m/.test(sh.textContent))&&/morning show/i.test(sh.textContent)),
    "tap: the whole letter, designed (the morning one with its show, the evening one at dusk)");
  if(!eve&&d.querySelector(".sheet .mp")){d.querySelector('.sheet .mp-card[data-mpgo="#/health"]').click();   // the evening page's taps: eveletter.jsawait W(700);
    ok(w.location.hash==="#/health","tap Last night: Health");
    w.location.hash="#/home";await W(800);d.querySelector("#ltOpen").click();await W(400);d.querySelector('.sheet .mp-chip[data-mpgo="#/money"]').click();await W(700);
    ok(w.location.hash==="#/money","tap a bill: Finance");
    w.location.hash="#/home";await W(800);d.querySelector("#ltOpen").click();await W(400);d.querySelector('.sheet .mp-card[data-mpgo="#/calendar"]').click();await W(700);
    ok(w.location.hash==="#/calendar","tap Today: Calendar");}
  console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
