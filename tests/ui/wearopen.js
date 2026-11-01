// Health on the iPhone: the ring syncs through its own app, so the button says "Open Oura" and opens it; back in
// Yolkee, the new numbers are pulled in by themselves (no refresh to tap).
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];const today=new Date().toISOString().slice(0,10);
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const wear={source:"Oura",day:today,values:{},days:{},usual:{sleep:7.2},synced:Date.now()/1000-3600,waiting:true,hr:null,hr_at:"",hr_series:[],advice:[]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/health/overview":{metrics:{},last_sync:today,connected:true,wear,scores:{areas:[],me:{}}},"/api/health/records":{records:[]},
 "/api/health/wearables":{apps:[{id:"oura",name:"Oura",icon:"ouraring.com",connected:true}]},"/api/health/me":{},"/api/chats":{chats:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/health",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o?.method==="POST")posts.push(p);const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const w=dom.window,d=w.document;
  const b=d.querySelector("#wtSyncNow");
  ok(b&&b.textContent.trim()==="Open Oura","the button says what it does: Open Oura");
  b.click();await W(100);ok(!posts.some(p=>/wearables\/oura\/sync/.test(p)),"tap: off to the Oura app (nothing fetched yet)");
  d.dispatchEvent(new w.Event("visibilitychange"));await W(300);
  ok(posts.some(p=>p==="/api/health/wearables/oura/sync"),"back in Yolkee: the new numbers are pulled in by themselves");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
