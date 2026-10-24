// Typing, then scrolling the chat: the keys go away (like WeChat) instead of the page shaking under a field held up on
// them; what you typed stays, and the chat isn't moved under your finger as the keys go down
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const msgs=[1,2,3].map(i=>({id:i,prompt:"Q"+i,status:"done",result:"A long answer "+i,steps:[],approvals:[],files:[],attachments:[],created_at:now-100+i}));
let y=0;const KB=336;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});
  Object.defineProperty(w,"scrollY",{get:()=>y,configurable:true});w.scrollTo=(a,b)=>{y=typeof a==="object"?a.top:b;};w.HTMLElement.prototype.scrollIntoView=()=>{};
  const vv=new w.EventTarget();vv.height=w.innerHeight;vv.offsetTop=0;w.visualViewport=vv;
  w.fetch=async(u)=>{const p=String(u);let body={};
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"T"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"T",updated_at:now}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const w=dom.window,d=w.document,comp=d.querySelector("#composer"),R=d.documentElement;
  comp.getBoundingClientRect=()=>{const kb=d.body.classList.contains("kb")?parseInt(R.style.getPropertyValue("--kb"))||0:0;
    const t=w.innerHeight-(kb?80+kb:140);return {top:t,bottom:t+80,left:0,right:400,width:400,height:80};};
  const touch=(el,type,cy)=>{const e=new w.Event(type,{bubbles:true});Object.defineProperty(e,"touches",{value:[{clientX:200,clientY:cy}]});el.dispatchEvent(e);};
  const m=d.querySelector("#msgs"), input=d.querySelector("#input");
  y=500;input.focus();input.value="half a thought";w.__yolkeeKeyboard(KB,.35);await W(400);
  touch(m,"touchstart",300);touch(m,"touchmove",304);
  console.log("a tap on the chat keeps the keys up:",d.activeElement===input||"Error");
  touch(input,"touchstart",300);touch(input,"touchmove",360);
  console.log("moving inside the field keeps the keys up:",d.activeElement===input||"Error");
  touch(m,"touchstart",300);touch(m,"touchmove",360);
  console.log("scrolling the chat puts the keys away:",d.activeElement!==input||"Error");
  console.log("what you typed stays:",input.value==="half a thought"||"Error");
  let scrolls=0;const st=w.scrollTo;w.scrollTo=(a,b)=>{scrolls++;st(a,b);};
  w.__yolkeeKeyboard(0);await W(600);
  console.log("the chat isn't moved under your finger:",scrolls===0||"Error: "+scrolls);
  console.log("the field goes back down:",!d.body.classList.contains("kb")||"Error");
  w.scrollTo=st;y=500;input.focus();w.__yolkeeKeyboard(KB);await W(400);input.blur();w.__yolkeeKeyboard(0);await W(600);
  console.log("closing the keys yourself still brings the chat back:",y===500||"Error: "+y);
  console.log("errors:",errs);process.exit(0);})();
