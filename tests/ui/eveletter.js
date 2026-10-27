// The evening letter is a designed page like the morning one: good evening and a warm line, how today went, what
// was spent, winding down (steps, when to be in bed), tomorrow with Join, and a good night; each part opens its page.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const d0=new Date(),day=`${d0.getFullYear()}-${String(d0.getMonth()+1).padStart(2,"0")}-${String(d0.getDate()).padStart(2,"0")}`;
const rep={id:day+"-evening",kind:"evening",date:day,made:Date.now()/1000-600,summary:"A full day, done.",letter:"x",spent:46.3,spent_on:[{what:"Juniper Café",amount:18.4}],
  done:[{time:"10 AM",title:"Design review",where:"Zoom"}],did:["Emailed Sam Rivera: Dinner Friday at 7?"],body:{steps:8240,usual_steps:9438,bed:"11:15 PM",wake:"7 AM"},
  events:[{time:"9 AM",title:"Team standup",where:"Zoom",join:"https://example.zoom.us/j/1"}],weather:"Tomorrow: sunny",
  parts:{hello:"You carried a lot today.",day:"Two meetings and a good lunch.",rest:"An early night will feel good.",tomorrow:"Standup at 9 is first.",wish:"Sleep well, Alex."}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/home",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];let body={};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[],you:"Alex"};
    else if(p==="/api/home")body={slot:"evening",line:"",items:[],people:[],report:rep};else if(p==="/api/chats")body={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const w=dom.window,d=w.document;w.eval("letterSheet(homeNow().report||"+JSON.stringify(rep)+")");await W(500);
  const sh=[...d.querySelectorAll(".sheet")].pop(),pg=sh?.querySelector(".mp.eve");
  ok(pg&&sh.classList.contains("eve")&&/Good evening/.test(pg.textContent)&&/carried a lot/.test(pg.textContent),"a designed evening page: good evening, and a warm line");
  ok(/Design review/.test(pg.textContent)&&/Emailed Sam Rivera/.test(pg.textContent),"how today went: meetings and what Yolkee did");
  ok(/\$46/.test(pg.textContent)&&/Juniper Café/.test(pg.textContent),"what was spent");
  ok(/8,240/.test(pg.textContent)&&/11:15 PM/.test(pg.textContent),"winding down: steps and when to be in bed");
  ok(pg.querySelector('.join-pill[href="https://example.zoom.us/j/1"]')&&/Standup at 9/.test(pg.textContent),"tomorrow, with Join");
  ok(/Sleep well, Alex\./.test(pg.querySelector(".mp-end").textContent),"and a good night");
  ok([...pg.querySelectorAll("[data-mpgo]")].map(x=>x.dataset.mpgo).join()==="#/calendar,#/money,#/health,#/calendar","each part opens its page");
  pg.querySelector('[data-mpgo="#/health"]').click();await W(500);ok(w.location.hash==="#/health","tap Winding down: Health");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
