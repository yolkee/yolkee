// Home shows your latest news: just one story, New if you haven't seen it; after opening News it isn't.
// It's fetched ahead so it opens straight to the photo, and once opened Home moves on to the next one.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const st=i=>({id:"br-h"+i,topic:"AI",title:"Story "+i,summary:"s",url:"https://x.org/"+i,source:"X"});
const BR={topics:[{name:"AI",weight:1}],suggested:[],date:new Date().toISOString().slice(0,10),times:["07:00"],archive:[],running:false,elapsed:0,took:90,items:[1,2,3,4].map(st)};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/news":{prefs:{quiz_at:1,topics:["AI"]}},"/api/briefing":BR,"/api/feed/read":{title:"t",url:"https://x.org/1",paragraphs:["p"],image:"https://x.org/a.jpg"}};
const reads=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];if(p==="/api/feed/read")reads.push(new URL(u,"http://x").searchParams.get("id"));return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const d=dom.window.document,w=dom.window;
 const box=()=>d.querySelector("#homeNews");
 ok(box()&&box().querySelectorAll("[data-hnews]").length===1&&/Story 1/.test(box().textContent),"Home shows just your latest story");
 ok(box()&&/News/.test(box().textContent)&&box().querySelector('a[href="#/news"]'),"…under News, with See All");
 ok(box()&&box().querySelectorAll(".nw-new").length===1,"…it says New, since you haven't seen it");
 ok(reads.includes("br-h1"),"…and it's fetched ahead, photo and all, while it waits");
 const n=reads.length;box()?.querySelector("[data-hnews]")?.click();await W(20);
 ok(d.querySelector("#rdBody .rd-img")&&!reads.slice(n).includes("br-h1"),"tap it: it opens straight to the photo, no loading");
 ok(reads.slice(n).includes("br-h2"),"…and the next story is fetched ahead in its place");
 ok(box()&&/Story 2/.test(box().textContent)&&!/Story 1/.test(box().textContent),"…and Home moves on to the next story");
 [...d.querySelectorAll(".scrim")].pop()?.click();
 w.location.hash="#/news";await W(1500);w.location.hash="#/chat";await W(1500);
 ok(box()&&box().querySelectorAll(".nw-new").length===0&&/Story 2/.test(box().textContent),"after opening News, nothing on Home says New");
 BR.items=[st(9),...BR.items];w.eval('memDrop("/api/briefing");loadHomeNews()');await W(500);
 ok(box()&&box().querySelectorAll(".nw-new").length===1&&/Story 9/.test(box().textContent),"a new story comes in: it shows on Home, New");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
