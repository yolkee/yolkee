// Home: when "let me get to know you" is decided only after Home is on screen (first launch, slow Mac), Right Now
// doesn't pop in above Ask and push Home down; the row is there the next time Home is drawn.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let knowAt=0;   // when the answer about how well Yolkee knows you comes back
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/home":{greeting:"Good morning",line:"",items:[],people:[]},"/api/identity/knowledge":{percent:10,topics:[],facts:0},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];
    if(p==="/api/identity/knowledge")await new Promise(r=>setTimeout(r,Math.max(0,knowAt-Date.now())));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
knowAt=Date.now()+4000;   // Home is drawn and settled well before this
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window,v=d.querySelector("#v-chat");
 const heads=()=>[...v.querySelectorAll("h3")].map(x=>x.textContent.trim());
 const first=heads();ok(first.includes("Ask Yolkee")&&!first.includes("Right Now"),"Home is on screen, no Right Now yet: "+first.join(", "));
 const seen=[];const mo=new w.MutationObserver(()=>seen.push(heads().join(",")));mo.observe(v,{childList:true,subtree:true});
 await W(2500);mo.disconnect();
 ok(!seen.some(h=>/Right Now/.test(h)),"the answer comes in late: nothing pops in above Ask");
 ok(w.localStorage.getItem("yolkee.fyKnow")==="1","…it's kept for next time");
 w.location.hash="#/inbox";await W(400);w.location.hash="#/chat";await W(800);
 ok(/Get to Know You/.test(d.querySelector("#forYou")?.textContent||""),"next time Home is drawn: the row is there");
 console.log(errs.length?"errors: "+JSON.stringify(errs):"all good");process.exit(0);})();
