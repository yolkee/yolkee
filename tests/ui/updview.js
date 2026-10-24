// An update: a calm full screen (your agent inside a progress ring, the step, the percent); Keep Using tucks it into a
// small island at the top; tap the island to see it again; restarting shows full; done, it fades away.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];let b={ok:true};if(p==="/api/ping")b={ok:true,authed:true};
    else if(p==="/api/state")b={ais:["claude"],agent:{name:"Pumpkin"},start_done:true,onboarded:true,waiting:[]};else if(p.startsWith("/api/chats"))b={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>b};};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
 w.eval('updShow({kind:"update",step:"Running the tests",pct:42})');
 const v=d.querySelector("#updView");
 ok(v&&/taking a short break/.test(v.textContent)&&/Back in a minute/.test(v.textContent)&&/42%/.test(v.textContent)&&v.querySelector(".uv-ring .fg"),"full screen: it's taking a short break, ring, percent");
 ok(!d.querySelector("#updPill"),"no floating card");
 v.querySelector(".uv-hide").click();await W(500);
 const isl=d.querySelector("#updIsland");ok(isl&&/42%/.test(isl.textContent)&&!d.querySelector("#updView"),"Keep Using: a small island at the top");
 w.eval('updShow({kind:"update",step:"Copying",pct:80})');ok(/80%/.test(d.querySelector("#updIsland").textContent),"the island keeps counting");
 isl.click();await W(50);ok(d.querySelector("#updView")&&/80%/.test(d.querySelector("#updView").textContent),"tap it: full again");
 d.querySelector(".uv-hide").click();await W(500);
 w.eval('updShow({kind:"update",step:"Restarting",pct:98,restarting:true})');await W(50);
 const r=d.querySelector("#updView");ok(r&&/waking up/.test(r.textContent)&&r.querySelector(".uv-ring.spin")&&r.querySelector(".uv-hide").hidden,"restarting: full screen, spinning, nothing to tap");
 w.eval("updShow(null)");await W(600);ok(!d.querySelector("#updView")&&!d.querySelector("#updIsland"),"done: it fades away");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
