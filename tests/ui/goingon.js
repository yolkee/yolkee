// Home: Going On gathers what's live in one place, what needs you first: a chat waiting for your OK, a chat working,
// a new answer, Developer news. Finished chats you've seen stay off it; nothing going on: no section at all.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000, ES=[];
const ch=(id,title,o)=>({id,title,last_prompt:"x",updated_at:now-id*60,pending:0,active:0,unread:0,...o});
const CH={chats:[ch(1,"Plan a Trip",{active:1}),ch(2,"Dinner Order",{pending:1,unread:1}),ch(3,"Week Plan",{unread:1}),ch(4,"Old Notes",{}),ch(5,"Last Week",{unread:1,updated_at:now-3*86400})]};
const DEV={on:true,ready:0,items:[{chat:20,title:"Bigger buttons and more",short:"Bigger buttons",status:"done",unread:true,updated:now-30},
  {chat:21,title:"Darker tabs",short:"Darker tabs",status:"done",unread:true,updated:now-4*86400}]};const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];let body={ok:true};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/dev")body=DEV;else if(p==="/api/chats")body=CH;
    else if(/^\/api\/chats\/\d+$/.test(p))body={chat:{id:+p.split("/").pop(),title:"Chat"},messages:[{id:1,prompt:"x",status:"done",result:"Done.",steps:[],attachments:[],created_at:now-600}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{constructor(){ES.push(this);}close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;w.eval("devCheck()");await W(3600);
 const box=d.querySelector("#v-chat #goingOn");ok(box&&/Going On/.test(box.textContent),"Home has one Going On section");
 const rows=[...box.querySelectorAll(".go-row")],t=rows.map(r=>r.querySelector("b").textContent);
 ok(t[0]==="Dinner Order"&&/Needs your OK/.test(rows[0].textContent),"what needs you comes first");
 ok(t[1]==="Plan a Trip"&&rows[1].querySelector(".go-work"),"then what's working, with a live dot");
 ok(t.includes("Week Plan")&&t.includes("Bigger buttons"),"new answers and Developer news are there too");
 ok(!t.includes("Old Notes"),"a finished chat you've seen isn't");
 ok(!t.includes("Last Week")&&!t.includes("Darker tabs"),"only today's news: an answer or Developer news from days ago isn't");
 ok(!/Developer/.test(box.querySelector("h3")?.textContent||"")&&!d.querySelector("#devNews"),"no separate Developer section");
 rows.forEach(r=>{const s=r.querySelector("small").textContent.trim().split(/\s+/);if(s.length>9)errs.push("over nine words: "+s.join(" "));});
 // the phone was away and missed the moment it finished: back, Home catches up (no Working for a done chat)
 const gb=()=>d.querySelector("#v-chat #goingOn");
 ES.at(-1).onopen();CH.chats[0]={...CH.chats[0],active:0,unread:1};ES.at(-1).onopen();await W(900);
 ok(!gb().querySelector(".go-work")&&/New answer/.test(gb().querySelector(".go-row[data-go='1']")?.textContent||""),"back after a drop: a finished chat says New answer, not Working");
 CH.chats[0]={...CH.chats[0],active:1};w.eval("loadChats()");await W(400);CH.chats[0]={...CH.chats[0],active:0};w.eval("workCheck()");await W(400);
 ok(!gb().querySelector(".go-work"),"while something works, Home looks again and sees it's done");
 CH.chats=[ch(4,"Old Notes",{})];w.eval("S.devm.items=[]");w.eval("loadChats()");await W(400);
 ok(!gb().querySelector(".go-sec"),"nothing going on: the section goes away");   // gb(): Home has been redrawn since box was found
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
