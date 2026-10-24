process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let fr=0;let st={open:true,enabled:true,url:"https://mychart.example.org/login",input_focus:true,password_focus:false,login_form:true,captured:false};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body]);let b={};
    if(p==="/api/ping")b={ok:true,authed:true};else if(p==="/api/state")b={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/browser/state")b=st;else if(p==="/api/browser/frame"){fr++;await new Promise(r=>setTimeout(r,200));return {ok:true,status:200,headers:{get:k=>k==="X-Seq"?String(fr):"image/jpeg"},json:async()=>({}),blob:async()=>new w.Blob(["x"])};}else if(p==="/api/browser/signin")b=JSON.parse(o.body).password==="good"?{ok:true,saved:true}:{ok:false,message:"Wrong password"};else if(p==="/api/logins")b={logins:[{id:"L1",site:"mychart.example.org",username:"me@x.org"}]};else if(p==="/api/sites/done")b={ok:true,saved:true,login:{id:"L1"}};else if(p==="/api/sites/open")b={ok:true,site:"mychart.example.org"};else if(p==="/api/browser/window-site")b={ok:true};else if(p==="/api/browser/otp")b=st.code_field?{code:"352804",source:"email",from:"Oura"}:{};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>b,blob:async()=>new w.Blob(["x"])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2000);const w=dom.window,d=w.document;let after=0;
  // signing in has one home: its own agent chat (the caller opens it); no sign-in card on this page, never Mac → Browser
  w.location.hash="#/health";await W(300);
  w.loginFlow("mychart.example.org","MyChart","https://mychart.example.org/",()=>after++);await W(1800);
  console.log(after===1?"handed to its agent chat":"Error: not handed on",w.location.hash!=="#/mac"?"not Mac → Browser":"Error: sent to "+w.location.hash,
    !/Sign in to MyChart/i.test([...d.querySelectorAll(".sheet")].pop()?.textContent||"")?"no second sign-in card":"Error: a sign-in card popped up");
  [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(400);
  // a task's sign-in, typed on the page yourself: the real page in a window here, not Mac → Browser
  w.signInOnMac({id:44,hash:"h",status:"pending",task_id:9,payload:{site:"mychart.example.org"}});await W(800);
  console.log(d.querySelector(".ws-sheet")?"the page opens in a window here":"Error: no window",w.location.hash!=="#/mac"?"not Mac → Browser":"Error: sent to Browser");
  [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(400);
  // the native sign-in card: saved logins on top, real fields, straight to the page
  let done=0;w.loginCard({site:"mychart.example.org",after:()=>done++});await W(400);
  const sh=[...d.querySelectorAll(".sheet")].pop();
  console.log(sh.querySelector('#lcUser[autocomplete="username"]')&&sh.querySelector('#lcPass[autocomplete="current-password"]')?"real fields for Passwords AutoFill":"Error: fields");
  console.log(sh.querySelector('[data-lid="L1"]')?"saved login offered":"Error: no saved login");
  sh.querySelector("#lcUser").value="me@x.org";sh.querySelector("#lcPass").value="bad";sh.querySelector("#lcForm").dispatchEvent(new w.Event("submit",{cancelable:true}));await W(300);
  console.log(/Wrong password/.test(sh.querySelector("#lcMsg").textContent)&&!sh.querySelector("#lcPass").value?"wrong: says so, field cleared":"Error: wrong pw handling");
  sh.querySelector("#lcPass").value="good";sh.querySelector("#lcForm").dispatchEvent(new w.Event("submit",{cancelable:true}));await W(400);
  const sp=posts.filter(p=>p[0]==="/api/browser/signin").pop();
  console.log(done===1&&JSON.parse(sp[1]).save===true&&JSON.parse(sp[1]).username==="me@x.org"?"signed in and saved":"Error: sign in");
  console.log("errors:",errs);process.exit(0);})();
