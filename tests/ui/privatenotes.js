// Memory shows which lines are private (kept from cloud AI) and which are an AI's guess; a guess can be confirmed;
// a kind shared with cloud AI ("Always") can be stopped from here.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let mem=[{text:"Has a peanut allergy",date:"",cat:"health",level:"private",by:"you",basis:"",confirmed:true},
 {text:"Usually orders oat milk",date:"",cat:"",level:"",by:"api:ollama",basis:"inferred",confirmed:false},
 {text:"Likes aisle seats",date:"",cat:"",level:"",by:"you",basis:"",confirmed:true}];
let shared=[{id:"health",label:"health notes"}],learned=4;const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.localStorage.setItem("yolkee.ctauto","1");
  w.fetch=async(u,o)=>{const p=String(u);let b={};if(o&&o.method&&o.method!=="GET")posts.push(o.method+" "+p);
    if(p.startsWith("/api/ping"))b={ok:true,authed:true};else if(p.startsWith("/api/state"))b={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/identity/knowledge"))b={percent:50,topics:[]};
    else if(p.startsWith("/api/identity"))b={fields:{name:"Yolkee",persona:"calm",color:"yellow"},soul:"# Soul",memory:mem};
    else if(p.startsWith("/api/experience")){if(o&&o.method==="DELETE")learned=0;b={count:learned};}
    else if(p.startsWith("/api/privacy")){if(o&&o.method==="POST")shared=[];b={always:shared};}
    else if(/\/api\/memory\/1\/confirm/.test(p)){mem=mem.map((m,i)=>i===1?{...m,by:"you",basis:"",confirmed:true}:m);b={ok:true,memory:mem};}
    else if(p.startsWith("/api/profile"))b={phone:"",email:"",address_fields:{},addresses:{},vault:[],suggested:[],doc:""};
    else if(p.startsWith("/api/connectors"))b={apps:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>b,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const d=dom.window.document;
  d.querySelector("#memTop").click();await W(500);
  const row=t=>[...d.querySelectorAll("[data-mi]")].find(b=>b.textContent.includes(t));
  console.log("private tagged:",row("peanut")?.querySelector(".mem-tag svg")?"yes":"Error: no lock");
  console.log("guess tagged:",/Guess/.test(row("oat milk")?.textContent||"")?"yes":"Error: no guess tag");
  console.log("plain untagged:",row("aisle")?.querySelector(".mem-tag")?"Error: tagged":"yes");
  console.log("shared row:",d.querySelector("[data-share]")?.textContent.includes("Health notes shared")?"yes":"Error: missing");
  row("oat milk").click();await W(300);
  const right=[...d.querySelectorAll(".as-btn,button")].find(b=>b.textContent==="That's Right");
  if(!right)console.log("Error: no That's Right");else{right.click();await W(400);}
  console.log("confirmed:",/Guess/.test(row("oat milk")?.textContent||"")?"Error: still a guess":"yes");
  d.querySelector("[data-share]").click();await W(400);
  console.log("stopped:",d.querySelector("[data-share]")?"Error: still shared":"yes");
  console.log("learned row:",/4 examples learned/.test(d.querySelector("#expRow")?.textContent||"")?"yes":"Error: no learned row");
  d.querySelector("#expRow").click();await W(300);
  const clr=[...d.querySelectorAll("button")].find(b=>b.textContent==="Clear");if(clr){clr.click();await W(400);}
  console.log("cleared:",d.querySelector("#expRow")?"Error: still there":"yes");
  console.log("calls:",posts.filter(x=>!/prefs/.test(x)).join(" | "));
  console.log("errors:",errs);process.exit(0);})();
