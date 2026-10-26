// Home: every email that needs you is in Going On (texts stay in the Inbox), first; tap it and the whole email opens
// with Reply, which first asks what you want to say (or Just Write It), then drafts it in the same thread. Swipe it Done and it leaves Home. Not twice in Right Now.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000, POSTS=[];
const CH={chats:[{id:1,title:"Plan a Trip",last_prompt:"x",updated_at:now,pending:0,active:1,unread:0}]};
const MI={items:[{id:"41",src:"email",from:"Dana Lee <dana@example.com>",subject:"Lease renewal",why:"Wants you to sign by Friday",ts:now-300,reply:true},
  {id:"42",src:"email",from:"Robinhood <notify@robinhood.com>",subject:"Order filled",why:"Your order filled",ts:now-900},
  {id:"43",src:"email",from:"Old Sender <old@example.com>",subject:"From last week",why:"Asked days ago",ts:now-5*86400},
  {id:"t7",src:"text",from:"Sam",handle:"+15550100",why:"Asked about dinner",ts:now-60}],stats:{seen:3},on:true};
const FYS={items:[{id:"reply:41",kind:"reply",label:"Reply to Dana Lee",prompt:"x"},{id:"bill:1",kind:"bill",label:"Pay the power bill",prompt:"y"}]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={ok:true};if(o&&o.method==="POST")POSTS.push(p);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body=CH;else if(p==="/api/mail-important")body=MI;else if(p==="/api/suggest")body=FYS;
    else if(p==="/api/mail/41")body={from:"Dana Lee <dana@example.com>",subject:"Lease renewal",date:"",body:"Hi, please sign the lease by Friday."};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3500);const d=dom.window.document,w=dom.window;
 const box=()=>d.querySelector("#v-chat #goingOn"),rows=()=>[...box().querySelectorAll(".go-row")];
 const t=rows().map(r=>r.querySelector("b").textContent);
 ok(t[0]==="Dana Lee"&&t[1]==="Robinhood","emails that need you are on Home, first, by who sent them");
 ok(/sign by Friday/.test(rows()[0].textContent),"with why, in a line");
 ok(!t.includes("Sam"),"texts stay in the Inbox");
 ok(!t.includes("Old Sender"),"an email from days ago isn't: only today's");
 ok(!t.includes("Working on it")&&!t.includes("Plan a Trip"),"what's working in Chat isn't repeated on Home");
 const fy=d.querySelector("#v-chat #forYou")?.textContent||"";
 ok(!/Reply to Dana/.test(fy)&&/power bill/.test(fy),"Right Now doesn't show the same email twice");
 rows()[0].click();await W(600);
 const rd=d.querySelector(".rd-sheet");ok(rd&&/sign the lease/.test(rd.textContent),"tap: the whole email opens");
 const rb=rd?.querySelector("[data-mreply]");ok(rb&&/Reply/.test(rb.textContent),"with Reply");
 let asked="";w.submit=(q)=>{asked=q;};w.askChat=(q)=>{asked=q;return Promise.resolve(0);};rb&&rb.click();await W(300);
 let ask=d.querySelector("#rpGist");ok(ask&&/What do you want to say/.test(d.querySelector("#layer .sheet").textContent)&&/to Dana Lee/.test(d.querySelector("#layer .sheet").textContent)&&!asked,"Reply asks what you want to say first, nothing drafted yet");
 ok(d.querySelector("#rpGo").disabled,"…the arrow waits for your words");
 ask.value="Yes, I'll sign Thursday";ask.dispatchEvent(new w.Event("input"));d.querySelector("#rpGo").click();await W(200);
 ok(/reply_to 41/.test(asked)&&/What I want to say: Yes, I'll sign Thursday/.test(asked)&&!d.querySelector("#rpGist"),"your words go in, and it drafts in the same thread");
 asked="";w.eval("mailReply('41','Dana Lee <dana@example.com>','Lease renewal')");await W(100);
 d.querySelector("[data-rpjust]").click();await W(200);
 ok(/reply_to 41/.test(asked)&&!/What I want to say/.test(asked),"Just Write It: Yolkee writes it on its own"); w.eval("mailDone('42')");await W(200);
 ok(!rows().some(r=>/Robinhood/.test(r.textContent))&&POSTS.includes("/api/mail-important/42/done"),"Done: it leaves Home");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
