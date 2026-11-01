// After Yolkee read something private (your calendar), a hotel or flight search shows a card with exactly what goes
// to the app; Send sends it (Face ID if it's on), Don't Send keeps it here.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];const b=o&&o.body?JSON.parse(o.body):{};if(o&&o.method&&o.method!=="GET")posts.push([p,b]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true,message:"Sent to trivago."}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2200);const d=dom.window.document,w=dom.window;
  const box=d.createElement("div");box.id="tbox";d.body.appendChild(box);
  const a=`{id:5,kind:"app_share",hash:"h5h5h5h5h5h5h5h5h5",status:"pending",payload:{app:"trivago",app_name:"trivago",tool:"trivago-accommodation-search",what:["query: Copley Square, Boston","arrival: 2026-11-17","departure: 2026-11-19"]}}`;
  box.innerHTML=w.eval(`card(${a},"")`);w.eval(`bindCards(document.getElementById("tbox"),()=>{})`);
  const c=box.querySelector('[data-kind="app_share"]');
  ok(c&&/Send this to trivago\?/.test(c.textContent)&&/Copley Square/.test(c.textContent)&&/2026-11-17/.test(c.textContent),"the card shows exactly what would go to trivago");
  ok(c.querySelector('[data-act="approve"]')?.textContent==="Send"&&c.querySelector('[data-act="reject"]')?.textContent==="Don't Send","Send or Don't Send");
  c.querySelector('[data-act="approve"]').click();await W(300);
  ok(posts.some(p=>p[0]==="/api/approvals/5/approve"&&p[1].hash==="h5h5h5h5h5h5h5h5h5"),"Send: approved, and the search goes ahead in the same chat");
  box.innerHTML=w.eval(`card({...${a},status:"used"},"")`);
  ok(/trivago · Sent/.test(box.textContent)&&!box.querySelector("[data-act]"),"afterwards: Sent, no buttons");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
