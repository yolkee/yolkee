// Inbox: tap any email or text and it opens right there (the whole thing); every email and text has Reply; Reply names the exact person.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const asked=[];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/mail-important":{items:[{id:"11",from:"Ann <a@x.org>",subject:"Lunch",why:"Asks about lunch",ts:now,src:"email"},
   {id:"t5",from:"Sam",handle:"+15555550002",why:"Dinner tonight?",ts:now,src:"text"}],stats:{seen:5,kept:2,filtered:2,checked:now}},
 "/api/mail-log":{items:[{id:"11",src:"email",from:"Ann",subject:"Lunch",state:"kept",ts:now},{id:"t5",src:"text",from:"Sam",handle:"+15555550002",why:"dinner",state:"kept",ts:now},
   {id:"t6",src:"text",from:"Bank",handle:"72000",why:"code",state:"filtered",ts:now}],kept:2,filtered:1},
 "/api/mail/11/link":{url:"message://%3Cabc@x.org%3E"},
 "/api/mail/90":{subject:"Lab sync",from:"Wang <w@x.org>",date:"Today",body:"Join https://example.zoom.us/j/9381",actions:[{kind:"join",url:"https://example.zoom.us/j/9381",label:"Join Zoom",app:"Zoom"},{kind:"code",value:"482913",label:"Copy 482913"}]},
 "/api/mail/77":{subject:"Contract",from:"Me",date:"Mon",body:"Did you get a chance to sign the contract?"},
 "/api/mail/11":{subject:"Lunch",from:"Ann <a@x.org>",date:"Today",body:"Hi!\n\nThe full email body that the Inbox row didn't show.\n\nOn Mon, Oct 12, 2026 at 9:00 AM Me <me@x.org> wrote:\n> earlier stuff"},
 "/api/messages/thread":{with:"Sam Park",handle:"+15555550002",group:false,messages:[{from:"Sam Park",when:"5 min ago",text:"Dinner tonight?"},{from:"me",when:"now",text:"Sure"}]},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/home":{items:[],people:[{id:"fu-e77",kind:"followup",who:"Lee",text:"No reply yet · 3 days · Contract",contact:"lee@x.org",channel:"email",mid:"77",about:"Contract"},{id:"fu-t88",kind:"followup",who:"Kim",text:"No reply yet · 2 days",contact:"+15555550003",channel:"text",about:"Free Friday?"}]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const full=String(u),p=full.split("?")[0];if(p==="/api/tasks"&&o&&o.body)asked.push(JSON.parse(o.body).prompt||o.body);
    if(p==="/api/messages/thread")asked.push("thread:"+full);
    const k=Object.keys(R).filter(x=>p===x||p.startsWith(x+"/")&&false).sort((a,b)=>b.length-a.length)[0]||Object.keys(R).find(x=>p===x);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;w.location.hash="#/inbox";await W(1200);
 const rows=[...d.querySelectorAll("#needsYou .ny-row")].filter(r=>r.querySelector('[data-mid],[data-th]'));ok(rows.length===2,"two rows: an email and a text");
 ok(rows.every(r=>r.querySelector('[aria-label="Reply"]')),"every email and text has Reply");
 // waiting on someone: tap opens what you sent, with Follow Up in the same thread
 d.querySelector('#needsYou [data-fuopen="fu-e77"]').click();await W(500);
 let s0=d.querySelector("#layer .sheet");ok(s0&&/sign the contract/.test(s0.textContent)&&/Follow Up/.test(s0.querySelector("[data-mreply]").textContent),"tap a no-reply email: your email opens, with Follow Up");
 s0.querySelector("[data-mreply]").click();await W(900);ok(asked.some(a=>/reply_to 77/.test(a)),"Follow Up replies in that same email thread");
 w.location.hash="#/inbox";await W(900);
 d.querySelector('#needsYou [data-fuopen="fu-t88"]').click();await W(500);
 ok(asked.some(a=>/thread:.*msg=88/.test(a)),"tap a no-reply text: opens that exact conversation");
 s0=d.querySelector("#layer .sheet");ok(s0&&/Follow Up/.test(s0.textContent),"…with Follow Up");s0.querySelector(".navbtn.l").click();await W(300);
 // tap the email: it opens here, all of it
 d.querySelector('#needsYou [data-mid="11"]').click();await W(500);
 let sh=d.querySelector("#layer .sheet");ok(sh&&/full email body/.test(sh.textContent),"tap an email: the whole email opens");
 ok(sh.querySelectorAll(".rd-body > p").length===2&&sh.querySelector(".rd-quote")&&!/earlier stuff/.test([...sh.querySelectorAll(".rd-body > p")].map(p=>p.textContent).join("")),"paragraphs; the quoted history folds away");
 ok(sh.querySelector("[data-mreply]")&&sh.querySelector(".rd-app")?.getAttribute("href")?.startsWith("message://")&&sh.querySelector(".rd-app .src-ic"),"…with Reply and Open in Mail");
 sh.querySelector(".navbtn.l").click();await W(300);
 // tap the text: the conversation opens
 const tx=d.querySelector('#needsYou [data-th="+15555550002"]');ok(!!tx,"a text row is tappable");tx.click();await W(500);
 sh=d.querySelector("#layer .sheet");ok(sh&&/Dinner tonight\?/.test(sh.textContent)&&sh.querySelectorAll(".tx-b").length===2,"tap a text: the conversation opens");
 ok(/Sure/.test(sh.querySelectorAll(".tx-b")[0].textContent),"newest message first, older ones below");
 ok(asked.some(a=>/thread:.*msg=5&who=%2B15555550002/.test(a)),"it asks for that exact message and number, not just a name");
 ok(sh.querySelector('a[href="sms:+15555550002"]'),"…with Open in Messages");
 sh.querySelector("[data-treply]").click();await W(900);
 ok(asked.some(a=>/messages_read who="\+15555550002"/.test(a)),"Reply from the conversation names the exact Sam");
 // the Today log: every email/text opens and has Reply
 w.location.hash="#/inbox";await W(800);w.eval("mailLogSheet()");await W(500);
 sh=d.querySelector("#layer .sheet");const lr=sh?.querySelectorAll("[data-lreply]").length;ok(lr===3,"Today: Reply on every email and text ("+lr+")");
 ok(sh.querySelectorAll("[data-th]").length===2&&sh.querySelectorAll("[data-mid]").length===1,"Today: every row opens");
 [...d.querySelectorAll("#layer .navbtn.l")].forEach(b=>b.click());await W(400);
 w.eval("mailSheet('90')");await W(500);sh=[...d.querySelectorAll("#layer .sheet")].pop();
 const ja=sh?.querySelector(".rd-act.join");ok(ja&&ja.getAttribute("href")==="https://example.zoom.us/j/9381"&&/Join Zoom/.test(ja.textContent),"an email with a meeting link: Join Zoom, one tap, above the text");
 ok(sh.querySelector('.rd-act.code[data-copy="482913"]'),"…and a code to copy");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
