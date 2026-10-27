// A shortcut above the field (Order Food…) opens its new chat at once, your words already there, even while the Mac
// takes its time (waking its model); when the Mac answers, you're in the real chat.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/home",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/tasks"&&o?.method==="POST"){await new Promise(r=>setTimeout(r,1500));body={id:41,chat_id:12};}
    else if(p==="/api/chats/12")body={chat:{id:12,title:"Order food"},messages:[{id:41,prompt:"I'd like to order food",label:"Order Food",status:"running",result:"",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;
  w.askChat("I'd like to order food","Order Food");await W(200);
  ok(!d.querySelector("#v-chat").hidden&&/Order Food/.test(d.querySelector("#msgs")?.textContent||""),"tap: the chat opens at once, your words there (the Mac hasn't answered yet)");
  await W(1800);ok(w.location.hash==="#/chat/12","the Mac answers: you're in the real chat");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
