// A photo you choose (not one you just took): Yolkee asks which meal and which day, guessed from when it was taken,
// so last night's dinner never shows up as today's second breakfast. A photo you take now just logs.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const sent=[];const y=new Date();y.setDate(y.getDate()-1);y.setHours(19,40,0,0);let fileTime=y.getTime();
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/food",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(p==="/api/health/meals"&&o&&o.method==="POST")sent.push(o.headers);
    const body=p==="/api/health/meals"&&o&&o.method==="POST"?{meal:{},task:9,chat:3}:R[p]||{ok:true};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.HTMLInputElement.prototype.click=function(){if(this.type!=="file")return;Object.defineProperty(this,"files",{value:[new w.File(["x"],"p.jpg",{type:"image/jpeg",lastModified:fileTime})]});setTimeout(()=>this.onchange&&this.onchange(),10);};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2400);const d=dom.window.document,w=dom.window;w.shrinkPhoto=async f=>f;
 w.quickMealPick(false);await W(400);let sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh&&/Which Meal/.test(sh.textContent),"a photo you chose: Which Meal?");
 ok(sh.querySelector('[data-mk="Dinner"].on')&&sh.querySelector('[data-md="1"].on'),"guessed from when it was taken: Dinner · Yesterday");
 ok(!sent.length,"nothing logged until you say");
 sh.querySelector(".navbtn.r").click();await W(500);
 const h=sent[0]||{};const want=`${y.getFullYear()}-${String(y.getMonth()+1).padStart(2,"0")}-${String(y.getDate()).padStart(2,"0")}T19:40`;
 ok(h["X-Kind"]==="Dinner"&&h["X-When"]===want,"logged as yesterday's dinner ("+h["X-When"]+")");
 // you change it: lunch, today
 fileTime=Date.now()-3*3600e3;w.quickMealPick(false);await W(400);sh=[...d.querySelectorAll(".sheet")].pop();
 sh.querySelector('[data-mk="Lunch"]').click();sh.querySelector('[data-md="0"]').click();sh.querySelector(".navbtn.r").click();await W(500);
 ok(sent[1]&&sent[1]["X-Kind"]==="Lunch"&&sent[1]["X-When"].slice(0,10)===new Date(Date.now()-new Date().getTimezoneOffset()*6e4).toISOString().slice(0,10),"tap Lunch · Today: logged that way");
 // Cancel: nothing logged
 w.quickMealPick(false);await W(400);[...d.querySelectorAll(".sheet")].pop().querySelector(".navbtn.l").click();await W(300);
 ok(sent.length===2,"Cancel: nothing logged");
 // a photo you just took: no question
 fileTime=Date.now();w.quickMealPick(true);await W(500);
 ok(sent.length===3&&!sent[2]["X-When"],"a photo you take now: logs right away");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
