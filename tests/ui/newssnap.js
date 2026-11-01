// News and Inbox open from their last look (it can't be tapped for a moment); once the fresh page is there, its
// buttons work: the Morning Show's play button plays. (The kept look used to stay untappable on these two pages.)
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e)+" "+(e?.stack||"").split("\n").slice(1,3).join(" | "));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];const today=new Date().toISOString().slice(0,10);
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const old='<div class="large">News</div><div id="nwTop"></div><div id="podBox"><div class="pod"><button class="pod-play" id="podPlay">▶</button></div></div><div id="brBox"><b id="oldBr">Old briefing</b></div>';
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/news",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.localStorage.setItem("yolkee.views",JSON.stringify({news:old,inbox:'<div class="large">Inbox</div><div id="needsYou"><b id="oldIb">old</b></div>'}));
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.HTMLMediaElement.prototype.play=function(){return Promise.resolve();};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,o.body||""]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/news")body={prefs:{quiz_at:1,topics:["AI"]}};
    else if(p==="/api/podcast")body={episode:{date:today,title:"Check your keys",secs:780,made:Date.now()/1000,url:"/api/podcast/audio?date="+today,hosts:{A:"Yolkee",B:"Pip"},lines:[]},settings:{minutes:10,on:true,at:"05:30"},lengths:[5,10]};
    else if(p==="/api/briefing")body={items:[],topics:["AI"],at:"07:00"};else if(p==="/api/mail-important")body={items:[],stats:{seen:0,kept:0,filtered:0}};else if(p==="/api/mail-log")body={items:[]};
    else if(p==="/api/home")body={items:[],people:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document,v=d.querySelector("#v-news");
  ok(!v.classList.contains("snap")&&!d.querySelector("#oldBr"),"News: the fresh page replaced the kept look, and it can be tapped");
  d.querySelector("#podPlay").click();await W(200);
  ok(posts.some(p=>p[0]==="/api/client-log"&&/morning show: tap/.test(p[1])),"the Morning Show's play button plays");
  w.location.hash="#/inbox";await W(1200);const ib=d.querySelector("#v-inbox");
  ok(ib&&!ib.classList.contains("snap"),"Inbox too: tappable once it's fresh");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
