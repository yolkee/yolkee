process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[],mac_icons:["mail","shortcuts","siri","settings"]},
 "/api/siri/shortcut":{url:"/s.shortcut"},"/api/siri/shortcut/mac":{ok:true},"/api/siri":{url:"https://m.ts.net/hook/ask/x",always:["Lights"]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.open=()=>({});
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push(p);const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2000);const w=dom.window,d=w.document;
  await w.siriSheet();await W(200);
  console.log("siri steps:",d.querySelectorAll(".sheet .hs-steps li").length);
  d.querySelector("#siriAdd").click();await W(200);console.log(posts.includes("/api/siri/shortcut/mac")?"opened on Mac":"Error: add did nothing");
  console.log(d.querySelector(".qr-box")?"Error: qr shown on Mac":"no qr");
  console.log(/Add Shortcut on your Mac/.test(d.querySelector("#siriAdd").textContent)?"says click Add":"Error: no hint");
  d.querySelector("#siriHand").click();await W(200);console.log(d.querySelector("#siriCopy")?"hand ok":"Error: no hand sheet");
  d.querySelector("#siriNew").click();await W(200);console.log(d.querySelector(".asheet, .action-sheet, .as")||d.body.innerHTML.includes("Make a New Link")?"new link ok":"Error: new link did nothing");
  w.appleAiSheet();await W(200);console.log("apple steps:",[...d.querySelectorAll(".sheet")].pop().querySelectorAll(".hs-steps li").length);
  console.log("errors:",errs);process.exit(0);})();
