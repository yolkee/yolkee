// News from the developer: a request that's Done or Needs You is +1 on the sidebar's Developer row and on Home (a short
// title; tap it and its conversation opens, and the +1 goes). New news while you're elsewhere: a banner that opens it.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];
const item=(chat,short,status,unread)=>({chat,title:short+" and a lot more words about it",short,status,unread,started:now-600,updated:now-60,finished:status==="done"?now-60:null,summary:"",installed:false});
const DEV={on:true,ready:1,items:[item(15,"Shorter briefs","running",false),item(12,"Bigger home buttons","done",true),item(11,"Calmer inbox","done",false)]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push(p);
    let body={ok:true};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/dev")body=DEV;
    else if(/^\/api\/chats\/1\d$/.test(p))body={chat:{id:+p.slice(-2),title:"Dev"},messages:[{id:1,prompt:"x",status:"done",result:"Done.",steps:[],attachments:[],created_at:now-600}]};
    else if(p==="/api/chats")body={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
 const nb=d.querySelector("#navDevBadge");
 ok(nb&&!nb.hidden&&nb.textContent==="1","sidebar: Developer shows +1 (only the request with news)");
 const row=d.querySelector('#goingOn a[data-godev="12"]');
 ok(row&&/Bigger home buttons/.test(row.textContent)&&!/a lot more words/.test(row.textContent)&&/Done/.test(row.textContent),"Home: a short title for it");
 ok(!d.querySelector('#goingOn a[data-godev="11"]'),"one you've opened isn't there");
 const wk=d.querySelector('#goingOn a[data-godev="15"]');
 ok(wk&&/Shorter briefs/.test(wk.textContent)&&wk.querySelector(".go-work")?.textContent==="Working"&&!wk.closest(".swipe"),"Home: one still working shows Working, live (no need to go look)");
 DEV.items[0]=item(15,"Shorter briefs","done",true);w.eval("workCheck()");await W(3600);
 ok(/Done/.test(d.querySelector('#goingOn a[data-godev="15"]')?.textContent||""),"…and turns Done by itself when it finishes");
 DEV.items[0].unread=false;d.querySelectorAll(".arr").forEach(b=>b.remove());
 ok(!d.querySelector(".arr"),"what was already there when you opened the app: no banner");
 (d.querySelector('#goingOn a[data-godev="12"]')||row).click();await W(1200);   // Home re-drew since the first look: tap the row that's there now

 ok(w.location.hash==="#/dev/12","tap the row on Home: its conversation opens");
 ok(posts.includes("/api/chats/12/seen"),"opening it tells the Mac you've seen it (every device)");
 ok(nb.hidden,"…and the +1 goes");
 DEV.items[1].unread=false;DEV.items.unshift(item(13,"Dark mode switch","need_me",true));
 w.location.hash="#/inbox";await W(500);w.eval("devCheck()");await W(3600);
 const ban=d.querySelector(".arr");
 ok(ban&&/Dark mode switch/.test(ban.textContent)&&/needs you/i.test(ban.textContent),"new news: a banner with its short title, wherever you are");
 ok(!nb.hidden&&nb.textContent==="1","sidebar +1 again");
 ban.click();await W(300);
 ok(w.location.hash==="#/dev/13","tap the banner: its conversation opens");
 // swipe a Home row left: Remove takes it off Home (it stays in Developer)
 DEV.items.unshift(item(14,"Swipe to remove","done",true));w.location.hash="#/";await W(600);w.eval("devCheck()");await W(3600);
 const T=(type,el,x,y)=>{const t={clientX:x,clientY:y,target:el,identifier:1};const e=new w.Event(type,{bubbles:true,cancelable:true});
   e.touches=type==="touchend"?[]:[t];e.changedTouches=[t];el.dispatchEvent(e);};
 const sw=d.querySelector('#goingOn .swipe[data-devsw="14"]');ok(sw,"Home: the row swipes");
 if(sw){const f=sw.querySelector(".front");T("touchstart",f,300,300);T("touchmove",f,200,302);T("touchmove",f,60,303);T("touchend",f,60,303);await W(250);
  ok(sw.classList.contains("open")&&sw.querySelector(".del").textContent==="Remove"&&w.location.hash==="#/","swipe left: Remove shows, nothing opens");
  posts.length=0;sw.querySelector(".del").click();await W(300);
  ok(posts.includes("/api/chats/14/seen")&&!d.querySelector('#goingOn [data-devsw="14"]'),"tap Remove: it's gone from Home, on every device");}
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
