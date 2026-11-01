// Shopping → Stores: shops that answer AI assistants. Add one by its website (it says why when a store can't),
// see what it can do, start shopping there, or remove it.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];const dels=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let ST=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/shopping",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={},status=200;const m=o?.method||"GET";
    if(m==="POST")posts.push([p,o.body?JSON.parse(o.body):null]);if(m==="DELETE")dels.push(p);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/purchases")body={purchases:[],packages:[],prefs:{}};
    else if(p==="/api/shopping")body={profile:{},searches:[],orders:[],where:{}};else if(p==="/api/usuals")body={usuals:[]};
    else if(p==="/api/stores"&&m==="GET")body={stores:ST};
    else if(p==="/api/stores"&&m==="POST"){const site=JSON.parse(o.body).site;
      if(/plain/.test(site)){status=400;body={error:"plain.example doesn't offer a shopping connection yet. Yolkee can still shop there in your browser."};}
      else{const s={id:"store-shop-example",name:"Northwind",site:"shop.example",connected:true,can:["cart","search"]};ST=[s];body={ok:true,store:s};}}
    else if(p.startsWith("/api/stores/")&&m==="DELETE"){ST=[];body={ok:true};}
    return {ok:status<400,status,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const w=dom.window,d=w.document,v=()=>d.querySelector("#v-shopping");
  ok(v().querySelector("#shStores")&&/Add a Store/.test(v().textContent),"Shopping has Stores (most come connected; presetapps.js), and Add a Store");
  v().querySelector("#shAddStore").click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
  sh.querySelector("#stSite").value="plain.example";sh.querySelector("#stGo").click();await W(400);
  ok(!sh.querySelector("#stErr").hidden&&/can still shop there in your browser/.test(sh.querySelector("#stErr").textContent),"a store without a connection: it says so, and what still works");
  sh.querySelector("#stSite").value="https://shop.example/lamps";sh.querySelector("#stGo").click();await W(900);
  ok(posts.some(x=>x[0]==="/api/stores"&&x[1].site==="https://shop.example/lamps"),"added by its website");
  ok(/Northwind/.test(v().textContent)&&/Search and cart/.test(v().textContent),"the store, and what it can do");
  v().querySelector('[data-store="store-shop-example"]').click();await W(400);
  ok(/What are you looking for at Northwind\?/.test(d.querySelector("#msgs .ce-app")?.textContent||"")&&d.querySelectorAll("#msgs [data-cechip]").length===3,"tap a store: a chat where Yolkee asks first, with a few quick answers");
  dom.window.location.hash="#/shopping";await W(700);
  v().querySelector('[data-store="store-shop-example"] [data-storemore]').click();await W(300);
  [...d.querySelectorAll(".as-btn,button")].find(b=>/^Remove$/.test(b.textContent.trim()))?.click();await W(700);
  ok(dels.includes("/api/stores/store-shop-example")&&!/Northwind/.test(v().textContent),"removed");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
