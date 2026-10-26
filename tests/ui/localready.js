// Home suggests the local AI that fits this Mac (until one is set up, or Not Now); the Local AI sheet says Ready
// for the model in use instead of offering to install it again.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let hint={ram:8,tag:"bonsai-2:4b",name:"Bonsai 2 4B",size_gb:1.6};
const la={ram:8,installed:[{tag:"bonsai-2:4b",size_gb:1.6}],lmstudio:[],in_use:"bonsai-2:4b",ollama_installed:true,ollama_running:false,
 suggested:[{tag:"bonsai-2:4b",name:"Bonsai 2 4B",size_gb:1.6,ram:8,fits:true,recommended:true,installed:true,in_use:true},
            {tag:"bonsai-2:9b",name:"Bonsai 2 9B",size_gb:3.2,ram:16,fits:false,recommended:false,installed:false,in_use:false}]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u);let b={};
    if(p.startsWith("/api/ping"))b={ok:true,authed:true};
    else if(p.startsWith("/api/state"))b={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[],local_hint:hint};
    else if(p.startsWith("/api/localai"))b=la;else if(p.startsWith("/api/chats"))b={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>b,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const d=dom.window.document;
  const card=d.querySelector("#lhCard");
  console.log("home card:",card&&/Bonsai 2 4B fits this Mac/.test(card.textContent)&&/8 GB memory/.test(card.textContent)?"yes":"Error: no suggestion");
  const hi=d.querySelector("#today");   // an offer from Yolkee comes after your day, never above it
  console.log("after your day:",hi&&card&&(hi.compareDocumentPosition(card)&dom.window.Node.DOCUMENT_POSITION_FOLLOWING)&&!d.querySelector("#v-chat #askGrid")?"yes":"Error: install card above your day");
  d.querySelector("#lhGo").click();await W(500);
  const sh=[...d.querySelectorAll(".sheet")].pop();
  console.log("ready shown:",/Ready/.test(sh?.querySelector(".la-hero")?.textContent||"")?"yes":"Error: not ready");
  console.log("no install for it:",sh?.querySelector('.la-hero [data-lainst]')?"Error: still Install":"yes");
  sh.querySelector(".navbtn.l")?.click();await W(300);
  d.querySelector("#lhNo").click();await W(200);
  console.log("not now hides:",d.querySelector("#lhCard")?"Error: still there":"yes");
  console.log("errors:",errs);process.exit(0);})();
