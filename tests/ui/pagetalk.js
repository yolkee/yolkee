// Tap the message field on a page: the page fades into a chat, and Yolkee asks (after a moment of typing) what you'd like
// there. On a search page typing brings the page back so you see what matches; keyboard down → the page again.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true,build:"b1"},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2200);const d=dom.window.document,w=dom.window,inp=d.querySelector("#input");
 const pt=()=>d.querySelector("#pageTalk");
 inp.focus();await W(100);
 ok(pt()&&pt().classList.contains("on")&&d.body.classList.contains("pt-on"),"Inbox: tap the field → the page turns into a chat");
 ok(pt().querySelector(".dots3"),"…Yolkee is typing first");
 await W(800);ok(/email/.test(pt().textContent)&&/inbox/.test(pt().textContent)&&!pt().querySelector(".dots3"),"…then asks: an email, or something about your inbox ("+pt().textContent.trim()+")");
 inp.value="dentist";inp.dispatchEvent(new w.Event("input"));await W(50);
 ok(!pt().classList.contains("on"),"typing on a search page brings the page back, so you see what matches");
 inp.value="";inp.dispatchEvent(new w.Event("input"));await W(50);
 ok(pt().classList.contains("on")&&/inbox/.test(pt().textContent),"clear it: the question is back (no typing again)");
 inp.blur();await W(300);ok(!pt().classList.contains("on")&&!d.body.classList.contains("pt-on"),"keyboard down: the page again");
 w.location.hash="#/calendar";await W(400);inp.focus();await W(900);
 ok(pt().classList.contains("on")&&/coming up/.test(pt().textContent),"Calendar asks its own question");
 inp.blur();await W(300);w.location.hash="#/chat";await W(400);inp.focus();await W(200);
 ok(!pt().classList.contains("on"),"in a chat nothing changes");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
