// Never a blank screen: a page whose app code doesn't start reloads fresh once, then shows Reload and tells the Mac.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const good=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const broken=good.replace("window.__ykReady=1;","window.__ykReady=1;const x={a:1,   // a comment that ate the rest b:2};");
const run=async(html,pre)=>{const vc=new VirtualConsole();const posts=[];
  const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]}};
  const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
   beforeParse(w){if(pre)w.sessionStorage.setItem("yolkee.bootTry","1");w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
    w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push(p+" "+o.body);return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
    w.EventSource=class{close(){}addEventListener(){}};}});
  await new Promise(r=>setTimeout(r,8500));return {d:dom.window.document,w:dom.window,posts};};
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{
 let r=await run(good);ok(r.w.__ykReady&&!r.d.querySelector("#bootFail"),"a working page: nothing extra");
 r=await run(broken,true);ok(!!r.d.querySelector("#bootFail")&&/Reload/.test(r.d.querySelector("#bootFail").textContent),"a page that can't start: a Reload button, not a blank screen");
 ok(r.posts.some(p=>/client-log/.test(p)&&/didn't start/.test(p)),"…and the Mac's log says so");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
