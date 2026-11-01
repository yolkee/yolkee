// A web task in your Chrome says what's going on in the same four words as its tab group: Working · Needs you ·
// You're driving · Done. Take Over and Hand Back are one tap each (⌘. on the Mac does both), a purchase card says
// what, how much, which store and which card, and a finished task closes its tabs with one tap.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[],gets=[];
const msg={id:77,prompt:"Book the 8 AM nonstop SFO to JFK on Nov 20",label:"Book SFO → JFK",status:"running",source:"web",backend:"claude",thread_id:5,attachments:[],created_at:now-60,updated_at:now,error_code:null,error_text:"",result:"",error_detail:"",can_continue:false,
  steps:[{kind:"tool",text:"Open https://flights.example.org",ts:now-50},{kind:"tool",text:"Read the page",ts:now-10}],files:[],approvals:[]};
const BUY={id:31,task_id:77,kind:"purchase",status:"pending",hash:"hb",payload:{site:"Example Air",summary:"SFO → JFK · Thu, Nov 20 · 1 adult",total:"$248.40",page_total:"$248.40",url:"https://flights.example.org/checkout",card:"Visa •••• 4242"}};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/tabs":{order:[]},
 "/api/chrome":{connected:true,ready:true,use:true},"/api/chrome/hold":{ok:true},"/api/chrome/act":{ok:true,closed:2}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,JSON.parse(o.body||"{}")]);else gets.push(String(u));
    if(p.startsWith("/api/browser/taskshot"))return {ok:true,status:200,headers:{get:()=>"image/jpeg"},blob:async()=>new w.Blob(["x"])};
    let body=R[p]||{ok:true};if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"Book SFO → JFK"},messages:[msg]};else if(p.startsWith("/api/chats"))body={chats:[]};
    else if(p==="/api/chrome/url")body=/tabs=1/.test(String(u))?{url:"",tabs:2}:{url:"https://flights.example.org/checkout"};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;w.eval("S.chrome={connected:true,ready:true,use:true};renderChat()");await W(300);
 const ctl=()=>d.querySelector('[data-lwctl="77"]'),st=()=>ctl()?.querySelector("[data-lwst]");
 const words=new Set(["Working","Needs you","You're driving","Done"]);
 ok(st()?.textContent==="Working"&&ctl().querySelector("[data-lwtake]")?.textContent==="Take Over","working: the state chip says Working, one Take Over");
 ok(!d.querySelector("[data-liveweb] span,[data-liveweb] em"),"…the page itself carries no badge or caption");
 const key=()=>d.dispatchEvent(new w.KeyboardEvent("keydown",{key:".",code:"Period",metaKey:true,bubbles:true,cancelable:true}));
 key();await W(300);
 ok(posts.some(p=>p[0]==="/api/chrome/hold"&&p[1].on===true&&p[1].task===77),"⌘. takes over");
 ok(st()?.textContent==="You're driving"&&ctl().querySelector("[data-lwdone]")?.textContent==="Hand Back"&&ctl().querySelector("[data-lwform]"),"…You're driving, Hand Back and the typing bar");
 key();await W(300);
 ok(posts.filter(p=>p[0]==="/api/chrome/hold"&&p[1].on===false).length===1&&st()?.textContent==="Working","⌘. again hands it back: Working");
 ctl().querySelector("[data-lwtake]").click();await W(300);ctl().querySelector("[data-lwdone]").click();await W(300);
 ok(posts.filter(p=>p[0]==="/api/chrome/hold").length===4&&st()?.textContent==="Working","the buttons do the same, one tap each");
 // an OK it waits for: Needs you, and the card's button is the one to tap
 w.eval("S.msgs.forEach(m=>{if(m.id===77)m.approvals=["+JSON.stringify(BUY)+"]});renderChat()");await W(200);
 ok(st()?.textContent==="Needs you","waiting for your OK: Needs you");
 ok(!ctl().querySelector("[data-lwtake]").classList.contains("fill"),"…Take Over steps back (Place Order is the one to tap)");
 const c=d.querySelector('.card[data-kind="purchase"]'),kv=c?[...c.querySelectorAll(".buy-kv div")].map(x=>x.textContent):[];
 ok(c&&/SFO → JFK/.test(c.textContent)&&c.querySelector(".total")?.textContent==="$248.40","the purchase card: what, and how much");
 ok(kv.join("|")==="Store|flights.example.org|Card|Visa •••• 4242","…which store (its own address) and which card");
 ok(c.querySelector('[data-act="approve"]')?.textContent==="Place Order"&&c.querySelector(".trust"),"…Place Order, for exactly this order");
 ok(!/Total read from/.test(c.textContent),"…no small print");
 // done: its tabs close with one tap
 msg.status="done";msg.result="Booked. Confirmation K7Q2PX.";msg.approvals=[{...BUY,status:"used"}];
 w.eval("S.msgs=[];");w.loadChat();await W(600);
 ok(gets.some(u=>/\/api\/chrome\/url\?task=77&tabs=1/.test(u)),"finished: asks how many tabs it left open");
 const fin=ctl();ok(fin&&fin.querySelector("[data-lwst]")?.textContent==="Done"&&fin.querySelector("[data-lwclose]")?.textContent==="Close Tabs","…Done, and Close Tabs");
 ok([...d.querySelectorAll("[data-lwst]")].every(x=>words.has(x.textContent)),"only the four words, everywhere");
 fin.querySelector("[data-lwclose]").click();await W(300);
 ok(posts.some(p=>p[0]==="/api/chrome/act"&&p[1].op==="close_tabs"&&p[1].task===77),"Close Tabs closes that task's tabs");
 ok(!d.querySelector("[data-lwclose]"),"…and the button goes away");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
