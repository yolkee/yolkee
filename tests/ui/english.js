// The app is English everywhere, even on a Mac or iPhone set to another language: every date and time in English.
// (run with LANG=zh_CN.UTF-8 to make the default language Chinese)
if(!String(process.env.LC_ALL||"").startsWith("zh")){const r=require("child_process").spawnSync(process.execPath,process.argv.slice(1),
  {env:{...process.env,LANG:"zh_CN.UTF-8",LC_ALL:"zh_CN.UTF-8"},stdio:"inherit"});process.exit(r.status||0);}   // a Chinese-language machine
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const now=Date.now()/1000;
const DEV={on:true,here:true,repo:"/Users/me/src/yolkee",build:"dev-abc",ready:0,job:null,app:true,auto:false,history:[{at:now-3600,build:"dev-a",head:"abc1234",changes:["Shorter news cards"],by:"auto"}],last:{at:now-3600,backup:"/x"},
 items:[{chat:13,title:"Shorter news cards",status:"done",started:now-1500,updated:now-600,finished:now-600,summary:"",installed:true}]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/dev":DEV};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/dev",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2600);const d=dom.window.document,w=dom.window;
 const cjk=/[一-鿿]/;
 ok(!cjk.test(new w.Date().toLocaleDateString(undefined,{month:"long",weekday:"short"})),"a date with no language given is English");
 ok(!cjk.test(new w.Date().toLocaleString())&&!cjk.test(new w.Intl.DateTimeFormat(undefined,{month:"long"}).format(new w.Date())),"…every way of writing a date");
 d.querySelector("#dvVer").click();await W(300);const vs=[...d.querySelectorAll(".sheet")].pop();vs.querySelector("[data-dvv]").click();await W(200);
 const t=[...d.querySelectorAll(".sheet")].pop().textContent+d.querySelector("#v-dev").textContent;
 ok(!cjk.test(t),"Developer and its Version sheet: no Chinese ("+(t.match(/[一-鿿].{0,10}/)||[""])[0]+")");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
