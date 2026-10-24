// Chats page: no pencil up top, and Clear sits at the bottom right (asks first). No Clear when there's nothing to clear.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[{id:1,title:"Calendar",preview:"Keep it tidy",updated_at:now}]},"/api/tabs":{order:[]},"/api/home":{items:[],people:[]},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/voice/settings":{voices:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chats",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 w.location.hash="#/chats";await W(900);
 ok(!d.querySelector("#navR #newBtn"),"no pencil at the top right");
 ok(!/Clear/.test(d.querySelector("#navL").textContent),"no Clear at the top left");
 const cb=d.querySelector("#v-chats #chatsClear");ok(cb&&cb.textContent==="Clear All","Clear All is on the page");
 const css=[...d.querySelectorAll("style")].map(s=>s.textContent).join("");
 ok(/#chatsClear\{position:fixed;right:16px;bottom:/.test(css),"pinned bottom right");
 cb.click();await W(300);ok(/Delete all conversations/.test(d.body.textContent),"asks before clearing");
 R["/api/chats"]={chats:[]};w.location.hash="#/inbox";await W(400);w.location.hash="#/chats";await W(900);
 ok(!d.querySelector("#chatsClear"),"no chats: no Clear");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
