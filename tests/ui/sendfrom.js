// Inbox → Send From (under Filtered today): which address emails go out from, and how texts go; pick when there's more than one.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let SF={mail:[{name:"iCloud",email:"me@icloud.com"},{name:"Work",email:"me@stateu.edu"}],mail_from:"me@icloud.com",
  texts:[{id:"IM-1",kind:"iMessage",label:"me@icloud.com"},{id:"SMS-1",kind:"SMS",label:""}],text_from:"IM-1"};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[{chat_id:4,n:1,kinds:["send_email"]}]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/mail-important":{items:[]},"/api/mail-log":{items:[],today:{filtered:3,in:5,for_you:2}},"/api/feed":{items:[]}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET"){posts.push([p,o.body]);if(p==="/api/send-from")SF={...SF,...JSON.parse(o.body)};}
    const body=p==="/api/send-from"?SF:R[p]||{ok:true};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const d=dom.window.document,w=dom.window;const box=d.querySelector("#sendFrom");
 ok(box&&/Send From/.test(box.textContent)&&/me@icloud\.com/.test(box.querySelector("#sfMail").textContent),"Inbox shows which address emails go from");
 ok(/iMessage · me@icloud\.com/.test(box.querySelector("#sfText").textContent),"…and how texts go");
 const rec=d.querySelector("#mailRec"),pos=rec.compareDocumentPosition(box);ok(pos&4,"right under Filtered today");
 box.querySelector("#sfMail").click();await W(300);
 const b=[...d.querySelectorAll(".asheet button")].find(x=>/me@stateu\.edu/.test(x.textContent));ok(b,"more than one: pick from a list");b.click();await W(600);
 ok(posts.some(p=>p[0]==="/api/send-from"&&/stateu/.test(p[1])),"saved");
 ok(/me@stateu\.edu/.test(d.querySelector("#sfMail")?.textContent||""),"…and shown");
 d.querySelector("#sfText").click();await W(300);[...d.querySelectorAll(".asheet button")].find(x=>/SMS/.test(x.textContent)).click();await W(600);
 ok(posts.some(p=>p[0]==="/api/send-from"&&/SMS-1/.test(p[1]))&&/SMS · via your iPhone/.test(d.querySelector("#sfText").textContent),"texts: SMS through the iPhone");
 ok(!/to send/.test(d.querySelector("#needsYou").textContent),"no 'Email to send' in Inbox: drafts live in their chat");
 // a draft card says From
 const html2=w.eval(`card({id:1,kind:"send_email",hash:"h",status:"pending",from:"me@stateu.edu",payload:{to:["a@b.com"],subject:"Hi",body:"Hello"}},"")`);
 ok(/From<\/div><div>me@stateu\.edu/.test(html2),"email drafts show From");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
