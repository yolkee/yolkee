// Out and about, the Mac out of reach for a moment: the app opens at once with what it kept (never "Hi, I'm Yolkee,
// what should I call you?"), says it's reconnecting, and catches up by itself as soon as the Mac answers.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let reachable=false,pings=0;const t0=Date.now();
const ST={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":ST,"/api/chats":{chats:[]},"/api/tabs":{order:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.localStorage.setItem("yolkee.st",JSON.stringify(ST));w.localStorage.setItem("yolkee.wasAuthed","1");   // opened before, at home
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=(u,o)=>{const p=String(u).split("?")[0];if(p==="/api/ping")pings++;
    if(!reachable)return new Promise((_,no)=>{setTimeout(()=>no(new TypeError("Load failed")),p==="/api/ping"?400:50);});   // Tailscale still waking up
    return Promise.resolve({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))});};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3200);const d=dom.window.document;const seen=()=>[...d.querySelectorAll("main.view:not([hidden]),#offline:not([hidden])")].map(e=>e.textContent).join(" "); ok(!/What should I call you/.test(seen())&&d.querySelector("#v-chat:not([hidden])"),"away from the Mac: never the first-run 'What should I call you?'");
 ok(!d.querySelector("#v-login:not([hidden])")&&!d.querySelector("#v-start:not([hidden])"),"…not the sign-in or setup screens either");
 ok(/Connecting/.test(seen()+" "+(d.querySelector("#navSub em")?.textContent||"")),"says it's connecting");
 const n=pings;await W(5000);ok(pings>n,"keeps trying every few seconds (not every 30)");
 reachable=true;await W(9000);
 ok(!/Reconnecting to your Mac/.test(seen()),"the Mac answers: back by itself");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
