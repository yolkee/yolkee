// The iPhone app tells the page the keyboard height as it starts to come up: the field rises with the keys in one
// move (no waiting for the page to slide), the chat comes along, and a field elsewhere still scrolls clear of the keys
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const msgs=[1,2,3].map(i=>({id:i,prompt:"Q"+i,status:"done",result:"A long answer "+i,steps:[],approvals:[],files:[],attachments:[],created_at:now-100+i}));
let y=0, shown=0;const KB=336;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});
  Object.defineProperty(w,"scrollY",{get:()=>y,configurable:true});w.scrollTo=(a,b)=>{y=typeof a==="object"?a.top:b;};w.HTMLElement.prototype.scrollIntoView=()=>{shown++;};
  const vv=new w.EventTarget();vv.height=w.innerHeight;vv.offsetTop=0;w.visualViewport=vv;   // the app keeps WebKit out of it: this never changes
  w.fetch=async(u)=>{const p=String(u);let body={};
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"T"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"T",updated_at:now}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const w=dom.window,d=w.document,comp=d.querySelector("#composer"),R=d.documentElement;
  comp.getBoundingClientRect=()=>{const kb=d.body.classList.contains("kb")?parseInt(R.style.getPropertyValue("--kb"))||0:0;
    const t=w.innerHeight-(kb?80+kb:140);return {top:t,bottom:t+80,left:0,right:400,width:400,height:80};};
  y=500;const input=d.querySelector("#input");input.focus();await W(30);
  console.log("tap the field → nothing moves before the keyboard:",!d.body.classList.contains("kb")||"Error");
  let scrolls=0;const st=w.scrollTo;w.scrollTo=(a,b)=>{scrolls++;st(a,b);};
  w.__yolkeeKeyboard(KB,.35);const m=d.querySelector("#msgs");
  console.log("the chat is put where it ends up in one go, not chased frame by frame:",(y===500+KB-60&&scrolls===1)||"Error: "+y+" "+scrolls);
  console.log("…and glides there with the keys:",m.style.transform===""||"Error: "+m.style.transform);
  console.log("on the keyboard's own timing:",/^0?\.35s$/.test(R.style.getPropertyValue("--kbT"))||"Error: "+R.style.getPropertyValue("--kbT"));
  console.log("keyboard starts up → the field goes with it at once:",(d.body.classList.contains("kb")&&R.style.getPropertyValue("--kb")===KB+"px")||"Error: "+R.style.getPropertyValue("--kb"));
  console.log("room is made for where the field ends up:",R.style.getPropertyValue("--compSpace")===(KB+80)+"px"||"Error: "+R.style.getPropertyValue("--compSpace"));
  await W(600);console.log("the chat comes along:",y===500+KB-60||"Error: "+y);
  console.log("the title bar isn't moved:",R.style.getPropertyValue("--vvTop")==="0px"||"Error");
  input.blur();w.__yolkeeKeyboard(0);await W(600);
  console.log("keyboard down → back where you were:",(y===500&&!d.body.classList.contains("kb"))||"Error: "+y);
  // a field near the bottom of a sheet: the sheet rides up and the field is scrolled into view
  const sh=d.createElement("div");sh.className="sheet";sh.innerHTML=`<input class="inp" id="shf">`;d.body.appendChild(sh);
  const f=d.querySelector("#shf");f.getBoundingClientRect=()=>({top:w.innerHeight-60,bottom:w.innerHeight-20,left:0,right:400,width:400,height:40});
  f.focus();w.__yolkeeKeyboard(KB);
  console.log("typing elsewhere → the page can scroll clear of the keys:",d.body.style.paddingBottom===KB+"px"||"Error: "+d.body.style.paddingBottom);
  await W(400);console.log("the field is brought into view:",shown>0||"Error");
  f.blur();w.__yolkeeKeyboard(0);await W(100);console.log("keyboard down → no extra room left:",d.body.style.paddingBottom===""||"Error");
  console.log("errors:",errs);process.exit(0);})();
