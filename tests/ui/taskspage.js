// The Tasks page: what needs you first, what's working now (a web task shows its live page), what keeps going (a
// tap on the switch pauses it, no question asked), what it's watching, what it finished today; ideas only when
// nothing keeps going yet, and none of them tied to one country's apps. New Task can pick the day of the week.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[];let empty=false;
const full={working:[{id:1,chat_id:5,title:"Book a table",status:"awaiting_approval",step:"",web:false},
    {id:2,chat_id:6,title:"Compare headphones",status:"running",step:"Open bestbuy.com",steps:3,since:now-240,web:true},
    {id:3,chat_id:7,title:"Sort my receipts",status:"running",step:"Reading 12 emails",since:now-90,web:false}],
  jobs:[{id:"j1",title:"Flight deals",prompt:"Watch flights to Tokyo",every:"hours",when:"Every 6 hours",on:true,next_at:now+7200,chat_id:9,fresh:true},
    {id:"j2",title:"Plan my week",prompt:"Plan my week",every:"weekly",day:"mon",at:"08:00",when:"Mons at 8 AM",on:false,next_at:now+86400,chat_id:10}],
  watches:[{id:"w1",label:"Sony WH-1000XM6",kind:"below",value:"300"}],
  done:[{id:4,chat_id:8,title:"Find a dentist",result:"Three dentists near you take your insurance.",at:now-600}],
  every:{hours:"Every 6 hours",daily:"Every day",weekly:"Every week"},days:["mon","tue","wed","thu","fri","sat","sun"]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/tasks",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST"||o?.method==="DELETE")posts.push([o.method,p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/jobs"&&o?.method==="POST")body={job:{id:"j3"},chat_id:11};
    else if(p==="/api/jobs")body=empty?{working:[],jobs:[],watches:[],done:[],every:full.every}:full;
    else if(p.startsWith("/api/jobs/"))body={job:{id:"j1"}};
    else if(p.startsWith("/api/browser/taskshot"))return {ok:false,status:404,headers:{get:()=>"application/json"},json:async()=>({}),blob:async()=>new w.Blob([])};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document,v=d.querySelector("#v-tasks");
  ok(w.location.hash==="#/tasks"&&!v.hidden&&d.querySelector("#v-chat").hidden,"Tasks opens the Tasks page (not Chat)");
  ok(v.querySelector(".section #tkNew")&&/Needs You/.test(v.querySelectorAll(".section")[1]?.textContent||"")&&/Book a table/.test(v.querySelector(".tk-ask")?.textContent||""),"New Task on top, then what needs you");
  ok(v.querySelector('.tk-live[href="#/chat/6"] [data-tkshot="2"]')&&/4 min/.test(v.querySelector(".tk-live .tk-time")?.textContent||""),"a web task shows its live page, and for how long");
  ok(v.querySelector(".tk-spin")&&/Reading 12 emails/.test(v.textContent),"…another shows the step it's on");
  const j1=v.querySelector('[data-job="j1"]'),j2=v.querySelector('[data-job="j2"]');
  ok(/Every 6 hours · next in 2 h/.test(j1.textContent)&&j1.querySelector(".tk-new"),"what keeps going: how often, when next, a dot when there's something new");
  ok(j2.classList.contains("off")&&/Paused/.test(j2.textContent),"a paused one says so");
  const sw=j1.querySelector("[data-jsw] input");sw.checked=false;sw.dispatchEvent(new w.Event("change"));await W(200);
  ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="pause")&&!d.querySelector(".asheet"),"the switch pauses it, no question asked");
  ok(/Under \$300/.test(v.textContent)&&v.querySelector('[data-wstop="w1"]'),"what it's watching, with Stop");
  ok(/Done Today/.test(v.textContent)&&/take your insurance/.test(v.textContent),"what it finished today, with what it found");
  ok(!v.querySelector(".tk-idea"),"no ideas while something keeps going");
  j2.querySelector(".txt").click();await W(200);const menu=d.querySelector(".asheet");
  ok(menu&&/Change/.test(menu.textContent)&&/Stop for Good/.test(menu.textContent),"tap a task: Open, Run Now, Change, Stop for Good");
  [...menu.querySelectorAll("button")].find(b=>b.textContent==="Change").click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
  ok(!sh.querySelector("#tkDayW").hidden&&sh.querySelector('[data-day="mon"]').classList.contains("on"),"Change shows the day it runs");
  sh.querySelector('[data-day="fri"]').click();sh.querySelector(".navbtn.r").click();await W(300);
  ok(posts.some(x=>x[1]==="/api/jobs/j2"&&x[2].op==="edit"&&x[2].day==="fri"&&x[2].every==="weekly"),"…and saves it in place (same chat)");
  empty=true;w.loadTasks();await W(400);
  const ideas=[...v.querySelectorAll(".tk-idea")];
  ok(ideas.length>=6&&!/Xiaohongshu|WeChat|RedNote/i.test(v.textContent),"with nothing yet: ideas anyone can use");
  ok(!/Needs You|Working Now|Done Today/.test(v.textContent),"empty sections aren't drawn");
  ideas.find(b=>/Plan my week/.test(b.textContent)).click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh.querySelector('[data-ev="weekly"]').classList.contains("on")&&sh.querySelector('[data-day="mon"]').classList.contains("on"),"an idea fills in how often and which day");
  sh.querySelector(".navbtn.r").click();await W(400);
  ok(posts.some(x=>x[1]==="/api/jobs"&&x[2].every==="weekly"&&x[2].day==="mon"&&/plan for the week/.test(x[2].prompt))&&/#\/chat\/11/.test(w.location.hash),"Start: it begins, and you're in its chat");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
