// Developer from the fresh home chat: the </> button is there before any chat exists;
// sending goes to the developer (not to the assistant) and you land in that request's own conversation.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[];let made=false;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0],post=o&&o.method&&o.method!=="GET";if(post)posts.push([p,o.body||""]);
    let body={ok:true};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/dev")body={on:true,ready:0,items:[]};
    else if(p==="/api/dev/tasks")body={chat:77,task:90,link:2};
    else if(p==="/api/chats"&&post){made=true;body={id:9};}
    else if(p.startsWith("/api/chats/9"))body={chat:{id:9,title:"New"},messages:[]};
    else if(p.startsWith("/api/chats"))body={chats:made?[{id:9,title:"New"}]:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;w.eval("S.devm={on:true};devLock()");
 const btn=d.querySelector("#devBtn"),inp=d.querySelector("#input");
 ok(!w.eval("S.chatId"),"home: a fresh chat, nothing sent yet");
 ok(btn&&btn.hidden,"Developer mode on: no </> button by the field (it stays full width; Developer is in the drawer)");
 btn.click();ok(btn.classList.contains("on")&&/developer/i.test(inp.placeholder),"tap it: the message goes to the developer");
 inp.value="Make the buttons bigger";inp.dispatchEvent(new w.Event("input"));w.eval("submit()");await W(900);
 const p=posts.find(x=>x[0]==="/api/dev/tasks");
 ok(p&&!/from_chat/.test(p[1])&&!posts.some(x=>x[0]==="/api/tasks")&&!posts.some(x=>x[0]==="/api/chats"),"sent to the developer (not to the assistant), no empty chat left behind");
 ok(/#\/dev\/77$/.test(w.location.hash),"you land in its own conversation ("+w.location.hash+")");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
