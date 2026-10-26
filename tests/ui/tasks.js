// Tasks: on the Mac a task on the web opens its page beside the chat (title, Working · site, Stop, Take Control,
// close → a small card in the chat that opens it again). The Tasks page lists what's working now and what keeps
// going, and New Task starts one in its own chat.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let msgs=[{id:1,prompt:"Find covers on xiaohongshu",label:"Searching for AI notes",status:"running",result:"",steps:[{kind:"tool",text:"Open xiaohongshu.com"}],approvals:[],files:[],attachments:[],created_at:now-30}];
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  Object.defineProperty(w,"innerWidth",{value:1400,configurable:true});w.WebSocket=undefined;
  w.fetch=async(u,o)=>{const p=String(u);let body={};if(o?.method==="POST"||o?.method==="DELETE")posts.push([o.method,p,o.body?JSON.parse(o.body):null]);
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[],chrome:{ready:true,use:true}};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"T"},messages:msgs};
    else if(p.startsWith("/api/chats/9"))body={chat:{id:9,title:"Cheap flights"},messages:[{id:20,prompt:"Watch fares… (This is “Cheap flights”…)",label:"Cheap flights",source:"job",status:"done",result:"Nothing new.",steps:[],approvals:[],files:[],attachments:[],created_at:now-60}]};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"T",updated_at:now}]};
    else if(p.startsWith("/api/chrome/url"))body={url:"https://www.xiaohongshu.com/search_result"};
    else if(p.startsWith("/api/chrome/hold"))body={ok:true};else if(/\/api\/tasks\/1\/stop/.test(p))body={message:"Stopping"};
    else if(p==="/api/tasks"&&o?.method==="POST")body={id:30,chat_id:5};
    else if(p==="/api/jobs"&&o?.method==="POST")body={job:{id:"j2"},chat_id:7};
    else if(p.startsWith("/api/jobs"))body={working:[{id:1,chat_id:5,title:"Searching for AI notes",status:"running",step:"Open xiaohongshu.com",web:true}],
      jobs:[{id:"j1",title:"Cheap flights",when:"Every 6 hours",on:true,last:"Nothing new.",chat_id:9}],watches:[],every:{hours:"Every 6 hours",daily:"Every day",weekly:"Every week"}};
    else if(p.startsWith("/api/chrome/shot")||p.startsWith("/api/browser/taskshot"))return {ok:false,status:404,headers:{get:()=>"application/json"},json:async()=>({}),blob:async()=>new w.Blob([])};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;w.eval("S.chrome={ready:true,use:true};renderChat()");await W(300);
  const pane=d.querySelector("#taskPane");
  ok(pane&&!pane.hidden&&d.body.classList.contains("tp-on"),"a task on the web opens its page beside the chat");
  ok(pane.querySelector(".tp-t b")?.textContent==="Searching for AI notes","the panel says what it's doing");
  await W(300);ok(/Working · xiaohongshu\.com/.test(pane.querySelector(".tp-t small")?.textContent||""),"…and where: "+pane.querySelector(".tp-t small")?.textContent);
  ok(!d.querySelector("#msgs [data-liveweb]")&&d.querySelector("#msgs .tp-card"),"the chat shows a small card, not a second live view");
  pane.querySelector("[data-tptake]").click();await W(200);
  ok(posts.some(x=>x[1]==="/api/chrome/hold"&&x[2].on===true&&x[2].task===1),"Take Control makes the page yours");
  ok(pane.querySelector("[data-tptake]").textContent==="Done","…and the button turns into Done");
  pane.querySelector("[data-tpstop]").click();await W(150);ok(posts.some(x=>x[1]==="/api/tasks/1/stop"),"Stop stops the task");
  pane.querySelector("[data-tpx]").click();await W(150);ok(pane.hidden&&!d.body.classList.contains("tp-on"),"close puts the panel away");
  d.querySelector("#msgs [data-tpopen]").click();await W(150);ok(!pane.hidden,"Open Browser in the card brings it back");
  msgs[0]={...msgs[0],status:"done",result:"Here are 5 covers."};w.loadChat();await W(500);
  ok(!pane.hidden&&/Finished/.test(pane.querySelector(".tp-t small").textContent)&&pane.classList.contains("fin"),"finished: the last page stays, marked Finished, until you close it");
  w.location.hash="#/tasks";await W(600);ok(pane.hidden,"the panel belongs to Chat only");
  const v=d.querySelector("#v-tasks");ok(!v.hidden&&/Working Now/.test(v.textContent)&&/Searching for AI notes/.test(v.textContent),"Tasks: what's working now");
  ok(/Keeps Going/.test(v.textContent)&&/Cheap flights/.test(v.textContent)&&/Every 6 hours/.test(v.textContent),"…and what keeps going");
  v.querySelector("#tkNew").click();await W(300);const sh=d.querySelector(".sheet");
  sh.querySelector("#tkP").value="Watch flights to Shanghai under $700";sh.querySelector('[data-ev="hours"]').click();
  ok(sh.querySelector("#tkAtW").hidden,"every few hours needs no time");
  sh.querySelector(".navbtn.r").click();await W(400);
  const np=posts.find(x=>x[1]==="/api/jobs");ok(np&&np[2].every==="hours"&&/Shanghai/.test(np[2].prompt)&&np[2].title,"New Task starts it");
  ok(/#\/chat\/7/.test(w.location.hash),"…and opens its chat");
  w.location.hash="#/chat/9";await W(900);w.renderChat();await W(200);
  ok(d.body.classList.contains("taskchat")&&/Task/.test(d.querySelector("#msgs .tk-head small")?.textContent||"")&&/Cheap flights/.test(d.querySelector("#msgs .tk-head b")?.textContent||""),"a task's chat says it's a task, at the top");
  ok(/Every 6 hours/.test(d.querySelector("#msgs .tk-head em")?.textContent||"")&&d.querySelector("#msgs [data-tkrun]"),"…how often, and Run Now");
  ok(d.querySelector("#msgs .tk-run")&&!d.querySelector('#msgs .me[data-tid="20"]'),"each run is a small line, not a message from you");
  d.querySelector("#msgs [data-tkrun]").click();await W(200);ok(posts.some(x=>x[1]==="/api/jobs/j1"&&x[2].op==="run"),"Run Now runs it");
  w.location.hash="#/health";await W(500);w.askChat("How should I take today?","About my day");await W(900);
  ok(w.location.hash==="#/chat/5"&&!d.querySelector("#v-chat").hidden&&posts.some(x=>x[1]==="/api/tasks"&&x[2].new_chat===true),"asked from another page: a new chat, and you're in it (not Chat's empty home)");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
