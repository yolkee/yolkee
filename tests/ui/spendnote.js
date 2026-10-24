// Spending: the total says what it leaves out and why (card payments, transfers) and what refunds took off.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const today=new Date().toISOString().slice(0,10), mo=today.slice(0,7);
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/money/month":{month:mo,total:6049.12,prev_total:4454.54,budget:0,history:[{month:mo,total:6049.12}],daily:{},categories:[{category:"Loans",total:509.04,prev:0}],merchants:[],
   refunds:10,left_out:{card_payments:1501.05,transfers:0,income:2596.9}},
 "/api/money/tx":{items:[],total:0,categories:[]},"/api/money/subscriptions":{items:[]},
 "/api/money":{ready:true,flags:[],upcoming:[],totals:{cash:100,owed:20,invest:0},accounts:[],holdings:[],banks:[{item:"b",institution:"Bank",status:"ok",synced:now}],env:"sandbox",month_total:6049.12,month_spend:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/money",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document;const n=d.querySelector("#spendBox .sp-note");
 ok(n&&/\$1,501 in card payments isn't counted/.test(n.textContent),"card payments: left out, and why");
 ok(n&&/\$10 in refunds is taken off/.test(n.textContent),"refunds: taken off");
 ok(n&&!/moved between/.test(n.textContent)&&!/income/i.test(n.textContent),"nothing to say about transfers: not said");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
