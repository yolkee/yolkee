// Mac off in a chat: the conversation stays, what you type shows as your message ("Sends when your Mac is back",
// Ask iPhone), and it goes into this same chat when the Mac is back. No Mac-offline banner.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];let up=true;
const msgs=[{id:1,prompt:"Plan my week",status:"done",source:"web",backend:"claude",thread_id:5,attachments:[],created_at:now-600,updated_at:now-500,result:"Here's your week.",steps:[],files:[],approvals:[]}];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(!up)throw new TypeError("Load failed");if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    let body={ok:true};if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"Week"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"Week"}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
 up=false;w.eval("S.online=false;S.saved=Date.now()-300000;paint();route()");await W(600);
 ok(/Here's your week/.test(d.querySelector("#msgs").textContent),"Mac off: the conversation is still here");
 ok(d.querySelector("#offline").hidden,"no Mac-offline banner");
 const inp=d.querySelector("#input");inp.value="Move gym to Friday";w.eval("submit()");await W(300);
 ok(/Move gym to Friday/.test(d.querySelector("#msgs").textContent)&&d.querySelector("[data-askphone]")&&/Sends when your Mac is back/.test(d.querySelector("#msgs").textContent),"your message stays in the chat, with Ask iPhone");
 ok(!d.querySelector(".toast"),"no pop-up");
 ok(JSON.parse(w.localStorage.getItem("yolkee.queue"))[0].chat===5,"it belongs to this chat");
 up=true;w.eval("S.online=true;OFF.flush()");await W(500);
 const p=posts.find(x=>x[0]==="/api/tasks");
 ok(p&&/"chat_id":5/.test(p[1])&&/Move gym/.test(p[1]),"Mac back: it goes into this same chat");
 ok(JSON.parse(w.localStorage.getItem("yolkee.queue")||"[]").length===0,"…and leaves the queue");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
