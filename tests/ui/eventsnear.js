// Events near you: Calendar offers it in one tap (until you have it); it becomes a task that keeps going, every
// morning, checking Luma, Eventbrite and local calendars in your city, telling you only what's new.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];let jobs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/calendar",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/home")body={slot:"morning",items:[],people:[],weather:{place:"Boston, MA",now:55,unit:"F",sky_now:"clear"}};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/calendar")body={allowed:true,events:[]};
    else if(p==="/api/jobs"&&o?.method==="POST")body={job:{id:"j9"},chat_id:33};else if(p==="/api/jobs")body={jobs,working:[],watches:[],done:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const w=dom.window,d=w.document;w.eval('S.home=S.home||{};S.home.weather={place:"Boston, MA"};CAL.cache={};renderCal()');await W(800);
  const row=d.querySelector("#calEv");ok(row&&/Events Near Boston/.test(row.textContent)&&/New ones each morning/.test(row.textContent),"Calendar: Events Near Boston, in one tap");
  row.click();await W(300);const sh=[...d.querySelectorAll(".sheet")].pop();
  ok(/Boston/.test(sh.querySelector("#tkP").value)&&/lu\.ma\/boston/.test(sh.querySelector("#tkP").value)&&/new since you last told me/.test(sh.querySelector("#tkP").value),"…a task for your city: Luma, Eventbrite, local calendars, only what's new");
  sh.querySelector(".navbtn.r").click();await W(400);
  const j=posts.find(x=>x[0]==="/api/jobs");ok(j&&j[1].every==="daily"&&j[1].at==="08:00"&&j[1].title==="Events near me","every morning at 8");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
