// Add AI from anywhere: ChatGPT not installed → installs with progress in front of you → then the sign-in, never a silent dead end.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];let installed=false,jobPolls=0;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const setup=()=>({items:[{id:"claude",kind:"ai",status:"ok",listed:true,title:"Claude",actions:[]},
  installed?{id:"codex",kind:"ai",status:"signin",listed:true,title:"ChatGPT",detail:"Not signed in",actions:[{action:"login_codex",label:"Sign In",primary:true}]}
           :{id:"codex",kind:"ai",status:"missing",listed:false,title:"ChatGPT",detail:"Plus or Pro plan",actions:[{action:"install_codex",label:"Install",primary:true}]},
  {id:"apple",kind:"ai",status:"missing",listed:false,title:"Apple Intelligence",actions:[{action:"apple_guide",label:"Set Up",primary:true}]}]});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:[],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/ai":{providers:[{id:"openai",name:"OpenAI",configured:false}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];
    if(o&&o.method==="POST"){posts.push([p,o.body]);if(p==="/api/setup/action"){const a=JSON.parse(o.body).action;return J({id:a==="install_codex"?1:2,status:"running",action:a,message:"Installing…"});}return J({ok:true});}
    if(p==="/api/setup")return J(setup());if(p==="/api/setup/jobs/1"){if(++jobPolls>1)installed=true;return J({id:1,status:installed?"done":"running",action:"install_codex",message:"Installing ChatGPT…"});}
    if(p.startsWith("/api/setup/jobs/"))return J({id:2,status:"running",action:"login_codex",link:"https://auth.openai.com/codex/device",code:"ABCD-1234"});
    return J(R[p]||{});};
  const J=x=>({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(x))});
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const add=[...d.querySelectorAll("#v-chat a.row")].find(a=>/Add an AI/.test(a.textContent));ok(add,"home offers Add an AI when there's none");
 add.click();await W(600);let sh=[...d.querySelectorAll(".sheet")].pop();ok(sh&&sh.querySelector('[data-addsub="codex"]'),"Add AI opens (from home, with no arguments) and lists ChatGPT");
 sh.querySelector('[data-addsub="codex"]').click();await W(900);sh=[...d.querySelectorAll(".sheet")].pop();
 ok(/Installing ChatGPT|Setting up ChatGPT|Adding ChatGPT/.test(sh.textContent),"progress in front of you while it installs");
 ok(posts.some(p=>p[0]==="/api/setup/action"&&p[1].includes("install_codex")),"install started");
 await W(4500);ok(posts.some(p=>p[0]==="/api/setup/action"&&p[1].includes("login_codex"))||/sign in|ABCD-1234|code/i.test([...d.querySelectorAll(".sheet")].pop()?.textContent||""),"then straight to signing in");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
