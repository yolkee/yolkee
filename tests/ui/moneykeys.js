// Finance: no empty months before your bank's data starts, no "2 years" talk; saved Plaid keys are hidden and locked until Edit; no Sandbox.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000, mo=new Date().toISOString().slice(0,7);
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/money":{ready:true,flags:[],upcoming:[],totals:{cash:100,owed:20,invest:0},accounts:[],holdings:[],banks:[{item:"b",institution:"Chase",status:"ok",synced:now,short:true,since:mo+"-01"}],env:"production",month_total:10,month_spend:[],recent:[]},
 "/api/money/month":{month:mo,first:mo,total:120,prev_total:null,budget:0,categories:[{category:"Food",total:120,prev:null,avg3:0}],merchants:[],daily:{},history:[{month:mo,total:120}]},
 "/api/money/tx":{items:[],total:0},"/api/money/subscriptions":{items:[]}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/money",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body]);
    const body=R[p]||{ok:true};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document;const v=d.querySelector("#v-money");
 ok(!/2 years|Last 6 months|last month/.test(v.textContent),"no '2 years', no empty months, no 'vs last month' before your data starts");
 ok(v.querySelector("#spPrev")?.style.visibility==="hidden","can't go back to months with no data");
 v.querySelector("[data-bank]").click();await W(300);
 ok(!/2 Years|90 days/.test(d.body.textContent),"bank: no 'bring in 2 years'");
 d.querySelectorAll(".scrim").forEach(x=>x.click());await W(200);
 ok(/Saved ✓/.test(v.textContent)&&!/Sandbox/.test(v.textContent),"Plaid Keys: Saved ✓, no Sandbox");
 v.querySelector("#plKeys").click();await W(300);
 const sh=d.querySelector(".sheet"),id=sh.querySelector("#plId"),r=sh.querySelector(".navbtn.r");
 ok(id.disabled&&/•/.test(id.value)&&r.textContent==="Edit"&&!/Sandbox/.test(sh.textContent),"saved keys: hidden dots, locked, Edit top-right");
 r.click();await W(200);
 ok(!id.disabled&&id.value===""&&r.textContent==="Save"&&d.querySelector(".sheet")===sh&&!posts.length,"Edit → fields open, Save; nothing sent yet");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
