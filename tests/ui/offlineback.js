// "Offline" never sticks: when one request falls back to what the phone kept (the Mac was restarting, Tailscale
// was slow), the page checks the Mac again by itself and shows it On as soon as it answers.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{const vc=new VirtualConsole();let pings=0;
  const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/home":{greeting:"Hi"}};
  const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
   beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
    w.fetch=async(u)=>{const p=String(u).split("?")[0];if(p==="/api/ping")pings++;
      const saved=p==="/api/home"&&w.__savedOnce&&!(w.__savedOnce=0);   // the iPhone app answers once from its kept copy
      return {ok:true,status:200,headers:{get:h=>saved&&/saved/i.test(h)?String(Date.now()-6e4):"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
    w.EventSource=class{close(){}addEventListener(){}};}});
  const w=dom.window,wait=ms=>new Promise(r=>setTimeout(r,ms));
  await wait(2500);ok(w.eval("S.online")===true,"the Mac answers: On");
  w.__savedOnce=1;await w.eval("api('/api/home')");
  ok(w.eval("S.online")===false,"one answer from the kept copy: Offline for now");
  const before=pings;await wait(3000);
  ok(pings>before,"…the page checks the Mac again by itself, without waiting for a restart");
  ok(w.eval("S.online")===true,"…and shows it On again once it answers");
  console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
