// The keyboard coming up keeps what you were reading right above the field (it doesn't jump to the end)
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const msgs=[1,2,3].map(i=>({id:i,prompt:"Q"+i,status:"done",result:"A long answer "+i,steps:[],approvals:[],files:[],attachments:[],created_at:now-100+i}));
let y=0;const KB=300;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});
  Object.defineProperty(w,"scrollY",{get:()=>y,configurable:true});w.scrollTo=(a,b)=>{y=typeof a==="object"?a.top:b;};w.HTMLElement.prototype.scrollIntoView=()=>{};
  const vv=new w.EventTarget();vv.height=w.innerHeight;vv.offsetTop=0;w.visualViewport=vv;
  w.fetch=async(u)=>{const p=String(u);let body={};
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"T"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"T",updated_at:now}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const w=dom.window,d=w.document,vv=w.visualViewport,comp=d.querySelector("#composer");
  // the field sits above the tab bar; with the keyboard up it rides on the keys
  comp.getBoundingClientRect=()=>{const kb=d.body.classList.contains("kb")?parseInt(d.documentElement.style.getPropertyValue("--kb"))||0:0;
    const t=w.innerHeight-(kb?80+kb:140);return {top:t,bottom:t+80,left:0,right:400,width:400,height:80};};
  y=500;const input=d.querySelector("#input");
  input.focus();vv.height=w.innerHeight-KB;vv.dispatchEvent(new w.Event("resize"));await W(600);
  console.log("keyboard up → moved with the field:",y===500+KB-60);
  input.blur();vv.height=w.innerHeight;vv.dispatchEvent(new w.Event("resize"));await W(600);
  console.log("keyboard down → back where you were:",y===500);
  // the field is still gliding when the keyboard has settled: the chat keeps following it to the end
  let glide=true;comp.getBoundingClientRect=()=>{const kb=d.body.classList.contains("kb")&&!glide?KB:0;
    const t=w.innerHeight-(kb?80+kb:140);return {top:t,bottom:t+80,left:0,right:400,width:400,height:80};};
  await W(1000);input.focus();vv.height=w.innerHeight-KB;vv.dispatchEvent(new w.Event("resize"));await W(600);
  glide=false;comp.dispatchEvent(new w.Event("transitionend"));await W(50);
  console.log("field glides up after the keyboard → chat comes along:",y===500+KB-60);
  // the phone slides the page up under the keyboard: the title bar stays at the top of the screen
  vv.offsetTop=120;vv.dispatchEvent(new w.Event("scroll"));await W(50);
  const pin=d.documentElement.style.getPropertyValue("--vvTop");console.log("title bar stays at the top:",pin==="120px"||"Error: "+pin);
  // the phone pans the page while the keys stay up: the chat isn't scrolled to chase the field (that loop made the screen flicker)
  const y1=y;for(const t of [40,90,10,120]){vv.offsetTop=t;vv.dispatchEvent(new w.Event("scroll"));vv.dispatchEvent(new w.Event("resize"));await W(30);}
  console.log("panning doesn't scroll the chat:",y===y1||"Error: "+y1+" → "+y);
  console.log("the field stays on the keys:",d.documentElement.style.getPropertyValue("--kb")===(KB-120)+"px"||"Error: "+d.documentElement.style.getPropertyValue("--kb"));
  input.blur();vv.offsetTop=0;vv.height=w.innerHeight;vv.dispatchEvent(new w.Event("resize"));await W(600);
  console.log("keyboard down → title bar back:",d.documentElement.style.getPropertyValue("--vvTop")==="0px"||"Error");
  // Yolkee working: no line under the title, the message field says it instead
  w.eval("S.online=true;S.st=S.st||{};S.st.current={id:9};paint()");
  const sub=d.querySelector("#navSub");console.log("working shows in the field, not on top:",(sub.hidden&&/is working/.test(input.placeholder))||"Error: "+input.placeholder);
  w.eval("S.st.current=null;paint()");console.log("done → usual field:",/^Message /.test(input.placeholder)||"Error: "+input.placeholder);
  console.log("errors:",errs);process.exit(0);})();
