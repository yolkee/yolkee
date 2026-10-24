// A brief in the chat: "See the details" is a link you tap, never raw text like [See the details](/#/report/…)
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const msgs=[{id:1,prompt:"Evening brief",label:"Evening brief",status:"done",source:"yolkee",backend:null,thread_id:5,attachments:[],created_at:now,updated_at:now,
  result:"Quiet evening. Two emails need you.\n\n[See the details](/#/report/2099-01-02-evening) and [the menu](https://food.example.com/menu)",steps:[],files:[],approvals:[]}];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];let b={ok:true};if(p==="/api/ping")b={ok:true,authed:true};else if(p==="/api/state")b={ais:["claude"],agent:{name:"Pumpkin"},start_done:true,onboarded:true,waiting:[]};
   else if(p.startsWith("/api/chats/5"))b={chat:{id:5,title:"Briefs"},messages:msgs};else if(p.startsWith("/api/chats"))b={chats:[]};
   return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>b};};w.EventSource=class{close(){}addEventListener(){}};}});
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
setTimeout(()=>{const b=dom.window.document.querySelector("#msgs .bubble");
 ok(b&&!/\]\(|\/#\/report/.test(b.textContent),"no raw link text in the message");
 const a=b&&b.querySelector("a.in-link");ok(a&&a.textContent==="See the details"&&a.getAttribute("href")==="#/report/2099-01-02-evening","See the details: a tap that opens the brief");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);},3000);
