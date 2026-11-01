// iPhone Take Over: the page opens full screen, laid out for the phone and live; Done hands it back.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let msgs=[{id:1,prompt:"Find hiking trails near me",label:"Finding hiking trails",status:"running",result:"",steps:[{kind:"tool",text:"Open alltrails.com"}],approvals:[],files:[],attachments:[],created_at:now-30}];
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.WebSocket=undefined;
  w.fetch=async(u,o)=>{const p=String(u);let body={};if(o?.method==="POST"||o?.method==="DELETE")posts.push([o.method,p,o.body?JSON.parse(o.body):null]);
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[],chrome:{ready:true,use:true}};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"T"},messages:msgs};
    else if(p.startsWith("/api/chats/9"))body={chat:{id:9,title:"Cheap flights"},messages:[{id:20,prompt:"Watch fares… (This is “Cheap flights”…)",label:"Cheap flights",source:"job",status:"done",result:"Nothing new.",steps:[],approvals:[],files:[],attachments:[],created_at:now-60}]};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"T",updated_at:now}]};
    else if(p.startsWith("/api/chrome/url"))body={url:"https://www.alltrails.com/explore"};
    else if(p.startsWith("/api/chrome/hold"))body={ok:true};else if(/\/api\/tasks\/1\/stop/.test(p))body={message:"Stopping"};
    else if(p==="/api/jobs"&&o?.method==="POST")body={job:{id:"j2"},chat_id:7};
    else if(p.startsWith("/api/jobs"))body={working:[{id:1,chat_id:5,title:"Finding hiking trails",status:"running",step:"Open alltrails.com",web:true}],
      jobs:[{id:"j1",title:"Cheap flights",when:"Every 6 hours",on:true,last:"Nothing new.",chat_id:9}],watches:[],every:{hours:"Every 6 hours",daily:"Every day",weekly:"Every week"}};
    else if(p.startsWith("/api/chrome/shot")||p.startsWith("/api/browser/taskshot"))return {ok:false,status:404,headers:{get:()=>"application/json"},json:async()=>({}),blob:async()=>new w.Blob([])};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;w.eval("S.chrome={ready:true,use:true};renderChat()");await W(300);
  ok(!d.querySelector("#taskPane:not([hidden])"),"no side panel on the phone");
  const b=d.querySelector("#msgs [data-lwfull]");ok(b&&/Take Over/.test(b.textContent),"Take Over under the live page");
  b.click();await W(400);
  ok(posts.some(x=>x[1]==="/api/chrome/hold"&&x[2].on===true&&x[2].task===1),"it's yours");
  const f=d.querySelector(".tkfull");ok(f&&f.querySelector(".cp")&&/You.re driving/.test(f.textContent)&&/Hand Back/.test(f.querySelector("#tkfDone").textContent),"the page full screen: You're driving, Hand Back");
  ok(posts.some(x=>x[1]==="/api/chrome/act"&&x[2].op==="view"&&x[2].phone===true),"laid out for the phone");
  f.querySelector("#tkfDone").click();await W(500);
  ok(posts.some(x=>x[1]==="/api/chrome/hold"&&x[2].on===false),"Hand Back gives it back");ok(!d.querySelector(".tkfull"),"…and it closes");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
