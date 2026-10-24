const fs=require("fs");const {JSDOM}=require("jsdom");const t=Math.floor(Date.now()/1000);
const MOCK={"/api/notebook":{items:[{id:"n1",kind:"meeting",title:"Lab meeting",preview:"RNA assay",ts:t-3600,minutes:42,status:"done"},{id:"n2",kind:"note",title:"Groceries",preview:"milk",ts:t-90000}],keep_audio:true}};
const dom=new JSDOM(fs.readFileSync("yolkee/static/index.html","utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/",beforeParse(w){w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async(u,o)=>{const p=new URL(u,"http://localhost/").pathname;if(p in MOCK)return {ok:true,status:200,json:async()=>MOCK[p]};if(o&&o.method==="POST")return {ok:true,status:200,json:async()=>({})};return new Promise(()=>{});};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(1500);const w=dom.window,d=w.document;w.location.hash="#/notes";await W(100);
 const t0=Date.now();await w.eval("loadNotes()");w.eval("typeof initSearch==='function'&&initSearch()");await W(500);
 for(let i=0;i<3;i++){await w.eval("loadNotes()");await W(100);}
 console.log("render time ok:",Date.now()-t0<5000);
 const v=d.querySelector("#v-notes");console.log("order:",[...v.children].map(c=>c.className||c.tagName).slice(0,6).join(" > "));
 console.log("title:",w.eval("tab()"),"| search boxes:",v.querySelectorAll(".sbar").length,"| bottom bar visible:",!!(d.querySelector("#nbBar")&&!d.querySelector("#nbBar").hidden));
 console.log("cards:",[...v.querySelectorAll(".nb-act b")].map(b=>b.textContent).join(","),"| notes:",v.querySelectorAll("[data-nb]").length,"| keep switch:",!!v.querySelector("#nbKeep"));
 let rec=0;w.recordNow=()=>rec++;w.eval("recordNow=()=>window.__rec=(window.__rec||0)+1");v.querySelector("#nbRec2").click();console.log("record tapped:",w.__rec===1);
 v.querySelector("#nbWrite2").click();await W(200);console.log("write sheet:",[...d.querySelectorAll(".sheet .sheet-nav b")].pop()?.textContent);
 process.exit(0);})();
