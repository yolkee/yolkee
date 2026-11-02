// Routines: one list, each row a sentence ("Every weekday 8 AM · Events near me") with its next run, its last result
// (✓ or ⚠) and a switch (a tap pauses it, no question asked). The morning letter is the first row and opens its own
// settings. A failed run is flagged, a paused row is grey. Tapping a row opens its own chat; its details (⋯ there): Run
// Now, Notify and Can act (a tap saves), Memory (forget one, keep a waiting one), history, Edit, Delete. Starters only while you have none of your own; New Routine is the form.
// One-off requests and their progress stay in Chat, never copied here.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[];let empty=false;
const full={working:[{id:1,chat_id:5,title:"Book a table",status:"awaiting_approval",step:"",web:false}],
  letter:{on:true,at:"07:30",last:"Rain at 4 PM, two meetings, Sam's birthday",last_date:"2026-11-01"},
  jobs:[{id:"j1",title:"Events near me",prompt:"Find events near me",every:"weekdays",at:"08:00",when:"Every weekday at 8 AM",on:true,next_at:now+7200,chat_id:9,fresh:true,
      notify:"important",act:"ask",ok:true,last:"Found 3 new events this week",
      memory:[{id:"m1",at:now-900,text:"Only free events"},{id:"m2",at:now-60,text:"Add events from this email",check:true}],hist:[{at:now-86400*2,ok:true,line:"Nothing new"},{at:now-86400,ok:true,line:"Found 3 new events this week"}]},
    {id:"j2",title:"Plan my week",prompt:"Plan my week",every:"weekly",day:"mon",at:"08:00",when:"Mons at 8 AM",on:false,next_at:now+86400,chat_id:10,notify:"important",act:"ask",ok:true,last:"",hist:[]},
    {id:"j3",title:"Price watch",prompt:"Check the price",every:"daily",at:"09:00",when:"Every day at 9 AM",on:true,next_at:now+3600,chat_id:9,notify:"never",act:"do",ok:false,last:"The page didn't load",
      hist:[{at:now-3600,ok:false,line:"The page didn't load"}]}],
  watches:[{id:"w1",label:"Sony WH-1000XM6",kind:"below",value:"300"}],
  every:{hours:"Every 6 hours",daily:"Every day",weekly:"Every week"},days:["mon","tue","wed","thu","fri","sat","sun"]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/tasks",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST"||o?.method==="DELETE")posts.push([o.method,p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/jobs"&&o?.method==="POST")body={job:{id:"j4"},chat_id:11};
    else if(p==="/api/jobs")body=empty?{working:[],jobs:[],watches:[],letter:full.letter,every:full.every}:full;
    else if(p.startsWith("/api/jobs/"))body={job:{id:"j1",chat_id:21}};
    else if(p==="/api/daily")body={brief_morning:"07:30",brief_evening:"21:00",speak_up:"normal"};else if(p==="/api/reports")body={reports:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const words=s=>s.trim().split(/\s+/).filter(x=>/[A-Za-z0-9]/.test(x)).length;   // ·, ✓ and ⚠ aren't words
(async()=>{await W(2500);const w=dom.window,d=w.document,v=d.querySelector("#v-tasks");const top=()=>[...d.querySelectorAll(".sheet")].pop();
  const closeAll=async()=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(60);}};
  ok(w.location.hash==="#/tasks"&&!v.hidden&&/Routines/.test(v.querySelector(".large").textContent),"Routines opens (not Chat)");
  ok(!/Book a table/.test(v.textContent),"nothing from Chat is copied here");
  const rows=[...v.querySelectorAll(".rt-row")];
  ok(rows[0]?.dataset.letter&&/Every day 7:30 AM · Morning letter/.test(rows[0].querySelector("b").textContent),"the morning letter is the first routine: "+rows[0]?.querySelector("b").textContent);
  const j1=v.querySelector('[data-job="j1"]'),j2=v.querySelector('[data-job="j2"]'),j3=v.querySelector('[data-job="j3"]');
  ok(j1.querySelector("b").textContent==="Every weekday 8 AM · Events near me","a row reads as a sentence");
  ok(/Next .*· ✓ Found 3 new events/.test(j1.querySelector("small").textContent)&&j1.querySelector(".tk-new"),"next run and the last result, one line: "+j1.querySelector("small").textContent);
  ok(rows.every(r=>words(r.querySelector("small").textContent)<=9),"each row's fact fits in nine words");
  ok(j2.classList.contains("off")&&/Paused/.test(j2.textContent),"a paused one is grey and says so");
  ok(j3.classList.contains("rt-fail")&&/⚠/.test(j3.textContent),"a failed last run is flagged");
  ok(/Under \$300 · Sony/.test(v.textContent)&&v.querySelector('[data-wstop="w1"]'),"pages it watches, with Stop");
  ok(!v.querySelector(".tk-idea"),"no starters while you have routines of your own");
  const sw=j1.querySelector("[data-jsw] input");sw.checked=false;sw.dispatchEvent(new w.Event("change"));await W(200);
  ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="pause")&&!d.querySelector(".asheet"),"the switch pauses it, no question asked");
  const ls=rows[0].querySelector("[data-jsw] input");ls.checked=false;ls.dispatchEvent(new w.Event("change"));await W(200);
  ok(posts.some(x=>x[1]==="/api/jobs/letter"&&x[2].op==="pause"),"…the morning letter's too");
  v.querySelector("[data-letter] .txt").click();await W(400);
  ok(/Morning Letter/.test(top()?.querySelector(".sheet-nav b")?.textContent||""),"the morning letter keeps its own settings");await closeAll();
  w.taskMenu(w.eval("TSK").jobs.find(x=>x.id==="j1"));await W(300);let sh=top();
  ok(/Every weekday 8 AM/.test(sh.querySelector(".rt-hero b").textContent)&&sh.querySelector("#rtRun"),"details: when it runs, Run Now");
  ok(sh.querySelector('[data-rn="important"]').classList.contains("on")&&sh.querySelector('[data-ra="ask"]').classList.contains("on"),"Notify and Can act as they are");
  const hs=[...sh.querySelectorAll(".rt-h")];ok(hs.length===2&&/✓/.test(hs[0].textContent)&&/Found 3/.test(hs[0].textContent),"run history, newest first");
  const ms=[...sh.querySelectorAll(".rt-m")];
  ok(ms.length===2&&/this email/.test(ms[0].textContent)&&ms[0].classList.contains("rt-wait")&&ms[0].querySelector("[data-mkeep]")&&!ms[1].querySelector("[data-mkeep]"),"Memory: newest first, one waiting for Keep");
  ms[0].querySelector("[data-mkeep]").click();await W(150);
  ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="keep"&&x[2].mid==="m2")&&!ms[0].classList.contains("rt-wait"),"Keep takes a waiting lesson in");
  ms[1].querySelector("[data-mdel]").click();await W(150);
  ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="forget"&&x[2].mid==="m1")&&!ms[1].isConnected,"× forgets one");
  sh.querySelector('[data-rn="always"]').click();await W(150);
  ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="set"&&x[2].notify==="always")&&sh.querySelector('[data-rn="always"]').classList.contains("on"),"a tap on Notify saves it");
  sh.querySelector('[data-ra="do"]').click();await W(150);
  ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="set"&&x[2].act==="do"),"…and Can act");
  sh.querySelector("#rtRun").click();await W(200);ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="run"),"Run Now runs it");await closeAll();
  w.taskMenu(w.eval("TSK").jobs.find(x=>x.id==="j3"));await W(300);sh=top();
  ok(sh.querySelector(".rt-h.rt-fail")&&/⚠/.test(sh.querySelector(".rt-h.rt-fail").textContent),"a failed run shows ⚠ in history");
  sh.querySelector("#rtDel").click();await W(200);const menu=d.querySelector(".asheet");
  ok(menu&&/Delete/.test(menu.textContent),"Delete asks once (it can't come back)");
  [...menu.querySelectorAll("button")].find(b=>b.textContent==="Delete").click();await W(200);
  ok(posts.some(x=>x[0]==="DELETE"&&x[1]==="/api/jobs/j3"),"…then it's gone");await closeAll();
  w.taskMenu(w.eval("TSK").jobs.find(x=>x.id==="j2"));await W(300);top().querySelector(".navbtn.r").click();await W(500);sh=top();
  ok(/Edit Routine/.test(sh.querySelector(".sheet-nav b").textContent)&&!sh.querySelector("#tkDayW").hidden&&sh.querySelector('[data-day="mon"]').classList.contains("on"),"Edit shows the day it runs");
  sh.querySelector('[data-day="fri"]').click();sh.querySelector(".navbtn.r").click();await W(300);
  ok(posts.some(x=>x[1]==="/api/jobs/j2"&&x[2].op==="edit"&&x[2].day==="fri"&&x[2].every==="weekly"),"…and saves it in place");await closeAll();
  w.loadTasks();await W(400);v.querySelector('[data-job="j1"] .txt').click();await W(400);
  ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="chat")&&w.location.hash==="#/chat/21","tapping a routine opens its own chat");
  await W(600);const ce=d.querySelector("#msgs .ce-rt");
  ok(ce&&/How should “Events near me” get better\?/.test(ce.textContent)&&d.querySelector("#msgs .tk-head")&&!/^Hi/.test(d.querySelector("#msgs h1")?.textContent||""),"…which asks how that routine should get better, not a general hello");
  ok(d.querySelector("#input").placeholder==="Tell it what to do better","…and the field says so");
  w.location.hash="#/tasks";await W(500);
  empty=true;w.loadTasks();await W(400);
  ok(!v.querySelector(".tk-idea")&&/New Routine/.test(v.textContent),"no ready-made examples: you make your own");
  v.querySelector("#tkNew").click();await W(400);
  ok(w.location.hash==="#/chat/new"&&/What would you like me to do for you, again and again\?/.test(d.querySelector("#msgs .ce-app")?.textContent||""),"New Routine: a chat where Yolkee asks what you'd like done");
  w.location.hash="#/tasks";await W(500);
  w.eval('taskNew({t:"Weekly review",p:"Review my week",every:"weekly",day:"fri",at:"16:00",act:"do"})');await W(300);sh=top();
  ok(sh.querySelector('[data-ev="weekly"]').classList.contains("on")&&sh.querySelector('[data-day="fri"]').classList.contains("on")&&sh.querySelector('[data-ac="do"]').classList.contains("on"),"the form (Edit) fills in when, which day and Can act");
  sh.querySelector('[data-ev="meeting"]').click();await W(50);
  ok(!sh.querySelector("#tkBfW").hidden&&sh.querySelector("#tkAtW").hidden,"before each meeting: minutes, no time");
  sh.querySelector('[data-bf="15"]').click();sh.querySelector('[data-nt="never"]').click();sh.querySelector(".navbtn.r").click();await W(400);
  const np=posts.find(x=>x[0]==="POST"&&x[1]==="/api/jobs");
  ok(np&&np[2].every==="meeting"&&np[2].before===15&&np[2].notify==="never"&&np[2].act==="do"&&np[2].now===false,"Create saves it with its settings");
  ok(w.location.hash==="#/tasks","…and you stay in Routines");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
