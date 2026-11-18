// Voice & Sounds → Listening: the speech models in a list with their sizes. Download one (it shows how far along it
// is), Use it, Delete the ones you don't need. The one in use says so and can't be deleted.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const M=[{id:"tiny",label:"Tiny",note:"Fastest",size_mb:75,state:"none",in_use:false},
  {id:"small",label:"Small",note:"Balanced",size_mb:480,state:"ready",in_use:true,recommended:true},
  {id:"medium",label:"Medium",note:"More accurate",size_mb:1500,state:"none",in_use:false}];
const VS={engine:"natural",natural:true,natural_voices:[],chinese_voices:[],voice_zh:"",voices:[],voice:"",mac_quality:2,here:false};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.confirm=()=>true;
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};
    if(p==="/api/voice/models"&&o?.method==="POST"){const b=JSON.parse(o.body);posts.push(b);const m=M.find(x=>x.id===b.id);
      if(b.action==="download"){m.state="downloading";m.pct=40;}
      if(b.action==="use"){M.forEach(x=>x.in_use=false);m.in_use=true;}
      if(b.action==="delete"){m.state="none";}}
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee",persona:"calm"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/voice/settings")body=VS;
    else if(p==="/api/voice/models")body={installed:true,models:M};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body)),blob:async()=>new w.Blob(["a"])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;w.eval("voiceSheet()");await W(500);const sh=()=>[...d.querySelectorAll(".sheet")].pop();
  const row=id=>sh().querySelector(`[data-lm$="|${id}"]`)?.closest(".row")||[...sh().querySelectorAll("#lmList .row")].find(r=>r.textContent.includes(id));
  ok(/Listening/.test(sh().textContent)&&sh().querySelectorAll("#lmList .row").length===3,"Listening: every model is a row");
  ok(/1\.5 GB/.test(sh().textContent)&&/75 MB/.test(sh().textContent)&&/Recommended/.test(sh().textContent),"…with its size, and the recommended one marked");
  const small=[...sh().querySelectorAll("#lmList .row")].find(r=>/Small/.test(r.textContent));
  ok(/In use/.test(small.textContent)&&!small.querySelector('[data-lm^="delete"]'),"the one in use says so and can't be deleted");
  sh().querySelector('[data-lm="download|tiny"]').click();await W(300);
  ok(posts.some(p=>p.action==="download"&&p.id==="tiny")&&/40%/.test(sh().textContent),"Download starts it, and shows how far along");
  M[0].state="ready";M[0].pct=null;await W(1800);
  ok(sh().querySelector('[data-lm="use|tiny"]'),"when it's here, it can be used");
  sh().querySelector('[data-lm="use|tiny"]').click();await W(300);
  ok(posts.some(p=>p.action==="use"&&p.id==="tiny")&&/In use/.test([...sh().querySelectorAll("#lmList .row")].find(r=>/Tiny/.test(r.textContent)).textContent),"Use: from now on it hears you");
  sh().querySelector('[data-lm="delete|small"]').click();await W(300);
  ok(posts.some(p=>p.action==="delete"&&p.id==="small")&&sh().querySelector('[data-lm="download|small"]'),"Delete: the one you don't use goes, Download is back");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
