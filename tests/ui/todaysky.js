// Home: the Today card is the sky where you are (time of day from sunrise and sunset, and the weather), dark
// skies get white text, and Right Now rows stay one name and one short fact.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const run=async(wx,hour=13)=>{   // the page's clock is pinned to `hour` today, so the test never depends on when it runs
  const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
  const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},
   "/api/home":{greeting:"Hi",line:"",slot:"afternoon",weather:wx},
   "/api/suggest":{items:[{id:"r",kind:"reply",label:"Reply to Dana",why:"Asks you to sign the lease by Friday",prompt:"x"}]}};
  const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
   beforeParse(w){const D=w.Date,t0=new D();t0.setHours(hour,0,0,0);const off=t0.getTime()-D.now();
    w.Date=class extends D{constructor(...a){a.length?super(...a):super(D.now()+off);}static now(){return D.now()+off;}};
    w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
    w.fetch=async(u)=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
    w.EventSource=class{close(){}addEventListener(){}};}});
  await new Promise(r=>setTimeout(r,2800));return dom.window;};
const SUN=["06:30","18:00"];
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{
 let w=await run({place:"Springfield",now:41,unit:"°F",sky:"light rain",high:50,low:39,rain:80,sun:SUN},22);
 let t=w.document.querySelector("#today");
 ok(t&&/ph-night/.test(t.className)&&/sk-rain/.test(t.className),"after sunset in the rain: a rainy night sky");
 ok(/td-dark/.test(t.className),"…with white text");
 ok(/41/.test(t.querySelector(".td-t").textContent)&&/Light rain/.test(t.textContent),"the weather is a proper block: temperature and sky");
 w=await run({place:"Springfield",now:62,unit:"°F",sky:"clear",high:64,low:50,rain:0,sun:SUN},13);
 t=w.document.querySelector("#today");
 ok(/sk-clear/.test(t.className)&&!/ph-night/.test(t.className)&&!/td-dark/.test(t.className),"daytime and clear: a light sky, dark text");
 const me=t.querySelector(".td-top>.hello-me");
 ok(me&&me===t.querySelector(".td-top").firstElementChild&&w.getComputedStyle(me).float==="right"&&w.getComputedStyle(t.querySelector(".td-top")).display!=="flex",
  "Yolkee sits on the right and the words wrap around it, so the line under the greeting runs to the right edge");
 const W_=x=>x.split(/\s+/).filter(s=>/[A-Za-z0-9]/.test(s)).length;
 ok([...w.document.querySelectorAll("#forYou small,#today p,#today small")].every(e=>W_(e.textContent)<=9),"every line on Home is nine words or fewer");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
