// Asking from Home (typed in the field at the bottom) starts a new conversation, never an old one, and you're in
// the chat at once with your message showing, before the Mac has answered.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];let answer=null;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const url=new URL(String(u),"http://127.0.0.1:8787");const p=url.pathname;let body={};
    if(p==="/api/tasks"&&o?.method==="POST"){posts.push(JSON.parse(o.body));await new Promise(r=>answer=r);body={id:21,chat_id:12};}
    else if(p==="/api/ping")body={ok:true,authed:true};
    else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[{id:5,title:"Take the stars",updated_at:now}],main:5};
    else if(p.startsWith("/api/chats/"))body={id:+p.split("/").pop(),title:"",messages:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;
  w.eval("S.chatId=5;S.mainChat=5");                     // you were last in "Take the stars"
  const input=d.querySelector("#input");input.value="What should I cook tonight?";input.dispatchEvent(new w.Event("input"));
  w.eval("submit()");await W(60);
  ok(!d.querySelector("#v-chat").hidden&&/What should I cook tonight/.test(d.querySelector("#msgs")?.textContent||""),"you're in the chat at once, your message showing");
  ok(posts[0]?.new_chat===true&&!posts[0].chat_id&&!posts[0].main,"a new conversation, not the last one");
  answer();await W(300);
  ok(w.location.hash==="#/chat/12","then it's that conversation");
  w.location.hash="#/drive";await W(500);                // from another page too: a new one, and you're in Chat right away
  input.value="Find my lease";input.dispatchEvent(new w.Event("input"));w.eval("submit()");await W(60);
  ok(w.location.hash==="#/chat"&&!d.querySelector("#v-chat").hidden&&/Find my lease/.test(d.querySelector("#msgs").textContent)&&!/cook tonight/.test(d.querySelector("#msgs").textContent),"from another page: straight into a new chat");
  ok(posts[1]?.new_chat===true&&!posts[1].chat_id,"not the conversation you were just in");answer();await W(200);
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
