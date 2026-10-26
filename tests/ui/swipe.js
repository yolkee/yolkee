// Swipe left turns to the next tab in the bar (the last goes round to the first); swipe right opens the drawer. No history to swipe through.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const T=(type,el,x,y)=>{const t={clientX:x,clientY:y,target:el,identifier:1};const e=new w.Event(type,{bubbles:true,cancelable:true});
   e.touches=type==="touchend"?[]:[t];e.changedTouches=[t];el.dispatchEvent(e);};
 const swipe=async(el,x0,x1)=>{T("touchstart",el,x0,300);T("touchmove",el,(x0+x1)/2,302);T("touchmove",el,x1,303);T("touchend",el,x1,303);await W(250);};
 const css=html.match(/<style[^>]*>([\s\S]*?)<\/style>/g).join("");
 ok(!/slide-l|slide-r|slideL|slideR|scroll-snap-type:\s*x[^}]*\}[^{]*\.view/.test(css),"no page-turn animations left");
 ok(/overscroll-behavior-x:none/.test(css),"the page itself never rubber-bands sideways");
 w.location.hash="#/home";await W(900);
 const vt=d.querySelector("#v-chat");ok(vt&&!vt.hidden,"on Home");
 const bar=w.eval("phoneBar()");
 await swipe(vt.querySelector(".hello")||vt,300,80);
 ok(/^#\/chat\//.test(w.location.hash)&&!d.querySelector("#drawer.open")&&!d.querySelector("#layer").children.length,"swipe left on Home: the next tab (Chat): "+w.location.hash);
 ok(!vt.style.transform&&![...vt.querySelectorAll("*")].some(n=>/translateX/.test(n.style.transform||"")),"nothing slid sideways");
 w.location.hash="#/"+bar[bar.length-1];await W(600);
 await swipe(d.querySelector("#v-"+bar[bar.length-1])||d.body,300,80);
 ok(w.location.hash==="#/"+bar[0],"swipe left on the last tab (More): back round to the first ("+w.location.hash+")");
 w.location.hash="#/inbox";await W(600);const v=d.querySelector("#v-inbox");
 await swipe(v.querySelector(".large")||v,60,300);
 ok(d.querySelector("#drawer.open"),"swipe right opens the drawer");
 const dr=d.querySelector("#drawer");T("touchstart",dr,300,300);T("touchend",dr,80,300);await W(300);
 ok(!d.querySelector("#drawer.open"),"swipe left closes it");
 // tabs and links replace the page, so the browser has no history to page through
 const h0=w.history.length;   // counted here: the test's own jumps above (location.hash=…) are history too
 for(const k of ["calendar","health","chat","inbox"]){d.querySelector(`.tabs .tab[data-tab="${k}"]`)?.click();await W(200);}
 ok(w.location.hash==="#/inbox","tab taps still navigate");
 ok(w.history.length===h0,"no history stacked by tab taps ("+h0+"→"+w.history.length+")");
 w.eval('nav("#/chats")');await W(600);ok(w.location.hash==="#/chats","nav() goes");
 const row=d.querySelector("#v-chats .swipe[data-id] .front")||d.querySelector(".swipe[data-id] .front");
 if(row){const h0=w.location.hash;await swipe(row,300,60);
  ok(/translateX\(-84px\)/.test(row.style.transform||"")&&row.parentElement.classList.contains("open")&&row.parentElement.querySelector(".del"),"swipe a chat left: Delete shows");
  ok(w.location.hash===h0&&!d.querySelector("#drawer.open"),"…and the page doesn't move");
  row.click();await W(300);ok(!row.parentElement.classList.contains("open"),"tap the row: it closes again");
  T("touchstart",row,200,300);await W(600);T("touchend",row,200,300);await W(200);
  ok(/Delete/.test(d.querySelector("#layer")?.textContent||""),"long-press a chat: Delete");}
 else ok(false,"chat list row found");
 // Inbox → Reply: Yolkee is told exactly which Sam
 {const q=w.eval('replyAsk("Sam","+15555550002")');ok(/messages_read who="\+15555550002"/.test(q)&&/don't ask which one/.test(q),"Reply from Inbox names the exact person");
  ok(!/messages_read/.test(w.eval('replyAsk("Sam","")')),"no number: plain ask");}
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
