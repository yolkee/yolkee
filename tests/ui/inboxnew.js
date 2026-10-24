// Inbox: the red number counts new mail/texts/calls only, each new one has a red dot, and the dot (and the count)
// goes away when you open that item or act on it — not just because you looked at Inbox.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[{chat_id:3,n:1,kinds:["send_email"]}],pending:1},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/mail-log":{items:[],today:{filtered:0,in:2,for_you:2}},"/api/feed":{items:[]},"/api/send-from":{mail:[],texts:[]},
 "/api/mail-important":{items:[{id:"11",from:"Ann <a@x.org>",subject:"Lunch",why:"Asks about lunch",ts:now,src:"email"},{id:"t:5",from:"Bob",handle:"+15550001111",why:"Running late",ts:now,src:"text"},
  {id:"p1",from:"Pat",subject:"Old",why:"Pinned",ts:now-9e4,src:"email",pinned:true},
  ...Array.from({length:8},(_,i)=>({id:"o"+i,from:"Old "+i,subject:"x",why:"x",ts:now-2e5-i,src:"email"}))]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.localStorage.setItem("yolkee.seenNY",JSON.stringify(["o0","o1","o2","o3","o4","o5"]));   // o6, o7: new but below the list
  Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3500);const d=dom.window.document,w=dom.window;const badge=()=>d.querySelector("#inboxBadge");
 ok(!badge().hidden&&badge().textContent==="2","the red number counts the 2 new messages you can see (not pinned ones, not ones below the list, not the draft in a chat)");
 ok(d.querySelectorAll(".ny-row.new").length===2,"each new one has a red dot");
 await W(2000);ok(d.querySelectorAll(".ny-row.new").length===2&&badge().textContent==="2","just looking at Inbox doesn't clear them");
 d.querySelector('[data-ny="11"] .ny-done').click();await W(300);
 ok(badge().textContent==="1","act on one (✓): the count drops to 1");
 const bob=d.querySelector('[data-ny="t:5"]');ok(bob&&bob.classList.contains("new"),"the other is still new");
 bob.querySelector(".ny-open").click();await W(400);
 ok(badge().hidden,"open it: nothing new left");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
