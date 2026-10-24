// Email draft card → Edit: change who it goes to (✕ to drop someone, type to add), Cc and Subject, without talking to Yolkee.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/approvals/9/edit":{ok:true,id:9,hash:"h2h2h2h2h2h2h2h2h2"},"/api/approvals/9/approve":{ok:true,message:"Email sent"}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2200);const d=dom.window.document,w=dom.window;
 const box=d.createElement("div");box.id="tbox";d.body.appendChild(box);
 box.innerHTML=w.eval(`card({id:9,kind:"send_email",hash:"h1h1h1h1h1h1h1h1h1",status:"pending",from:"me@icloud.com",payload:{to:["sam@example.com","amy@example.com"],subject:"Dinner",body:"See you at 7"}},"")`);
 w.eval(`bindCards(document.getElementById("tbox"),()=>{})`);
 const c=box.querySelector(".card");c.querySelector('[data-act="revise"]').click();await W(200);
 const ek=c.querySelector(".ed-kv");ok(ek&&ek.querySelectorAll('[data-f="to"] i').length===2&&c.querySelector(".ed-subj").value==="Dinner","Edit: To as chips, Subject editable");
 ek.querySelector('[data-rm="to|0"]').click();await W(50);
 ok(c.querySelectorAll('.ed-kv [data-f="to"] i').length===1&&!/sam@/.test(c.querySelector('.ed-kv [data-f="to"]').textContent),"tap × : Sam is off the list");
 const add=c.querySelector('.ed-kv [data-add="cc"]');add.value="boss@example.com";add.dispatchEvent(new w.KeyboardEvent("keydown",{key:"Enter"}));await W(50);
 ok(/boss@example\.com/.test(c.querySelector('.ed-kv [data-f="cc"]').textContent),"type an address: added to Cc");
 c.querySelector(".ed-subj").value="Dinner tonight";c.querySelector('[data-ed="send"]').click();await W(500);
 const e=posts.find(p=>p[0]==="/api/approvals/9/edit"),b=e&&JSON.parse(e[1]);
 ok(b&&b.to.join()==="amy@example.com"&&b.cc.join()==="boss@example.com"&&b.subject==="Dinner tonight"&&b.body==="See you at 7","Send: saved with the new recipients and subject");
 ok(posts.some(p=>p[0]==="/api/approvals/9/approve"),"…and sent, no chat needed");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
