// Goals, Travel, News pages; tab order → iPhone bar (first 6 + More)
const fs=require("fs");const {JSDOM}=require("jsdom");const posts=[];const t=Math.floor(Date.now()/1000);
const goals={goals:[],done:[{id:"d1",title:"Read 3 books",done:t-86400,progress:100,steps:[],area:"learning",horizon:"short"}],
  short:[{id:"g1",title:"Sleep 7 hours",horizon:"short",area:"health",due:"2026-11-15",steps:[{text:"Bed by 11",done:true},{text:"No phone after 10:30",done:false}],progress:50}],
  long:[{id:"g2",title:"Run a half marathon",horizon:"long",area:"health",steps:[],progress:0}],areas:[]};
const travel={upcoming:[{id:"tr1",title:"Tokyo",place:"Tokyo",start:"2099-03-01",end:"2099-03-08",items:[{kind:"flight",title:"UA 837 SFO → NRT",when:"2099-03-01T11:00",where:"",conf:"ABC123",note:""},{kind:"stay",title:"Park Hyatt",when:"2099-03-01T15:00",where:"Shinjuku",conf:"",note:""}],packing:[{text:"Passport",done:false}]}],
  past:[],calendar:[{kind:"flight",title:"Flight to Chicago (AA 123)",when:"2026-11-02T08:00",where:"BOS"}],mail:[{id:"5",subject:"Your flight confirmation",from:"United",ts:t}],leave:{}};
const MOCK={"/api/goals":goals,"/api/travel":travel,"/api/feed":{items:[{id:"a",title:"A big story",topic:"World",ts:t,link:"https://www.theguardian.com/x"}]},
  "/api/news":{items:[{id:"r1",title:"New paper on RNA",source:"Nature",ts:t,link:"https://www.nature.com/x"}],sources:[{name:"Nature",url:"https://www.nature.com/nature.rss"}],suggested:[{name:"BBC News",url:"https://feeds.bbci.co.uk/news/rss.xml"}]},
  "/api/briefing":{topics:[],items:[]},"/api/tabs":{order:["chat","inbox","goals","calendar","health","travel","money","shopping","yolkee","news"]}};
const dom=new JSDOM(fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/",beforeParse(w){w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async(u,o)=>{const p=new URL(u,"http://localhost/").pathname;if(o&&o.method&&o.method!=="GET"){posts.push(o.method+" "+p+" "+(o.body||""));return {ok:true,status:200,json:async()=>(p==="/api/goals/g2/plan"?{prompt:"plan it"}:p.startsWith("/api/travel")?travel:p==="/api/tabs"?JSON.parse(o.body):{ok:true})};}
   if(p in MOCK)return {ok:true,status:200,json:async()=>MOCK[p]};return new Promise(()=>{});};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const errs=[];
(async()=>{await W(1500);const w=dom.window,d=w.document;w.submit=x=>posts.push("SUBMIT "+x.slice(0,40));
 const top=()=>[...d.querySelectorAll(".sheet")].pop(), close=async()=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}};
 const ok=(c,m)=>{if(!c){errs.push(m);console.log("Error: "+m);}};
 // Goals: see goals.js
 // Travel
 w.location.hash="#/travel";await W(50);await w.eval("loadTravel()");v=d.querySelector("#v-travel");
 console.log("travel:",v.querySelector("[data-trip] b")?.textContent,"|",[...v.querySelectorAll(".ed-h h3")].map(h=>h.textContent).join(" | "));
 v.querySelector("[data-trip]").click();await W(250);console.log("trip sheet:",[...top().querySelectorAll(".row b")].map(b=>b.textContent).join(", "));
 top().querySelector('[data-pk="0"]').click();await W(150);ok(posts.some(p=>p.includes('/api/travel/tr1/pack {"index":0}')),"pack toggle");await close();
 // News
 w.location.hash="#/news";await W(50);await w.eval("loadNews()");v=d.querySelector("#v-news");
 console.log("news:",[...v.querySelectorAll(".ed-h h3")].map(h=>h.textContent).join(" | "),"| browse:",v.querySelectorAll("[data-bw]").length);
 ok(!v.querySelector("#nwAdd")&&!/Sources/.test([...v.querySelectorAll(".ed-h h3")].map(h=>h.textContent).join()),"no sources to manage: News is Yolkee's research");
 ok(!v.querySelector("[data-bw]")&&!/Browse yourself/.test(v.textContent),"no Browse yourself");
 // tab order
 await w.eval("loadTabOrder()");await W(100);
 const bar=[...d.querySelectorAll(".tabs > .tab")].filter(t=>!t.classList.contains("pt-off")&&!t.hidden).map(t=>t.dataset.tab||t.id);
 console.log("iPhone bar:",bar.join(", "));ok(bar.join(",")==="inbox,goals,calendar,chat,health,travel,yolkee","your saved bar: up to 6 with Chat in the middle, then Profile");
 console.log("sidebar:",[...d.querySelectorAll(".navrow[data-nav]")].map(r=>r.dataset.nav).slice(0,8).join(", "));ok(!d.querySelector(".nav-cut"),"no hint line in the sidebar");
 console.log(errs.length?"FAILED":"all good");process.exit(0);})();
