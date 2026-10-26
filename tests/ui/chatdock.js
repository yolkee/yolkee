// The field is on every page (Home, Chat, Profile…), so you can ask from anywhere; what you were typing comes along.
// A group chat keeps its own field.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/home":{greeting:"Hi",line:""}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/main",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2600);const d=dom.window.document,w=dom.window;
 ok(d.body.classList.contains("chatdock")&&!d.querySelector("#composer").hidden,"chat screen: the field at the bottom, the tabs above it");
 const css=[...d.querySelectorAll("style")].map(s=>s.textContent).join("");
 ok(/body\.chatdock \.tabs\{bottom:calc\(env\(safe-area-inset-bottom\) \+ 8px \+ var\(--compH/.test(css),"the tabs ride just above the field");
 d.querySelector('.tabs .tab[data-tab="chat"]')?.click();await W(600);
 ok(/#\/chats/.test(w.location.hash)&&!d.querySelector("#toChats"),"the Chat tab, tapped again in Chat, opens your History (no History button at the top)");
 w.location.hash="#/chat/main";await W(600);
 w.location.hash="#/inbox";await W(900);
 ok(!d.querySelector("#composer").hidden&&d.body.classList.contains("chatdock")&&d.querySelector("#askFab").hidden,"another page: the field is there too (no extra Ask button)");
 d.querySelector("#input").value="what's on today?";
 w.location.hash="#/calendar";await W(900);
 ok(d.body.classList.contains("chatdock")&&!d.querySelector("#composer").hidden,"something typed: the field stays up on the next page");
 ok(d.querySelector("#input").value==="what's on today?","what you were typing comes along");
 d.querySelector("#input").value="";w.location.hash="#/home";await W(900);
 ok(!d.querySelector("#composer").hidden&&d.querySelector("#askFab").hidden,"Home: the brief, and the field to ask from");
 d.querySelector('.tabs .tab[data-tab="chat"]')?.click();await W(600);
 ok(/#\/chat\/main/.test(w.location.hash)&&!d.querySelector("#composer").hidden,"the Chat tab, from anywhere: your conversation");
 ok(/body\.chatdock \.view\{padding-bottom:calc\(var\(--compSpace/.test(css),"every page leaves room for the field");
 w.location.hash="#/group/g1";await W(900);
 ok(d.querySelector("#composer").hidden&&!d.body.classList.contains("chatdock"),"a group chat keeps its own field");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
