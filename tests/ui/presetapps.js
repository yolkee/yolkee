// Stores and travel apps that come connected: Shopping → Stores already lists shops (with their own icons, the first
// few and Show All), and Travel has Book With (Kiwi.com · Flights, trivago · Hotels); tap one to use it or remove it.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const ST=["Northwind","Contoso","Fabrikam","Tailspin","Litware","Wingtip","Adatum"].map(n=>({id:"store-"+n.toLowerCase()+"-example",name:n,site:n.toLowerCase()+".example",connected:true,can:["cart","search"]}));
let APPS=[{id:"kiwi",name:"Kiwi.com",what:"Flights",about:"Search flights between any two places.",site:"www.kiwi.com"},
          {id:"trivago",name:"trivago",what:"Hotels",about:"Compare hotel prices across booking sites.",site:"www.trivago.com"}];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/shopping",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};const m=o?.method||"GET";
    if(m==="POST")posts.push(p);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/purchases")body={purchases:[],packages:[],prefs:{}};
    else if(p==="/api/shopping")body={profile:{},searches:[],orders:[],where:{}};else if(p==="/api/usuals")body={usuals:[]};
    else if(p==="/api/stores")body={stores:ST};
    else if(p==="/api/travel")body={upcoming:[],past:[],life:{prefs:{quiz_at:1},learned:{},suggest:{},bookings:[]},apps:APPS};
    else if(p==="/api/connectors/trivago/disconnect"){APPS=APPS.filter(a=>a.id!=="trivago");body={ok:true};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const w=dom.window,d=w.document;let v=d.querySelector("#v-shopping");
  const rows=()=>[...v.querySelectorAll("#shStores [data-store]")];
  ok(rows().length===5&&/Northwind/.test(v.textContent)&&!/Adatum/.test(v.textContent),"Stores: the first few, already there");
  ok(rows().every(r=>/\/api\/site-icon\//.test(r.innerHTML)),"each with its own site icon");
  ok(!/answer AI assistants/.test(v.textContent)&&v.querySelector("#shAddStore"),"Add a Store… stays, without copy about typing");
  v.querySelector("#shAllStores").click();await W(500);v=d.querySelector("#v-shopping");
  ok(rows().length===7&&/Adatum/.test(v.textContent)&&!v.querySelector("#shAllStores"),"Show All: every store");
  w.location.hash="#/travel";await W(900);v=d.querySelector("#v-travel");
  const sec=v.querySelector("#trApps");
  ok(sec&&/Book With/.test(sec.textContent)&&/Kiwi\.com/.test(sec.textContent)&&/Flights/.test(sec.textContent)&&/trivago/.test(sec.textContent)&&/Hotels/.test(sec.textContent),"Travel: Book With, Kiwi.com · Flights, trivago · Hotels");
  sec.querySelector('[data-trapp="kiwi"] .row-more').click();await W(300);
  ok(/Search flights between any two places/.test(d.body.textContent),"tap: what it does");
  [...d.querySelectorAll(".as-btn,button")].find(b=>/^Search Kiwi\.com$/.test(b.textContent.trim()))?.click();await W(200);
  ok(/With Kiwi\.com, find/.test(d.querySelector("#input").value),"Search: you say what, it knows where");
  v.querySelector('[data-trapp="trivago"]').click();await W(400);
  ok(/Where to, and when\? I'll search trivago\./.test(d.querySelector("#msgs .ce-app")?.textContent||""),"tap a travel app: a chat that asks first");
  w.location.hash="#/travel";await W(900);v=d.querySelector("#v-travel");
  v.querySelector('[data-trapp="trivago"] .row-more').click();await W(300);
  [...d.querySelectorAll(".as-btn,button")].find(b=>/^Remove$/.test(b.textContent.trim()))?.click();await W(800);v=d.querySelector("#v-travel");
  ok(posts.includes("/api/connectors/trivago/disconnect")&&!/trivago/.test(v.querySelector("#trApps")?.textContent||"")&&/Kiwi\.com/.test(v.textContent),"Remove: gone, the rest stays");
  APPS=[];w.location.hash="#/shopping";await W(600);w.location.hash="#/travel";await W(900);v=d.querySelector("#v-travel");
  ok(!v.querySelector("#trApps"),"none connected: no section");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
