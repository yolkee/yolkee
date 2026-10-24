// Local AI: the best model for this Mac on top, three short tiers below, each model one name and one fact. No paragraphs.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const LA=JSON.parse(fs.readFileSync(process.argv[3]||__dirname+"/data/localai_8gb.json","utf8"));
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/localai":LA};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document;dom.window.localAiSheet([]);await W(800);const t=d.querySelector(".sheet").textContent;
 ok(/Light · 8 GB/.test(t)&&/Everyday · 16 GB/.test(t)&&/Strong · 32 GB\+/.test(t),"three tiers");
 ok(/Best for this 8 GB Mac · passed 5\/8 tests/.test(t),"one line: this Mac, and how the one in use did");
 ok(/Needs 32 GB/.test(t),"each model marked for this Mac");
 const big=[...d.querySelectorAll(".la-m.no")];ok(big.length&&big.every(r=>!r.querySelector("[data-lainst]")),"too big: no Install button");
 const W_=x=>x.split(/\s+/).filter(w=>/[A-Za-z0-9]/.test(w)).length, words=W_(t);
 ok(words<=110,`few words (${words}): names, sizes and one line, no paragraphs`);
 ok(![...d.querySelectorAll(".sheet small,.sheet p")].some(e=>W_(e.textContent)>9),"no line longer than nine words");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
