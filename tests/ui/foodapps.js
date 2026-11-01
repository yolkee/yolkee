// Food apps that come connected: the Food page has Order With (a restaurant app your AI searches directly); tap one
// to see what it does, start a search (you say what, it knows where) or remove it. None connected: no section.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let APPS=[{id:"tabletop",name:"Tabletop",what:"Restaurants",about:"Find restaurants near you and their menus.",site:"tabletop.example"}];
const PREFS={allergies:[],diet:"",avoid:[],loves:[],spice:"",cuisines:[],quiz_at:1};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/food",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};const m=o?.method||"GET";
    if(m==="POST")posts.push(p);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/approvals")body={approvals:[]};
    else if(p==="/api/food")body={prefs:PREFS,meals:{totals:{kcal:0}},apps:APPS};
    else if(p==="/api/connectors/tabletop/disconnect"){APPS=[];body={ok:true};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body)),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;let v=d.querySelector("#v-food");
  const sec=v.querySelector("#fdApps");
  ok(sec&&/Order With/.test(sec.textContent)&&/Tabletop/.test(sec.textContent)&&/Restaurants/.test(sec.textContent),"Food: Order With, Tabletop · Restaurants");
  ok(/\/api\/site-icon\//.test(sec.innerHTML),"with its own site icon");
  sec.querySelector('[data-fdapp="tabletop"] .row-more').click();await W(300);
  ok(/Find restaurants near you and their menus/.test(d.body.textContent),"tap: what it does");
  [...d.querySelectorAll(".as-btn,button")].find(b=>/^Search Restaurants$/.test(b.textContent.trim()))?.click();await W(200);
  ok(/^With Tabletop, find $/.test(d.querySelector("#input").value),"Search: you say what, it knows where");
  ok(!posts.length,"searching sends nothing by itself");
  v.querySelector('[data-fdapp="tabletop"]').click();await W(400);
  ok(/What are you in the mood for\? I'll look on Tabletop\./.test(d.querySelector("#msgs .ce-app")?.textContent||""),"tap the app: a chat that asks first");
  w.location.hash="#/food";await W(900);v=d.querySelector("#v-food");
  v.querySelector('[data-fdapp="tabletop"] .row-more').click();await W(300);
  [...d.querySelectorAll(".as-btn,button")].find(b=>/^Remove$/.test(b.textContent.trim()))?.click();await W(800);v=d.querySelector("#v-food");
  ok(posts.includes("/api/connectors/tabletop/disconnect"),"Remove: disconnects it");
  ok(!v.querySelector("#fdApps")&&/Food/.test(v.textContent),"none connected: no section, the page stays");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
