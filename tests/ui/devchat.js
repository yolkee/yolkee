// Developer from a chat: the </> button (only with Developer mode on) sends the message to the Mac's developer;
// its timeline shows in this chat, the chat waits while it works, then Reply / Update Now.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];let devOn=true,devStatus="running";
const base={backend:"claude",thread_id:5,attachments:[],created_at:now-120,updated_at:now,error_code:null,error_text:"",error_detail:"",can_continue:false,steps:[],files:[],approvals:[]};
const msgs=[{...base,id:1,prompt:"Order noodles",status:"done",source:"web",result:"The page keeps stalling."}];
const devTask=()=>({...base,id:90,thread_id:77,prompt:"Change Yolkee: x",status:devStatus,source:"web",result:devStatus==="done"?"Ordering now keeps its page. Want me to also cache menus?":"",
  steps:[{kind:"init",text:"Claude",ts:now-100},{kind:"tool",text:"Read yolkee/chrome.py",ts:now-90},{kind:"tool",text:"Run the tests",ts:now-30}]});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    let body={ok:true};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/dev")body={on:devOn,ready:devStatus==="done"?1:0,items:[]};
    else if(p==="/api/dev/tasks"){msgs.push({...base,id:2,prompt:JSON.parse(o.body).text,status:"done",source:"dev-link",backend:null,result:"```cards\n"+JSON.stringify([{type:"dev",chat:77,task:90}])+"\n```"});body={chat:77,task:90,link:2};}
    else if(p.startsWith("/api/chats/77"))body={chat:{id:77,title:"Dev"},messages:[devTask()]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"Lunch"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"Lunch"}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;w.eval("S.devm={on:true};devLock()");
 const btn=d.querySelector("#devBtn"),inp=d.querySelector("#input");
 ok(btn&&btn.hidden,"Developer mode on: no </> button by the field (it stays full width; Developer is in the drawer)");
 btn.click();ok(btn.classList.contains("on")&&/developer/i.test(inp.placeholder),"tap it: the message goes to the developer");
 inp.value="Ordering is still too slow";inp.dispatchEvent(new w.Event("input"));w.eval("submit()");await W(900);
 const p=posts.find(x=>x[0]==="/api/dev/tasks");
 ok(p&&/"from_chat":5/.test(p[1])&&!posts.some(x=>x[0]==="/api/tasks"),"sent to the developer, from this chat (not to the assistant)");
 const card=d.querySelector('[data-devlive="77"]');
 ok(card&&/Working/.test(card.textContent)&&card.querySelectorAll(".dv-tl li").length===2&&/Run the tests/.test(card.textContent),"its timeline in this chat");
 ok(inp.disabled&&/working/i.test(inp.placeholder)&&btn.hidden,"the chat waits while it works");
 ok(d.querySelector(".me-dev")&&/Ordering is still too slow/.test(d.querySelector(".me-dev").textContent),"your message, marked To Developer");
 devStatus="done";await W(3300);
 ok(!inp.disabled&&/cache menus/.test(card.textContent)&&card.querySelector("[data-devreply]")&&card.querySelector("[data-updnow]"),"done: what it did, Reply, Update Now");
 card.querySelector("[data-devreply]").click();
 ok(/Answer the developer/.test(inp.placeholder),"Reply: your answer goes to the same request");
 inp.value="Yes";w.eval("submit()");await W(500);
 ok(/"to_dev":77/.test(posts.filter(x=>x[0]==="/api/dev/tasks").pop()[1]),"…to that request");
 w.location.hash="#/inbox";await W(600);w.eval("S.chatId=5;devAim({})");inp.value="The inbox is too busy";w.eval("submit()");await W(600);
 ok(/^#\/chat\/5/.test(w.location.hash),"asked from Inbox: you land in the chat, not left on Inbox ("+w.location.hash+")");
 w.eval("S.devm={on:false};devLock()");ok(d.querySelector("#devBtn").hidden,"Developer mode off: no button");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
