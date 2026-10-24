// A chat you're not looking at gets an answer (or needs your OK): a banner wherever you are, and tapping it opens
// that chat. What was already unread when you opened the app, and a chat still working, get no banner.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const chat=(id,title,o={})=>({id,title,unread:0,active:false,pending:false,updated_at:now-60,last_prompt:"x",...o});
const CHATS=[chat(1,"Old news",{unread:1}),chat(2,"Dinner Friday")];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];
    let body={ok:true};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:CHATS};
    else if(/^\/api\/chats\/\d+$/.test(p))body={chat:{id:+p.split("/").pop(),title:"Chat"},messages:[{id:1,prompt:"x",status:"done",result:"Done.",steps:[],attachments:[],created_at:now-600}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
 await w.eval("loadChats()");await W(100);
 ok(!d.querySelector(".arr"),"what was already unread when you opened the app: no banner");
 CHATS[1].active=true;CHATS[1].unread=1;await w.eval("loadChats()");await W(100);
 ok(!d.querySelector(".arr"),"still working: no banner yet");
 CHATS[1].active=false;await w.eval("loadChats()");await W(100);
 const ban=d.querySelector(".arr");
 ok(ban&&/Dinner Friday/.test(ban.textContent)&&/Done/.test(ban.textContent),"it answered: a banner with the chat's name, on another page");
 ok(ban&&ban.textContent.trim().split(/\s+/).length<=9,"a few words");
 ban.click();await W(400);
 ok(w.location.hash==="#/chat/2","tap the banner: that chat opens");
 CHATS.push(chat(3,"Book a table",{unread:1,pending:true}));await w.eval("loadChats()");await W(100);
 const b2=d.querySelector(".arr");
 ok(b2&&/Book a table/.test(b2.textContent)&&/Needs your OK/.test(b2.textContent),"one that needs your OK says so");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
