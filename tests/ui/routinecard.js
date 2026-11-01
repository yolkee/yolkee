// Routines in the one Chat: asked by talking ("every Friday, check…"), Yolkee answers with a confirm card (When,
// What, Notify, Can act) and nothing runs until you tap Create. A routine's run comes back into the same Chat as a
// small card labelled "Routine · <name>" you can reply to; a run with nothing new stays out of the way; the one Chat
// never turns into a routine's own page.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const card={type:"routine",title:"Weekly review",prompt:"Look back at my week and draft what's next. Don't send it.",every:"weekly",at:"16:00",day:"fri",notify:"important",act:"ask",when:"Fris at 4 PM"};
const base={steps:[],approvals:[],files:[],attachments:[]};
const msgs=[{...base,id:1,prompt:"Every Friday afternoon, review my week",status:"done",source:"web",created_at:now-600,
    result:"I'll look back at your week every Friday at 4 PM.\n```cards\n"+JSON.stringify([card])+"\n```"},
  {...base,id:2,prompt:"(routine)",label:"Price watch",source:"job",status:"done",result:"Nothing new.",created_at:now-300},
  {...base,id:3,prompt:"(routine)",label:"Events near me",source:"job",status:"done",result:"Three new events this week: a design meetup on Thursday is the best fit.",created_at:now-120}];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const url=new URL(String(u),"http://127.0.0.1:8787");const p=url.pathname;let body={};
    if(o?.method==="POST")posts.push([p,JSON.parse(o.body||"{}")]);
    if(p==="/api/ping")body={ok:true,authed:true};
    else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[{id:5,title:"",updated_at:now}],main:5};
    else if(p==="/api/chats/5")body={chat:{id:5,title:""},messages:msgs};
    else if(p==="/api/jobs"&&o?.method==="POST")body={job:{id:"j7",title:card.title,prompt:card.prompt},chat_id:5};
    else if(p==="/api/jobs")body={jobs:[{id:"j1",title:"Events near me",prompt:"x",every:"daily",when:"Every day at 8 AM",on:true,chat_id:5}],working:[],watches:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;w.eval("S.mainChat=5");w.renderChat();await W(300);
  const m=d.querySelector("#msgs"),c=m.querySelector(".rt-card");
  ok(c&&/New Routine/.test(c.textContent)&&/Weekly review/.test(c.textContent),"Yolkee answers with a routine to confirm");
  ok(/When\s*Fridays 4 PM/.test(c.textContent)&&/What\s*Look back at my week/.test(c.textContent),"When and What, as a sentence");
  ok(c.querySelector('[data-rcn="important"].on')&&c.querySelector('[data-rca="ask"].on'),"Notify: If Important, Can act: Ask First, as offered");
  ok(/Always/.test(c.textContent)&&/Never/.test(c.textContent)&&/Just Do It/.test(c.textContent),"…each one a tap to change");
  ok(!posts.some(x=>x[0]==="/api/jobs"),"nothing is set up before Create");
  c.querySelector('[data-rcn="always"]').click();c.querySelector('[data-rca="do"]').click();await W(50);
  ok(c.querySelector('[data-rcn="always"]').classList.contains("on")&&!c.querySelector('[data-rcn="important"]').classList.contains("on"),"picking one moves the mark");
  c.querySelector("[data-rtgo]").click();await W(200);
  const p=posts.find(x=>x[0]==="/api/jobs");
  ok(p&&p[1].title==="Weekly review"&&p[1].every==="weekly"&&p[1].day==="fri"&&p[1].notify==="always"&&p[1].act==="do"&&p[1].now===false,"Create saves it with what you picked");
  ok(c.classList.contains("made")&&/Created/.test(c.textContent)&&!c.querySelector("[data-rtgo]"),"…and the card says Created");
  w.renderChat();await W(200);
  ok(/Created/.test(m.querySelector(".rt-card").textContent),"still Created after the chat redraws");
  const runs=[...m.querySelectorAll(".rt-run")];
  ok(runs.length===1&&/Routine · Events near me/.test(runs[0].textContent)&&/design meetup/.test(m.textContent),"a run comes back as “Routine · Events near me” with what it found");
  ok(!/Price watch/.test(m.textContent),"a run with nothing new stays out of Chat");
  ok(!m.querySelector(".tk-head")&&!d.body.classList.contains("taskchat"),"the one Chat never becomes a routine's own page");
  ok(!m.querySelector('.me[data-tid="3"]'),"a run isn't a message from you");
  m.querySelector("[data-rtopen]").click();await W(300);ok(w.location.hash==="#/tasks","Created opens Routines");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
