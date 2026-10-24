// Activity: what Yolkee did by itself (with Undo) and the "Without Asking" switches; Plugins: yours, the
// community's, add one after seeing what it can do. Plugin asks show up on Home.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const WP={id:"weekend-planner",name:"Weekend Planner",description:"Plans your weekend.",capabilities:["web","your-data","notify"],contributes:{asks:[{label:"Plan My Weekend",prompt:"Plan my weekend."}],routines:[{id:"fri",label:"Your weekend",days:["fri"],time:"16:30",prompt:"x"}]}};
let installed=[];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/activity":{items:[{id:"a1",kind:"done",text:"Added Flight to SFO",area:"calendar",at:now-60,can_undo:true},{id:"a2",kind:"routine",text:"Ran Your week (Weekly Review)",area:"plugins",at:now-9e4,can_undo:false}],
   trust:[{key:"auto_cal_add",label:"Add confirmed bookings to my calendar",sub:"From email",on:true},{key:"auto_world",label:"Mark things done when I say so",sub:"",on:true}],always:"Sending, buying, paying and deleting always ask you first."}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.localStorage.setItem("yolkee.seen","x");
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.body)(w.__p=w.__p||[]).push([p,o.body]);
    if(p==="/api/plugins"&&o&&o.body){installed=[{...WP,on:true}];}
    const body=p==="/api/plugins"?{installed,catalog:installed.length?[]:[WP],caps:{web:"Search and read the web","your-data":"Read your own things","notify":"Notifications"},asks:installed.length?[{id:"p:weekend-planner:0",label:"Plan My Weekend",prompt:"Plan my weekend."}]:[]}
      :p==="/api/activity/undo"?{ok:true}:R[p]||{};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const top=()=>[...d.querySelectorAll(".sheet")].pop();
 w.eval("activitySheet()");await W(300);let sh=top();
 ok(sh&&/Without Asking/.test(sh.textContent)&&/always ask you first/.test(sh.textContent)&&sh.querySelectorAll("[data-trust]").length===2,"Activity: your switches, and the line that never changes");
 ok(/Added Flight to SFO/.test(sh.textContent)&&sh.querySelector('[data-aundo="a1"]')&&!sh.querySelector('[data-aundo="a2"]'),"what Yolkee did, Undo where it can be put back");
 const t=sh.querySelector('[data-trust="auto_cal_add"]');t.checked=false;t.dispatchEvent(new w.Event("change"));await W(200);
 ok((w.__p||[]).some(p=>p[0]==="/api/activity/trust"&&/"on":false/.test(p[1])),"a switch off: saved");
 sh.querySelector('[data-aundo="a1"]').click();await W(300);
 ok((w.__p||[]).some(p=>p[0]==="/api/activity/undo"&&/a1/.test(p[1])),"Undo: one tap");
 [...d.querySelectorAll(".sheet,.scrim")].forEach(x=>x.remove());
 w.eval("pluginsSheet()");await W(300);sh=top();
 ok(/From the Community/.test(sh.textContent)&&/Weekend Planner/.test(sh.textContent)&&/Add from a File/.test(sh.textContent)&&/can't run code/.test(sh.textContent),"Plugins: the community's, and add your own file");
 sh.querySelector('[data-pcat="weekend-planner"]').click();await W(200);
 const as=d.querySelector(".asheet");ok(as&&/It can: Search and read the web; Read your own things; Notifications/.test(as.textContent),"before adding: exactly what it can do");
 [...as.querySelectorAll("button")].find(b=>b.textContent==="Add").click();await W(500);
 ok((w.__p||[]).some(p=>p[0]==="/api/plugins"&&/weekend-planner/.test(p[1]))&&/Yours/.test(top().textContent),"Add → it's yours, with an on/off switch");
 w.location.hash="#/chat";await W(800);
 ok(w.eval("askAll().some(a=>a.label==='Plan My Weekend')"),"its ask joins the one-tap asks on Home");
 console.log(errs.length?"errors: "+JSON.stringify(errs):"all good");process.exit(0);})();
