// A meeting about to start (with a join link) shows its card on Home, and the pages still work around it: the ✓ on
// a For you email in Mail takes it away. (A lost line break once broke the card and, with it, every ✓ on Home.)
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const done=[];
const soon=new Date(Date.now()+10*6e4).toISOString(),end=new Date(Date.now()+40*6e4).toISOString(),now=Date.now()/1000;
const home={greeting:"Good morning",line:"",items:[],people:[],meeting:{title:"Design review",start:soon,end,join:{url:"https://example.zoom.us/j/1",app:"Zoom"}}};
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const url=new URL(String(u),"http://127.0.0.1:8787");const p=url.pathname;let body={};
    if(/\/done$/.test(p)&&o?.method==="POST")done.push(p);
    else if(p==="/api/ping")body={ok:true,authed:true};
    else if(p==="/api/home")body=home;
    else if(p==="/api/mail-important")body={items:[{id:"m1",from:"Sam Lee <sam@example.org>",subject:"Lunch",why:"Asks about lunch Friday",ts:now,src:"email"}]};
    else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[],main:0};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;
  w.eval("loadImportant&&loadImportant()");await W(300);w.eval("loadHome()");await W(400);
  const card=d.querySelector("#homeMeeting .join-now");
  ok(card&&/Design review/.test(card.textContent)&&/in (9|10) min/.test(card.textContent),"the meeting card: its name and when it starts");
  w.location.hash="#/inbox";await W(700);              // the Mail page's For you: loadHome runs there too
  const tick=d.querySelector('[data-nydone="m1"]');
  ok(!!tick,"the email is in For You with its ✓");
  tick?.click();await W(200);
  ok(!d.querySelector('[data-nydone="m1"]')&&done.some(p=>/mail-important\/m1\/done/.test(p)),"tap ✓: it's gone, and the Mac is told");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
