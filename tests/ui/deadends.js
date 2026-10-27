// No dead ends: errors come with the fix, failed pages with Try Again; Profile's ring, theme symbol, and a
// "What Yolkee knows" you can add to.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];let goalsUp=false;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const K={percent:40,facts:3,topics:[{key:"name",label:"Your name",known:true,count:1},{key:"work",label:"Work or school",known:false,count:0},{key:"money",label:"Your money",known:false,count:0},{key:"style",label:"How you write",known:false,count:0}]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee",color:"green"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
  "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"green"}},"/api/identity/knowledge":K,"/api/devices":{here:false,mac:"Alex's MacBook Air",devices:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST"){posts.push([p,o.body]);return J({ok:true});}
    if(p==="/api/goals"&&!goalsUp)throw new TypeError("Load failed");if(p==="/api/goals")return J({goals:[],done:[],short:[],long:[],areas:[]});return J(R[p]||{});};
  const J=x=>({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(x))});
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
 const ring=d.querySelector("#v-yolkee .know-ring");ok(ring&&/--kc:#/.test(ring.getAttribute("style")||""),"the ring takes Yolkee's color");
 ok(!d.querySelector("#v-yolkee .ap-card"),"no Appearance card on the page");
 ok(/2aa84b/i.test(d.documentElement.style.getPropertyValue("--tint")),"green Yolkee: the app is green too (buttons and links follow your colour)");
 const tb=d.querySelector("#themeBtn");ok(tb,"theme symbol at the top right");tb.click();ok(w.localStorage.getItem("yolkee.theme")==="light","tap: Light");
 ok(!/· Claude|· Codex/.test(d.querySelector("#pfStatus")?.textContent||""),"status line without the AI name");
 d.querySelector("#knowOpen").click();await W(400);let sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh.querySelector('[data-kt="work"] .pill-btn')&&sh.querySelector("#editColor"),"knows: rows you can add to, and Color with the name");
 sh.querySelector('[data-kt="work"]').click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
 sh.querySelector('[data-c]').click();sh.querySelector(".navbtn.r").click();await W(300);ok(posts.some(p=>p[0]==="/api/memory"),"adding a fact saves it");
 [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(300);
 // a page that can't load: Try Again works
 w.location.hash="#/goals";await W(800);const v=d.querySelector("#v-goals");ok(/Couldn't reach your Mac/.test(v.textContent)&&v.querySelector("[data-fretry]"),"failed page: what happened + Try Again");
 goalsUp=true;v.querySelector("[data-fretry]").click();await W(600);ok(!v.querySelector("[data-fretry]"),"Try Again loads it");
 // an error that names a fix gets the button
 w.toast("The web browser is off.");const ta=d.querySelector(".toast .toast-act");ok(ta&&ta.textContent==="Turn On","errors come with the fix");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
