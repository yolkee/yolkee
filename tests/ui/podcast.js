// News → Morning Show: today's news as two hosts talking, ready each morning; play it, set the length, make one now.
// And the dots: a page with something new gets one (Shopping here); opening News clears its own.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[],gets=[];
const TODAY=(d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`)(new Date());   // local, like the page
const BR={topics:[{name:"AI",weight:1}],suggested:[],date:TODAY,times:["07:00"],archive:[],running:false,elapsed:0,took:90,
  items:[{id:"br-n1",topic:"AI",title:"Today's story",summary:"s",url:"https://x.org/1",source:"X"}]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/news":{prefs:{quiz_at:1,topics:["AI"]}},"/api/briefing":BR,
 "/api/podcast":{settings:{on:true,minutes:10,at:"05:30"},lengths:[5,10,15,20],making:false,episode:{date:TODAY,title:"Rates hold, AI everywhere",secs:612,minutes:10,made:Date.now()/1000,hosts:{A:"Maya",B:"Leo"},lines:[{host:"A",text:"Good morning!"},{host:"B",text:"Morning, Maya."}],url:"/api/podcast/audio?date=x"}},
 "/api/tabdots":{news:1,shopping:2,tasks:0}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/news",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET"){posts.push([p,o.body||""]);if(p==="/api/briefing/refresh"&&!R[p])Object.assign(BR,{running:true,elapsed:30});}else gets.push(String(u));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;
  const pod=d.querySelector("#podBox .pod");
  ok(pod&&/Morning Show · Today/.test(pod.textContent)&&/Rates hold, AI everywhere/.test(pod.textContent)&&/Maya & Leo · 10 min/.test(pod.textContent),"News: today's Morning Show, two hosts, 10 min");
  let played=0;w.HTMLMediaElement.prototype.play=function(){played++;return Promise.resolve();};
  pod.querySelector("#podPlay").click();await W(100);ok(played===1,"Play plays it");
  ok(d.querySelector("#podPlay")?.classList.contains("pod-wait"),"tapped: the button shows it's loading");
  w.eval("POD.audio.pause()");w.HTMLMediaElement.prototype.play=function(){return Promise.reject(Object.assign(new Error("not supported"),{name:"NotSupportedError"}));};
  w.eval("POD.audio.dispatchEvent(new Event(\"pause\"))");await W(400);
  d.querySelector("#podPlay").click();await W(200);
  ok(posts.some(p=>p[0]==="/api/client-log"&&/morning show: play NotSupportedError/.test(p[1]))&&/Couldn't play the show/.test(d.body.textContent),"can't play: it says so, and the Mac's log gets why");
  ok(posts.some(p=>p[0]==="/api/client-log"&&/morning show: tap \(play, ready/.test(p[1])),"each tap is noted, with how far the audio got");
  w.HTMLMediaElement.prototype.play=function(){return Promise.reject(Object.assign(new Error("needs a tap"),{name:"NotAllowedError"}));};
  w.eval("podToggle(POD.d.episode,true)");await W(200);
  ok(/Tap ▶ to listen/.test(d.body.textContent)&&d.querySelector("#podPlay")?.classList.contains("pod-nudge"),"opened from the notification and the iPhone wants a tap: it asks for one");
  d.querySelector("#podSet").click();await W(200);const sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh&&[...sh.querySelectorAll("[data-len]")].map(b=>b.textContent).join(",")==="5 min,10 min,15 min,20 min"&&/Read Along/.test(sh.textContent),"you set the length; read along");
  sh.querySelector('[data-len="15"]').click();await W(100);ok(posts.some(p=>p[0]==="/api/podcast"&&/"minutes":15/.test(p[1])),"15 minutes it is");
  sh.querySelector("#podMake").click();await W(200);ok(posts.some(p=>p[0]==="/api/podcast"&&/"make":true/.test(p[1])),"Make Today's Show Now");
  await W(1800);
  {const sb=d.querySelector('.side [data-nav="shopping"]');ok(sb.classList.contains("has-new")&&sb.dataset.n==="2","Shopping has two new things: a red 2");}
  ok(posts.some(p=>p[0]==="/api/tabdots"&&/"tab":"news"/.test(p[1])),"you're on News: its dot is cleared everywhere");
  console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
