process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let msgs=[1,2,3].map(i=>({id:i,prompt:"Q"+i,status:"done",result:"A"+i,steps:[],approvals:[],files:[],attachments:[],created_at:now-100+i}));
const scrolls=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=(o)=>scrolls.push(typeof o==="object"?o.top:o);w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u);let body={};
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"T"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"T",updated_at:now}]};
    else if(p==="/api/tasks")body={id:4,chat_id:5};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const w=dom.window,d=w.document;
  console.log("open chat → scrolls:",scrolls.length>0);scrolls.length=0;
  w.renderChat();await W(400);console.log("refresh, nothing new → scrolls:",scrolls.length);
  msgs[2]={...msgs[2],result:"A3 longer"};w.loadChat();await W(400);console.log("answer grows → scrolls:",scrolls.length);
  msgs=[...msgs,{id:4,prompt:"Q4",status:"running",result:"",steps:[],approvals:[],files:[],attachments:[],created_at:now}];
  await w.submit("Q4");await W(500);console.log("sent → scrolls:",scrolls.length>0);scrolls.length=0;
  msgs[3]={...msgs[3],status:"done",result:"A4 long answer"};w.loadChat();await W(400);console.log("answer done → scrolls:",scrolls.length);
  {const t=[...d.querySelectorAll("#msgs .turn")].pop();if(!t.classList.contains("fresh-r"))errs.push("the reply should slide in on its own: "+t.className);
   const old=d.querySelector("#msgs .turn");if(old.classList.contains("fresh")||old.classList.contains("fresh-r"))errs.push("an old message moved");}
  w.location.hash="#/chat";await W(800);console.log("home row:",d.querySelector("#homeChats")?.textContent.replace(/\s+/g," ").trim());
  console.log("errors:",errs);process.exit(0);})();
