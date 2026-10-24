// Searching from the field at the bottom looks on the Mac too: in Inbox, every email and text (not just what's on the
// page), in Notes every note (each once), in Finance all transactions. Each one found opens like it does on its page.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,gets=[];
const FOUND={inbox:[{kind:"email",id:"41",title:"Riverside Dental",sub:"Your cleaning on Friday",when:"Mon Oct 19 09:12"},
   {kind:"text",id:977,handle:"+15550100",title:"Sam Lee",sub:"see you at the dentist?",when:"Tue Oct 20 6:05 PM"}],
 notes:[{kind:"note",id:"n2",title:"Call the dentist",sub:"",when:"Oct 20"},{kind:"note",id:"n9",title:"Teeth plan",sub:"ask the dentist about…",when:"Oct 02"}],
 money:[{kind:"tx",id:"t1",title:"Riverside Dental",sub:"2026-10-02 · Medical",amount:120,tx:{id:"t1",name:"Riverside Dental",amount:120,date:"2026-10-02",category:"Medical"}}]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/mail-important":{items:[{id:"1",from:"Ann",subject:"Lunch",why:"Lunch on Sunday?",ts:now,src:"email"}]},
 "/api/notebook":{items:[{id:"n1",kind:"note",title:"Milk and eggs",preview:"",ts:now},{id:"n2",kind:"note",title:"Call the dentist",preview:"",ts:now}]},
 "/api/messages/thread":{with:"Sam Lee",handle:"+15550100",messages:[]},"/api/mail/41":{id:"41",from:"Riverside Dental",subject:"Your cleaning on Friday",body:"See you then."},
 "/api/money":{ready:true,flags:[],upcoming:[],totals:{cash:100,owed:20,invest:0},accounts:[],holdings:[],banks:[],env:"sandbox",month_total:0,month_spend:[],recent:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const s=String(u),p=s.split("?")[0];gets.push(s);
    const q=new URLSearchParams(s.split("?")[1]||"");
    const body=p==="/api/search"?{items:/dentist/i.test(q.get("q"))?FOUND[q.get("scope")]||[]:[]}:R[p]||{ok:true};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;let v=d.querySelector("#v-inbox");
 const inp=d.querySelector("#input"),type=async t=>{inp.value=t;inp.dispatchEvent(new w.Event("input",{bubbles:true}));await W(700);};
 await type("dentist");
 ok(gets.some(u=>/\/api\/search\?scope=inbox&q=dentist/.test(u)),"Inbox: typing below searches all your mail and texts on the Mac");
 const more=v.querySelector(".aa-more");
 ok(more&&/Mail and messages/.test(more.textContent)&&more.querySelectorAll(".row").length===2,"what's found sits under the title: the email and the text");
 ok(more&&v.querySelector(".large").nextElementSibling===more&&!v.querySelector(".aa-none"),"right under the title, and no 'No matches'");
 ok(/Mon Oct 19/.test(more.textContent)&&!/09:12/.test(more.textContent),"dates kept short");
 more.querySelectorAll(".row")[1].click();await W(500);
 ok(gets.some(u=>/\/api\/messages\/thread\?msg=977&who=%2B15550100/.test(u)),"tap the text → that conversation opens, at that message");
 d.querySelector("#layer").innerHTML="";
 await type("zzzz");ok(!v.querySelector(".aa-more")&&/No matches/.test(v.querySelector(".aa-none")?.textContent||""),"nothing anywhere → a quiet 'No matches'");
 await type("");ok(!v.querySelector(".aa-more")&&!v.querySelector(".aa-none"),"clear it → the page is back");
 w.location.hash="#/notes";await W(900);v=d.querySelector("#v-notes");
 await type("dentist");const nm=v.querySelector(".aa-more");
 ok(nm&&nm.querySelectorAll(".row").length===1&&/Teeth plan/.test(nm.textContent)&&!/Call the dentist/.test(nm.textContent),"Notes: notes that say it inside show too, each only once");
 await type("");w.location.hash="#/money";await W(1200);v=d.querySelector("#v-money");
 await type("dentist");const mm=v.querySelector(".aa-more");
 ok(mm&&/Transactions/.test(mm.textContent)&&/\$120/.test(mm.textContent),"Finance: every transaction, not just this month");
 mm.querySelector(".row").click();await W(400);ok(/Transaction/.test(d.querySelector("#layer").textContent),"tap → the transaction opens");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
